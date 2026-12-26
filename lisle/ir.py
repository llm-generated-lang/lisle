"""The Lisle IR: a JSON-serializable, position-annotated program form.

The IR is the contract between front ends and the VM.  Two compilers
produce it: the reference front end (`lisle ir`, implemented here from
the checked AST) and Throstle, the self-hosting compiler written in
Lisle itself.  `lisle irun` executes an IR file on the VM, which
compiles IR nodes to the same runtime closures the interpreter uses.

Schema (JSON):

    {"lisleIr": 1,
     "defs": [ def, ... ]}

    def  := {"k": "fn",   "n": name, "ps": [name...], "b": expr,
             "f": file, "p": [line, col]}
          | {"k": "let",   "n": name, "b": expr, "f": file, "p": [line, col]}
          | {"k": "main",  "n": "main", "b": expr, "f": file, "p": [line, col]}

    expr := {"t":"int","v":n,"p":[l,c]}     | {"t":"float","v":x,"p":...}
          | {"t":"str","v":s,"p":...}       | {"t":"bool","v":b,"p":...}
          | {"t":"unit","p":...}
          | {"t":"name","n":name,"r":ref,"p":...}
          | {"t":"list","xs":[expr...],"p":...}
          | {"t":"rec","fs":[[name,expr]...],"p":...}
          | {"t":"upd","b":expr,"fs":[[name,expr]...],"p":...}
          | {"t":"field","o":expr,"n":name,"r":ref?,"p":...}
          | {"t":"idx","o":expr,"i":expr,"p":...}
          | {"t":"call","f":expr,"as":[expr...],"p":...}
          | {"t":"lam","ps":[name...],"b":expr,"p":...}
          | {"t":"let","bs":[[name,expr]...],"b":expr,"p":...}
          | {"t":"bin","op":op,"l":expr,"r":expr,"p":...}
          | {"t":"un","op":op,"e":expr,"p":...}

    ref  := ["L", depth, slot]                    local slot access
          | ["T", name, is_function(0|1)]         top-level definition
          | ["B", name]                           flat builtin (value)
          | ["MOD", name]                         module namespace
          | ["MF", mod, field]                    module function
          | ["MC", mod, field]                    module constant
          | ["U"]                                 unresolved (checked programs
                                                  never contain this)
"""

import json

from .errors import LisleError
from .astnodes import (
    IntLit, FloatLit, StrLit, BoolLit, UnitLit, NameLit, ListLit, RecLit,
    RecUpd, FieldAcc, IndexAcc, Call, Lambda, LetExpr, BinOp, UnOp, Def,
)

IR_VERSION = 1


# ----------------------------------------------------------------------
# AST (checked, annotated) -> IR dict
def ref_to_json(ref):
    kind = ref[0]
    if kind == "local":
        return ["L", ref[1], ref[2]]
    if kind == "top":
        return ["T", ref[1].name, 1 if ref[2] else 0]
    if kind == "builtin":
        return ["B", ref[1]]
    if kind == "module":
        return ["MOD", ref[1]]
    if kind == "modfield":
        return ["MF", ref[1], ref[2]]
    if kind == "modconst":
        return ["MC", ref[1], ref[2]]
    return ["U"]


def expr_to_ir(node):
    t = node.__class__
    p = [node.line, node.col]
    if t is IntLit:
        return {"t": "int", "v": node.value, "p": p}
    if t is FloatLit:
        return {"t": "float", "v": node.value, "p": p}
    if t is StrLit:
        return {"t": "str", "v": node.value, "p": p}
    if t is BoolLit:
        return {"t": "bool", "v": node.value, "p": p}
    if t is UnitLit:
        return {"t": "unit", "p": p}
    if t is NameLit:
        return {"t": "name", "n": node.name, "r": ref_to_json(node.ref), "p": p}
    if t is ListLit:
        return {"t": "list", "xs": [expr_to_ir(x) for x in node.items], "p": p}
    if t is RecLit:
        return {"t": "rec", "fs": [[n, expr_to_ir(e)] for n, e in node.fields], "p": p}
    if t is RecUpd:
        return {"t": "upd", "b": expr_to_ir(node.base),
                "fs": [[n, expr_to_ir(e)] for n, e in node.fields], "p": p}
    if t is FieldAcc:
        d = {"t": "field", "o": expr_to_ir(node.obj), "n": node.name, "p": p}
        if node.ref is not None and node.ref[0] in ("modfield", "modconst", "unknown"):
            d["r"] = ref_to_json(node.ref)
        return d
    if t is IndexAcc:
        return {"t": "idx", "o": expr_to_ir(node.obj), "i": expr_to_ir(node.idx), "p": p}
    if t is Call:
        return {"t": "call", "f": expr_to_ir(node.callee),
                "as": [expr_to_ir(a) for a in node.args], "p": p}
    if t is Lambda:
        return {"t": "lam", "ps": list(node.params), "b": expr_to_ir(node.body), "p": p}
    if t is LetExpr:
        return {"t": "let", "bs": [[n, expr_to_ir(e)] for n, e in node.bindings],
                "ss": list(node.slots or []),
                "b": expr_to_ir(node.body), "p": p}
    if t is BinOp:
        return {"t": "bin", "op": node.op, "l": expr_to_ir(node.left),
                "r": expr_to_ir(node.right), "p": p}
    if t is UnOp:
        return {"t": "un", "op": node.op, "e": expr_to_ir(node.operand), "p": p}
    raise LisleError("internal: cannot lower node %r" % t.__name__)


