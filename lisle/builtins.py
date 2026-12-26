"""The Lisle standard library: implementations of every builtin.

Functions raise LisleRuntimeError with a plain message; the compiled
call site attaches the source position.  Combinators receive Lisle
function values and call them with call_fn.
"""

import math
import os

from .values import (
    Rec, Task, UNIT, call_fn, type_name, lisle_eq, lisle_cmp,
    want_bool, want_int, want_str, want_list, want_rec, want_num, show,
)
from .errors import LisleRuntimeError
from .sigs import BUILTINS, IO_FIELDS, TERM_FIELDS


# ----------------------------------------------------------------------
# program arguments (io.args constant)
_ARGS = []


def set_program_args(args):
    global _ARGS
    _ARGS = list(args)


def CONST(mod, field):
    if mod == "io" and field == "args":
        return list(_ARGS)
    raise LisleRuntimeError("internal: unknown constant %s.%s" % (mod, field))


# ----------------------------------------------------------------------
# helpers
from .values import ok_result as _ok, fail_result as _fail


def _is_result(r):
    return isinstance(r, Rec) and "ok" in r.fields and isinstance(r.fields["ok"], bool)


def _char_width(ch):
    o = ord(ch)
    if (0x0300 <= o <= 0x036F or 0x200B <= o <= 0x200F
            or 0xFE00 <= o <= 0xFE0F or 0xFE20 <= o <= 0xFE2F):
        return 0
    if (0x1100 <= o <= 0x115F or 0x2E80 <= o <= 0x303E or 0x3041 <= o <= 0x33FF
            or 0x3400 <= o <= 0x4DBF or 0x4E00 <= o <= 0x9FFF or 0xA000 <= o <= 0xA4CF
            or 0xAC00 <= o <= 0xD7A3 or 0xF900 <= o <= 0xFAFF or 0xFE10 <= o <= 0xFE19
            or 0xFE30 <= o <= 0xFE6F or 0xFF00 <= o <= 0xFF60 or 0xFFE0 <= o <= 0xFFE6
            or 0x1F300 <= o <= 0x1F64F or 0x1F900 <= o <= 0x1F9FF
            or 0x20000 <= o <= 0x2FFFD or 0x30000 <= o <= 0x3FFFD):
        return 2
    return 1


_FLOAT_RE_OK = None


def _valid_float_text(s):
    body = s
    if body[:1] in ("+", "-"):
        body = body[1:]
    mant, _, exp = body.partition("e")
    if not exp and not _:
        mant, _, exp = body.partition("E")
    if exp:
        if exp[:1] in ("+", "-"):
            exp = exp[1:]
        if not exp.isdigit():
            return False
    if mant.count(".") > 1:
        return False
    ip, _, fp = mant.partition(".")
    if not (ip.isdigit() or fp.isdigit()):
        return False
    if ip and not ip.isdigit():
        return False
    if fp and not fp.isdigit():
        return False
    return True


# ----------------------------------------------------------------------
# selection
def bi_pick(c, a, b):
    want_bool(c, "pick condition")
    return a if c else b


# ----------------------------------------------------------------------
# lists
def bi_len(x):
    if isinstance(x, (list, str)):
        return len(x)
    if isinstance(x, Rec):
        return len(x.fields)
    raise LisleRuntimeError("len needs a list, string or record, got %s" % type_name(x))


def bi_at(xs, i):
    if isinstance(xs, list):
        want_int(i, "list index")
        if i < 0 or i >= len(xs):
            raise LisleRuntimeError("index %d out of bounds for list of length %d"
                                    % (i, len(xs)))
        return xs[i]
    if isinstance(xs, str):
        want_int(i, "string index")
        if i < 0 or i >= len(xs):
            raise LisleRuntimeError("index %d out of bounds for string of length %d"
                                    % (i, len(xs)))
        return xs[i]
    raise LisleRuntimeError("at needs a list or string, got %s" % type_name(xs))


def bi_atOr(xs, i, d):
    try:
        return bi_at(xs, i)
    except LisleRuntimeError:
        return d


def bi_setAt(xs, i, v):
    want_list(xs, "setAt list")
    want_int(i, "setAt index")
    if i < 0 or i >= len(xs):
        raise LisleRuntimeError("setAt index %d out of bounds for list of length %d"
                                % (i, len(xs)))
    out = list(xs)
    out[i] = v
    return out


def bi_map(fn, xs):
    want_list(xs, "map list")
    return [call_fn(fn, [x]) for x in xs]


