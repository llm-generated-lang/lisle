"""Task execution engine.

Task values are pure data; this module is the only place that performs
effects.  `run_task` interprets a Task to completion and returns its
final value.  `term.session` drives an interactive terminal program:
it sets the terminal to raw mode, decodes key events (including
multi-byte UTF-8 and escape sequences), calls the program's pure step
function once per event, and writes whatever bytes the step returns.
"""

import os
import select
import shutil
import signal
import subprocess
import sys

from .values import (Rec, Task, UNIT, call_fn, type_name, want_rec,
                     want_str, ok_result, fail_result)
from .errors import LisleRuntimeError


class ExitProgram(Exception):
    def __init__(self, code):
        super().__init__(str(code))
        self.code = code


def _read_file_bytes(path):
    try:
        with open(path, "rb") as f:
            return f.read(), None
    except OSError as e:
        return None, (e.strerror or str(e))


def _decode(path, data):
    try:
        return data.decode("utf-8"), None
    except UnicodeDecodeError as e:
        return None, ("invalid UTF-8 in %s: %s" % (path, e.reason))


def _write_out(path, data, clobber):
    if not clobber and os.path.exists(path):
        return "output file already exists (pass clobber = true to overwrite)"
    try:
        with open(path, "wb") as f:
            f.write(data)
        return None
    except OSError as e:
        return e.strerror or str(e)


def _utf8_bytes(v):
    if isinstance(v, list):
        for b in v:
            if isinstance(b, bool) or not isinstance(b, int) or not (0 <= b <= 255):
                raise LisleRuntimeError("expected bytes (ints 0..255)")
        return bytes(v)
    if isinstance(v, str):
        return v.encode("utf-8")
    raise LisleRuntimeError("expected a byte list or string, got %s" % type_name(v))


def run_task(task, out=None, err=None, cwd=None):
    """Execute a task; returns the final value.  Raises ExitProgram for io.exit."""
    if out is None:
        out = sys.stdout
    if err is None:
        err = sys.stderr
    while True:
        op = task.op
        a = task.args

        if op == "pure":
            return a[0]

        if op == "seq":
            task = a[0]
            result = run_task(task, out, err, cwd)
            task = a[1]
            continue

        if op == "bind":
            v = run_task(a[0], out, err, cwd)
            nxt = call_fn(a[1], [v])
            if not isinstance(nxt, Task):
                raise LisleRuntimeError("io.bind function must return a task, got %s"
                                        % type_name(nxt))
            task = nxt
            continue

        if op == "tmap":
            v = run_task(a[0], out, err, cwd)
            return call_fn(a[1], [v])

        if op == "each":
            results = []
            for x in a[0]:
                t = call_fn(a[1], [x])
                if not isinstance(t, Task):
                    raise LisleRuntimeError("io.each function must return a task, got %s"
                                            % type_name(t))
                results.append(run_task(t, out, err, cwd))
            return results

        if op == "print":
            out.write(a[0] + "\n")
            out.flush()
            return UNIT

        if op == "write":
            out.write(a[0])
            out.flush()
            return UNIT

        if op == "eprint":
            err.write(a[0] + "\n")
            err.flush()
            return UNIT

        if op == "ewrite":
            err.write(a[0])
            err.flush()
            return UNIT

        if op == "readFile":
            data, e = _read_file_bytes(a[0])
            if e:
                return fail_result(e)
            text, e = _decode(a[0], data)
            if e:
                return fail_result(e)
            return ok_result(text)

        if op == "writeFile":
            e = _write_out(a[0], a[1].encode("utf-8"), a[2])
            if e:
                return fail_result(e)
            return ok_result(UNIT)

        if op == "readBytes":
            data, e = _read_file_bytes(a[0])
            if e:
                return fail_result(e)
            return ok_result(list(data))

        if op == "readStdin":
            data = sys.stdin.buffer.read()
            text, e = _decode("<stdin>", data)
            if e:
                return fail_result(e)
            return ok_result(text)

        if op == "writeBytes":
            e = _write_out(a[0], bytes(a[1]), a[2])
            if e:
                return fail_result(e)
            return ok_result(UNIT)

        if op == "run":
            try:
                proc = subprocess.run([a[0]] + a[1], capture_output=True, cwd=cwd)
                code = proc.returncode
                o = proc.stdout.decode("utf-8", errors="replace")
                e = proc.stderr.decode("utf-8", errors="replace")
                return ok_result(Rec({"code": code, "out": o, "err": e}))
            except OSError as e:
                return fail_result("%s: %s" % (a[0], e.strerror or str(e)))

        if op == "exit":
            raise ExitProgram(a[0])

        if op == "session":
            return run_session(a[0], a[1], out)

        raise LisleRuntimeError("internal: unknown task op '%s'" % op)


