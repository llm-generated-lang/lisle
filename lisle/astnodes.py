"""AST node classes for Lisle.

Every node carries `(line, col)` for diagnostics.  The nodes are plain
mutable classes; the checker annotates some of them (name resolution,
lambda taint) during checking.
"""


class Node:
    __slots__ = ("line", "col")

    def __init__(self, line, col):
        self.line = line
        self.col = col


class IntLit(Node):
    __slots__ = ("value",)

    def __init__(self, value, line, col):
        super().__init__(line, col)
        self.value = value


class FloatLit(Node):
    __slots__ = ("value",)

    def __init__(self, value, line, col):
        super().__init__(line, col)
        self.value = value


class StrLit(Node):
    __slots__ = ("value",)

    def __init__(self, value, line, col):
        super().__init__(line, col)
        self.value = value


class BoolLit(Node):
    __slots__ = ("value",)

    def __init__(self, value, line, col):
        super().__init__(line, col)
        self.value = value


class UnitLit(Node):
    __slots__ = ()


class NameLit(Node):
    __slots__ = ("name", "ref")  # ref is filled in by the checker

    def __init__(self, name, line, col):
        super().__init__(line, col)
        self.name = name
        self.ref = None


class ListLit(Node):
    __slots__ = ("items",)

    def __init__(self, items, line, col):
        super().__init__(line, col)
        self.items = items


class RecLit(Node):
    __slots__ = ("fields",)  # list of (name, expr)

    def __init__(self, fields, line, col):
        super().__init__(line, col)
        self.fields = fields


class RecUpd(Node):
    __slots__ = ("base", "fields")  # {base | f = e, ...}

    def __init__(self, base, fields, line, col):
        super().__init__(line, col)
        self.base = base
        self.fields = fields


class FieldAcc(Node):
    __slots__ = ("obj", "name", "ref")  # ref is filled in by the checker

    def __init__(self, obj, name, line, col):
        super().__init__(line, col)
        self.obj = obj
        self.name = name
        self.ref = None


class IndexAcc(Node):
    __slots__ = ("obj", "idx")

    def __init__(self, obj, idx, line, col):
        super().__init__(line, col)
        self.obj = obj
        self.idx = idx


class Call(Node):
    __slots__ = ("callee", "args")

    def __init__(self, callee, args, line, col):
        super().__init__(line, col)
        self.callee = callee
        self.args = args


class Lambda(Node):
    __slots__ = ("params", "body", "invokes", "used")

    def __init__(self, params, body, line, col):
        super().__init__(line, col)
        self.params = params
        self.body = body
        self.invokes = None  # set of top-level def names, filled by checker
        self.used = False


class LetExpr(Node):
    __slots__ = ("bindings", "body", "slots")  # bindings: list of (name, expr)

    def __init__(self, bindings, body, line, col):
        super().__init__(line, col)
        self.bindings = bindings
        self.body = body
        self.slots = None  # slot index per binding, filled by checker


class BinOp(Node):
    __slots__ = ("op", "left", "right")

    def __init__(self, op, left, right, line, col):
        super().__init__(line, col)
        self.op = op
        self.left = left
        self.right = right


class UnOp(Node):
    __slots__ = ("op", "operand")

    def __init__(self, op, operand, line, col):
        super().__init__(line, col)
        self.op = op
        self.operand = operand


class Def:
    """A top-level definition: kind is 'fn' | 'let' | 'main'."""

    __slots__ = ("kind", "name", "params", "body", "line", "col", "file",
                 "invokes", "demand_refs")

    def __init__(self, kind, name, params, body, line, col, file):
        self.kind = kind
        self.name = name
        self.params = params
        self.body = body
        self.line = line
        self.col = col
        self.file = file
        self.invokes = None
        self.demand_refs = None


def walk(node):
    """Yield every AST node in `node`, depth-first, including `node`."""
    if isinstance(node, Def):
        yield node
        yield from walk(node.body)
    elif isinstance(node, (IntLit, FloatLit, StrLit, BoolLit, UnitLit, NameLit)):
        yield node
    elif isinstance(node, ListLit):
        yield node
        for it in node.items:
            yield from walk(it)
    elif isinstance(node, RecLit):
        yield node
        for _, e in node.fields:
            yield from walk(e)
    elif isinstance(node, RecUpd):
        yield node
        yield from walk(node.base)
        for _, e in node.fields:
            yield from walk(e)
    elif isinstance(node, FieldAcc):
        yield node
        yield from walk(node.obj)
    elif isinstance(node, IndexAcc):
        yield node
        yield from walk(node.obj)
        yield from walk(node.idx)
    elif isinstance(node, Call):
        yield node
        yield from walk(node.callee)
        for a in node.args:
            yield from walk(a)
    elif isinstance(node, Lambda):
        yield node
        yield from walk(node.body)
    elif isinstance(node, LetExpr):
        yield node
        for _, e in node.bindings:
            yield from walk(e)
        yield from walk(node.body)
    elif isinstance(node, BinOp):
        yield node
        yield from walk(node.left)
        yield from walk(node.right)
    elif isinstance(node, UnOp):
        yield node
        yield from walk(node.operand)
    else:  # pragma: no cover
        raise TypeError("unknown node %r" % (node,))
