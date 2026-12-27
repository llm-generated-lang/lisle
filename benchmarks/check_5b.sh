#!/bin/sh
# check_5b.sh — batch-b verification: run every Lisle benchmark and its
# Python reference on small inputs and diff the outputs byte-for-byte.
#
# Usage:  benchmarks/check_5b.sh
# Exits 0 only if every task passes; prints one PASS/FAIL line per task.
set -u

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
LISLE="$ROOT/bin/lisle"
REFS="$ROOT/benchmarks/refs"
TMP="$(mktemp -d /tmp/opencode/check5b.XXXXXX)"
trap 'rm -rf "$TMP"' EXIT
status=0

fail() { echo "FAIL $1"; status=1; }

echo "== lisle check (parse + branchless/loopless) =="
for prog in binary-trees k-nucleotide pidigits regex-redux reverse-complement; do
    if "$LISLE" check "$ROOT/benchmarks/$prog.lisle" >/dev/null 2>&1; then
        echo "check ok: $prog.lisle"
    else
        "$LISLE" check "$ROOT/benchmarks/$prog.lisle"
        fail "check $prog.lisle"
    fi
done

echo "== output diffs vs refs/ =="

# 1. binary-trees: N=6 (small) and N=10 (the official sample size)
for n in 6 10; do
    "$LISLE" run "$ROOT/benchmarks/binary-trees.lisle" -- "$n" > "$TMP/bt.$n.l" 2>&1
    python3 "$REFS/binary-trees.py" "$n" > "$TMP/bt.$n.p"
    if cmp -s "$TMP/bt.$n.l" "$TMP/bt.$n.p"; then
        echo "PASS binary-trees N=$n"
    else
        diff "$TMP/bt.$n.p" "$TMP/bt.$n.l" | head -10
        fail "binary-trees N=$n"
    fi
done
# default argument (no args) must equal N=10
"$LISLE" run "$ROOT/benchmarks/binary-trees.lisle" > "$TMP/bt.def.l" 2>&1
python3 "$REFS/binary-trees.py" 10 > "$TMP/bt.def.p"
if cmp -s "$TMP/bt.def.l" "$TMP/bt.def.p"; then
    echo "PASS binary-trees (default)"
else
    diff "$TMP/bt.def.p" "$TMP/bt.def.l" | head -10
    fail "binary-trees (default)"
fi

# 2. k-nucleotide: FASTA on stdin
"$LISLE" run "$ROOT/benchmarks/k-nucleotide.lisle" \
    < "$REFS/inputs/knucleotide_input.txt" > "$TMP/kn.l" 2>&1
python3 "$REFS/k-nucleotide.py" \
    < "$REFS/inputs/knucleotide_input.txt" > "$TMP/kn.p"
if cmp -s "$TMP/kn.l" "$TMP/kn.p"; then
    echo "PASS k-nucleotide"
else
    diff "$TMP/kn.p" "$TMP/kn.l" | head -20
    fail "k-nucleotide"
fi

# 3. pidigits: N=20 (default), 1, 5, 33
"$LISLE" run "$ROOT/benchmarks/pidigits.lisle" > "$TMP/pi.def.l" 2>&1
python3 "$REFS/pidigits.py" > "$TMP/pi.def.p"
if cmp -s "$TMP/pi.def.l" "$TMP/pi.def.p"; then
    echo "PASS pidigits (default N=20)"
else
    diff "$TMP/pi.def.p" "$TMP/pi.def.l" | head -10
    fail "pidigits (default)"
fi
for n in 1 5 33; do
    "$LISLE" run "$ROOT/benchmarks/pidigits.lisle" -- "$n" > "$TMP/pi.$n.l" 2>&1
    python3 "$REFS/pidigits.py" "$n" > "$TMP/pi.$n.p"
    if cmp -s "$TMP/pi.$n.l" "$TMP/pi.$n.p"; then
        echo "PASS pidigits N=$n"
    else
        diff "$TMP/pi.$n.p" "$TMP/pi.$n.l" | head -10
        fail "pidigits N=$n"
    fi
done

# 4. regex-redux: FASTA on stdin
"$LISLE" run "$ROOT/benchmarks/regex-redux.lisle" \
    < "$REFS/inputs/regexredux_input.txt" > "$TMP/rr.l" 2>&1
python3 "$REFS/regex-redux.py" \
    < "$REFS/inputs/regexredux_input.txt" > "$TMP/rr.p"
if cmp -s "$TMP/rr.l" "$TMP/rr.p"; then
    echo "PASS regex-redux"
else
    diff "$TMP/rr.p" "$TMP/rr.l" | head -20
    fail "regex-redux"
fi

# 5. reverse-complement: FASTA on stdin
"$LISLE" run "$ROOT/benchmarks/reverse-complement.lisle" \
    < "$REFS/inputs/revcomp_input.txt" > "$TMP/rc.l" 2>&1
python3 "$REFS/reverse-complement.py" \
    < "$REFS/inputs/revcomp_input.txt" > "$TMP/rc.p"
if cmp -s "$TMP/rc.l" "$TMP/rc.p"; then
    echo "PASS reverse-complement"
else
    diff "$TMP/rc.p" "$TMP/rc.l" | head -20
    fail "reverse-complement"
fi

if [ "$status" -eq 0 ]; then
    echo "ALL PASS"
else
    echo "FAILURES PRESENT"
fi
exit "$status"
