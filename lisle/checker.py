"""Static checker for Lisle.

Responsibilities (in order):

1.  Register top-level definitions; reject duplicates and shadowing of
    builtins or modules.
2.  Resolve every name, annotate it with enough information for the
    closure compiler (lexical depth + slot, or a top-level/builtin
    reference), and check arities.
3.  Enforce the function-value discipline: functions are not data.
    A function-valued expression may appear only as a binding's right
    hand side, in callee position, or as the function argument of a
    builtin combinator.  It may never sit inside a list, a record, or a
    call argument of a user function.
4.  Enforce the loopless condition: the *invocation graph* must be
    acyclic.  An edge A -> B means B may be invoked while A runs —
    through a direct call, or because a function defined in A (or named
    by A) is handed to an iteration combinator.  A cycle is reported
    with the full path and guidance for rewriting it as a fold.
"""

from .errors import LisleCheckError
from .sigs import BUILTINS, MODULES
from .astnodes import (
    IntLit, FloatLit, StrLit, BoolLit, UnitLit, NameLit, ListLit, RecLit,
    RecUpd, FieldAcc, IndexAcc, Call, Lambda, LetExpr, BinOp, UnOp,
)


class Scope:
    """One lexical scope; every function or lambda body gets its own.

    All bindings in one function share the function's flat slot space:
    Lisle forbids shadowing, so a name maps to exactly one slot.
    """

    __slots__ = ("parent", "names", "nslots")

    def __init__(self, parent):
        self.parent = parent
        # name -> (slot, is_function, lambda_node_or_None, top_name_or_None)
        self.names = {}
        self.nslots = 0

    def bind(self, name, is_function, lam=None, top_name=None):
        slot = self.nslots
        self.nslots += 1
        self.names[name] = (slot, is_function, lam, top_name)
        return slot

    def lookup(self, name):
        scope = self
        depth = 0
        while scope is not None:
            if name in scope.names:
                slot, is_fn, lam, top_name = scope.names[name]
                return (depth, slot, is_fn, lam, top_name)
            scope = scope.parent
            depth += 1
        return None


class _Collector:
    """Invocation targets for one body: direct refs plus used lambdas."""

    __slots__ = ("direct", "used")

    def __init__(self):
        self.direct = set()
        self.used = []

    def merge_lambda(self, lam):
        self.direct |= lam.invokes
        self.used.append(lam)

    def finish(self):
        out = set(self.direct)
        for lam in self.used:
            out |= lam.invokes
        return out


