"""The `lisle` command-line interface.

Commands:
    lisle run FILE [FILE...] [-- ARG...]   run a program
    lisle check FILE [FILE...]             parse and check only
    lisle ir FILE [FILE...] -o OUT         compile to IR JSON
    lisle irun IRFILE [-- ARG...]          run an IR file on the VM
    lisle version                          print the version

Exit codes: 0 success; 1 runtime or data error; 2 usage, parse or
check error.
"""

import sys

from .errors import (LisleError, LisleParseError, LisleCheckError,
                     LisleRuntimeError, LisleCliError)
from .lexer import tokenize
from .parser import parse_source
from .checker import check_program
from .build import compile_program
from . import builtins as B
from . import tasks
from .values import Task, type_name
from . import ir as irm

USAGE = """usage: lisle <command> [arguments]

commands:
  run FILE [FILE...] [-- ARG...]   run a program (one or more .lisle files)
  check FILE [FILE...]             parse and check a program; no execution
  ir FILE [FILE...] -o OUT         compile a program to IR JSON
  irun IRFILE [-- ARG...]          run an IR file on the virtual machine
  version                          print the version
"""


def _load_source(path):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return f.read()
    except OSError as e:
        raise LisleCliError("cannot read %s: %s" % (path, e.strerror or str(e)))
    except UnicodeDecodeError as e:
        raise LisleCliError("cannot read %s: invalid UTF-8 (%s)" % (path, e.reason))


def _split_args(argv):
    """Split argv at '--': returns (front, program_args)."""
    if "--" in argv:
        i = argv.index("--")
        return argv[:i], argv[i + 1:]
    return argv, []


def _parse_files(paths):
    defs = []
    sources = {}
    for path in paths:
        text = _load_source(path)
        sources[path] = text
        defs.extend(parse_source(text, path))
    return defs, sources


def _need_main(defs):
    mains = [d for d in defs if d.kind == "main"]
    if not mains:
        raise LisleCheckError("no 'main' definition found; a program needs "
                              "exactly one: main = <task>", file=defs[0].file if defs else None)
    if len(mains) > 1:
        d = mains[1]
        raise LisleCheckError(
            "duplicate 'main' (also defined at %s:%d:%d); a program needs "
            "exactly one" % (mains[0].file, mains[0].line, mains[0].col),
            file=d.file, line=d.line, col=d.col)
    return mains[0]


def cmd_run(paths, prog_args):
    defs, sources = _parse_files(paths)
    main_def = _need_main(defs)
    tops = check_program(defs)
    B.set_program_args(prog_args)
    from .build import Compiler, count_slots
    c = Compiler(tops)
    c.build()
    main_code = c.expr(main_def.body, main_def.file)
    frame = [None] * count_slots(main_def.body)
    value = main_code([frame])
    if not isinstance(value, Task):
        raise LisleRuntimeError("main must evaluate to a task (built with "
                                "io.* or term.*), got %s" % type_name(value))
    try:
        result = tasks.run_task(value)
    except tasks.ExitProgram as e:
        return _clamp_exit(e.code)
    if isinstance(result, Task):
        raise LisleRuntimeError("main's task produced a task; finish the "
                                "chain with io.pure, or return the inner task")
    if isinstance(result, bool):
        return 0
    if isinstance(result, int):
        return _clamp_exit(result)
    if isinstance(result, type(None)):  # pragma: no cover
        return 0
    from .values import Rec
    if isinstance(result, Rec) and "ok" in result.fields:
        if result.fields["ok"] is False:
            msg = result.fields.get("error", "failed")
            sys.stderr.write("lisle: %s\n" % msg)
            return 1
        return 0
    return 0


def _clamp_exit(code):
    try:
        code = int(code)
    except (TypeError, ValueError):
        return 1
    if code < 0:
        code = 256 + (code % 256) if code > -256 else 1
    return code % 256


def cmd_check(paths):
    defs, sources = _parse_files(paths)
    _need_main(defs)
    check_program(defs)
    return 0


