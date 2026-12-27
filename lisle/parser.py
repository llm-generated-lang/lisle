"""Parser for Lisle.

Grammar (layout-sensitive at column 1 only):

    program  := def*
    def      := "fn" NAME "(" params? ")" "=" expr
              | "let" NAME "=" expr
              | "main"        "=" expr

    expr     := letExpr | lambda | orExpr
    letExpr  := "let" binding ("," binding)* ("let" binding ...)* "in" expr
    binding  := NAME "=" expr
    lambda   := "fn" "(" params? ")" "=>" expr
    orExpr   := andExpr ("or" andExpr)*          -- eager, both sides evaluated
    andExpr  := cmpExpr ("and" cmpExpr)*         -- eager, both sides evaluated
    cmpExpr  := addExpr (cmlop addExpr)?         -- comparisons do not chain
    addExpr  := mulExpr (("+"|"-") mulExpr)*
    mulExpr  := unary (("*"|"/"|"div"|"mod") unary)*
    unary    := "-" unary | "not" unary | postfix
    postfix  := atom (call | index | "." NAME)*
    atom     := literal | NAME | "(" expr ")" | list | record | lambda

Definitions start at column 1.  An expression may continue onto
following lines (any indentation, or none when the grammar clearly
continues, e.g. an operator at the start of the line); a `fn`/`let`/
`main` token at column 1 always begins a new definition, never part
of an expression.
"""

from .errors import LisleParseError
from .lexer import tokenize
from .astnodes import (
    IntLit, FloatLit, StrLit, BoolLit, UnitLit, NameLit, ListLit, RecLit,
    RecUpd, FieldAcc, IndexAcc, Call, Lambda, LetExpr, BinOp, UnOp, Def,
)

CMP_OPS = ("==", "!=", "<", "<=", ">", ">=")
DEF_STARTERS = ("fn", "let", "main")


