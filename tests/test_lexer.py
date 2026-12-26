"""Lexer tests: tokens, positions, escapes, comments."""

from conftest import run_fail
from lisle.lexer import tokenize
from lisle.tokens import Token


def toks(src):
    return [t for t in tokenize(src, "<test>") if t.kind != "eof"]


def test_int_float_hex():
    ts = toks("12 0 0x1F 3.5 1.5e3 2E-2 1_000_000")
    assert [t.value for t in ts] == [12, 0, 31, 3.5, 1500.0, 0.02, 1000000]
    assert ts[3].kind == "float" and ts[2].kind == "int"


def test_positions():
    ts = toks("main = 5\nio.print(\"x\")")
    assert (ts[0].line, ts[0].col) == (1, 1)
    assert (ts[2].line, ts[2].col) == (1, 8)
    assert (ts[3].line, ts[3].col) == (2, 1)


def test_string_escapes():
    ts = toks('"a\\n\\t\\r\\0\\"\\\\\\e\\u{1F600}b"')
    assert ts[0].value == "a\n\t\r\0\"\\\x1b\U0001F600b"


def test_string_bad_escape():
    run_fail('main = io.print("\\q")', "unknown escape")


def test_string_unterminated():
    run_fail('main = io.print("abc')


def test_comments():
    ts = toks("-- a comment\nmain = 1 -- trailing\n-- more\nlet x = 2")
    assert [t.value for t in ts] == ["main", "=", 1, "let", "x", "=", 2]


def test_operators():
    ts = toks("== != <= >= => >> < > = + - * / ( ) [ ] { } , . |")
    kinds = [(t.kind, t.value) for t in ts]
    assert ("op", "==") in kinds and ("op", ">>") in kinds and ("op", "=>") in kinds


def test_short_circuit_symbols_rejected():
    run_fail("main = io.print(1 && 2)", "&&")
    run_fail("main = io.print(1 || 2)", "||")
    run_fail("main = io.print(1 ? 2 : 3)", "?")
