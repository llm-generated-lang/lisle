# Batch A — Benchmarks Game ports to Lisle (5 tasks)

## Status

**COMPLETE** — all five programs written, `bin/lisle check` passes for
every file, and every Lisle program produces output byte-identical to
its Python reference (which is itself verified against the official
published outputs of the Benchmarks Game). The checker
`benchmarks/check_5a.sh` runs 11 comparisons: **11 passed, 0 failed**
in ~6 s.

Stronger-than-required validations performed along the way:

| task | official anchor | result |
| --- | --- | --- |
| spectral-norm | published output for N=100 is `1.274219991` | Lisle prints `1.274219991` exactly |
| n-body | published output for N=1000 is `-0.169075164` / `-0.169087605` | Lisle prints both exactly |
| fannkuch-redux | published output for N=7 is `228` / `Pfannkuchen(7) = 16` | Lisle matches; also N=8 (`1616`/`22`) and N=9 (`8629`/`30`) |
| fasta | official download `fasta-output.txt` (N=1000) | Lisle output byte-identical (10 245 bytes) |
| mandelbrot | official download `mandelbrot-output.txt` (N=200, binary P4) | Lisle P4 file byte-identical (5 011 bytes, ~4.6 s) |

Golden files were fetched from
`https://benchmarksgame-team.pages.debian.net/benchmarksgame/download/…`
into `/tmp` for validation only; they are not committed (the refs are
the committed ground truth).

## Implementation

All five programs are pure Lisle under README §1: no `if`/`while`, no
recursion, `pick`/indexing for selection, `map`/`fold`/`foldUntil`/
`iterate`/`range` over finite lists for iteration, `io.args` for
parameters, `fixed(x, 9)` for the float formats. Function values appear
only as combinator arguments; the invocation graphs are acyclic (checked
by `lisle check`). Float arithmetic follows the official C programs'
operation order so that the Python reference (same order, same IEEE
doubles) matches to the last digit.

### benchmarks/spectral-norm.lisle
Official algorithm (spectralnorm.c, Loisel): `A(i,j) = 1.0/((i+j)(i+j+1)/2 + i+1)`
with integer `/2` (Lisle `div`); ten rounds of `v = AᵀA·u; u = AᵀA·v`
from `u = 1…1`; result `sqrt(<u,v>/<v,v>)` as `fixed(…, 9)`. Each
matrix-vector product is `map` over rows of a `fold` over columns; the
ten rounds are one `fold` carrying `{u, v}`. Default N=100; official
format check N=100, performance size N=5500. Note: the task text
sketches "v = Av/|Av|", but the official algorithm is the un-normalized
alternating form above — implemented and verified against the published
`1.274219991`.

### benchmarks/n-body.lisle
Official bodies/constants (Sun, Jupiter, Saturn, Uranus, Neptune;
`SOLAR_MASS = 4π²`, `DAYS_PER_YEAR = 365.24`), official
`offset_momentum`, official symplectic step (`mag = dt/(d²·|d|)`, pair
velocity updates for i<j in order, then `x += dt·v`), `dt = 0.01`, and
the official energy function — two `fixed(energy, 9)` lines. State is a
list of body records; each step folds `pairStep` over the 10 index
pairs, then maps the position update. Default N=1000; official format
check N=1000, performance size N=50000000.

### benchmarks/fannkuch-redux.lisle
Official prefix-rotation order via the reference `count[]` array
(initial `count[i] = i+1`; advance = rotate first r+1 left, decrement
`count[r]`, on zero reset to `r+1` and carry), flips by first-element
prefix reversal, `checksum += (index even ? +flips : −flips)`, two
output lines: checksum then `Pfannkuchen(<n>) = <max>`. The n!
permutations are one `fold`; each flip loop is a `foldUntil` over a
`repeat(n·n, 0)` bound list (never reached — stops when the first
element is 1); the advance is a `foldUntil` over `range(1, n)`. Default
N=7; official format check N=7, performance size N=12.

### benchmarks/fasta.lisle
Official tables (ALU string; IUB 15 entries; Homo sapiens
`0.3029549426680/0.1979883004921/0.1975473066391/0.3015094502008`),
LCG `IM=139968, IA=3877, IC=29573, Seed=42` with one shared seed stream
across TWO and THREE, cumulative probabilities in official order,
first-cum > r linear selection, 2N/3N/5N split, 60-char wrapping.
Seed stream = `iterate(8N+1, 42, step)` (initial seed dropped); each
nucleotide = `map` seed → `findIndexOr` over the cumulative table.
Default N=100; official format check N=1000, performance size N=25000000.
**Note:** the task text said `IC=29273`, but the official value is
`IC=29573` — verified: 29573 reproduces the official published output,
29273 does not. The official value is used.