# ----------------------------------------------------------------------
# terminal session
class _KeyDecoder:
    """Incremental decoder: bytes -> events.  Handles UTF-8 and CSI/SS3."""

    def __init__(self):
        self.pending = b""
        self.utf8 = b""

    def feed(self, data, on_event):
        self.pending += data
        while self.pending:
            b = self.pending[0]
            if b == 0x1B:
                ev, used = _decode_escape(self.pending)
                if ev is None:
                    return  # need more bytes
                self.pending = self.pending[used:]
                on_event(ev)
                continue
            if b < 0x20 or b == 0x7F:
                self.pending = self.pending[1:]
                ev = _control_event(b)
                if ev is not None:
                    on_event(ev)
                continue
            # UTF-8 sequence
            need = _utf8_need(b)
            if need == 0:
                self.pending = self.pending[1:]
                on_event({"kind": "key", "ch": "\ufffd"})
                continue
            if len(self.pending) < need:
                return  # need more bytes
            chunk = self.pending[:need]
            try:
                ch = chunk.decode("utf-8")
            except UnicodeDecodeError:
                ch = "\ufffd"
            self.pending = self.pending[need:]
            on_event({"kind": "key", "ch": ch})


def _utf8_need(b):
    if b < 0x80:
        return 1
    if 0xC0 <= b < 0xE0:
        return 2
    if 0xE0 <= b < 0xF0:
        return 3
    if 0xF0 <= b < 0xF5:
        return 4
    return 0


_CSI_KEYS = {
    "A": "up", "B": "down", "C": "right", "D": "left",
    "H": "home", "F": "end", "Z": "shifttab",
}
_CSI_TILDE = {
    "1": "home", "2": "insert", "3": "delete", "4": "end",
    "5": "pgup", "6": "pgdn", "7": "home", "8": "end",
    "11": "f1", "12": "f2", "13": "f3", "14": "f4", "15": "f5",
    "17": "f6", "18": "f7", "19": "f8", "20": "f9", "21": "f10",
    "23": "f11", "24": "f12",
}


def _decode_escape(buf):
    """buf starts with ESC.  Return (event, bytes_consumed) or (None, 0)."""
    if len(buf) < 2:
        return None, 0
    b = buf[1]
    if b == 0x5B:  # CSI [
        i = 2
        while i < len(buf) and (0x30 <= buf[i] <= 0x3F):
            i += 1
        if i >= len(buf):
            return None, 0
        final = buf[i]
        params = buf[2:i].decode("ascii", "replace")
        if final == 0x7E:  # ~
            name = _CSI_TILDE.get(params, "other")
            return {"kind": "key", "name": name}, i + 1
        if final in (0x41, 0x42, 0x43, 0x44, 0x48, 0x46, 0x5A):
            name = _CSI_KEYS.get(chr(final), "other")
            # strip modifier parameters (e.g. "1;5" for ctrl+arrow)
            return {"kind": "key", "name": name}, i + 1
        if 0x4D <= final <= 0x4D:  # mouse 'M' — consume 3 more bytes
            if len(buf) < i + 4:
                return None, 0
            return {"kind": "key", "name": "mouse"}, i + 4
        return {"kind": "key", "name": "other"}, i + 1
    if b == 0x4F:  # SS3 O
        if len(buf) < 3:
            return None, 0
        name = _CSI_KEYS.get(chr(buf[2]), "other")
        return {"kind": "key", "name": name}, 3
    # Alt+key: ESC followed by a printable char
    if 0x20 <= b < 0x7F:
        return {"kind": "key", "name": "alt-" + chr(b)}, 2
    return {"kind": "key", "name": "esc"}, 1


