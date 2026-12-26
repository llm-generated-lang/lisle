"""Closure compiler: checked AST -> Python closures.

The checker has already resolved every name (NameLit.ref) and enforced
the branchless/loopless conditions, so compilation is a straightforward
translation.  Each Lisle function body becomes a Python function taking
an environment chain `env` (a list of frames, innermost first); `let`
bindings allocate slots in the innermost frame; lambdas capture the
chain at their definition site.
"""

from .values import (Rec, Task, Closure, UNIT, call_fn, type_name, lisle_eq,
                     lisle_cmp, want_bool)
from .errors import LisleRuntimeError
from . import builtins as B


class Globals:
    """Top-level runtime environment: closures and lazy memoized lets."""

    def __init__(self):
        self.funcs = {}    # name -> callable (Closure or builtin)
        self.thunks = {}   # name -> [code, env, done, value]

    def func(self, name):
        try:
            return self.funcs[name]
        except KeyError:
            raise LisleRuntimeError("internal: missing function '%s'" % name)

    def value(self, name):
        t = self.thunks[name]
        if not t[2]:
            t[3] = t[0](t[1])
            t[2] = True
            t[0] = None
            t[1] = None
        return t[3]


def _index(v, i, pos):
    if isinstance(v, list):
        if isinstance(i, bool) or not isinstance(i, int):
            raise LisleRuntimeError("list index must be an integer, got %s" % type_name(i))
        if i < 0 or i >= len(v):
            raise LisleRuntimeError("index %d out of bounds for list of length %d"
                                    % (i, len(v)))
        return v[i]
    if isinstance(v, str):
        if isinstance(i, bool) or not isinstance(i, int):
            raise LisleRuntimeError("string index must be an integer, got %s" % type_name(i))
        if i < 0 or i >= len(v):
            raise LisleRuntimeError("index %d out of bounds for string of length %d"
                                    % (i, len(v)))
        return v[i]
    raise LisleRuntimeError("cannot index %s" % type_name(v))


def _field(v, name, pos):
    if isinstance(v, Rec):
        try:
            return v.fields[name]
        except KeyError:
            raise LisleRuntimeError("record has no field '%s'" % name)
    raise LisleRuntimeError("cannot access field '%s' on %s" % (name, type_name(v)))


def _at_pos(e, pos):
    if e.line is None:
        e.file, e.line, e.col = pos
    raise e


def count_slots(node):
    """Total frame slots for a function scope: params are counted by the
    caller; this adds every `let` binding in the same scope (lambda
    bodies own their scopes)."""
    from .astnodes import Lambda, LetExpr, ListLit, RecLit, RecUpd, FieldAcc, \
        IndexAcc, Call, BinOp, UnOp

    total = 0

    def children(n):
        t = n.__class__
        if t is ListLit:
            return n.items
        if t is RecLit:
            return [e for _, e in n.fields]
        if t is RecUpd:
            return [n.base] + [e for _, e in n.fields]
        if t is FieldAcc:
            return [n.obj]
        if t is IndexAcc:
            return [n.obj, n.idx]
        if t is Call:
            return [n.callee] + n.args
        if t is LetExpr:
            return [e for _, e in n.bindings] + [n.body]
        if t is BinOp:
            return [n.left, n.right]
        if t is UnOp:
            return [n.operand]
        return []

    def walk(n):
        nonlocal total
        t = n.__class__
        if t is Lambda:
            return
        if t is LetExpr:
            total += len(n.bindings)
        for c in children(n):
            walk(c)

    walk(node)
    return total


