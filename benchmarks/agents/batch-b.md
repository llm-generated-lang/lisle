# batch-b — benchmarks port report (binary-trees, k-nucleotide, pidigits, regex-redux, reverse-complement)

## Status

**COMPLETE — all 5 tasks implemented, all pass `bin/lisle check`, all outputs
byte-identical to their Python references.** `benchmarks/check_5b.sh` exits 0:

```
check ok: binary-trees.lisle      check ok: k-nucleotide.lisle
check ok: pidigits.lisle          check ok: regex-redux.lisle
check ok: reverse-complement.lisle
PASS binary-trees N=6   PASS binary-trees N=10   PASS binary-trees (default)
PASS k-nucleotide       PASS pidigits (default N=20)
PASS pidigits N=1 5 33 PASS regex-redux         PASS reverse-complement
ALL PASS
```

Every program runs in well under a second at test size (binary-trees N=10:
0.45 s; N=12: 2.1 s; the others: ≤ 0.35 s; pidigits N=200: 0.05 s).

## Implementation

All five are pure `map`/`fold`/`foldUntil`/`iterate`-over-finite-lists
programs — no recursion, no if/while, selection only via `pick`/indexing/
`get`, both pick arms total (`unwrapOr`/`atOr`/`get` defaults only).

1. **binary-trees.lisle** — official item/check form (`make` with children
   `2*item-1` / `2*item`; check `item + check(left) - check(right)`; trees
   with items `+i` and `-i`; `check: -1` / `-2^k` values, matching the
   shootout's official output file `binary-tree.txt`). Trees are
   **array-encoded**: depth-d tree = flat list of `2^(d+1)-1` values in
   level order, built by a fold that doubles each level
   (`concat(map(fn(v) => [2*v-1, 2*v], level))`). The official signed check
   becomes a fold: node at level-k position j has sign `(-1)^popcount(j)`;
   that sign table is precomputed once per depth (levels double as
   `[s, -s]`) and zipped against the values. Note: "item = i mod 256"
   (mentioned in the task brief) does not appear in any official source I
   could find (old shootout description, C/Go/Tcl/Haskell entries, and the
   official output file all use plain `2i-1/2i` items with the signed
   check); the implementation follows those.

2. **k-nucleotide.lisle** — `io.readStdin`, fold over `splitLines` to take
   the upper-cased lines after the `>THREE` header until the next `>`;
   k-mer counting is a fold that bumps keys in a record-as-table
   (`recSet`/`get`), for frames 1, 2 and the five specific lengths
   3/4/6/12/18 (7 frame lengths total, per the brief). Percentages
   (`fixed(100.0*count/total, 3)`) for frames 1 and 2, sorted by
   descending count then ascending sequence (`sortBy` on `[-count, seq]`
   pairs — lexicographic list compare does the composite key), each
   section followed by a blank line; then `count\Tsequence` for GGT, GGTA,
   GGTATT, GGTATTTTAATT, GGTATTTTAATTTATAGT in official order. The brief's
   "specific 18/12/6/4/3/2" is read as the official five specific queries
   (18/12/6/4/3) — the 2-frame is already fully reported in the percentage
   section, and this gives exactly the official 7 frame lengths
   (1,2 = percentages; 3,4,6,12,18 = specific).

3. **pidigits.lisle** — Gibbons' unbounded spigot exactly as published
   (`g(1,0,1,1,3,3)`; emit iff `4q+r-t < n*t`, then
   `(10q, 10(r-nt), t, k, (10(3q+r)) div t - 10n, l)`; else
   `(qk, (2q+r)l, tl, k+1, (q(7k+2)+rl) div (tl), l+2)` — this is the
   algorithm the benchmarks-game description points at, doing both
   extract(3) and extract(4)), on Lisle's native arbitrary-precision ints
   (`div` is floor division, same as Haskell `div`/Python `//`). The
   emit-or-consume choice is one `foldUntil` over a fixed step bound
   (`range(0, 64 + 40*want)`; each digit needs ~log2(10) ≈ 3.4 consumes),
   stopping when `want` digits are out. Output: 10 digits per line,
   `padEnd`-padded to width 10, then `\t:<running total>`; N=0 prints
   nothing. Verified correct (vs. reference) for N = 0, 1, 5, 20, 33, 60,
   100, 200.

4. **regex-redux.lisle** — a small regex engine in Lisle: patterns are
   alternations (`split(pat, "|")`) parsed by a `foldUntil` scanner into
   atoms `{kind = 0, ch = c}` (literal) / `{kind = 1, neg, chars}` (the
   `[...]` and `[^...]` classes); matching is a fold over the atoms with
   the text position as state (`atOr` gives a total out-of-bounds char);
   `any` picks the alternation. The nine official count patterns (and the
   three fixed-width replacements `tHa[Nt]`→`<4>`, `aND|caN|Ha[DS]|WaS`→
   `<3>`, `a[NSt]|BY`→`<2>`) run on this engine as non-overlapping
   leftmost scans (all alternatives of an official pattern have equal
   width, so the scan step is that width — same counts as `re.findall`).
   The two variable-width official patterns get dedicated folds with the
   same leftmost semantics: `<[^>]*>`→`|` (a `<` up to and including the
   next `>`; `[^>]` cannot cross `>`, so greediness never changes the
   extent) and `\|[^|][^|]*\|`→`-` (`|` + ≥1 non-`|` + next `|`; an
   adjacent `||` starts no match and the scan advances by one). FASTA
   headers (lines starting with `>`) and newlines are stripped; output is
   the 9 count lines `<pattern> <count>`, a blank line, then the input,
   stripped, and post-replacement lengths. The engine supports exactly
   literal / class / alternation (+ the `^` negation the official table
   needs); `*` quantifiers are never parsed by it.

5. **reverse-complement.lisle** — fold over `splitLines` grouping
   `{header, body}` sections; each section is concatenated, `rev`ed, and
   mapped through the IUB complement record
   (A↔T, C↔G, B↔V, D↔H, R↔Y, K↔M, N/S/W fixed, unknown chars unchanged),
   then re-wrapped at 60 with `sub`. Headers pass through unchanged.

**Notes on Lisle quirks encountered** (worth knowing for other batches):
`foldUntil`'s result *is* the step's final `value` record (access its
fields directly, not `.value`); the step must return `{stop, value}`;
`set` and `chars` cannot be used as identifiers/field names (`set` is a
rejected loopless token, `chars` collides with the builtin); `elem` takes
lists only — use `contains` for strings; `fn` requires a parameter list
(values are `let`).

## Test commands

```
cd /home/johnny/lang
benchmarks/check_5b.sh                       # everything below, PASS/FAIL per task

bin/lisle check benchmarks/binary-trees.lisle  # (+ the other four)
bin/lisle run benchmarks/binary-trees.lisle -- 10
python3 benchmarks/refs/binary-trees.py 10
bin/lisle run benchmarks/k-nucleotide.lisle < benchmarks/refs/inputs/knucleotide_input.txt
python3 benchmarks/refs/k-nucleotide.py < benchmarks/refs/inputs/knucleotide_input.txt
bin/lisle run benchmarks/pidigits.lisle -- 33
python3 benchmarks/refs/pidigits.py 33
bin/lisle run benchmarks/regex-redux.lisle < benchmarks/refs/inputs/regexredux_input.txt
python3 benchmarks/refs/regex-redux.py < benchmarks/refs/inputs/regexredux_input.txt
bin/lisle run benchmarks/reverse-complement.lisle < benchmarks/refs/inputs/revcomp_input.txt
python3 benchmarks/refs/reverse-complement.py < benchmarks/refs/inputs/revcomp_input.txt
```

Inputs under `benchmarks/refs/inputs/` are small deterministic FASTA files
(k-nucleotide: 3 sections, ~600 nt in THREE with planted GGT/GGTA/GGTATT/
12-mer/18-mer motifs; regex-redux: exercises all 9 count patterns and all 5
replacement patterns including `<...>`, `|x|`, `<>`, adjacent `||`;
revcomp: IUB codes, 60-char lines with a short last line).

## Observed output

binary-trees (N=10, default) — matches the official item-based format:

```
stretch tree of depth 11	 check: -1
2048	 trees of depth 4	 check: -2048
512	 trees of depth 6	 check: -512
128	 trees of depth 8	 check: -128
32	 trees of depth 10	 check: -32
long lived tree of depth 10	 check: -1
```
(same structure as the official output file: N=15 → stretch 16 `-1`,
65536 trees `-65536`, … long lived 15 `-1`.)

pidigits (N=33):

```
3141592653	:10
5897932384	:20
6264338327	:30
950       	:33
```

k-nucleotide (small input): 4 one-mer percentages, blank, 16 two-mer
percentages, blank, then `11	GGT / 3	GGTA / 2	GGTATT /
2	GGTATTTTAATT / 1	GGTATTTTAATTTATAGT` — the planted 18-mer motif is
found exactly once.

regex-redux (small input): 9 count lines (e.g. `agggtaaa|tttaccct 2`),
blank, `413 / 360 / 125` lengths — identical to the `re`-based reference
including the `<...>`→`|` and `|x|`→`-` replacement effects.

reverse-complement (small input): 2 sections, headers unchanged, 60-char
wrapped reverse complements with IUB codes (`…TGAACTAGGDHBVWSKMRYNACGT`).

All diffs against `refs/*.py` are byte-exact, including empty stdin
(prints nothing) and `pidigits 0`.

## Changed files

Everything inside `benchmarks/` only (nothing else in the repo touched):

- `benchmarks/binary-trees.lisle` (new)
- `benchmarks/k-nucleotide.lisle` (new)
- `benchmarks/pidigits.lisle` (new)
- `benchmarks/regex-redux.lisle` (new)
- `benchmarks/reverse-complement.lisle` (new)
- `benchmarks/refs/binary-trees.py`, `refs/k-nucleotide.py`,
  `refs/pidigits.py`, `refs/regex-redux.py`, `refs/reverse-complement.py` (new)
- `benchmarks/refs/inputs/{knucleotide,regexredux,revcomp}_input.txt` (new)
- `benchmarks/check_5b.sh` (new, executable)
- `benchmarks/agents/batch-b.md` (this report)

Note: the parallel batch-a commit (`027a373`) swept in earlier snapshots of
`benchmarks/regex-redux.lisle` and `benchmarks/refs/reverse-complement.py`;
the working tree now holds the final versions. Batch-b's files were left
uncommitted (nothing outside `benchmarks/` was touched; `M
subprojects/compiler` in `git status` predates this task and is not mine).

## Blockers

None.

SUBTASK_COMPLETE