def _control_event(b):
    if b in (0x0D, 0x0A):
        return {"kind": "key", "name": "enter"}
    if b == 0x09:
        return {"kind": "key", "name": "tab"}
    if b == 0x7F or b == 0x08:
        return {"kind": "key", "name": "backspace"}
    if b == 0x00:
        return {"kind": "key", "name": "ctrl-@"}
    if 0x01 <= b <= 0x1A and b not in (0x09, 0x0A, 0x0D):
        return {"kind": "key", "name": "ctrl-" + chr(ord("a") + b - 1)}
    if b == 0x1C:
        return {"kind": "key", "name": "ctrl-\\"}
    if b == 0x1D:
        return {"kind": "key", "name": "ctrl-]"}
    if b == 0x1E:
        return {"kind": "key", "name": "ctrl-^"}
    if b == 0x1F:
        return {"kind": "key", "name": "ctrl-_"}
    return None


def run_session(step, init, out):
    """Drive an interactive session.  step(state, event) -> {state, stop, out}."""
    import termios
    import tty

    stdin = sys.stdin
    stdout = sys.stdout
    saved = None
    is_tty = False
    try:
        is_tty = stdin.isatty() and stdout.isatty()
    except Exception:
        is_tty = False

    if is_tty:
        try:
            saved = termios.tcgetattr(0)
            tty.setraw(0)
        except Exception:
            saved = None
            is_tty = False

    def finish():
        if saved is not None:
            termios.tcsetattr(0, termios.TCSADRAIN, saved)

    state = init
    winch = {"flag": False}

    def on_winch(signum, frame):
        winch["flag"] = True

    old_winch = None
    try:
        old_winch = signal.getsignal(signal.SIGWINCH)
        signal.signal(signal.SIGWINCH, on_winch)
    except (ValueError, OSError):
        old_winch = None

    try:
        cols, rows = shutil.get_terminal_size((80, 24))
        ev0 = {"kind": "start", "w": cols, "h": rows}
        state = _step_once(step, state, ev0, out)
        if state is None:
            return UNIT
        if is_tty:
            decoder = _KeyDecoder()
            while True:
                if winch["flag"]:
                    winch["flag"] = False
                    c2, r2 = shutil.get_terminal_size((80, 24))
                    state = _step_once(step, state, {"kind": "resize", "w": c2, "h": r2}, out)
                    if state is None:
                        return UNIT
                    continue
                ready, _, _ = select.select([0], [], [], 0.1)
                if ready:
                    try:
                        data = os.read(0, 4096)
                    except OSError:
                        data = b""
                    if not data:
                        state = _step_once(step, state, {"kind": "eof"}, out)
                        return UNIT if state is None else state
                    events = []
                    decoder.feed(data, events.append)
                    for ev in events:
                        state = _step_once(step, state, ev, out)
                        if state is None:
                            return UNIT
        else:
            state = _step_once(step, state, {"kind": "eof"}, out)
        return UNIT if state is None else state
    finally:
        finish()
        if old_winch is not None:
            try:
                signal.signal(signal.SIGWINCH, old_winch)
            except (ValueError, OSError):
                pass


def _step_once(step, state, ev, out):
    r = call_fn(step, [state, Rec(ev)])
    want_rec(r, "session step result")
    for k in ("state", "stop", "out"):
        if k not in r.fields:
            raise LisleRuntimeError("session step must return a record with "
                                    "'state', 'stop' and 'out' fields")
    if not isinstance(r.fields["stop"], bool):
        raise LisleRuntimeError("session step 'stop' must be true or false")
    o = r.fields["out"]
    if not isinstance(o, str):
        raise LisleRuntimeError("session step 'out' must be a string, got %s"
                                % type_name(o))
    if o:
        out.write(o)
        out.flush()
    if r.fields["stop"]:
        return None
    return r.fields["state"]
