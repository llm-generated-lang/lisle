"""Parser tests: layout, records, lambdas, precedence, definitions."""

from conftest import run_fail, run_src


def test_definitions_and_layout():
    out, _, code, _ = run_src('''
fn add(a, b) =
  let s = a + b
  in s

let ten = 10

main = io.print(show(add(2, ten)))
''')
    assert out == "12\n" and code == 0


def test_def_must_start_at_column_1():
    run_fail('  main = io.print("")', "definition")


def test_expression_continuation_indented():
    out, _, _, _ = run_src('''
main =
  io.print(show(
    1 +
    2))
''')
    assert out == "3\n"


def test_def_starter_in_operand_rejected():
    run_fail('main = 1 +\nlet x = 2', "appears where a value is expected")


def test_records_and_updates():
    out, _, _, _ = run_src('''
main = io.print(show({a = 1, b = "x"}))
''')
    assert out == '{a = 1, b = "x"}\n'
    out, _, _, _ = run_src('''
main =
  let r = {a = 1, b = 2}
  let r2 = {r | b = 9, c = 3}
  in io.print(show(r2))
''')
    assert out == '{a = 1, b = 9, c = 3}\n'
    out, _, _, _ = run_src('''
main =
  let r = {a = 1}
  in io.print(show({r | a = 2}))
''')
    assert out == "{a = 2}\n"


def test_duplicate_record_field_rejected():
    run_fail('main = io.print(show({a = 1, a = 2}))', "duplicate field")


def test_let_sequences():
    out, _, _, _ = run_src('''
main =
  let a = 1
  let b = a + 1
  let c = b + 1
  in io.print(show(a + b + c))
''')
    assert out == "6\n"
    out, _, _, _ = run_src('main = io.print(show(let a = 1, b = a + 1 in b))')
    assert out == "2\n"


def test_let_implicit_body():
    # sequential bindings may be followed by the body without 'in'
    out, _, _, _ = run_src("fn f(x) =\n  let a = x\n  a + 1\n\nmain = io.print(show(f(2)))")
    assert out == "3\n"
    out, _, _, _ = run_src("main = io.print(show(let a = 1\n  a + 1))")
    assert out == "2\n"
    # a col-1 'let' after a complete binding starts a new definition,
    # so an unfinished let-expression still errors
    run_fail('fn f(x) =\n  let a = x\nlet g = 2', "expected")
    run_fail("main = let a = 1 let b = 2", "expected")


def test_div_mod_both_forms():
    out, _, _, _ = run_src('main = io.print(show(7 div 2) + " " + show(7 mod 2))')
    assert out == "3 1\n"
    out, _, _, _ = run_src('main = io.print(show(div(7, 2)) + " " + show(mod(7, 2)))')
    assert out == "3 1\n"


def test_comparisons_do_not_chain():
    run_fail('main = io.print(show(1 < 2 < 3))', "chain")


def test_precedence():
    out, _, _, _ = run_src('main = io.print(show(2 + 3 * 4) + " " + show(-2 * 3) + " " + show(not true))')
    assert out == "14 -6 false\n"
    out, _, _, _ = run_src('main = io.print(show(1 + 2 == 3 and 4 < 5))')
    assert out == "true\n"


def test_lambdas():
    out, _, _, _ = run_src('main = io.print(show((fn(x, y) => x * y)(6, 7)))')
    assert out == "42\n"
    out, _, _, _ = run_src('''
main =
  let mul = fn(a, b) => a * b
  in io.print(show(mul(3, 4)))
''')
    assert out == "12\n"


def test_indexing_and_fields():
    out, _, _, _ = run_src('''
let m = [[1, 2], [3, 4]]
main = io.print(show(m[1][0]) + " " + show({a = {b = 7}}.a.b))
''')
    assert out == "3 7\n"


def test_index_out_of_bounds_is_runtime_error():
    from conftest import cli
    import tempfile, os
    with tempfile.TemporaryDirectory() as td:
        p = os.path.join(td, "oob.lisle")
        with open(p, "w") as f:
            f.write('main = io.print(show([1, 2][5]))')
        r = cli("run", p)
        assert r.returncode == 1
        assert "out of bounds" in r.stderr


def test_negative_numbers():
    out, _, _, _ = run_src('main = io.print(show(-5) + " " + show(2 - -3) + " " + show(-x))'
                           .replace("-x", "-(1 - 4)"))
    assert out == "-5 5 3\n"


def test_string_multiline_expr_in_call():
    out, _, _, _ = run_src('''
main = io.print(join(
  ["a",
   "b"],
  "-"))
''')
    assert out == "a-b\n"


def test_main_cannot_be_called():
    run_fail('main = main', "entry point")
    run_fail('fn f() = main\nmain = io.print("")', "entry point")


def test_comments_between_defs():
    out, _, _, _ = run_src('''
-- leading comment
fn one() = 1
-- another
let two = 2
main = io.print(show(one() + two))  -- trailing
''')
    assert out == "3\n"