### benchmarks/mandelbrot.lisle
Official coordinates/iterations (`Cr = 2.0x/N − 1.5`, `Ci = 2.0y/N − 1.0`,
50 iterations of the Tr/Ti form, escape `Tr+Ti > 4.0`, bit set when
inside). Output modes (documented in the file header): with a second
argument (a path) the binary P4 output (`P4\n<N> <N>\n` + MSB-first
padded row bytes) is written with `io.writeBytes(path, bytes, clobber=true)`;
with no second argument an ASCII P1 rendering goes to stdout
(`P1\n<N> <N>\n`, one line of `'0'/'1'` per row, same bit meaning).
Escape iteration = `foldUntil` over 50 slots; the pixel grid = `map` of
`map`; row bytes and P1 text are two more maps over the grid. Default
N=100; official format check N=200, performance size N=16000.

## Test commands

```
bin/lisle check benchmarks/spectral-norm.lisle          # and the other four
./benchmarks/check_5a.sh                                # full batch A checker

# individual runs (lisle vs reference):
bin/lisle run benchmarks/spectral-norm.lisle  -- 100        | python3 benchmarks/refs/spectral-norm.py 100
bin/lisle run benchmarks/n-body.lisle         -- 1000       | python3 benchmarks/refs/n-body.py 1000
bin/lisle run benchmarks/fannkuch-redux.lisle -- 7          | python3 benchmarks/refs/fannkuch-redux.py 7
bin/lisle run benchmarks/fasta.lisle          -- 1000       | python3 benchmarks/refs/fasta.py 1000
bin/lisle run benchmarks/mandelbrot.lisle     -- 64         | python3 benchmarks/refs/mandelbrot.py 64
bin/lisle run benchmarks/mandelbrot.lisle     -- 64 out.pbm # P4 file; ref: python3 refs/mandelbrot.py 64 ref.pbm
```

## Observed output

`./benchmarks/check_5a.sh`:

```
== batch A: Benchmarks Game tasks in Lisle ==
-- sized runs (lisle vs python reference, exact text diff)
PASS  spectral-norm (100)
PASS  n-body (1000)
PASS  fannkuch-redux (7)
PASS  fasta (1000)
PASS  mandelbrot-p1 (64)
-- mandelbrot P4 file mode (binary, byte compare)
PASS  mandelbrot-p4 (64, binary P4 file identical)
-- default runs (no arguments: documented default N)
PASS  spectral-norm (default args)
PASS  n-body (default args)
PASS  fannkuch-redux (default args)
PASS  fasta (default args)
PASS  mandelbrot-p1 (default args)
== 11 passed, 0 failed ==
```

Sample program outputs (all equal to the official published values):

```
$ bin/lisle run benchmarks/spectral-norm.lisle            # N=100
1.274219991
$ bin/lisle run benchmarks/n-body.lisle -- 1000
-0.169075164
-0.169087605
$ bin/lisle run benchmarks/fannkuch-redux.lisle -- 7
228
Pfannkuchen(7) = 16
$ bin/lisle run benchmarks/fasta.lisle -- 1000 | head -3
>ONE Homo sapiens alu
GGCCGGGCGCGGTGGCTCACGCCTGTAATCCCAGCACTTTGGGAGGCCGAGGCGGGCGGA
TCACCTGAGGTCAGGAGTTCGAGACCAGCCTGGCCAACATGGTGAAACCCCGTCTCTACT
$ bin/lisle run benchmarks/mandelbrot.lisle -- 8
P1
8 8
11111111
...
```

Timing on this machine (interpreter): spectral N=100 ≈ 1.2 s, n-body
N=1000 ≈ 0.2 s, fannkuch N=7 ≈ 0.2 s (N=8 ≈ 4 s), fasta N=1000 ≈ 0.1 s,
mandelbrot N=64 ≈ 0.5 s, mandelbrot N=200 ≈ 4.6 s.

Two bugs were found and fixed during verification (both caught by the
exact-output diff): (1) the fannkuch flip loop counted the terminating
step, inflating every flip count by 1 (checksum masked it because n! is
even; maxflips showed 17 instead of 16); (2) fasta restarted the LCG at
seed 42 for each random sequence instead of sharing one stream across
TWO and THREE. Edge cases N=1 and tiny-N variants were also diffed for
all tasks.

## Changed files

Everything below is inside `benchmarks/`; nothing else in the repo was
modified (nothing was committed):

- `benchmarks/spectral-norm.lisle` — new
- `benchmarks/n-body.lisle` — new
- `benchmarks/fannkuch-redux.lisle` — new
- `benchmarks/fasta.lisle` — new
- `benchmarks/mandelbrot.lisle` — new
- `benchmarks/refs/spectral-norm.py` — new reference
- `benchmarks/refs/n-body.py` — new reference
- `benchmarks/refs/fannkuch-redux.py` — new reference
- `benchmarks/refs/fasta.py` — new reference
- `benchmarks/refs/mandelbrot.py` — new reference
- `benchmarks/check_5a.sh` — new checker (executable)
- `benchmarks/agents/batch-a.md` — this report

(Files from other batches — `binary-trees.lisle`, `k-nucleotide.lisle`,
`pidigits.lisle`, their refs — were present in the shared directory and
were left untouched.)

## Blockers

None. The interpreter is far too slow for the official performance
sizes (e.g. n-body N=50000000, mandelbrot N=16000, fasta N=25000000 —
many CPU-hours), so those are documented in each file header and only
small parameters are exercised by the checker; that is inherent to the
environment, not a task failure.

SUBTASK_COMPLETE
