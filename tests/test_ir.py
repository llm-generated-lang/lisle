"""IR pipeline tests: AST->IR->VM equivalence with the interpreter."""

from conftest import run_src
from lisle.parser import parse_source
from lisle.checker import check_program
from lisle.build import Compiler, count_slots
from lisle import builtins as B
from lisle import tasks, ir as irm
from lisle.values import Task, Rec

import io


PROGRAMS = [
    'main = io.print(show(fold(fn(a, x) => a + x, 0, range(1, 11))))',
    'main = io.print(join(map(fn(s) => s + "!", ["a", "b"]), "-"))',
    'main = io.print(show({a = 1, b = [true, "x"]}))',
    'main = io.print(show(let a = 1, b = a + 1 in a * b))',
    '''fn f(x) = x * 2
fn g(x) = f(x) + 1
main = io.print(show(g(10)))''',
    '''let base = 100
fn add(x) = base + x
main = io.print(show(map(add, [1, 2, 3])))''',
    'main = io.print(show(sortBy([{k = 2}, {k = 1}], fn(r) => r.k)))',
    'main = io.print(show(pick(1 < 2, "y", "n")))',
    'main = io.print(show(mod(-7, 3)) + " " + show(div(-7, 3)))',
    '''main =
  let r = {x = {y = 5}}
  in io.print(show(r.x.y + [1, 2, 3][2]))''',
]


def _run_interpreter(src):
    out, err, code, _ = run_src(src)
    return out, code


def _run_vm(src):
    defs = parse_source(src, "<vm>")
    mains = [d for d in defs if d.kind == "main"]
    assert len(mains) == 1
    check_program(defs)
    data = irm.program_to_ir(defs)
    # round-trip through JSON text (as the CLI and Throstle do)
    data = irm.ir_from_text(irm.ir_to_text(data))
    vdefs = irm.ir_to_defs(data)
    vtops = check_program(vdefs)
    B.set_program_args([])
    c = Compiler(vtops)
    c.build()
    code = c.expr(mains[0].body, mains[0].file)
    frame = [None] * count_slots(mains[0].body)
    v = code([frame])
    assert isinstance(v, Task)
    out = io.StringIO()
    err = io.StringIO()
    try:
        tasks.run_task(v, out=out, err=err)
        return out.getvalue(), 0
    except tasks.ExitProgram as e:
        return out.getvalue(), e.code


def test_ir_vm_matches_interpreter():
    for i, src in enumerate(PROGRAMS):
        a = _run_interpreter(src)
        b = _run_vm(src)
        assert a == b, "program %d diverged:\n%s\ninterp=%r vm=%r" % (i, src, a, b)


def test_ir_has_positions():
    defs = parse_source('main = io.print("x")', "pos.lisle")
    check_program(defs)
    data = irm.program_to_ir(defs)
    d = data["defs"][0]
    assert d["f"] == "pos.lisle" and d["p"] == [1, 1]
    body = d["b"]
    assert body["t"] == "call" and body["p"] == [1, 8]


def test_ir_json_roundtrip_is_stable():
    defs = parse_source(PROGRAMS[4], "s.lisle")
    check_program(defs)
    data = irm.program_to_ir(defs)
    t1 = irm.ir_to_text(data)
    t2 = irm.ir_to_text(irm.ir_from_text(t1))
    assert t1 == t2