class Parser:
    def __init__(self, tokens, filename="<source>"):
        self.toks = tokens
        self.file = filename
        self.pos = 0
        self.bracket_depth = 0

    # -- plumbing ---------------------------------------------------------
    def peek(self, k=0):
        j = min(self.pos + k, len(self.toks) - 1)
        return self.toks[j]

    def next(self):
        tok = self.toks[self.pos]
        if tok.kind != "eof":
            self.pos += 1
        return tok

    def err(self, msg, tok=None):
        tok = tok or self.peek()
        raise LisleParseError(msg, file=tok.file, line=tok.line, col=tok.col)

    def expect_op(self, sym, what=None):
        tok = self.peek()
        if tok.kind == "op" and tok.value == sym:
            return self.next()
        want = what or "'%s'" % sym
        self.err("expected %s, found %s" % (want, _describe(tok)))

    def expect_kw(self, word):
        tok = self.peek()
        if tok.kind == "kw" and tok.value == word:
            return self.next()
        self.err("expected '%s', found %s" % (word, _describe(tok)))

    def expect_name(self, what="a name"):
        tok = self.peek()
        if tok.kind == "name":
            return self.next()
        self.err("expected %s, found %s" % (what, _describe(tok)))

    def _enter(self):
        self.bracket_depth += 1

    def _leave(self):
        self.bracket_depth -= 1

    def _at_def_starter(self):
        """True when the next token necessarily begins a top-level definition."""
        tok = self.peek()
        if tok.kind == "kw" and tok.value in ("fn", "let", "main") and tok.col == 1:
            return True
        if tok.kind == "name" and tok.value == "main" and tok.col == 1:
            return True
        return False

    def _reject_def_in_operand(self):
        if self.bracket_depth == 0 and self._at_def_starter():
            self.err(
                "a definition ('%s') appears where a value is expected; the "
                "previous line ends an incomplete expression" % self.peek().value)

    # -- program ----------------------------------------------------------
    def parse_program(self):
        defs = []
        while True:
            tok = self.peek()
            if tok.kind == "eof":
                return defs
            defs.append(self.parse_def())

    def parse_def(self):
        tok = self.peek()
        if tok.col != 1:
            self.err("definitions must start at column 1 (continuation lines "
                     "of the previous definition must be indented)")
        if tok.kind == "kw" and tok.value == "fn":
            self.next()
            name = self.expect_name("a function name")
            params = self.parse_params()
            self.expect_op("=")
            body = self.parse_expr()
            return Def("fn", name.value, params, body, tok.line, tok.col, tok.file)
        if tok.kind == "kw" and tok.value == "let":
            self.next()
            name = self.expect_name("a name")
            self.expect_op("=")
            body = self.parse_expr()
            return Def("let", name.value, [], body, tok.line, tok.col, tok.file)
        if tok.kind == "kw" and tok.value == "main":
            self.next()
            self.expect_op("=")
            body = self.parse_expr()
            return Def("main", "main", [], body, tok.line, tok.col, tok.file)
        if tok.kind == "kw" and tok.value == "in":
            self.err("'in' is only used in let expressions ('let x = ... in "
                     "...'); top-level definitions are separated by layout")
        self.err("expected a definition ('fn', 'let' or 'main'), found %s"
                 % _describe(tok))

    def parse_params(self):
        self.expect_op("(", "a parameter list")
        params = []
        if not (self.peek().kind == "op" and self.peek().value == ")"):
            while True:
                p = self.expect_name("a parameter name")
                if p.value in params:
                    self.err("duplicate parameter '%s'" % p.value, p)
                params.append(p.value)
                tok = self.peek()
                if tok.kind == "op" and tok.value == ",":
                    self.next()
                    continue
                break
        self.expect_op(")")
        return params

    # -- expressions ------------------------------------------------------
    def parse_expr(self):
        tok = self.peek()
        if tok.kind == "kw" and tok.value == "let" and (tok.col > 1 or self.bracket_depth > 0):
            return self.parse_let_expr()
        if tok.kind == "kw" and tok.value == "fn":
            if tok.col == 1 and self.bracket_depth == 0:
                self.err("a definition ('fn') appears where a value is "
                         "expected; the previous line ends an incomplete "
                         "expression (indent the lambda if you meant one)")
            return self.parse_lambda()
        return self.parse_seq()

    def parse_seq(self):
        left = self.parse_or()
        while self.peek().kind == "op" and self.peek().value == ">>":
            op = self.next()
            right = self.parse_or()
            left = BinOp(">>", left, right, op.line, op.col)
        return left

    def parse_let_expr(self):
        start = self.next()  # 'let'
        bindings = [self.parse_binding()]
        body = None
        while True:
            tok = self.peek()
            if tok.kind == "op" and tok.value == ",":
                self.next()
                bindings.append(self.parse_binding())
            elif tok.kind == "kw" and tok.value == "let" and tok.col > 1:
                # sequential binding on an indented continuation line
                self.next()
                bindings.append(self.parse_binding())
            elif tok.kind == "kw" and tok.value == "in":
                self.next()
                body = self.parse_expr()
                break
            else:
                # implicit 'in': the body begins here.  (Expressions are
                # greedy across lines, so operator continuations belong to
                # the binding and never reach this branch.)
                body = self.parse_expr()
                break
        return LetExpr(bindings, body, start.line, start.col)

    def parse_binding(self):
        name = self.expect_name("a binding name")
        self.expect_op("=")
        value = self.parse_expr()
        return (name.value, value)

    def parse_divmod_call(self):
        tok = self.next()  # 'div' or 'mod'
        self.expect_op("(")
        self._enter()
        a = self.parse_expr()
        self.expect_op(",", "',' between div/mod operands")
        b = self.parse_expr()
        self.expect_op(")")
        self._leave()
        return BinOp(tok.value, a, b, tok.line, tok.col)

    def parse_lambda(self):
        start = self.next()  # 'fn'
        params = self.parse_params()
        self.expect_op("=>", "'=>' to start the lambda body")
        body = self.parse_expr()
        return Lambda(params, body, start.line, start.col)

    def parse_or(self):
        left = self.parse_and()
        while self.peek().kind == "kw" and self.peek().value == "or":
            op = self.next()
            right = self.parse_and()
            left = BinOp("or", left, right, op.line, op.col)
        return left

    def parse_and(self):
        left = self.parse_cmp()
        while self.peek().kind == "kw" and self.peek().value == "and":
            op = self.next()
            right = self.parse_cmp()
            left = BinOp("and", left, right, op.line, op.col)
        return left

    def parse_cmp(self):
        left = self.parse_add()
        tok = self.peek()
        if tok.kind == "op" and tok.value in CMP_OPS:
            op = self.next()
            right = self.parse_add()
            nxt = self.peek()
            if nxt.kind == "op" and nxt.value in CMP_OPS:
                self.err("comparisons do not chain (a %s b %s c); combine with "
                         "'and' — both sides are always evaluated"
                         % (op.value, nxt.value), nxt)
            return BinOp(op.value, left, right, op.line, op.col)
        return left

    def parse_add(self):
        left = self.parse_mul()
        while True:
            tok = self.peek()
            if tok.kind == "op" and tok.value in ("+", "-"):
                op = self.next()
                right = self.parse_mul()
                left = BinOp(tok.value, left, right, op.line, op.col)
            else:
                return left

    def parse_mul(self):
        left = self.parse_unary()
        while True:
            tok = self.peek()
            if tok.kind == "op" and tok.value in ("*", "/"):
                op = self.next()
                right = self.parse_unary()
                left = BinOp(tok.value, left, right, op.line, op.col)
            elif tok.kind == "kw" and tok.value in ("div", "mod"):
                op = self.next()
                right = self.parse_unary()
                left = BinOp(tok.value, left, right, op.line, op.col)
            else:
                return left

    def parse_unary(self):
        tok = self.peek()
        if tok.kind == "op" and tok.value == "-":
            self.next()
            operand = self.parse_unary()
            return UnOp("-", operand, tok.line, tok.col)
        if tok.kind == "kw" and tok.value == "not":
            self.next()
            operand = self.parse_unary()
            return UnOp("not", operand, tok.line, tok.col)
        return self.parse_postfix()

    def parse_postfix(self):
        expr = self.parse_atom()
        start_line, start_col = expr.line, expr.col
        while True:
            tok = self.peek()
            if tok.kind == "op" and tok.value == "(":
                self.next()
                self._enter()
                args = []
                if not (self.peek().kind == "op" and self.peek().value == ")"):
                    while True:
                        args.append(self.parse_expr())
                        t = self.peek()
                        if t.kind == "op" and t.value == ",":
                            self.next()
                            continue
                        break
                self.expect_op(")")
                self._leave()
                expr = Call(expr, args, start_line, start_col)
            elif tok.kind == "op" and tok.value == "[":
                self.next()
                self._enter()
                idx = self.parse_expr()
                self.expect_op("]")
                self._leave()
                expr = IndexAcc(expr, idx, tok.line, tok.col)
            elif tok.kind == "op" and tok.value == ".":
                self.next()
                name = self.expect_name("a field name after '.'")
                expr = FieldAcc(expr, name.value, name.line, name.col)
            else:
                return expr

    def parse_atom(self):
        self._reject_def_in_operand()
        tok = self.peek()
        if tok.kind == "int":
            self.next()
            return IntLit(tok.value, tok.line, tok.col)
        if tok.kind == "float":
            self.next()
            return FloatLit(tok.value, tok.line, tok.col)
        if tok.kind == "str":
            self.next()
            return StrLit(tok.value, tok.line, tok.col)
        if tok.kind == "kw" and tok.value in ("true", "false"):
            self.next()
            return BoolLit(tok.value == "true", tok.line, tok.col)
        if tok.kind == "kw" and tok.value == "main":
            self.err("'main' is the program entry point; it cannot be used "
                     "as a value", tok)
        if tok.kind == "name":
            self.next()
            return NameLit(tok.value, tok.line, tok.col)
        if tok.kind == "op" and tok.value == "(":
            self.next()
            self._enter()
            if self.peek().kind == "op" and self.peek().value == ")":
                self.next()
                self._leave()
                return UnitLit(tok.line, tok.col)
            inner = self.parse_expr()
            self.expect_op(")")
            self._leave()
            return inner
        if tok.kind == "op" and tok.value == "[":
            self.next()
            self._enter()
            items = []
            if not (self.peek().kind == "op" and self.peek().value == "]"):
                while True:
                    items.append(self.parse_expr())
                    t = self.peek()
                    if t.kind == "op" and t.value == ",":
                        self.next()
                        continue
                    break
            self.expect_op("]")
            self._leave()
            return ListLit(items, tok.line, tok.col)
        if tok.kind == "op" and tok.value == "{":
            return self.parse_record()
        if tok.kind == "kw" and tok.value in ("div", "mod"):
            # allow both `a mod b` and `mod(a, b)`
            return self.parse_divmod_call()
        if tok.kind == "kw" and tok.value == "fn":
            return self.parse_lambda()
        if tok.kind == "kw" and tok.value == "let":
            self.err("'let' here must be indented (a token at column 1 starts "
                     "a new definition)")
        self.err("expected an expression, found %s" % _describe(tok))

    def parse_record(self):
        start = self.expect_op("{")
        self._enter()
        fields = []
        base = None
        tok = self.peek()
        if tok.kind == "name" and self.peek(1).kind == "op" and self.peek(1).value == "|":
            self.next()
            self.next()
            base = NameLit(tok.value, tok.line, tok.col)
        elif tok.kind == "op" and tok.value == "(":
            base = self.parse_postfix()
            if not (self.peek().kind == "op" and self.peek().value == "|"):
                self.err("expected '|' in record update {base | field = value}")
            self.next()
        elif tok.kind == "op" and tok.value == "|":
            self.err("record update needs a base record: {base | field = value}")
        if base is None and not (self.peek().kind == "op" and self.peek().value == "}"):
            while True:
                fname = self.expect_name("a field name")
                self.expect_op("=")
                val = self.parse_expr()
                for existing, _ in fields:
                    if existing == fname.value:
                        self.err("duplicate field '%s' in record" % fname.value, fname)
                fields.append((fname.value, val))
                t = self.peek()
                if t.kind == "op" and t.value == ",":
                    self.next()
                    continue
                break
        elif base is not None:
            while True:
                fname = self.expect_name("a field name")
                self.expect_op("=")
                val = self.parse_expr()
                for existing, _ in fields:
                    if existing == fname.value:
                        self.err("duplicate field '%s' in record update" % fname.value, fname)
                fields.append((fname.value, val))
                t = self.peek()
                if t.kind == "op" and t.value == ",":
                    self.next()
                    continue
                break
        self.expect_op("}")
        self._leave()
        if base is not None:
            return RecUpd(base, fields, start.line, start.col)
        return RecLit(fields, start.line, start.col)


def _describe(tok):
    if tok.kind == "eof":
        return "end of file"
    if tok.kind == "str":
        return "a string literal"
    return "'%s'" % (tok.value,)


def parse_source(text, filename="<source>"):
    """Parse a full program; return the list of Defs."""
    return Parser(tokenize(text, filename), filename).parse_program()


def parse_expr(text, filename="<expr>"):
    """Parse a standalone expression (for tests and `lisle eval`)."""
    toks = tokenize(text, filename)
    p = Parser(toks, filename)
    e = p.parse_expr()
    trailing = p.peek()
    if trailing.kind != "eof":
        p.err("unexpected %s after expression" % _describe(trailing))
    return e
