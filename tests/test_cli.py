"""CLI behavior tests with real files and arguments."""

import os
import tempfile

from conftest import cli, ROOT


def test_run_hello():
    r = cli("run", "examples/hello.lisle")
    assert r.returncode == 0 and r.stdout == "Hello, World!\n"


def test_run_multiple_files():
    with tempfile.TemporaryDirectory() as td:
        a = os.path.join(td, "a.lisle")
        b = os.path.join(td, "b.lisle")
        with open(a, "w") as f:
            f.write('fn greet(who) = "hi " + who\n')
        with open(b, "w") as f:
            f.write('main = io.print(greet("lisle"))\n')
        r = cli("run", a, b)
        assert r.returncode == 0 and r.stdout == "hi lisle\n"


def test_program_args():
    r = cli("run", "examples/hello.lisle", "--", "x", "y")
    assert r.returncode == 0
    # args are visible via io.args (checked in a dedicated program below)
    with tempfile.TemporaryDirectory() as td:
        p = os.path.join(td, "args.lisle")
        with open(p, "w") as f:
            f.write('main = io.print(join(io.args, "|"))')
        r2 = cli("run", p, "--", "a", "b", "c")
        assert r2.stdout == "a|b|c\n"


def test_check_ok_and_bad():
    r = cli("check", "examples/fizzbuzz.lisle")
    assert r.returncode == 0
    with tempfile.TemporaryDirectory() as td:
        p = os.path.join(td, "bad.lisle")
        with open(p, "w") as f:
            f.write('main = if true then 1 else 2')
        r2 = cli("check", p)
        assert r2.returncode == 2
        assert "branchless" in r2.stderr
        assert "main.lisle" not in r2.stderr


def test_missing_file():
    r = cli("run", "/nonexistent/nope.lisle")
    assert r.returncode == 2 and "cannot read" in r.stderr


def test_no_main():
    with tempfile.TemporaryDirectory() as td:
        p = os.path.join(td, "nomain.lisle")
        with open(p, "w") as f:
            f.write('let x = 1')
        r = cli("run", p)
        assert r.returncode == 2 and "main" in r.stderr


def test_exit_codes():
    with tempfile.TemporaryDirectory() as td:
        p = os.path.join(td, "ex.lisle")
        with open(p, "w") as f:
            f.write('main = io.exit(3)')
        assert cli("run", p).returncode == 3
        p2 = os.path.join(td, "fail.lisle")
        with open(p2, "w") as f:
            f.write('main = io.readFile("/no/such/path")')
        assert cli("run", p2).returncode == 1


def test_ir_and_irun_equivalence():
    with tempfile.TemporaryDirectory() as td:
        out = os.path.join(td, "fb.ir.json")
        r = cli("ir", "examples/fizzbuzz.lisle", "-o", out)
        assert r.returncode == 0 and os.path.exists(out)
        r1 = cli("run", "examples/fizzbuzz.lisle")
        r2 = cli("irun", out)
        assert r2.returncode == 0
        assert r1.stdout == r2.stdout


def test_version():
    r = cli("version")
    assert r.returncode == 0 and r.stdout.startswith("lisle ")


def test_help():
    r = cli("--help")
    assert r.returncode == 0 and "usage" in r.stdout


def test_stdin_reading():
    with tempfile.TemporaryDirectory() as td:
        p = os.path.join(td, "echo.lisle")
        with open(p, "w") as f:
            f.write('main = io.bind(io.readStdin(), fn(r) => '
                    'pick(r.ok, io.write(r.value), io.eprint(r.error)))')
        r = cli("run", p, stdin_text="hi there\n")
        assert r.returncode == 0 and r.stdout == "hi there\n"
