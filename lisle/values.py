"""Runtime values for Lisle.

Value model:
    Int    -> Python int (arbitrary precision)
    Float  -> Python float
    Bool   -> Python bool
    Str    -> Python str (sequence of Unicode code points)
    List   -> Python list (treated as immutable)
    Record -> Rec (ordered, immutable field map)
    Unit   -> UNIT (the single unit value)
    Task   -> Task (opaque; executed by the host)
    Func   -> Closure / builtin callables — never stored in data
"""

from .errors import LisleRuntimeError


class _Unit:
    __slots__ = ()

    def __repr__(self):
        return "()"


UNIT = _Unit()


class Rec:
    """An immutable record: ordered name -> value fields."""
    __slots__ = ("fields",)

    def __init__(self, fields):
        self.fields = fields

    def updated(self, changes):
        f = dict(self.fields)
        for k, v in changes.items():
            f[k] = v
        return Rec(f)

    def __eq__(self, other):
        return isinstance(other, Rec) and self.fields == other.fields

    def __ne__(self, other):
        return not self.__eq__(other)

    def __hash__(self):
        raise TypeError("records are not hashable")


class Task:
    """A reified effect.  Pure to construct; executed only by the host."""
    __slots__ = ("op", "args")

    def __init__(self, op, args):
        self.op = op
        self.args = args

    def __repr__(self):
        return "<task %s>" % self.op


class Closure:
    """A function value: compiled code plus its captured frame chain."""
    __slots__ = ("params", "code", "env", "name", "nslots")

    def __init__(self, params, code, env, name="<fn>", nslots=0):
        self.params = params
        self.code = code
        self.env = env
        self.name = name
        self.nslots = nslots

    def __repr__(self):
        return "<fn %s>" % self.name


def call_fn(clo, args):
    """Call a Lisle function value with a list of argument values."""
    if isinstance(clo, Closure):
        frame = list(args)
        pad = clo.nslots - len(frame)
        if pad > 0:
            frame.extend([None] * pad)
        return clo.code([frame] + clo.env)
    if callable(clo):
        return clo(*args)
    raise LisleRuntimeError("attempted to call a non-function value")


def type_name(v):
    if isinstance(v, bool):
        return "bool"
    if isinstance(v, int):
        return "int"
    if isinstance(v, float):
        return "float"
    if isinstance(v, str):
        return "str"
    if isinstance(v, list):
        return "list"
    if isinstance(v, Rec):
        return "record"
    if v is UNIT:
        return "unit"
    if isinstance(v, Task):
        return "task"
    if isinstance(v, Closure) or callable(v):
        return "fn"
    return type(v).__name__


def _escape_str(s):
    out = ['"']
    for ch in s:
        o = ord(ch)
        if ch == '"':
            out.append('\\"')
        elif ch == "\\":
            out.append("\\\\")
        elif ch == "\n":
            out.append("\\n")
        elif ch == "\t":
            out.append("\\t")
        elif ch == "\r":
            out.append("\\r")
        elif ch == "\0":
            out.append("\\0")
        elif ch == "\x1b":
            out.append("\\e")
        elif o < 0x20 or o == 0x7F:
            out.append("\\u{%x}" % o)
        else:
            out.append(ch)
    out.append('"')
    return "".join(out)


def show(v, depth=0):
    """Render any Lisle value the way it would be written in source."""
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, int):
        return str(v)
    if isinstance(v, float):
        return repr(v)
    if isinstance(v, str):
        return _escape_str(v)
    if isinstance(v, list):
        if depth > 6:
            return "[...]"
        return "[" + ", ".join(show(x, depth + 1) for x in v) + "]"
    if isinstance(v, Rec):
        if depth > 6:
            return "{...}"
        inner = ", ".join("%s = %s" % (k, show(x, depth + 1))
                          for k, x in v.fields.items())
        return "{" + inner + "}"
    if v is UNIT:
        return "()"
    if isinstance(v, Task):
        return "<task %s>" % v.op
    if isinstance(v, Closure) or callable(v):
        return "<fn>"
    return repr(v)


def rt_error(msg):
    raise LisleRuntimeError(msg)


def ok_result(v):
    """A Result record.  All three fields are always present so that both
    arms of a pick can access them safely (picks compute both sides)."""
    return Rec({"ok": True, "value": v, "error": ""})


def fail_result(msg):
    return Rec({"ok": False, "value": UNIT, "error": msg})


def want_bool(v, what):
    if not isinstance(v, bool):
        raise LisleRuntimeError("%s must be true or false, got %s"
                                % (what, type_name(v)))
    return v


def want_int(v, what):
    if isinstance(v, bool) or not isinstance(v, int):
        raise LisleRuntimeError("%s must be an integer, got %s"
                                % (what, type_name(v)))
    return v


def want_str(v, what):
    if not isinstance(v, str):
        raise LisleRuntimeError("%s must be a string, got %s"
                                % (what, type_name(v)))
    return v


def want_list(v, what):
    if not isinstance(v, list):
        raise LisleRuntimeError("%s must be a list, got %s"
                                % (what, type_name(v)))
    return v


def want_rec(v, what):
    if not isinstance(v, Rec):
        raise LisleRuntimeError("%s must be a record, got %s"
                                % (what, type_name(v)))
    return v


def want_num(v, what):
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        raise LisleRuntimeError("%s must be a number, got %s"
                                % (what, type_name(v)))
    return v


def lisle_eq(a, b):
    if isinstance(a, bool) or isinstance(b, bool):
        return isinstance(a, bool) and isinstance(b, bool) and a == b
    if isinstance(a, Task) or isinstance(b, Task):
        raise LisleRuntimeError("tasks cannot be compared; compare their "
                                "results after io.bind")
    if isinstance(a, (Closure,)) or callable(a) or isinstance(b, (Closure,)) or callable(b):
        raise LisleRuntimeError("functions cannot be compared; functions are "
                                "not data in Lisle")
    if type(a) is not type(b):
        # allow int/float cross comparison
        if isinstance(a, (int, float)) and isinstance(b, (int, float)):
            return a == b
        return False
    if isinstance(a, list):
        if len(a) != len(b):
            return False
        return all(lisle_eq(x, y) for x, y in zip(a, b))
    return a == b


def lisle_cmp(a, b):
    """Total ordering on ints, floats, bools, strings and lists."""
    if isinstance(a, bool) and isinstance(b, bool):
        return (a > b) - (a < b)
    if isinstance(a, (int, float)) and not isinstance(a, bool) \
            and isinstance(b, (int, float)) and not isinstance(b, bool):
        return (a > b) - (a < b)
    if isinstance(a, str) and isinstance(b, str):
        return (a > b) - (a < b)
    if isinstance(a, list) and isinstance(b, list):
        for x, y in zip(a, b):
            c = lisle_cmp(x, y)
            if c != 0:
                return c
        return (len(a) > len(b)) - (len(a) < len(b))
    raise LisleRuntimeError("cannot order %s and %s" % (type_name(a), type_name(b)))