def bi_mapI(fn, xs):
    want_list(xs, "mapI list")
    return [call_fn(fn, [x, i]) for i, x in enumerate(xs)]


def bi_filter(fn, xs):
    want_list(xs, "filter list")
    return [x for x in xs if want_bool(call_fn(fn, [x]), "filter predicate")]


def bi_fold(fn, init, xs):
    want_list(xs, "fold list")
    acc = init
    for x in xs:
        acc = call_fn(fn, [acc, x])
    return acc


def bi_scan(fn, init, xs):
    want_list(xs, "scan list")
    acc = init
    out = []
    for x in xs:
        acc = call_fn(fn, [acc, x])
        out.append(acc)
    return out


def bi_foldUntil(fn, init, xs):
    """fn(acc, x) -> {stop = Bool, value = acc'}.  Ends when stop is true."""
    want_list(xs, "foldUntil list")
    acc = init
    for x in xs:
        r = call_fn(fn, [acc, x])
        want_rec(r, "foldUntil step result")
        if "stop" not in r.fields or "value" not in r.fields:
            raise LisleRuntimeError("foldUntil step must return a record with "
                                    "'stop' and 'value' fields")
        want_bool(r.fields["stop"], "foldUntil 'stop'")
        acc = r.fields["value"]
        if r.fields["stop"]:
            return acc
    return acc


def bi_zip(xs, ys):
    want_list(xs, "zip first list")
    want_list(ys, "zip second list")
    return [[a, b] for a, b in zip(xs, ys)]


def bi_append(xs, ys):
    want_list(xs, "append first list")
    want_list(ys, "append second list")
    return xs + ys


def bi_concat(xss):
    want_list(xss, "concat list of lists")
    out = []
    for xs in xss:
        want_list(xs, "concat element")
        out.extend(xs)
    return out


def bi_rev(xs):
    want_list(xs, "rev list")
    return xs[::-1]


def bi_range(a, b):
    want_int(a, "range start")
    want_int(b, "range end")
    return list(range(a, b))


def bi_repeat(n, x):
    want_int(n, "repeat count")
    if n < 0:
        raise LisleRuntimeError("repeat count must not be negative")
    return [x] * n


def bi_iterate(n, x, step):
    """n successive values starting at x: [x, step(x), step(step(x)), ...]."""
    want_int(n, "iterate count")
    if n < 0:
        raise LisleRuntimeError("iterate count must not be negative")
    out = []
    cur = x
    for _ in range(n):
        out.append(cur)
        cur = call_fn(step, [cur])
    return out


def bi_sort(xs):
    want_list(xs, "sort list")
    try:
        return sorted(xs, key=_sort_key)
    except TypeError:
        raise LisleRuntimeError("sort: elements are not ordered "
                                "(orderable: bool, int, float, str, list)")


class _sort_key:
    __slots__ = ("v",)

    def __init__(self, v):
        self.v = v

    def __lt__(self, other):
        return lisle_cmp(self.v, other.v) < 0

    def __eq__(self, other):
        return lisle_cmp(self.v, other.v) == 0


def bi_sortBy(xs, keyfn):
    want_list(xs, "sortBy list")
    try:
        return sorted(xs, key=lambda x: _sort_key(call_fn(keyfn, [x])))
    except TypeError:
        raise LisleRuntimeError("sortBy: keys are not ordered "
                                "(orderable: bool, int, float, str, list)")


def bi_elem(x, xs):
    want_list(xs, "elem list")
    for y in xs:
        if lisle_eq(x, y):
            return True
    return False


def bi_findOr(xs, fn, d):
    want_list(xs, "findOr list")
    for x in xs:
        if want_bool(call_fn(fn, [x]), "findOr predicate"):
            return x
    return d


def bi_findIndexOr(xs, fn, d):
    want_list(xs, "findIndexOr list")
    for i, x in enumerate(xs):
        if want_bool(call_fn(fn, [x]), "findIndexOr predicate"):
            return i
    return d


def bi_all(xs, fn):
    want_list(xs, "all list")
    for x in xs:
        if not want_bool(call_fn(fn, [x]), "all predicate"):
            return False
    return True


def bi_any(xs, fn):
    want_list(xs, "any list")
    for x in xs:
        if want_bool(call_fn(fn, [x]), "any predicate"):
            return True
    return False


