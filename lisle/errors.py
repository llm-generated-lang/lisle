"""Error types for the Lisle reference implementation.

Every user-facing error carries a source position (file, 1-based line,
1-based column) so that both humans and the self-hosting tooling can
point at the exact character that went wrong.
"""


class LisleError(Exception):
    """Base class for all Lisle diagnostics."""

    def __init__(self, message, file=None, line=None, col=None):
        super().__init__(message)
        self.message = message
        self.file = file
        self.line = line
        self.col = col

    def render(self, sources=None):
        """Format as `file:line:col: error: message` plus a caret line.

        `sources` maps file path -> source text; when the file is known
        and present in the mapping the offending line is echoed with a
        caret under the column.
        """
        loc = ""
        if self.file is not None:
            loc = self.file
            if self.line is not None:
                loc += ":" + str(self.line)
                if self.col is not None:
                    loc += ":" + str(self.col)
        out = (loc + ": " if loc else "") + "error: " + self.message
        if sources and self.file in sources and self.line is not None:
            lines = sources[self.file].splitlines()
            if 1 <= self.line <= len(lines):
                text = lines[self.line - 1]
                out += "\n    " + text
                if self.col is not None:
                    pad = " " * max(0, self.col - 1)
                    out += "\n    " + pad + "^"
        return out


class LisleParseError(LisleError):
    pass


class LisleCheckError(LisleError):
    pass


class LisleRuntimeError(LisleError):
    pass


class LisleCliError(LisleError):
    """Usage-level problems (bad arguments, missing files, ...)."""
