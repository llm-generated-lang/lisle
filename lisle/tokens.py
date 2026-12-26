"""Token model for Lisle."""

# Words with grammatical meaning.
KEYWORDS = {
    "fn", "let", "in", "main", "true", "false", "and", "or", "not", "div", "mod",
}

# Reserved words that would express branching.  They are not in the
# grammar; the parser rejects them with a message that names the
# branchless alternative.
BRANCH_WORDS = {
    "if": "Lisle is branchless: 'if' is not in the grammar. Compute both values "
          "and select with pick(cond, a, b), or index into a list of options.",
    "then": "Lisle is branchless: 'then' belongs to an 'if', which is not in the "
            "grammar. Use pick(cond, a, b) to select between two values.",
    "else": "Lisle is branchless: 'else' belongs to an 'if', which is not in the "
            "grammar. Use pick(cond, a, b) to select between two values.",
    "elif": "Lisle is branchless: 'elif' is not in the grammar. Chain picks: "
            "pick(c1, a, pick(c2, b, c)).",
    "case": "Lisle is branchless: 'case' is not in the grammar. Select with "
            "pick(cond, a, b), get(rec, key, default), or list indexing.",
    "of": "Lisle is branchless: 'of' belongs to a 'case', which is not in the "
          "grammar. Select with pick(cond, a, b) or get(rec, key, default).",
    "match": "Lisle is branchless: 'match' is not in the grammar. Select on "
             "values with pick(cond, a, b); select on shape by folding over the "
             "structure with map/fold.",
    "switch": "Lisle is branchless: 'switch' is not in the grammar. Put the "
              "options in a list or record and select with an index or "
              "get(rec, key, default).",
    "when": "Lisle is branchless: 'when' is not in the grammar. Use "
            "pick(cond, a, b) — both sides are always computed.",
    "unless": "Lisle is branchless: 'unless' is not in the grammar. Use "
              "pick(not cond, a, b).",
    "cond": "Lisle is branchless: 'cond' is not in the grammar. Chain picks: "
            "pick(c1, a, pick(c2, b, c)).",
    "guard": "Lisle is branchless: 'guard' is not in the grammar. Fallible "
             "operations return Result values; test them with pick on .ok.",
    "ternary": "Lisle is branchless: pick(cond, a, b) is the selection form.",
}

# Reserved words that would express loops or recursion.  Rejected with a
# message that names the loopless alternative.
LOOP_WORDS = {
    "while": "Lisle is loopless: 'while' is not in the grammar. Iterate with "
             "fold or map over a finite structure (range, a list, a string).",
    "for": "Lisle is loopless: 'for' is not in the grammar. Iterate with "
           "fold or map over a finite structure (range, a list, a string).",
    "until": "Lisle is loopless: 'until' is not in the grammar. Iterate a "
             "bounded number of times with fold over range(0, n).",
    "loop": "Lisle is loopless: 'loop' is not in the grammar. Iterate with "
            "fold or map over a finite structure.",
    "foreach": "Lisle is loopless: 'foreach' is not in the grammar. Iterate "
               "with map or fold over the list.",
    "break": "Lisle is loopless: 'break' is not in the grammar; there are no "
             "loops to break out of. Use foldUntil to stop a fold early.",
    "continue": "Lisle is loopless: 'continue' is not in the grammar; there "
                "are no loops to continue. Use pick inside the fold step to "
                "select between the two accumulator outcomes.",
    "return": "Lisle is loopless: 'return' is not in the grammar; a function's "
              "body is a single expression.",
    "goto": "Lisle is loopless: 'goto' is not in the grammar.",
    "do": "Lisle is loopless: 'do' is not in the grammar. Sequence tasks with "
          "io.seq and io.bind.",
    "end": "Lisle is loopless: 'end' is not in the grammar; expressions end "
           "with layout, not keywords.",
    "begin": "Lisle is loopless: 'begin' is not in the grammar.",
    "try": "Lisle is loopless: 'try' is not in the grammar. Fallible builtins "
           "return Result records ({ok = true, value = ...} or "
           "{ok = false, error = ...}); select with pick on .ok.",
    "catch": "Lisle is loopless: 'catch' is not in the grammar. Fallible "
             "builtins return Result records; select with pick on .ok.",
    "throw": "Lisle is loopless: 'throw' is not in the grammar. Call "
             "halt(message) to abort with a runtime error.",
    "raise": "Lisle is loopless: 'raise' is not in the grammar. Call "
             "halt(message) to abort with a runtime error.",
    "fix": "Lisle is loopless: 'fix' (fixed-point recursion) is not in the "
           "grammar. Iterate with fold or map over a finite structure.",
    "rec": "Lisle is loopless: 'rec' (recursive definitions) is not in the "
           "grammar. Iterate with fold or map over a finite structure.",
    "self": "Lisle is loopless: 'self' is not in the grammar; functions cannot "
            "call themselves. Iterate with fold or map over a finite structure.",
    "this": "Lisle is loopless: 'this' is not in the grammar.",
    "lambda": "Lisle uses 'fn (x, y) => expr' for anonymous functions.",
    "def": "Lisle uses 'fn name(a, b) = expr' for definitions.",
    "func": "Lisle uses 'fn name(a, b) = expr' for definitions.",
    "defn": "Lisle uses 'fn name(a, b) = expr' for definitions.",
    "var": "Lisle values are immutable; bind with 'let'.",
    "mut": "Lisle values are immutable; bind with 'let'.",
    "set": "Lisle values are immutable; build the updated value and rebind "
           "with 'let', or use recSet / setAt which return new values.",
    "yield": "Lisle is loopless: 'yield' is not in the grammar. Build lists "
             "with map / iterate / range.",
}

# Symbols the lexer recognises specially to give branchless hints.
SYMBOL_HINTS = {
    "&&": "Lisle is branchless: '&&' would short-circuit. Use 'and' — in Lisle "
          "both sides are always evaluated.",
    "||": "Lisle is branchless: '||' would short-circuit. Use 'or' — in Lisle "
          "both sides are always evaluated.",
    "?": "Lisle is branchless: the ternary 'c ? a : b' is not in the grammar. "
         "Use pick(c, a, b) — both sides are computed, one is kept.",
    ":": "Unexpected ':'. Record fields use '=': {name = value}.",
    "!": "Unexpected '!'. Inequality is '!='; boolean negation is 'not x'.",
    "++": "Unexpected '++'. In Lisle one '+' concatenates strings and lists.",
    "**": "Unexpected '**'. Exponentiation is the builtin pow(a, b).",
    ";": "Unexpected ';'. Definitions and expressions are separated by layout.",
}

MAX_IDENT = 200


class Token:
    __slots__ = ("kind", "value", "line", "col", "file")

    def __init__(self, kind, value, line, col, file=None):
        self.kind = kind      # 'int' | 'float' | 'str' | 'name' | 'kw' | 'op' | 'eof'
        self.value = value
        self.line = line
        self.col = col
        self.file = file

    def __repr__(self):
        return "Token(%s, %r, %d:%d)" % (self.kind, self.value, self.line, self.col)