class Checker:
    def __init__(self, defs):
        self.defs = defs
        self.tops = {}
        self.errors = []
        self._fn_cache = {}
        self.cur_file = None

    # ------------------------------------------------------------------
    def error(self, msg, node):
        f = getattr(node, "file", None) or self.cur_file
        self.errors.append((msg, f, node.line, node.col))

    def run(self):
        for d in self.defs:
            if d.name in self.tops:
                prev = self.tops[d.name]
                self.error("duplicate definition '%s' (previously defined at "
                           "%s:%d:%d)" % (d.name, prev.file, prev.line, prev.col), d)
                continue
            if d.name in BUILTINS:
                self.error("'%s' is a builtin; choose another name" % d.name, d)
                continue
            if d.name in MODULES:
                self.error("'%s' is a builtin module; choose another name" % d.name, d)
                continue
            self.tops[d.name] = d

        for d in self.defs:
            if self.tops.get(d.name) is not d:
                continue
            self.cur_file = d.file
            scope = Scope(None)
            for p in d.params:
                if p in scope.names:
                    self.error("duplicate parameter '%s'" % p, d)
                elif p in BUILTINS or p in MODULES or p in self.tops:
                    self.error("'%s' is already defined in this scope; Lisle "
                               "does not shadow names" % p, d)
                scope.bind(p, False)
            collector = _Collector()
            ctx = "binding" if d.kind == "let" else "value"
            self.check_expr(d.body, scope, ctx, collector)
            d.invokes = collector.finish()
        self.cur_file = None

        self.detect_cycles()
        self.detect_value_cycles()

        if self.errors:
            msgs = []
            for msg, f, line, col in self.errors[:8]:
                loc = ("%s:%d:%d: " % (f, line, col)) if f else ""
                msgs.append(loc + msg)
            if len(self.errors) > 8:
                msgs.append("... and %d more errors" % (len(self.errors) - 8))
            first = self.errors[0]
            raise LisleCheckError("\n".join(msgs))
        return self.tops

    # ------------------------------------------------------------------
    def detect_cycles(self):
        WHITE, GRAY, BLACK = 0, 1, 2
        color = {name: WHITE for name in self.tops}
        stack = []

        def dfs(name):
            color[name] = GRAY
            stack.append(name)
            for target in sorted(self.tops[name].invokes):
                if target not in self.tops:
                    continue
                if color[target] == GRAY:
                    i = stack.index(target)
                    cycle = stack[i:] + [target]
                    d = self.tops[target]
                    self.error(
                        "loop detected: %s. Lisle is loopless: functions may "
                        "not call themselves or each other in a cycle (here "
                        "indirectly, through a function passed to a combinator "
                        "such as map or fold). Restructure the computation as "
                        "a fold over a finite structure — a list, a range, or "
                        "a string; see 'Iteration without loops' in the README."
                        % " -> ".join(cycle), d)
                elif color[target] == WHITE:
                    dfs(target)
            stack.pop()
            color[name] = BLACK

        for name in sorted(self.tops):
            if color[name] == WHITE:
                dfs(name)

    # ------------------------------------------------------------------
    def detect_value_cycles(self):
        """Reject `let` values whose demand may loop back to themselves.

        Edges: D -> every top name referenced in D's body (outside unused
        lambdas), plus D -> every definition D may invoke.  A cycle that
        contains at least one `let` would demand itself forever.  Cycles
        made purely of `fn` nodes are invocation cycles, already reported
        by detect_cycles.
        """
        from .astnodes import Lambda, NameLit

        def children(n):
            if isinstance(n, ListLit):
                return n.items
            if isinstance(n, RecLit):
                return [e for _, e in n.fields]
            if isinstance(n, RecUpd):
                return [n.base] + [e for _, e in n.fields]
            if isinstance(n, FieldAcc):
                return [n.obj]
            if isinstance(n, IndexAcc):
                return [n.obj, n.idx]
            if isinstance(n, Call):
                return [n.callee] + n.args
            if isinstance(n, LetExpr):
                return [e for _, e in n.bindings] + [n.body]
            if isinstance(n, BinOp):
                return [n.left, n.right]
            if isinstance(n, UnOp):
                return [n.operand]
            return []

        def collect(node, out):
            if isinstance(node, Lambda):
                if node.used:
                    collect(node.body, out)
                return
            if isinstance(node, NameLit):
                if node.ref is not None and node.ref[0] == "top":
                    out.add(node.ref[1].name)
                return
            for c in children(node):
                collect(c, out)

        for d in self.defs:
            if self.tops.get(d.name) is not d:
                continue
            refs = set()
            collect(d.body, refs)
            d.demand_refs = refs

        WHITE, GRAY, BLACK = 0, 1, 2
        color = {name: WHITE for name in self.tops}
        stack = []

        def dfs(name):
            color[name] = GRAY
            stack.append(name)
            d = self.tops[name]
            targets = set(d.demand_refs or ()) | (d.invokes or set())
            for t in sorted(targets):
                if t not in self.tops:
                    continue
                if color[t] == GRAY:
                    i = stack.index(t)
                    cyc = stack[i:] + [t]
                    if any(self.tops[n].kind == "let" for n in cyc):
                        self.error(
                            "value cycle: %s. A let-defined value may not "
                            "depend on itself (even indirectly through "
                            "function calls); compute it with fold over a "
                            "finite structure instead." % " -> ".join(cyc),
                            self.tops[cyc[0]])
                elif color[t] == WHITE:
                    dfs(t)
            stack.pop()
            color[name] = BLACK

        for name in sorted(self.tops):
            if color[name] == WHITE:
                dfs(name)

    # ------------------------------------------------------------------
    def def_is_function(self, d):
        """Statically decide whether a top-level definition is a function."""
        if d.name in self._fn_cache:
            return self._fn_cache[d.name]
        if d.kind == "fn":
            self._fn_cache[d.name] = True
            return True
        if d.kind == "main":
            self._fn_cache[d.name] = False
            return False
        self._fn_cache[d.name] = False  # cycle guard for alias chains
        body = d.body
        if isinstance(body, Lambda):
            result = True
        elif isinstance(body, NameLit):
            if body.name in self.tops:
                result = self.def_is_function(self.tops[body.name])
            elif body.name in BUILTINS or body.name in MODULES:
                result = True
            else:
                result = False
        elif isinstance(body, FieldAcc) and isinstance(body.obj, NameLit) \
                and body.obj.name in MODULES:
            sig = MODULES[body.obj.name].get(body.name)
            result = sig is not None and sig[0] is not None
        else:
            result = False
        self._fn_cache[d.name] = result
        return result

    def resolve_name(self, node, scope):
        found = scope.lookup(node.name)
        if found is not None:
            depth, slot, is_fn, lam, top_name = found
            node.ref = ("local", depth, slot, is_fn)
            return node.ref
        if node.name in self.tops:
            d = self.tops[node.name]
            node.ref = ("top", d, self.def_is_function(d))
            return node.ref
        if node.name in BUILTINS:
            node.ref = ("builtin", node.name)
            return node.ref
        if node.name in MODULES:
            node.ref = ("module", node.name)
            return node.ref
        self.error("unknown name '%s'" % node.name, node)
        node.ref = ("unknown",)
        return None

    def is_function_ref(self, ref):
        if ref is None:
            return False
        kind = ref[0]
        if kind == "local":
            return ref[3]
        if kind == "top":
            return ref[2]
        if kind == "builtin":
            return True
        return False

    def builtin_sig(self, ref):
        kind = ref[0]
        if kind == "builtin":
            arity, slots = BUILTINS[ref[1]]
            return (ref[1], arity, slots)
        if kind == "modfield":
            arity, slots = MODULES[ref[1]][ref[2]]
            return (ref[1] + "." + ref[2], arity, slots)
        return None

    def use_local(self, node, scope, col):
        """A function-typed local name was called or passed to a combinator."""
        found = scope.lookup(node.name)
        if found is None:
            return
        _, _, _, lam, top_name = found
        if lam is not None:
            lam.used = True
            col.merge_lambda(lam)
        if top_name is not None:
            col.direct.add(top_name)

    # ------------------------------------------------------------------
    def check_expr(self, node, scope, ctx, col):
        if isinstance(node, (IntLit, FloatLit, StrLit, BoolLit, UnitLit)):
            return
        if isinstance(node, NameLit):
            ref = self.resolve_name(node, scope)
            if ref is None:
                return
            if ref[0] == "module" and ctx == "value":
                self.error("'%s' is a module namespace, not a value; use "
                           "'%s.something'" % (node.name, node.name), node)
                return
            if ref[0] == "unknown":
                return
            if self.is_function_ref(ref) and ctx == "value":
                self.error("functions are not data: '%s' is a function and may "
                           "only be called, bound with 'let', or passed as the "
                           "function argument of a combinator such as map/fold"
                           % node.name, node)
            return
        if isinstance(node, Lambda):
            if ctx not in ("binding", "callee", "fnarg"):
                self.error("functions are not data: a lambda may only be bound "
                           "with 'let', called, or passed to a combinator "
                           "(map, fold, filter, io.bind, ...)", node)
            if len(set(node.params)) != len(node.params):
                self.error("duplicate parameter in lambda", node)
            inner = Scope(scope)
            for p in node.params:
                inner.bind(p, False)
            sub = _Collector()
            self.check_expr(node.body, inner, "value", sub)
            node.invokes = sub.finish()
            if ctx in ("callee", "fnarg"):
                node.used = True
                col.merge_lambda(node)
            return
        if isinstance(node, LetExpr):
            slots = []
            node.slots = slots
            for name, value in node.bindings:
                if name in scope.names or name in self.tops or name in BUILTINS \
                        or name in MODULES:
                    self.error("'%s' is already defined in this scope; Lisle "
                               "does not shadow names" % name, node)
                    slots.append(scope.bind(name, False))
                    continue
                lam_node = value if isinstance(value, Lambda) else None
                top_name = None
                if isinstance(value, NameLit) and value.ref is not None:
                    ref = value.ref
                    if ref[0] == "local":
                        found = scope.lookup(name and value.name)
                        if found:
                            lam_node, top_name = found[3], found[4]
                    elif ref[0] == "top" and ref[2]:
                        top_name = ref[1].name
                self.check_expr(value, scope, "binding", col)
                is_fn = lam_node is not None or top_name is not None \
                    or (isinstance(value, FieldAcc) and value.ref is not None
                        and value.ref[0] == "modfield")
                slots.append(scope.bind(name, is_fn, lam_node, top_name))
            self.check_expr(node.body, scope, "value", col)
            return
        if isinstance(node, Call):
            self.check_call(node, scope, col)
            return
        if isinstance(node, FieldAcc):
            self.check_field(node, scope, ctx, col)
            return
        if isinstance(node, ListLit):
            for item in node.items:
                self.check_expr(item, scope, "value", col)
            return
        if isinstance(node, RecLit):
            for _, e in node.fields:
                self.check_expr(e, scope, "value", col)
            return
        if isinstance(node, RecUpd):
            self.check_expr(node.base, scope, "value", col)
            for _, e in node.fields:
                self.check_expr(e, scope, "value", col)
            return
        if isinstance(node, IndexAcc):
            self.check_expr(node.obj, scope, "value", col)
            self.check_expr(node.idx, scope, "value", col)
            return
        if isinstance(node, BinOp):
            self.check_expr(node.left, scope, "value", col)
            self.check_expr(node.right, scope, "value", col)
            return
        if isinstance(node, UnOp):
            self.check_expr(node.operand, scope, "value", col)
            return
        raise TypeError("unknown node %r" % (node,))  # pragma: no cover

    # ------------------------------------------------------------------
    def check_call(self, node, scope, col):
        callee = node.callee

        if isinstance(callee, NameLit):
            ref = self.resolve_name(callee, scope)
            if ref is None:
                self.check_args(node, scope, col, "user")
                return
            kind = ref[0]
            if kind == "local":
                if ref[3]:
                    self.use_local(callee, scope, col)
                    found = scope.lookup(callee.name)
                    lam = found[3] if found else None
                    if lam is not None:
                        self.check_arity(callee.name, len(lam.params),
                                         len(node.args), node)
                else:
                    self.error("cannot apply '%s': it holds data, not a "
                               "function (functions are not data in Lisle)"
                               % callee.name, node)
                self.check_args(node, scope, col, "user")
                return
            if kind == "top":
                d = ref[1]
                if d.kind == "main":
                    self.error("'main' is the program entry point; it cannot "
                               "be called", node)
                elif not ref[2]:
                    self.error("cannot call '%s': it is not a function" % d.name,
                               node)
                else:
                    self.check_arity(d.name, len(d.params), len(node.args), node)
                    col.direct.add(d.name)
                self.check_args(node, scope, col, "user")
                return
            if kind == "builtin":
                self.check_builtin_call(callee.name, ref, node, scope, col)
                return
            if kind == "module":
                self.error("'%s' is a module namespace; name a function inside "
                           "it, e.g. io.print(...)" % callee.name, node)
                self.check_args(node, scope, col, "user")
                return
            self.error("cannot apply unknown name '%s'" % callee.name, node)
            self.check_args(node, scope, col, "user")
            return

        if isinstance(callee, FieldAcc):
            root = callee.obj
            if isinstance(root, NameLit) and root.name in MODULES:
                rref = self.resolve_name(root, scope)
                if rref is not None and rref[0] == "module":
                    mod = root.name
                    if callee.name not in MODULES[mod]:
                        self.error("module '%s' has no field '%s' (available: %s)"
                                   % (mod, callee.name,
                                      ", ".join(sorted(MODULES[mod]))), callee)
                    else:
                        callee.ref = ("modfield", mod, callee.name)
                        self.check_builtin_call(mod + "." + callee.name,
                                                callee.ref, node, scope, col)
                        return
            elif isinstance(root, NameLit):
                rref = self.resolve_name(root, scope)
                if rref is not None and self.is_function_ref(rref):
                    self.error("builtin functions have no fields", callee)
                else:
                    self.error("cannot apply a record field: functions are "
                               "not data in Lisle; call a named function or "
                               "a lambda", node)
            elif isinstance(root, FieldAcc) and root.ref is not None \
                    and root.ref[0] in ("modfield", "modconst"):
                self.error("builtin functions have no fields", callee)
            else:
                self.error("cannot apply a record field: functions are not "
                           "data in Lisle; call a named function or a lambda",
                           node)
            self.check_expr(callee, scope, "value", col)
            self.check_args(node, scope, col, "user")
            return

        if isinstance(callee, Lambda):
            self.check_arity("<lambda>", len(callee.params), len(node.args), node)
            self.check_expr(callee, scope, "callee", col)
            self.check_args(node, scope, col, "user")
            return

        self.error("cannot apply this expression: the callee must be a named "
                   "function, a lambda, or a builtin (functions are not data "
                   "in Lisle, so nothing else can be called)", node)
        self.check_expr(callee, scope, "value", col)
        self.check_args(node, scope, col, "user")

    def check_args(self, node, scope, col, mode, fn_slots=()):
        for i, a in enumerate(node.args):
            if i in fn_slots:
                self.check_fnarg(a, scope, col)
            else:
                self.check_expr(a, scope, "value", col)

    def check_arity(self, name, want, got, node):
        if want != got:
            self.error("'%s' takes %d argument%s, got %d"
                       % (name, want, "" if want == 1 else "s", got), node)

    def check_builtin_call(self, qualname, ref, node, scope, col):
        sig = self.builtin_sig(ref)
        if sig is None:
            self.error("'%s' is not a function" % qualname, node)
            self.check_args(node, scope, col, "user")
            return
        _, arity, fn_slots = sig
        if arity is None:
            self.error("'%s' is a value, not a function" % qualname, node)
            self.check_args(node, scope, col, "user")
            return
        self.check_arity(qualname, arity, len(node.args), node)
        self.check_args(node, scope, col, "builtin", fn_slots)

    def check_fnarg(self, node, scope, col):
        """A function-argument slot: lambdas and function names are allowed."""
        if isinstance(node, Lambda):
            self.check_expr(node, scope, "fnarg", col)
            return
        if isinstance(node, NameLit):
            ref = self.resolve_name(node, scope)
            if ref is None:
                return
            kind = ref[0]
            if kind == "local":
                if ref[3]:
                    self.use_local(node, scope, col)
                else:
                    self.error("'%s' holds data, not a function; combinator "
                               "arguments must be lambdas or functions"
                               % node.name, node)
                return
            if kind == "top":
                if ref[2]:
                    col.direct.add(ref[1].name)
                else:
                    self.error("'%s' is not a function" % node.name, node)
                return
            if kind in ("builtin", "module"):
                return
            self.error("cannot pass this as a function argument", node)
            return
        if isinstance(node, FieldAcc):
            self.check_field(node, scope, "fnarg", col)
            if node.ref is not None and node.ref[0] == "modfield":
                return
            if node.ref is not None and node.ref[0] == "unknown":
                return
            self.error("only a lambda or a named function can be passed as a "
                       "function argument", node)
            return
        self.check_expr(node, scope, "value", col)

    def check_field(self, node, scope, ctx, col):
        obj = node.obj
        if isinstance(obj, NameLit):
            ref = self.resolve_name(obj, scope)
            if ref is not None and ref[0] == "module":
                mod = ref[1]
                if node.name not in MODULES[mod]:
                    self.error("module '%s' has no field '%s' (available: %s)"
                               % (mod, node.name,
                                  ", ".join(sorted(MODULES[mod]))), node)
                    node.ref = ("unknown",)
                else:
                    arity, _ = MODULES[mod][node.name]
                    if arity is None:
                        node.ref = ("modconst", mod, node.name)
                    else:
                        node.ref = ("modfield", mod, node.name)
                        if ctx == "value":
                            self.error("functions are not data: '%s.%s' is a "
                                       "function and may only be called, "
                                       "bound, or passed to a combinator"
                                       % (mod, node.name), node)
                return
            if ref is not None and ref[0] == "builtin":
                self.error("builtin functions have no fields", node)
                node.ref = ("unknown",)
                return
        self.check_expr(obj, scope, "value", col)


def check_program(defs):
    """Check a parsed program; returns the top-level definition table.

    Raises LisleCheckError when anything violates the branchless or
    loopless conditions or the name rules.
    """
    return Checker(defs).run()
