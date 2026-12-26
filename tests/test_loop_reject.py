"""The loopless condition: recursion (direct, mutual, and through
combinators), value cycles, and functions stored in data are all
rejected statically, with errors that name the loopless alternative."""

import pytest

from conftest import run_fail, run_src


LOOP_PROGRAMS = [
    ("while", 'main = while true io.print("x")'),
    ("for", 'main = for x in [1] io.print("x")'),
    ("loop", 'main = loop io.print("x")'),
    ("until", 'main = until false io.print("x")'),
    ("break", 'main =\n  let x = 1\n  in io.print("")\n  break'),
    ("continue", 'fn f(x) = continue\nmain = io.print("x")'),
    ("goto", 'main = goto end'),
    ("rec", 'fn f(x) = rec f(x - 1)\nmain = io.print("x")'),
    ("fix", 'fn f(x) = fix f\nmain = io.print("x")'),
    ("do-end", 'main = do io.print("a") end'),
]

RECURSION_PROGRAMS = [
    ("self recursion",
     'fn down(n) = pick(n == 0, 0, down(n - 1))\nmain = io.print(show(down(3)))'),
    ("mutual recursion",
     'fn even(n) = pick(n == 0, true, odd(n - 1))\n'
     'fn odd(n) = pick(n == 0, false, even(n - 1))\n'
     'main = io.print(show(even(4)))'),
    ("three-way cycle",
     'fn a(x) = b(x)\nfn b(x) = c(x)\nfn c(x) = a(x)\nmain = io.print("")'),
    ("recursion through map",
     'fn evil(x) = map(evil, [x])\nmain = io.print("")'),
    ("recursion through fold",
     'fn evil(x) = fold(fn(a, y) => a, 0, [1])\nfn caller(x) = evil(caller(x))\nmain = io.print("")'),
    ("recursion through let-bound lambda",
     'fn f(x) =\n  let g = fn(y) => f(y) in g(x)\nmain = io.print("")'),
]

VALUE_CYCLES = [
    ("direct cycle", 'let a = b\nlet b = a\nmain = io.print("")'),
    ("self reference", 'let a = [1, a]\nmain = io.print("")'),
    ("cycle through a call",
     'fn f(x) = g\nlet g = f(1)\nmain = io.print("")'),
]

FN_IN_DATA = [
    ("lambda in list",
     'main =\n  let fs = [fn(x) => x]\n  in io.print("")'),
    ("lambda in record",
     'main =\n  let r = {f = fn(x) => x}\n  in io.print("")'),
    ("function to user function",
     'fn apply(f, x) = f(x)\nmain = io.print("")'),
    ("builtin function in list",
     'main =\n  let fs = [io.print]\n  in io.print("")'),
]


@pytest.mark.parametrize("name,src", LOOP_PROGRAMS, ids=[n for n, _ in LOOP_PROGRAMS])
def test_loop_words_rejected(name, src):
    msg = run_fail(src)
    assert "loopless" in msg.lower(), msg


@pytest.mark.parametrize("name,src", RECURSION_PROGRAMS, ids=[n for n, _ in RECURSION_PROGRAMS])
def test_recursion_rejected(name, src):
    msg = run_fail(src)
    assert "loop detected" in msg, msg


def test_cycle_path_is_reported():
    msg = run_fail('fn even(n) = pick(n == 0, true, odd(n - 1))\n'
                   'fn odd(n) = pick(n == 0, false, even(n - 1))\n'
                   'main = io.print("")')
    assert "even -> odd -> even" in msg


@pytest.mark.parametrize("name,src", VALUE_CYCLES, ids=[n for n, _ in VALUE_CYCLES])
def test_value_cycles_rejected(name, src):
    msg = run_fail(src)
    assert "value cycle" in msg, msg


@pytest.mark.parametrize("name,src", FN_IN_DATA, ids=[n for n, _ in FN_IN_DATA])
def test_functions_not_data(name, src):
    msg = run_fail(src)
    assert "functions are not data" in msg, msg


def test_terminating_fold_passes():
    out, _, code, _ = run_src(
        'main = io.print(show(fold(fn(a, x) => a + x, 0, range(1, 101))))')
    assert out == "5050\n" and code == 0


def test_nested_folds_pass():
    src = '''
fn rowTotal(r) = fold(fn(a, x) => a + x, 0, r)
let grid = [[1, 2, 3], [4, 5, 6], [7, 8, 9]]
main = io.print(show(fold(fn(a, r) => a + rowTotal(r), 0, grid)))
'''
    out, _, _, _ = run_src(src)
    assert out == "45\n"


def test_dead_lambda_does_not_create_cycle():
    # A lambda that is never used must not make the program look cyclic.
    src = '''
fn helper(x) = map(other, [x])
fn other(x) = x + 1
fn quiet(x) =
  let dead = fn(y) => helper(y)
  in x + 1
main = io.print(show(quiet(1)))
'''
    out, _, _, _ = run_src(src)
    assert out == "2\n"


def test_fold_until_stops_early():
    src = '''
fn step(acc, x) = {stop = x > 5, value = pick(x > 5, acc, acc + x)}
main = io.print(show(foldUntil(step, 0, range(1, 100))))
'''
    out, _, _, _ = run_src(src)
    assert out == "15\n"


def test_iterate_is_bounded():
    src = '''
fn dbl(n) = n * 2
main = io.print(show(iterate(5, 1, dbl)))
'''
    out, _, _, _ = run_src(src)
    assert out == "[1, 2, 4, 8, 16]\n"