def cmd_ir(paths, out_path):
    defs, sources = _parse_files(paths)
    _need_main(defs)
    check_program(defs)
    data = irm.program_to_ir(defs)
    text = irm.ir_to_text(data)
    if out_path in (None, "-"):
        sys.stdout.write(text + "\n")
        return 0
    try:
        with open(out_path, "w", encoding="utf-8") as f:
            f.write(text + "\n")
    except OSError as e:
        raise LisleCliError("cannot write %s: %s" % (out_path, e.strerror or str(e)))
    return 0


def cmd_irun(ir_path, prog_args):
    text = _load_source(ir_path)
    data = irm.ir_from_text(text)
    defs = irm.ir_to_defs(data)
    main_def = _need_main(defs)
    tops = check_program(defs)
    B.set_program_args(prog_args)
    from .build import Compiler, count_slots
    c = Compiler(tops)
    c.build()
    main_code = c.expr(main_def.body, main_def.file)
    frame = [None] * count_slots(main_def.body)
    value = main_code([frame])
    if not isinstance(value, Task):
        raise LisleRuntimeError("main must evaluate to a task, got %s"
                                % type_name(value))
    try:
        result = tasks.run_task(value)
    except tasks.ExitProgram as e:
        return _clamp_exit(e.code)
    from .values import Rec
    if isinstance(result, Rec) and "ok" in result.fields:
        if result.fields["ok"] is False:
            sys.stderr.write("lisle: %s\n" % result.fields.get("error", "failed"))
            return 1
        return 0
    if isinstance(result, bool):
        return 0
    if isinstance(result, int):
        return _clamp_exit(result)
    return 0


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    sys.setrecursionlimit(100000)
    if not argv or argv[0] in ("-h", "--help", "help"):
        sys.stdout.write(USAGE)
        return 0
    cmd = argv[0]
    try:
        if cmd == "version" or cmd == "--version":
            from . import __version__
            sys.stdout.write("lisle %s\n" % __version__)
            return 0
        if cmd == "run":
            front, pargs = _split_args(argv[1:])
            if not front:
                raise LisleCliError("run needs at least one source file")
            return cmd_run(front, pargs)
        if cmd == "check":
            front, _ = _split_args(argv[1:])
            if not front:
                raise LisleCliError("check needs at least one source file")
            return cmd_check(front)
        if cmd == "ir":
            front, _ = _split_args(argv[1:])
            if not front:
                raise LisleCliError("ir needs at least one source file")
            out_path = None
            rest = []
            i = 0
            while i < len(front):
                if front[i] == "-o":
                    if i + 1 >= len(front):
                        raise LisleCliError("-o needs a path")
                    out_path = front[i + 1]
                    i += 2
                    continue
                rest.append(front[i])
                i += 1
            return cmd_ir(rest, out_path)
        if cmd == "irun":
            front, pargs = _split_args(argv[1:])
            if len(front) != 1:
                raise LisleCliError("irun needs exactly one IR file")
            return cmd_irun(front[0], pargs)
        raise LisleCliError("unknown command '%s'\n%s" % (cmd, USAGE))
    except LisleCliError as e:
        sys.stderr.write("lisle: %s\n" % e.message)
        return 2
    except LisleParseError as e:
        sys.stderr.write(e.render(_sources_for(argv)) + "\n")
        return 2
    except LisleCheckError as e:
        sys.stderr.write(e.render(_sources_for(argv)) + "\n")
        return 2
    except LisleRuntimeError as e:
        sys.stderr.write(e.render(_sources_for(argv)) + "\n")
        return 1
    except LisleError as e:
        sys.stderr.write("lisle: %s\n" % e.message)
        return 2
    except RecursionError:
        sys.stderr.write("lisle: internal stack overflow\n")
        return 1
    except BrokenPipeError:
        return 0


def _sources_for(argv):
    """Best-effort map of file path -> text for error rendering."""
    sources = {}
    for a in argv:
        if isinstance(a, str) and a.endswith(".lisle") and not a.startswith("-"):
            try:
                sources[a] = _load_source(a)
            except LisleCliError:
                pass
        elif isinstance(a, str) and a.endswith(".json"):
            try:
                sources[a] = _load_source(a)
            except LisleCliError:
                pass
    return sources


if __name__ == "__main__":
    sys.exit(main())
