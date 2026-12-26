"""Checker tests: names, arity, shadowing, modules, main."""

from conftest import run_fail, run_src


def test_unknown_name():
    msg = run_fail('main = io.print(show(nothing))', "unknown name 'nothing'")


def test_arity_builtin():
    run_fail('main = io.print(show(len([1], 2)))', "takes 1 argument")
    run_fail('main = io.print(show(range(1)))', "takes 2 arguments")


def test_arity_user_function():
    run_fail('fn f(a, b) = a\nmain = io.print(show(f(1)))',
             "takes 2 arguments")
    run_fail('fn f(a) = a\nmain = io.print(show(f(1, 2)))',
             "takes 1 argument")


def test_shadowing_rejected():
    run_fail('fn f(x) =\n  let x = 1 in x\nmain = io.print("")',
             "already defined")
    run_fail('fn f(len) = len\nmain = io.print("")', "already defined")
    run_fail('let len = 5\nmain = io.print("")', "builtin")
    run_fail('fn io() = 1\nmain = io.print("")', "builtin module")
    run_fail('let x = 1\nlet x = 2\nmain = io.print("")', "duplicate")


def test_duplicate_params():
    run_fail('fn f(a, a) = a\nmain = io.print("")', "duplicate parameter")


def test_module_fields():
    out, _, _, _ = run_src('main = io.print(join(io.args, ","))', args=["a", "b"])
    assert out == "a,b\n"
    run_fail('main = io.printt("x")', "no field")
    run_fail('main = len.foo', "no fields")
    run_fail('main = io', "module namespace")
    run_fail('main = io.args(1)', "value, not a function")


def test_calling_non_functions():
    run_fail('main = let x = 5 in x(1)', "holds data")
    run_fail('let n = 5\nmain = n()', "not a function")
    run_fail('main = let r = {a = 1} in r.a()', "record field")


def test_main_rules():
    run_fail('main = main', "entry point")
    run_fail('main = io.print("a")\nmain = io.print("b")', "duplicate definition 'main'")


def test_result_shape():
    out, _, _, _ = run_src('main = io.print(show(ok(5)) + " " + show(fail("boom")))')
    assert out == ('{ok = true, value = 5, error = ""} '
                   '{ok = false, value = (), error = "boom"}\n')


def test_show_and_typeof():
    out, _, _, _ = run_src(
        'main = io.print(show([1, "a", true, (), {x = 2}]) + " " + typeOf(1.5))')
    assert out == '[1, "a", true, (), {x = 2}] float\n'
