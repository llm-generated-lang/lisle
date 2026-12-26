"""Semantic tests for the standard library, driven through programs."""

from conftest import run_src, run_fail


def ev(expr):
    out, _, code, _ = run_src('main = io.print(show(%s))' % expr)
    assert code == 0
    return out[:-1]  # strip newline


def evs(expr):
    """Evaluate and print the result raw (for string-valued results)."""
    out, _, code, _ = run_src('main = io.print(%s)' % expr)
    assert code == 0
    return out[:-1]


def test_arithmetic():
    assert ev("7 + 2 * 3") == "13"
    assert ev("7 / 2") == "3.5"
    assert ev("7 div 2") == "3"
    assert ev("-7 mod 3") == "2"          # sign follows the divisor
    assert ev("pow(2, 62)") == "4611686018427387904"
    assert evs("intToStr(pow(10, 25))") == "10000000000000000000000000"


def test_float_ops():
    assert ev("fixed(3.14159, 2)") == '"3.14"'
    assert ev("floor(2.7)") == "2"
    assert ev("ceil(2.1)") == "3"
    assert ev("round(2.5)") == "2"        # banker's rounding
    assert ev("round(3.5)") == "4"
    assert ev("sqrt(144.0)") == "12.0"
    assert ev("intOf(2.9)") == "2"


def test_string_ops():
    assert evs('join(split("a,b,c", ","), "|")') == 'a|b|c'
    assert evs('join(splitLines("x\\ny\\n"), "/")') == 'x/y/'
    assert ev('len("héllo")') == "5"
    assert evs('sub("hello", 1, 3)') == 'el'
    assert evs('replace("aaa", "a", "bb")') == 'bbbbbb'
    assert ev('indexOf("hello", "ll")') == '{ok = true, value = 2, error = ""}'
    assert ev('startsWith("lisle", "li")') == "true"
    assert evs('padStart("7", 3, "0")') == '007'
    assert evs('padEnd("7", 3, ".")') == '7..'
    assert evs('upper("abc") + lower("DEF")') == 'ABCdef'
    assert evs('trim("  hi  ")') == 'hi'
    assert evs('codeStr(0x1F600)') == '\U0001F600'


def test_utf8_roundtrip():
    out, _, code, _ = run_src(
        'main = io.print(show(strFromUtf8(utf8Bytes("héllo wörld")).ok))')
    assert out == "true\n"
    out, _, _, _ = run_src(
        'main = io.print(show(len(utf8Bytes("é"))))')
    assert out == "2\n"
    # invalid UTF-8 is reported as data, not a crash
    out, _, _, _ = run_src(
        'main = io.print(show(strFromUtf8([255, 254]).ok))')
    assert out == "false\n"


def test_lists():
    assert ev("rev(range(1, 4))") == "[3, 2, 1]"
    assert ev("append([1], [2, 3])") == "[1, 2, 3]"
    assert ev("concat([[1], [], [2, 3]])") == "[1, 2, 3]"
    assert ev("zip([1, 2], [\"a\", \"b\"])") == '[[1, "a"], [2, "b"]]'
    assert ev("sortBy([{k = \"b\", v = 2}, {k = \"a\", v = 1}], fn(r) => r.k)")
    assert ev("take(range(1, 10), 3)") == "[1, 2, 3]"
    assert ev("drop(range(1, 10), 7)") == "[8, 9]"
    assert ev("slice(range(1, 10), 2, 5)") == "[3, 4, 5]"
    assert ev("sum(range(1, 11))") == "55"
    assert ev("maxOf([3, 9, 2]).value") == "9"
    assert ev("maxOf([]).ok") == "false"
    assert ev("all([2, 4], fn(x) => mod(x, 2) == 0)") == "true"
    assert ev("any([1, 3], fn(x) => x > 2)") == "true"
    assert ev("elem(2, [1, 2, 3])") == "true"
    assert ev("findIndexOr([5, 6, 7], fn(x) => x > 5, -1)") == "1"
    assert ev("setAt([1, 2, 3], 1, 9)") == "[1, 9, 3]"
    assert ev("scan(fn(a, x) => a + x, 0, [1, 2, 3])") == "[1, 3, 6]"
    assert ev("sortBy([[2, 1], [1, 9], [2, 0]], fn(x) => x)") == "[[1, 9], [2, 0], [2, 1]]"


def test_records():
    out, _, _, _ = run_src('''
main =
  let r = {a = 1, b = 2}
  in io.print(show(keys(r)) + " " + show(has(r, "b")) + " " +
              show(get(r, "z", 99)) + " " + show(recSet(r, "c", 3).c))
''')
    assert out == '["a", "b"] true 99 3\n'
    out, _, _, _ = run_src('''
main =
  let a = {x = 1, y = 2}
  let b = {y = 9, z = 3}
  in io.print(show(recMerge(a, b)))
''')
    assert out == '{x = 1, y = 9, z = 3}\n'


def test_results():
    assert ev('unwrapOr(ok(42), 0)') == "42"
    assert ev('unwrapOr(fail("x"), 0)') == "0"
    assert evs('errOf(fail("boom"))') == 'boom'
    assert ev('isOk(ok(1)) and not isOk(fail("y"))') == "true"


def test_errors_are_data_not_crashes():
    # fallible operations return Results the program can pick on
    out, err, code, _ = run_src('''
main =
  let r = strToInt("12x")
  in io.print(pick(r.ok, show(r.value), "bad input: " + r.error))
''')
    assert out.startswith("bad input:") and code == 0


def test_division_by_zero_is_error():
    from conftest import cli
    import tempfile, os
    with tempfile.TemporaryDirectory() as td:
        p = os.path.join(td, "dz.lisle")
        with open(p, "w") as f:
            f.write('main = io.print(show(1 / 0))')
        r = cli("run", p)
        assert r.returncode == 1 and "division by zero" in r.stderr


def test_halt():
    from conftest import cli
    import tempfile, os
    with tempfile.TemporaryDirectory() as td:
        p = os.path.join(td, "h.lisle")
        with open(p, "w") as f:
            f.write('main = halt("custom failure")')
        r = cli("run", p)
        assert r.returncode == 1 and "custom failure" in r.stderr


def test_char_width():
    assert ev('charWidth("a")') == "1"
    assert ev('charWidth("中")') == "2"
    assert ev('charWidth("\\u{200B}")') == "0"


def test_int_to_base():
    assert evs('intToBase(255, 16)') == 'ff'
    assert evs('intToBase(-5, 2)') == '-101'
    assert evs('intToBase(0, 7)') == '0'