def bi_sum(xs):
    want_list(xs, "sum list")
    total = 0
    for x in xs:
        if isinstance(x, bool) or not isinstance(x, (int, float)):
            raise LisleRuntimeError("sum needs numbers, got %s" % type_name(x))
        total = total + x
    return total


def bi_minOf(xs):
    want_list(xs, "minOf list")
    if not xs:
        return _fail("minOf: empty list")
    best = xs[0]
    for x in xs[1:]:
        if lisle_cmp(x, best) < 0:
            best = x
    return _ok(best)


def bi_maxOf(xs):
    want_list(xs, "maxOf list")
    if not xs:
        return _fail("maxOf: empty list")
    best = xs[0]
    for x in xs[1:]:
        if lisle_cmp(x, best) > 0:
            best = x
    return _ok(best)


def bi_take(xs, n):
    want_list(xs, "take list")
    want_int(n, "take count")
    return xs[:max(0, n)]


def bi_drop(xs, n):
    want_list(xs, "drop list")
    want_int(n, "drop count")
    return xs[max(0, n):]


def bi_slice(xs, i, j):
    want_list(xs, "slice list")
    want_int(i, "slice start")
    want_int(j, "slice end")
    if i < 0:
        i = 0
    if j > len(xs):
        j = len(xs)
    if j <= i:
        return []
    return xs[i:j]


# ----------------------------------------------------------------------
# strings
def bi_join(strs, sep):
    want_list(strs, "join list")
    want_str(sep, "join separator")
    for s in strs:
        if not isinstance(s, str):
            raise LisleRuntimeError("join needs strings, got %s" % type_name(s))
    return sep.join(strs)


def bi_split(s, sep):
    want_str(s, "split string")
    want_str(sep, "split separator")
    if sep == "":
        raise LisleRuntimeError("split separator must not be empty")
    return s.split(sep)


def bi_splitLines(s):
    want_str(s, "splitLines string")
    if s == "":
        return []
    return s.split("\n")


def bi_chars(s):
    want_str(s, "chars string")
    return list(s)


def bi_sub(s, i, j):
    want_str(s, "sub string")
    want_int(i, "sub start")
    want_int(j, "sub end")
    if i < 0:
        i = 0
    if j > len(s):
        j = len(s)
    if j <= i:
        return ""
    return s[i:j]


def bi_startsWith(s, p):
    return want_str(s, "startsWith string").startswith(want_str(p, "startsWith prefix"))


def bi_endsWith(s, p):
    return want_str(s, "endsWith string").endswith(want_str(p, "endsWith suffix"))


def bi_contains(s, p):
    return want_str(p, "contains part") in want_str(s, "contains string")


def bi_indexOf(s, p):
    want_str(s, "indexOf string")
    want_str(p, "indexOf part")
    if p == "":
        raise LisleRuntimeError("indexOf part must not be empty")
    i = s.find(p)
    if i < 0:
        return _fail("indexOf: not found")
    return _ok(i)


def bi_replace(s, a, b):
    want_str(s, "replace string")
    want_str(a, "replace target")
    want_str(b, "replace with")
    if a == "":
        raise LisleRuntimeError("replace target must not be empty")
    return s.replace(a, b)


def bi_trim(s):
    return want_str(s, "trim string").strip(" \t\r\n\x0b\x0c")


def bi_padStart(s, n, ch):
    want_str(s, "padStart string")
    want_int(n, "padStart width")
    want_str(ch, "padStart fill")
    if len(ch) != 1:
        raise LisleRuntimeError("padStart fill must be one character")
    return s.rjust(n, ch)


def bi_padEnd(s, n, ch):
    want_str(s, "padEnd string")
    want_int(n, "padEnd width")
    want_str(ch, "padEnd fill")
    if len(ch) != 1:
        raise LisleRuntimeError("padEnd fill must be one character")
    return s.ljust(n, ch)


def bi_upper(s):
    return want_str(s, "upper string").upper()


def bi_lower(s):
    return want_str(s, "lower string").lower()


def bi_codeOf(ch):
    want_str(ch, "codeOf character")
    if len(ch) != 1:
        raise LisleRuntimeError("codeOf needs exactly one character, got %d"
                                % len(ch))
    return ord(ch)


def bi_codeStr(i):
    want_int(i, "codeStr code point")
    if i < 0 or i > 0x10FFFF or 0xD800 <= i <= 0xDFFF:
        raise LisleRuntimeError("codeStr: %d is not a valid code point" % i)
    return chr(i)


