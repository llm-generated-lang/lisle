"""Static signatures of the Lisle standard library.

The checker needs only these tables; the implementations live in
builtins.py.  A signature is `(arity, fn_slots)` where `fn_slots` is a
tuple of 0-based argument positions that accept function values.
Everything else is a data slot: passing a function there is rejected.

`io.args` is a module *constant* (a list of strings), marked with
arity None.
"""

# Flat builtins: name -> (arity, fn_slots)
BUILTINS = {
    # selection
    "pick":        (3, ()),
    # lists
    "len":         (1, ()),
    "at":          (2, ()),
    "atOr":        (3, ()),
    "setAt":       (3, ()),
    "map":         (2, (0,)),
    "mapI":        (2, (0,)),
    "filter":      (2, (0,)),
    "fold":        (3, (0,)),
    "scan":        (3, (0,)),
    "foldUntil":   (3, (0,)),
    "zip":         (2, ()),
    "append":      (2, ()),
    "concat":      (1, ()),
    "rev":         (1, ()),
    "range":       (2, ()),
    "repeat":      (2, ()),
    "iterate":     (3, (2,)),
    "sort":        (1, ()),
    "sortBy":      (2, (1,)),
    "elem":        (2, ()),
    "findOr":      (3, (1,)),
    "findIndexOr": (3, (1,)),
    "all":         (2, (1,)),
    "any":         (2, (1,)),
    "sum":         (1, ()),
    "minOf":       (1, ()),
    "maxOf":       (1, ()),
    "take":        (2, ()),
    "drop":        (2, ()),
    "slice":       (3, ()),
    # strings
    "join":        (2, ()),
    "split":       (2, ()),
    "splitLines":  (1, ()),
    "chars":       (1, ()),
    "sub":         (3, ()),
    "startsWith":  (2, ()),
    "endsWith":    (2, ()),
    "contains":    (2, ()),
    "indexOf":     (2, ()),
    "replace":     (3, ()),
    "trim":        (1, ()),
    "padStart":    (3, ()),
    "padEnd":      (3, ()),
    "upper":       (1, ()),
    "lower":       (1, ()),
    "codeOf":      (1, ()),
    "codeStr":     (1, ()),
    "charWidth":   (1, ()),
    "utf8Bytes":   (1, ()),
    "strFromUtf8": (1, ()),
    # numbers
    "numToStr":    (1, ()),
    "intToStr":    (1, ()),
    "intToBase":   (2, ()),
    "strToInt":    (1, ()),
    "parseFloat":  (1, ()),
    "fixed":       (2, ()),
    "floatOf":     (1, ()),
    "intOf":       (1, ()),
    "abs":         (1, ()),
    "min":         (2, ()),
    "max":         (2, ()),
    "clamp":       (3, ()),
    "sqrt":        (1, ()),
    "pow":         (2, ()),
    "floor":       (1, ()),
    "ceil":        (1, ()),
    "round":       (1, ()),
    # records
    "get":         (3, ()),
    "keys":        (1, ()),
    "has":         (2, ()),
    "recSet":      (3, ()),
    "recMerge":    (2, ()),
    # results and misc
    "ok":          (1, ()),
    "fail":        (1, ()),
    "isOk":        (1, ()),
    "unwrapOr":    (2, ()),
    "errOf":       (1, ()),
    "show":        (1, ()),
    "typeOf":      (1, ()),
    "halt":        (1, ()),
}

# Module constants / functions: field -> (arity | None for constants, fn_slots)
IO_FIELDS = {
    "args":      (None, ()),          # constant List<Str>: program arguments
    "print":     (1, ()),
    "write":     (1, ()),
    "eprint":    (1, ()),
    "ewrite":    (1, ()),
    "readFile":  (1, ()),
    "writeFile": (3, ()),
    "readBytes": (1, ()),
    "readStdin": (0, ()),
    "writeBytes": (3, ()),
    "mtime":     (1, ()),
    "run":       (2, ()),
    "exit":      (1, ()),
    "seq":       (2, ()),
    "bind":      (2, (1,)),
    "map":       (2, (1,)),
    "each":      (2, (1,)),
    "pure":      (1, ()),
}

TERM_FIELDS = {
    "session":   (2, (0,)),
}

MODULES = {"io": IO_FIELDS, "term": TERM_FIELDS}
