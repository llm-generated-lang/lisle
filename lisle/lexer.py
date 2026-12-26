"""Lexer for Lisle source files.

The lexer tracks 1-based line and column for every token so that
diagnostics can point at exact positions.  It also performs the
first layer of constraint enforcement: reserved words and symbols
that would express branching or looping are rejected here with
messages that name the branchless/loopless alternative.
"""

from .errors import LisleParseError
from .tokens import Token, KEYWORDS, BRANCH_WORDS, LOOP_WORDS, SYMBOL_HINTS

TWO_CHAR_OPS = ("==", "!=", "<=", ">=", "=>", ">>")
SINGLE_CHARS = set("+-*/<>=()[]{},.|")


class Lexer:
    def __init__(self, text, filename="<source>"):
        self.text = text
        self.file = filename
        self.n = len(text)
        self.i = 0
        self.line = 1
        self.col = 1

    # -- helpers ----------------------------------------------------------
    def _peek(self, k=0):
        j = self.i + k
        return self.text[j] if j < self.n else ""

    def _advance(self):
        ch = self.text[self.i]
        self.i += 1
        if ch == "\n":
            self.line += 1
            self.col = 1
        else:
            self.col += 1
        return ch

    def _err(self, msg, line=None, col=None):
        raise LisleParseError(
            msg, file=self.file, line=self.line if line is None else line,
            col=self.col if col is None else col)

    def _skip_trivia(self):
        while self.i < self.n:
            ch = self._peek()
            if ch in " \t\r":
                self._advance()
            elif ch == "\n":
                self._advance()
            elif ch == "-" and self._peek(1) == "-":
                while self.i < self.n and self._peek() != "\n":
                    self._advance()
            else:
                return

    # -- tokens -----------------------------------------------------------
    def next_token(self):
        self._skip_trivia()
        line, col = self.line, self.col
        if self.i >= self.n:
            return Token("eof", "", line, col, self.file)
        ch = self._peek()

        if ch.isdigit() or (ch == "." and self._peek(1).isdigit()):
            return self._number(line, col)
        if ch.isalpha() or ch == "_":
            return self._name(line, col)
        if ch == '"':
            return self._string(line, col)
        return self._operator(line, col)

    def _number(self, line, col):
        start = self.i
        is_float = False
        if self._peek() == "0" and self._peek(1) in ("x", "X"):
            self._advance(); self._advance()
            digits = 0
            while self._peek() in "0123456789abcdefABCDEF_":
                if self._peek() != "_":
                    digits += 1
                self._advance()
            if digits == 0:
                self._err("hex literal needs at least one digit", line, col)
            text = self.text[start:self.i].replace("_", "")
            return Token("int", int(text, 16), line, col, self.file)
        while self._peek().isdigit() or self._peek() == "_":
            self._advance()
        if self._peek() == "." and self._peek(1).isdigit():
            is_float = True
            self._advance()
            while self._peek().isdigit() or self._peek() == "_":
                self._advance()
        elif self._peek() == "." and not (self._peek(1).isdigit()):
            # '1.' at end or followed by a name: the dot is field access only
            # if a name follows; a bare trailing dot is an error.
            pass
        if self._peek() in ("e", "E"):
            k = 1
            if self._peek(1) in ("+", "-"):
                k = 2
            if self._peek(k).isdigit():
                is_float = True
                self._advance()
                if self._peek() in ("+", "-"):
                    self._advance()
                while self._peek().isdigit():
                    self._advance()
        text = self.text[start:self.i].replace("_", "")
        if is_float:
            return Token("float", float(text), line, col, self.file)
        return Token("int", int(text, 10), line, col, self.file)

    def _name(self, line, col):
        start = self.i
        while self._peek().isalnum() or self._peek() == "_":
            self._advance()
        word = self.text[start:self.i]
        if word in BRANCH_WORDS:
            self._err(BRANCH_WORDS[word], line, col)
        if word in LOOP_WORDS:
            self._err(LOOP_WORDS[word], line, col)
        if word in KEYWORDS:
            return Token("kw", word, line, col, self.file)
        return Token("name", word, line, col, self.file)

    def _string(self, line, col):
        self._advance()  # opening quote
        parts = []
        while True:
            if self.i >= self.n:
                self._err("unterminated string literal", line, col)
            ch = self._advance()
            if ch == '"':
                break
            if ch == "\n":
                self._err("unterminated string literal (newline in string)", line, col)
            if ch != "\\":
                parts.append(ch)
                continue
            if self.i >= self.n:
                self._err("unterminated escape sequence", self.line, self.col)
            esc = self._advance()
            if esc == "n":
                parts.append("\n")
            elif esc == "t":
                parts.append("\t")
            elif esc == "r":
                parts.append("\r")
            elif esc == "0":
                parts.append("\0")
            elif esc == '"':
                parts.append('"')
            elif esc == "\\":
                parts.append("\\")
            elif esc == "e":
                parts.append("\x1b")
            elif esc == "u":
                if self._advance() != "{":
                    self._err("expected '{' after \\u", self.line, self.col - 2)
                hexs = ""
                while self._peek() != "}":
                    if not self._peek():
                        self._err("unterminated \\u{...} escape", self.line, self.col)
                    if self._peek() not in "0123456789abcdefABCDEF":
                        self._err("bad hex digit in \\u{...} escape", self.line, self.col)
                    hexs += self._advance()
                self._advance()  # closing }
                if not (1 <= len(hexs) <= 6):
                    self._err("\\u{...} needs 1..6 hex digits", self.line, self.col)
                cp = int(hexs, 16)
                if cp > 0x10FFFF or 0xD800 <= cp <= 0xDFFF:
                    self._err("invalid unicode code point in \\u{...}", self.line, self.col)
                parts.append(chr(cp))
            else:
                self._err("unknown escape '\\%s' (known: \\n \\t \\r \\0 \\\" \\\\ \\e \\u{...})" % esc,
                          self.line, self.col - 2)
        return Token("str", "".join(parts), line, col, self.file)

    def _operator(self, line, col):
        ch = self._advance()
        two = ch + self._peek()
        if two in SYMBOL_HINTS:
            self._err(SYMBOL_HINTS[two], line, col)
        if two in TWO_CHAR_OPS:
            self._advance()
            return Token("op", two, line, col, self.file)
        if ch in SYMBOL_HINTS:
            self._err(SYMBOL_HINTS[ch], line, col)
        if ch in SINGLE_CHARS:
            return Token("op", ch, line, col, self.file)
        self._err("unexpected character %r" % ch, line, col)


def tokenize(text, filename="<source>"):
    """Return the full token list (ending with an 'eof' token)."""
    lx = Lexer(text, filename)
    out = []
    while True:
        tok = lx.next_token()
        out.append(tok)
        if tok.kind == "eof":
            return out