def bi_charWidth(ch):
    want_str(ch, "charWidth character")
    if len(ch) != 1:
        raise LisleRuntimeError("charWidth needs exactly one character")
    return _char_width(ch)


def bi_utf8Bytes(s):
    want_str(s, "utf8Bytes string")
    return list(s.encode("utf-8"))


def bi_strFromUtf8(bs):
    want_list(bs, "strFromUtf8 bytes")
    for b in bs:
        if isinstance(b, bool) or not isinstance(b, int):
            raise LisleRuntimeError("strFromUtf8 needs a list of bytes (ints)")
        if b < 0 or b > 255:
            raise LisleRuntimeError("strFromUtf8: byte %d out of range 0..255" % b)
    try:
        return _ok(bytes(bs).decode("utf-8"))
    except UnicodeDecodeError as e:
        return _fail("invalid UTF-8: %s" % e.reason)


# ----------------------------------------------------------------------
# numbers
def bi_numToStr(x):
    if isinstance(x, bool):
        raise LisleRuntimeError("numToStr needs a number, got bool")
    if isinstance(x, int):
        return str(x)
    if isinstance(x, float):
        return repr(x)
    raise LisleRuntimeError("numToStr needs a number, got %s" % type_name(x))


def bi_intToStr(i):
    return str(want_int(i, "intToStr"))


def bi_intToBase(i, base):
    want_int(i, "intToBase value")
    want_int(base, "intToBase base")
    if base < 2 or base > 36:
        raise LisleRuntimeError("intToBase base must be 2..36")
    if i == 0:
        return "0"
    digits = "0123456789abcdefghijklmnopqrstuvwxyz"
    neg = i < 0
    n = -i if neg else i
    out = []
    while n:
        out.append(digits[n % base])
        n //= base
    if neg:
        out.append("-")
    return "".join(reversed(out))


def bi_strToInt(s):
    want_str(s, "strToInt")
    t = s
    if t[:1] in ("+", "-"):
        t = t[1:]
    if t == "" or not t.isdigit():
        return _fail("strToInt: '%s' is not an integer" % s)
    return _ok(int(s))


def bi_parseFloat(s):
    want_str(s, "parseFloat")
    if not _valid_float_text(s):
        return _fail("parseFloat: '%s' is not a number" % s)
    return _ok(float(s))


def bi_fixed(f, n):
    if isinstance(f, bool) or not isinstance(f, (int, float)):
        raise LisleRuntimeError("fixed needs a number, got %s" % type_name(f))
    want_int(n, "fixed digits")
    if n < 0 or n > 30:
        raise LisleRuntimeError("fixed digits must be 0..30")
    return "%.*f" % (n, f)


def bi_floatOf(i):
    if isinstance(i, bool) or not isinstance(i, (int, float)):
        raise LisleRuntimeError("floatOf needs a number, got %s" % type_name(i))
    try:
        return float(i)
    except OverflowError:
        raise LisleRuntimeError("integer too large to convert to float")


def bi_intOf(f):
    if isinstance(f, bool) or not isinstance(f, (int, float)):
        raise LisleRuntimeError("intOf needs a number, got %s" % type_name(f))
    if isinstance(f, int):
        return f
    if math.isnan(f) or math.isinf(f):
        raise LisleRuntimeError("intOf: cannot convert %r to an integer" % f)
    return int(f)  # truncates toward zero


def bi_abs(x):
    if isinstance(x, bool) or not isinstance(x, (int, float)):
        raise LisleRuntimeError("abs needs a number, got %s" % type_name(x))
    return abs(x)


def bi_min(a, b):
    c = lisle_cmp(want_num(a, "min"), want_num(b, "min"))
    return a if c <= 0 else b


def bi_max(a, b):
    c = lisle_cmp(want_num(a, "max"), want_num(b, "max"))
    return a if c >= 0 else b


def bi_clamp(x, lo, hi):
    want_num(x, "clamp value")
    want_num(lo, "clamp low")
    want_num(hi, "clamp high")
    if lisle_cmp(lo, hi) > 0:
        raise LisleRuntimeError("clamp: low bound exceeds high bound")
    if lisle_cmp(x, lo) < 0:
        return lo
    if lisle_cmp(x, hi) > 0:
        return hi
    return x


def bi_sqrt(f):
    f = want_num(f, "sqrt")
    if f < 0:
        raise LisleRuntimeError("sqrt of negative number")
    return math.sqrt(f)