def program_to_ir(defs):
    out = []
    for d in defs:
        base = {"n": d.name, "b": expr_to_ir(d.body), "f": d.file,
                "p": [d.line, d.col]}
        if d.kind == "fn":
            base["k"] = "fn"
            base["ps"] = list(d.params)
        else:
            base["k"] = d.kind
        out.append(base)
    return {"lisleIr": IR_VERSION, "defs": out}


def ir_to_text(ir):
    return json.dumps(ir, indent=1, sort_keys=True, ensure_ascii=False)


def ir_from_text(text):
    data = json.loads(text)
    if not isinstance(data, dict) or data.get("lisleIr") != IR_VERSION:
        raise LisleError("not a Lisle IR file (expected lisleIr = %d)" % IR_VERSION)
    return data


# ----------------------------------------------------------------------
# IR dict -> checked AST (with refs), ready for the closure compiler
def ref_from_json(r):
    kind = r[0]
    if kind == "L":
        return ("local", r[1], r[2], True)
    if kind == "T":
        return ("top", _TopMarker(r[1]), bool(r[2]))
    if kind == "B":
        return ("builtin", r[1])
    if kind == "MOD":
        return ("module", r[1])
    if kind == "MF":
        return ("modfield", r[1], r[2])
    if kind == "MC":
        return ("modconst", r[1], r[2])
    return ("unknown",)


class _TopMarker:
    """Lightweight stand-in for a Def when building AST from IR.

    build.py only needs `.name` for top-level references.
    """
    __slots__ = ("name",)

    def __init__(self, name):
        self.name = name


def _pos(d):
    p = d.get("p", [0, 0])
    return p[0], p[1]


def ir_to_expr(e):
    t = e["t"]
    line, col = _pos(e)
    if t == "int":
        return IntLit(e["v"], line, col)
    if t == "float":
        return FloatLit(e["v"], line, col)
    if t == "str":
        return StrLit(e["v"], line, col)
    if t == "bool":
        return BoolLit(e["v"], line, col)
    if t == "unit":
        return UnitLit(line, col)
    if t == "name":
        n = NameLit(e.get("n") or _ref_name(e["r"]), line, col)
        n.ref = ref_from_json(e["r"])
        return n
    if t == "list":
        return ListLit([ir_to_expr(x) for x in e["xs"]], line, col)
    if t == "rec":
        return RecLit([(n, ir_to_expr(x)) for n, x in e["fs"]], line, col)
    if t == "upd":
        return RecUpd(ir_to_expr(e["b"]),
                      [(n, ir_to_expr(x)) for n, x in e["fs"]], line, col)
    if t == "field":
        f = FieldAcc(ir_to_expr(e["o"]), e["n"], line, col)
        if "r" in e:
            f.ref = ref_from_json(e["r"])
        return f
    if t == "idx":
        return IndexAcc(ir_to_expr(e["o"]), ir_to_expr(e["i"]), line, col)
    if t == "call":
        return Call(ir_to_expr(e["f"]), [ir_to_expr(a) for a in e["as"]], line, col)
    if t == "lam":
        return Lambda(list(e["ps"]), ir_to_expr(e["b"]), line, col)
    if t == "let":
        le = LetExpr([(n, ir_to_expr(x)) for n, x in e["bs"]],
                     ir_to_expr(e["b"]), line, col)
        le.slots = list(e.get("ss", list(range(len(e["bs"])))))
        return le
    if t == "bin":
        return BinOp(e["op"], ir_to_expr(e["l"]), ir_to_expr(e["r"]), line, col)
    if t == "un":
        return UnOp(e["op"], ir_to_expr(e["e"]), line, col)
    raise LisleError("internal: bad IR node type '%s'" % t)


def _ref_name(r):
    kind = r[0]
    if kind == "T":
        return r[1]
    if kind == "B":
        return r[1]
    if kind in ("MF", "MC"):
        return r[2]
    return "<ref>"


def ir_to_defs(data):
    defs = []
    for d in data["defs"]:
        line, col = _pos(d)
        kind = d["k"]
        params = list(d.get("ps", []))
        body = ir_to_expr(d["b"])
        dd = Def(kind, d["n"], params, body, line, col, d.get("f", "<ir>"))
        defs.append(dd)
    return defs
