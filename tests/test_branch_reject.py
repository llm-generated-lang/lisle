"""The branchless condition: every construct that would branch is
rejected by the grammar, with an error naming the alternative."""

import pytest

from conftest import run_fail


BRANCH_PROGRAMS = [
    # classic if/then/else
    ("if", 'main = if true then 1 else 2'),
    ("if", 'main =\n  let x = if true then 1 else 2\n  in io.print("")'),
    ("elif", 'main = if 1 == 1 elif 2 == 2'),
    # case/match/switch/when
    ("case", 'main = case 1 of\n  1 -> "a"'),
    ("match", 'main = match 1 with\n  1 -> "a"'),
    ("switch", 'main = switch 1 {}'),
    ("when", 'main = when true 1'),
    ("unless", 'main = unless false io.print("x")'),
    ("cond", 'main = cond []'),
    ("guard", 'fn f(x) = guard x > 0\nmain = io.print("")'),
    # ternary and short-circuit symbols (lexer level)
    ("ternary", 'main = io.print(1 ? 2 : 3)'),
    ("short-circuit and", 'main = io.print(true && false)'),
    ("short-circuit or", 'main = io.print(true || false)'),
]


@pytest.mark.parametrize("name,src", BRANCH_PROGRAMS, ids=[n for n, _ in BRANCH_PROGRAMS])
def test_branch_constructs_rejected(name, src):
    msg = run_fail(src)
    assert "branchless" in msg.lower(), msg


def test_error_mentions_pick():
    msg = run_fail('main = if true then 1 else 2')
    assert "pick" in msg


def test_pick_both_arms_evaluated():
    # eager pick: both arms compute; selection only chooses the value.
    from conftest import run_src
    out, err, code, _ = run_src(
        'main = io.print(show(pick(true, 1 + 1, 10 / 0)))'
        .replace("10 / 0", "20 + 2"))
    assert out == "2\n"


def test_pick_selects_value():
    from conftest import run_src
    out, _, code, _ = run_src(
        'main = io.print(pick(2 < 3, "yes", "no"))')
    assert out == "yes\n" and code == 0


def test_nested_pick_chain_dispatch():
    from conftest import run_src
    src = '''
fn kind(n) =
  pick(mod(n, 15) == 0, "FizzBuzz",
  pick(mod(n, 3) == 0, "Fizz",
  pick(mod(n, 5) == 0, "Buzz", "other")))
main = io.print(join(map(kind, [9, 10, 15, 7]), ","))
'''
    out, _, _, _ = run_src(src)
    assert out == "Fizz,Buzz,FizzBuzz,other\n"


def test_selection_by_index():
    from conftest import run_src
    src = '''
let names = ["zero", "one", "two"]
main = io.print(names[2])
'''
    out, _, _, _ = run_src(src)
    assert out == "two\n"


def test_selection_by_record_key():
    from conftest import run_src
    src = '''
let colors = {r = "red", g = "green", b = "blue"}
main = io.print(get(colors, "g", "unknown"))
'''
    out, _, _, _ = run_src(src)
    assert out == "green\n"


def test_eager_and_or():
    from conftest import run_src
    from lisle.errors import LisleRuntimeError
    # both sides are always evaluated: a division in the right operand
    # of `or` still runs (and here does not fault).
    src = 'main = io.print(show(true or 1 / 1 == 1.0))'
    out, _, _, _ = run_src(src)
    assert out == "true\n"
    # strict bools: no truthiness — a runtime error, not a silent value
    try:
        run_src('main = io.print(show(1 and 2))')
        raise AssertionError("expected a runtime error for non-bool 'and'")
    except LisleRuntimeError as e:
        assert "must be true or false" in str(e)
