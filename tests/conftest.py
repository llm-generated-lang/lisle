"""Shared helpers for the Lisle test suite."""

import io
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LISLE = os.path.join(ROOT, "bin", "lisle")

sys.path.insert(0, ROOT)

from lisle.parser import parse_source            # noqa: E402
from lisle.checker import check_program          # noqa: E402
from lisle.build import Compiler, count_slots    # noqa: E402
from lisle import builtins as B                  # noqa: E402
from lisle import tasks                          # noqa: E402
from lisle.values import Task, Rec               # noqa: E402
from lisle.errors import LisleError              # noqa: E402


def run_src(src, args=None, stdin_text=None):
    """Run a program in-process.  Returns (stdout, stderr, exit_code, value)."""
    import contextlib
    defs = parse_source(src, "<test>")
    mains = [d for d in defs if d.kind == "main"]
    assert len(mains) == 1, "test program needs exactly one main"
    tops = check_program(defs)
    B.set_program_args(args or [])
    c = Compiler(tops)
    c.build()
    code = c.expr(mains[0].body, mains[0].file)
    frame = [None] * count_slots(mains[0].body)
    value = code([frame])
    assert isinstance(value, Task)
    out, err = io.StringIO(), io.StringIO()
    real_stdin = sys.stdin
    if stdin_text is not None:
        sys.stdin = io.StringIO(stdin_text)
        sys.stdin.buffer = io.BytesIO(stdin_text.encode("utf-8"))
    try:
        try:
            result = tasks.run_task(value, out=out, err=err)
            code_ = 0
        except tasks.ExitProgram as e:
            result, code_ = None, e.code
    finally:
        sys.stdin = real_stdin
    if isinstance(result, Rec) and result.fields.get("ok") is False:
        err.write(result.fields.get("error", "failed"))
        code_ = 1
    return out.getvalue(), err.getvalue(), code_, result


def run_fail(src, fragment=None):
    """Assert that a program is rejected (parse or check); optionally
    require the message to contain `fragment`.  Returns the message."""
    try:
        parse_source(src, "<test>")
        defs = parse_source(src, "<test>")
        check_program(defs)
    except LisleError as e:
        msg = str(e)
        if fragment is not None:
            assert fragment in msg, "expected %r in error, got: %s" % (fragment, msg)
        return msg
    raise AssertionError("expected the program to be rejected:\n" + src)


def cli(*args, stdin_text=None, cwd=None):
    """Run bin/lisle as a subprocess; returns CompletedProcess."""
    return subprocess.run(
        [LISLE] + list(args), capture_output=True, text=True,
        input=stdin_text, cwd=cwd or ROOT, timeout=120)
