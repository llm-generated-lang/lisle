#!/usr/bin/env bash
# check_5a.sh — checker for batch A of the Benchmarks Game ports to Lisle.
#
# For each of the five tasks (spectral-norm, n-body, fannkuch-redux,
# fasta, mandelbrot) it runs the Lisle program and the Python reference
# (benchmarks/refs/<name>.py, which implements the same official
# algorithm with the same floating-point operation order) with small
# parameters and requires the outputs to be byte-identical.  The float
# algorithms are deterministic and the formats fixed, so a plain diff of
# the exact text is used.  mandelbrot is checked in both output modes:
# ASCII P1 on stdout and binary P4 written to a file (byte compare).
# Each program is also run with no arguments (its documented default N).
#
# The Python references are themselves verified against the official
# published outputs of the Benchmarks Game (spectral-norm N=100 ->
# 1.274219991; n-body N=1000 -> -0.169075164 / -0.169087605; fannkuch
# N=7 -> 228 / "Pfannkuchen(7) = 16"; fasta N=1000 and mandelbrot N=200
# byte-identical to the official download files).
#
# Test parameters are kept small on purpose: the Lisle interpreter is
# slow, and the official performance sizes (spectral 5500, n-body
# 50000000, fannkuch 12, fasta 25000000, mandelbrot 16000) are out of
# reach for the interpreter — they are documented in each file header.
#
# Usage:  benchmarks/check_5a.sh     (from anywhere; exit 0 = all pass)
set -u

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
LISSLE="$ROOT/bin/lisle"
REFS="$ROOT/benchmarks/refs"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

pass=0
fail=0

run_pair() {                     # name lislefile refscript args...
    local name="$1" prog="$2" ref="$3"
    shift 3
    if ! "$LISSLE" check "$prog" > "$TMP/$name.check" 2>&1; then
        echo "FAIL  $name (lisle check)"
        sed 's/^/      /' "$TMP/$name.check"
        fail=$((fail + 1))
        return 1
    fi
    "$LISSLE" run "$prog" -- "$@" > "$TMP/$name.lisle" 2> "$TMP/$name.err"
    local rc=$?
    if [ $rc -ne 0 ]; then
        echo "FAIL  $name (lisle run exited $rc)"
        sed 's/^/      /' "$TMP/$name.err"
        fail=$((fail + 1))
        return 1
    fi
    python3 "$REFS/$ref" "$@" > "$TMP/$name.ref"
    if diff -u "$TMP/$name.ref" "$TMP/$name.lisle" > "$TMP/$name.diff"; then
        echo "PASS  $name ($*)"
        pass=$((pass + 1))
        return 0
    fi
    echo "FAIL  $name ($*) — output differs"
    head -20 "$TMP/$name.diff" | sed 's/^/      /'
    fail=$((fail + 1))
    return 1
}

echo "== batch A: Benchmarks Game tasks in Lisle =="
echo "-- sized runs (lisle vs python reference, exact text diff)"
run_pair spectral-norm   "$ROOT/benchmarks/spectral-norm.lisle"   spectral-norm.py   100
run_pair n-body          "$ROOT/benchmarks/n-body.lisle"          n-body.py          1000
run_pair fannkuch-redux  "$ROOT/benchmarks/fannkuch-redux.lisle"  fannkuch-redux.py  7
run_pair fasta           "$ROOT/benchmarks/fasta.lisle"           fasta.py           1000
run_pair mandelbrot-p1   "$ROOT/benchmarks/mandelbrot.lisle"      mandelbrot.py      64

echo "-- mandelbrot P4 file mode (binary, byte compare)"
"$LISSLE" run "$ROOT/benchmarks/mandelbrot.lisle" -- 64 "$TMP/mb.lisle.pbm" \
    > "$TMP/mb-file-mode.stdout" 2> "$TMP/mb-file-mode.err"
if [ $? -ne 0 ]; then
    echo "FAIL  mandelbrot-p4 (lisle run)"
    sed 's/^/      /' "$TMP/mb-file-mode.err"
    fail=$((fail + 1))
else
    python3 "$REFS/mandelbrot.py" 64 "$TMP/mb.ref.pbm"
    if cmp -s "$TMP/mb.ref.pbm" "$TMP/mb.lisle.pbm" && [ ! -s "$TMP/mb-file-mode.stdout" ]; then
        echo "PASS  mandelbrot-p4 (64, binary P4 file identical)"
        pass=$((pass + 1))
    else
        echo "FAIL  mandelbrot-p4 (64) — P4 bytes differ or stdout not quiet"
        fail=$((fail + 1))
    fi
fi

echo "-- default runs (no arguments: documented default N)"
"$LISSLE" run "$ROOT/benchmarks/spectral-norm.lisle"  > "$TMP/d1.lisle" 2>/dev/null
python3 "$REFS/spectral-norm.py"  > "$TMP/d1.ref"
"$LISSLE" run "$ROOT/benchmarks/n-body.lisle"         > "$TMP/d2.lisle" 2>/dev/null
python3 "$REFS/n-body.py"         > "$TMP/d2.ref"
"$LISSLE" run "$ROOT/benchmarks/fannkuch-redux.lisle" > "$TMP/d3.lisle" 2>/dev/null
python3 "$REFS/fannkuch-redux.py" > "$TMP/d3.ref"
"$LISSLE" run "$ROOT/benchmarks/fasta.lisle"          > "$TMP/d4.lisle" 2>/dev/null
python3 "$REFS/fasta.py"          > "$TMP/d4.ref"
"$LISSLE" run "$ROOT/benchmarks/mandelbrot.lisle"     > "$TMP/d5.lisle" 2>/dev/null
python3 "$REFS/mandelbrot.py"     > "$TMP/d5.ref"

i=1
for name in spectral-norm n-body fannkuch-redux fasta mandelbrot-p1; do
    if diff -u "$TMP/d$i.ref" "$TMP/d$i.lisle" > "$TMP/d$i.diff"; then
        echo "PASS  $name (default args)"
        pass=$((pass + 1))
    else
        echo "FAIL  $name (default args) — output differs"
        head -20 "$TMP/d$i.diff" | sed 's/^/      /'
        fail=$((fail + 1))
    fi
    i=$((i + 1))
done

echo "== $pass passed, $fail failed =="
[ $fail -eq 0 ]