class Compiler:
    def __init__(self, tops):
        self.tops = tops
        self.g = Globals()
        self.main_def = tops.get("main")

    # ------------------------------------------------------------------
    def build(self):
        from .astnodes import Lambda, NameLit, FieldAcc
        tops = self.tops
        # pass 1: plain function definitions
        for d in tops.values():
            if d.kind == "fn":
                code = self.expr(d.body, d.file)
                nslots = len(d.params) + count_slots(d.body)
                self.g.funcs[d.name] = Closure(tuple(d.params), code, [], d.name,
                                               nslots)
        # pass 2: let-bound lambdas
        for d in tops.values():
            if d.kind == "let" and isinstance(d.body, Lambda):
                code = self.expr(d.body, d.file)
                nslots = len(d.body.params) + count_slots(d.body.body)
                self.g.funcs[d.name] = Closure(tuple(d.body.params), code, [],
                                               d.name, nslots)
        # pass 3: let-bound function aliases (possibly chained)
        for d in tops.values():
            if d.kind != "let" or isinstance(d.body, Lambda):
                continue
            if not self.is_function_alias(d.body):
                continue
            seen = set()
            cur = d
            value = None
            while True:
                if cur.name in seen:
                    raise LisleRuntimeError("internal: alias cycle at '%s'" % d.name)
                seen.add(cur.name)
                body = cur.body
                if isinstance(body, Lambda):
                    value = self.g.funcs[cur.name]
                    break
                if isinstance(body, NameLit):
                    ref = body.ref
                    if ref is None or ref[0] == "unknown":
                        break
                    if ref[0] == "top":
                        nxt = ref[1]
                        if nxt.kind == "fn":
                            value = self.g.funcs[nxt.name]
                            break
                        cur = nxt
                        continue
                    if ref[0] == "builtin":
                        value = B.IMPL[ref[1]]
                        break
                    break
                if isinstance(body, FieldAcc) and body.ref is not None \
                        and body.ref[0] == "modfield":
                    value = B.IMPL[body.ref[1] + "." + body.ref[2]]
                    break
                break
            if value is not None:
                self.g.funcs[d.name] = value
        # pass 4: data lets (lazy, memoized)
        for d in tops.values():
            if d.kind == "let" and d.name not in self.g.funcs:
                code = self.expr(d.body, d.file)
                frame = [None] * count_slots(d.body)
                self.g.thunks[d.name] = [code, [frame], False, None]
        return self.g

    def is_function_alias(self, body):
        from .astnodes import Lambda, NameLit, FieldAcc
        if isinstance(body, Lambda):
            return True
        if isinstance(body, NameLit):
            ref = body.ref
            if ref is None:
                return False
            if ref[0] == "builtin":
                return True
            if ref[0] == "top":
                return ref[2]
        if isinstance(body, FieldAcc) and body.ref is not None \
                and body.ref[0] == "modfield":
            return True
        return False

    # ------------------------------------------------------------------
    def expr(self, node, file):
        from .astnodes import (
            IntLit, FloatLit, StrLit, BoolLit, UnitLit, NameLit, ListLit,
            RecLit, RecUpd, FieldAcc, IndexAcc, Call, Lambda, LetExpr,
            BinOp, UnOp,
        )
        tag = node.__class__

        if tag is IntLit or tag is FloatLit or tag is StrLit:
            v = node.value
            return lambda env: v
        if tag is BoolLit:
            v = node.value
            return lambda env: v
        if tag is UnitLit:
            return lambda env: UNIT

        if tag is NameLit:
            ref = node.ref
            kind = ref[0] if ref else "unknown"
            if kind == "local":
                depth, slot = ref[1], ref[2]
                def get_local(env, _d=depth, _s=slot):
                    return env[_d][_s]
                return get_local
            if kind == "top":
                d = ref[1]
                if ref[2]:
                    name = d.name
                    return lambda env, _g=self.g, _n=name: _g.func(_n)
                name = d.name
                return lambda env, _g=self.g, _n=name: _g.value(_n)
            if kind == "builtin":
                impl = B.IMPL[ref[1]]
                return lambda env: impl
            if kind == "modconst":
                return lambda env, _m=ref[1], _f=ref[2]: B.CONST(_m, _f)
            raise LisleRuntimeError("internal: unresolved name '%s'" % node.name)

        if tag is ListLit:
            fns = [self.expr(x, file) for x in node.items]
            def build_list(env):
                return [f(env) for f in fns]
            return build_list

        if tag is RecLit:
            pairs = [(name, self.expr(e, file)) for name, e in node.fields]
            def build_rec(env):
                return Rec({name: f(env) for name, f in pairs})
            return build_rec

        if tag is RecUpd:
            base = self.expr(node.base, file)
            pairs = [(name, self.expr(e, file)) for name, e in node.fields]
            pos = (file, node.line, node.col)
            def build_upd(env):
                b = base(env)
                if not isinstance(b, Rec):
                    raise LisleRuntimeError("record update needs a record, got %s"
                                            % type_name(b))
                return b.updated({name: f(env) for name, f in pairs})
            return build_upd

        if tag is FieldAcc:
            if node.ref is not None and node.ref[0] == "modconst":
                m, f = node.ref[1], node.ref[2]
                return lambda env, _m=m, _f=f: B.CONST(_m, _f)
            if node.ref is not None and node.ref[0] == "modfield":
                impl = B.IMPL[node.ref[1] + "." + node.ref[2]]
                return lambda env: impl
            obj = self.expr(node.obj, file)
            name = node.name
            pos = (file, node.line, node.col)
            def get_field(env):
                try:
                    return _field(obj(env), name, pos)
                except LisleRuntimeError as e:
                    _at_pos(e, pos)
            return get_field

        if tag is IndexAcc:
            obj = self.expr(node.obj, file)
            idx = self.expr(node.idx, file)
            pos = (file, node.line, node.col)
            def get_index(env):
                try:
                    return _index(obj(env), idx(env), pos)
                except LisleRuntimeError as e:
                    _at_pos(e, pos)
            return get_index

        if tag is Lambda:
            body_code = self.expr(node.body, file)
            params = tuple(node.params)
            nslots = len(params) + count_slots(node.body)
            def make_closure(env):
                return Closure(params, body_code, env, "<lambda>", nslots)
            return make_closure

        if tag is LetExpr:
            pairs = [(slot, self.expr(v, file))
                     for slot, (_, v) in zip(node.slots, node.bindings)]
            body_code = self.expr(node.body, file)
            def run_let(env):
                fr = env[0]
                for slot, vf in pairs:
                    fr[slot] = vf(env)
                return body_code(env)
            return run_let

        if tag is Call:
            return self.call(node, file)

        if tag is BinOp:
            return self.binop(node, file)

        if tag is UnOp:
            return self.unop(node, file)

        raise LisleRuntimeError("internal: cannot compile node %r" % tag.__name__)

    # ------------------------------------------------------------------
    def call(self, node, file):
        from .astnodes import NameLit, FieldAcc, Lambda
        callee = node.callee
        argfns = [self.expr(a, file) for a in node.args]
        pos = (file, node.line, node.col)

        impl = None
        if isinstance(callee, NameLit) and callee.ref is not None \
                and callee.ref[0] == "builtin":
            impl = B.IMPL[callee.ref[1]]
        elif isinstance(callee, FieldAcc) and callee.ref is not None \
                and callee.ref[0] == "modfield":
            impl = B.IMPL[callee.ref[1] + "." + callee.ref[2]]

        if impl is not None:
            n = len(argfns)
            if n == 0:
                def call0(env):
                    try:
                        return impl()
                    except LisleRuntimeError as e:
                        _at_pos(e, pos)
                return call0
            if n == 1:
                a0 = argfns[0]
                def call1(env):
                    try:
                        return impl(a0(env))
                    except LisleRuntimeError as e:
                        _at_pos(e, pos)
                return call1
            if n == 2:
                a0, a1 = argfns
                def call2(env):
                    try:
                        return impl(a0(env), a1(env))
                    except LisleRuntimeError as e:
                        _at_pos(e, pos)
                return call2
            if n == 3:
                a0, a1, a2 = argfns
                def call3(env):
                    try:
                        return impl(a0(env), a1(env), a2(env))
                    except LisleRuntimeError as e:
                        _at_pos(e, pos)
                return call3
            def callN(env):
                try:
                    return impl(*[f(env) for f in argfns])
                except LisleRuntimeError as e:
                    _at_pos(e, pos)
            return callN

        if isinstance(callee, NameLit) and callee.ref is not None \
                and callee.ref[0] == "top":
            name = callee.ref[1].name
            def call_top(env):
                return call_fn(self.g.func(name), [f(env) for f in argfns])
            return call_top

        if isinstance(callee, NameLit) and callee.ref is not None \
                and callee.ref[0] == "local":
            depth, slot = callee.ref[1], callee.ref[2]
            def call_local(env):
                return call_fn(env[depth][slot], [f(env) for f in argfns])
            return call_local

        if isinstance(callee, Lambda):
            maker = self.expr(callee, file)
            def call_iife(env):
                return call_fn(maker(env), [f(env) for f in argfns])
            return call_iife

        raise LisleRuntimeError("internal: unchecked call at %s:%d:%d" % pos)

    # ------------------------------------------------------------------
    def binop(self, node, file):
        op = node.op
        lf = self.expr(node.left, file)
        rf = self.expr(node.right, file)
        pos = (file, node.line, node.col)

        if op == "+":
            def add(env):
                a = lf(env)
                b = rf(env)
                if isinstance(a, bool) or isinstance(b, bool):
                    raise LisleRuntimeError("'+' needs numbers, strings or lists; got %s and %s"
                                            % (type_name(a), type_name(b)))
                if isinstance(a, str) and isinstance(b, str):
                    return a + b
                if isinstance(a, list) and isinstance(b, list):
                    return a + b
                if isinstance(a, (int, float)) and isinstance(b, (int, float)):
                    return a + b
                raise LisleRuntimeError("'+' needs numbers, strings or lists; got %s and %s"
                                        % (type_name(a), type_name(b)))
            return add

        if op == "-":
            def sub(env):
                a = lf(env)
                b = rf(env)
                if isinstance(a, bool) or isinstance(b, bool) \
                        or not isinstance(a, (int, float)) \
                        or not isinstance(b, (int, float)):
                    raise LisleRuntimeError("'-' needs numbers; got %s and %s"
                                            % (type_name(a), type_name(b)))
                return a - b
            return sub

        if op == "*":
            def mul(env):
                a = lf(env)
                b = rf(env)
                if isinstance(a, bool) or isinstance(b, bool) \
                        or not isinstance(a, (int, float)) \
                        or not isinstance(b, (int, float)):
                    raise LisleRuntimeError("'*' needs numbers; got %s and %s"
                                            % (type_name(a), type_name(b)))
                return a * b
            return mul

        if op == "/":
            def divf(env):
                a = lf(env)
                b = rf(env)
                if isinstance(a, bool) or isinstance(b, bool) \
                        or not isinstance(a, (int, float)) \
                        or not isinstance(b, (int, float)):
                    raise LisleRuntimeError("'/' needs numbers; got %s and %s"
                                            % (type_name(a), type_name(b)))
                if b == 0:
                    raise LisleRuntimeError("division by zero")
                try:
                    return a / b
                except OverflowError:
                    raise LisleRuntimeError("integer too large for float division")
            return divf

        if op == "div":
            def divi(env):
                a = lf(env)
                b = rf(env)
                if isinstance(a, bool) or isinstance(b, bool) \
                        or not isinstance(a, int) or not isinstance(b, int):
                    raise LisleRuntimeError("'div' needs integers; got %s and %s"
                                            % (type_name(a), type_name(b)))
                if b == 0:
                    raise LisleRuntimeError("division by zero")
                return a // b
            return divi

        if op == "mod":
            def modi(env):
                a = lf(env)
                b = rf(env)
                if isinstance(a, bool) or isinstance(b, bool) \
                        or not isinstance(a, int) or not isinstance(b, int):
                    raise LisleRuntimeError("'mod' needs integers; got %s and %s"
                                            % (type_name(a), type_name(b)))
                if b == 0:
                    raise LisleRuntimeError("division by zero")
                return a % b
            return modi

        if op == "==":
            def eq(env):
                return lisle_eq(lf(env), rf(env))
            return eq

        if op == "!=":
            def ne(env):
                return not lisle_eq(lf(env), rf(env))
            return ne

        if op in ("<", "<=", ">", ">="):
            def cmp_op(env):
                c = lisle_cmp(lf(env), rf(env))
                if op == "<":
                    return c < 0
                if op == "<=":
                    return c <= 0
                if op == ">":
                    return c > 0
                return c >= 0
            return cmp_op

        if op == "and":
            def and_op(env):
                a = lf(env)
                b = rf(env)
                return want_bool(a, "left side of 'and'") and want_bool(b, "right side of 'and'")
            return and_op

        if op == "or":
            def or_op(env):
                a = lf(env)
                b = rf(env)
                return want_bool(a, "left side of 'or'") or want_bool(b, "right side of 'or'")
            return or_op

        if op == ">>":
            def seq_op(env):
                a = lf(env)
                b = rf(env)
                if not isinstance(a, Task) or not isinstance(b, Task):
                    raise LisleRuntimeError("'>>' sequences two tasks; got %s and %s"
                                            % (type_name(a), type_name(b)))
                return Task("seq", (a, b))
            return seq_op

        raise LisleRuntimeError("internal: unknown operator %s" % op)

    def unop(self, node, file):
        op = node.op
        ef = self.expr(node.operand, file)
        pos = (file, node.line, node.col)
        if op == "-":
            def neg(env):
                v = ef(env)
                if isinstance(v, bool) or not isinstance(v, (int, float)):
                    raise LisleRuntimeError("unary '-' needs a number, got %s"
                                            % type_name(v))
                return -v
            return neg
        if op == "not":
            def not_op(env):
                return not want_bool(ef(env), "operand of 'not'")
            return not_op
        raise LisleRuntimeError("internal: unknown unary operator %s" % op)


def compile_program(tops):
    """Compile a checked program; returns (globals, main_def)."""
    c = Compiler(tops)
    c.build()
    return c.g, c.main_def