def bi_pow(a, b):
    want_num(a, "pow base")
    want_num(b, "pow exponent")
    if isinstance(a, int) and isinstance(b, int) and b >= 0:
        return a ** b
    try:
        return float(a) ** float(b)
    except (OverflowError, ValueError, ZeroDivisionError) as e:
        raise LisleRuntimeError("pow: %s" % e)


def bi_floor(f):
    return math.floor(want_num(f, "floor"))


def bi_ceil(f):
    return math.ceil(want_num(f, "ceil"))


def bi_round(f):
    return round(want_num(f, "round"))  # banker's rounding (half to even)


# ----------------------------------------------------------------------
# records
def bi_get(r, name, d):
    r = want_rec(r, "get record")
    want_str(name, "get field name")
    return r.fields.get(name, d)


def bi_keys(r):
    r = want_rec(r, "keys record")
    return list(r.fields.keys())


def bi_has(r, name):
    r = want_rec(r, "has record")
    want_str(name, "has field name")
    return name in r.fields


def bi_recSet(r, name, v):
    r = want_rec(r, "recSet record")
    want_str(name, "recSet field name")
    return r.updated({name: v})


def bi_recMerge(a, b):
    a = want_rec(a, "recMerge first record")
    b = want_rec(b, "recMerge second record")
    f = dict(a.fields)
    f.update(b.fields)
    return Rec(f)


# ----------------------------------------------------------------------
# results and misc
def bi_ok(v):
    return _ok(v)


def bi_fail(msg):
    return _fail(want_str(msg, "fail message"))


def bi_isOk(r):
    r = want_rec(r, "isOk")
    if "ok" not in r.fields:
        raise LisleRuntimeError("isOk needs a Result record (with an 'ok' field)")
    return want_bool(r.fields["ok"], "isOk 'ok' field")


def bi_unwrapOr(r, d):
    r = want_rec(r, "unwrapOr")
    if "ok" not in r.fields:
        raise LisleRuntimeError("unwrapOr needs a Result record")
    if want_bool(r.fields["ok"], "unwrapOr 'ok' field"):
        if "value" not in r.fields:
            raise LisleRuntimeError("unwrapOr: ok Result has no 'value' field")
        return r.fields["value"]
    return d


def bi_errOf(r):
    r = want_rec(r, "errOf")
    if want_bool(r.fields.get("ok", False), "errOf 'ok' field"):
        return ""
    return r.fields.get("error", "")


def bi_show(v):
    return show(v)


def bi_typeOf(v):
    return type_name(v)


def bi_halt(msg):
    raise LisleRuntimeError(want_str(msg, "halt message"))


# ----------------------------------------------------------------------
# tasks (pure constructors)
def t_print(s):
    return Task("print", (want_str(s, "print"),))


def t_write(s):
    return Task("write", (want_str(s, "write"),))


def t_eprint(s):
    return Task("eprint", (want_str(s, "eprint"),))


def t_ewrite(s):
    return Task("ewrite", (want_str(s, "ewrite"),))


def t_readFile(p):
    return Task("readFile", (want_str(p, "readFile path"),))


def t_writeFile(p, s, clobber):
    return Task("writeFile", (want_str(p, "writeFile path"),
                              want_str(s, "writeFile content"),
                              want_bool(clobber, "writeFile clobber")))


def t_readBytes(p):
    return Task("readBytes", (want_str(p, "readBytes path"),))


def t_readStdin():
    return Task("readStdin", ())


def t_writeBytes(p, bs, clobber):
    want_list(bs, "writeBytes bytes")
    for b in bs:
        if isinstance(b, bool) or not isinstance(b, int) or not (0 <= b <= 255):
            raise LisleRuntimeError("writeBytes needs bytes (ints 0..255)")
    return Task("writeBytes", (want_str(p, "writeBytes path"), list(bs),
                               want_bool(clobber, "writeBytes clobber")))


def t_mtime(p):
    return Rec({})  # unused; mtime is a plain function below


def t_run(cmd, args):
    want_str(cmd, "run command")
    want_list(args, "run arguments")
    for a in args:
        want_str(a, "run argument")
    return Task("run", (cmd, list(args)))


def t_exit(code):
    return Task("exit", (want_int(code, "exit code"),))


def t_seq(a, b):
    if not isinstance(a, Task) or not isinstance(b, Task):
        raise LisleRuntimeError("io.seq needs two tasks (got %s and %s)"
                                % (type_name(a), type_name(b)))
    return Task("seq", (a, b))


def t_bind(t, f):
    if not isinstance(t, Task):
        raise LisleRuntimeError("io.bind needs a task, got %s" % type_name(t))
    return Task("bind", (t, f))


def t_tmap(t, f):
    if not isinstance(t, Task):
        raise LisleRuntimeError("io.map needs a task, got %s" % type_name(t))
    return Task("tmap", (t, f))


def t_each(xs, f):
    want_list(xs, "io.each list")
    return Task("each", (list(xs), f))


def t_pure(x):
    return Task("pure", (x,))


def t_session(step, init):
    return Task("session", (step, init))


# plain (non-task) queries
def bi_mtime(p):
    want_str(p, "mtime path")
    try:
        return _ok(int(os.stat(p).st_mtime))
    except OSError as e:
        return _fail("mtime: %s" % e.strerror or str(e))


# ----------------------------------------------------------------------
IMPL = {
    "pick": bi_pick,
    "len": bi_len,
    "at": bi_at,
    "atOr": bi_atOr,
    "setAt": bi_setAt,
    "map": bi_map,
    "mapI": bi_mapI,
    "filter": bi_filter,
    "fold": bi_fold,
    "scan": bi_scan,
    "foldUntil": bi_foldUntil,
    "zip": bi_zip,
    "append": bi_append,
    "concat": bi_concat,
    "rev": bi_rev,
    "range": bi_range,
    "repeat": bi_repeat,
    "iterate": bi_iterate,
    "sort": bi_sort,
    "sortBy": bi_sortBy,
    "elem": bi_elem,
    "findOr": bi_findOr,
    "findIndexOr": bi_findIndexOr,
    "all": bi_all,
    "any": bi_any,
    "sum": bi_sum,
    "minOf": bi_minOf,
    "maxOf": bi_maxOf,
    "take": bi_take,
    "drop": bi_drop,
    "slice": bi_slice,
    "join": bi_join,
    "split": bi_split,
    "splitLines": bi_splitLines,
    "chars": bi_chars,
    "sub": bi_sub,
    "startsWith": bi_startsWith,
    "endsWith": bi_endsWith,
    "contains": bi_contains,
    "indexOf": bi_indexOf,
    "replace": bi_replace,
    "trim": bi_trim,
    "padStart": bi_padStart,
    "padEnd": bi_padEnd,
    "upper": bi_upper,
    "lower": bi_lower,
    "codeOf": bi_codeOf,
    "codeStr": bi_codeStr,
    "charWidth": bi_charWidth,
    "utf8Bytes": bi_utf8Bytes,
    "strFromUtf8": bi_strFromUtf8,
    "numToStr": bi_numToStr,
    "intToStr": bi_intToStr,
    "intToBase": bi_intToBase,
    "strToInt": bi_strToInt,
    "parseFloat": bi_parseFloat,
    "fixed": bi_fixed,
    "floatOf": bi_floatOf,
    "intOf": bi_intOf,
    "abs": bi_abs,
    "min": bi_min,
    "max": bi_max,
    "clamp": bi_clamp,
    "sqrt": bi_sqrt,
    "pow": bi_pow,
    "floor": bi_floor,
    "ceil": bi_ceil,
    "round": bi_round,
    "get": bi_get,
    "keys": bi_keys,
    "has": bi_has,
    "recSet": bi_recSet,
    "recMerge": bi_recMerge,
    "ok": bi_ok,
    "fail": bi_fail,
    "isOk": bi_isOk,
    "unwrapOr": bi_unwrapOr,
    "errOf": bi_errOf,
    "show": bi_show,
    "typeOf": bi_typeOf,
    "halt": bi_halt,
    "io.print": t_print,
    "io.write": t_write,
    "io.eprint": t_eprint,
    "io.ewrite": t_ewrite,
    "io.readFile": t_readFile,
    "io.writeFile": t_writeFile,
    "io.readBytes": t_readBytes,
    "io.readStdin": t_readStdin,
    "io.writeBytes": t_writeBytes,
    "io.run": t_run,
    "io.exit": t_exit,
    "io.seq": t_seq,
    "io.bind": t_bind,
    "io.map": t_tmap,
    "io.each": t_each,
    "io.pure": t_pure,
    "io.mtime": bi_mtime,
    "term.session": t_session,
}

assert set(IMPL) == set(BUILTINS) | {m + "." + f for m, fs in (("io", IO_FIELDS), ("term", TERM_FIELDS)) for f, (a, s) in fs.items() if a is not None}, \
    "IMPL table must match the signature tables"
