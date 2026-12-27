# Benchmarks

Ten tasks from The Computer Language Benchmarks Game, ported to pure
Lisle under the branchless/loopless constraints (README §1): no
recursion, no loops — iteration is `fold`/`map`/`foldUntil` over finite
lists; trees are array-encoded; the regex engine is an NFA simulated
with folds; permutation generation for fannkuch is the official
prefix-order algorithm as a fold over `n!` with explicit arrays.

## Tasks

| task | file | note |
| --- | --- | --- |
| spectral-norm | `spectral-norm.lisle` | power method, integer Av formula |
| n-body | `n-body.lisle` | 5 bodies, symplectic pair update |
| fannkuch-redux | `fannkuch-redux.lisle` | prefix-rotation order, checksum + P |
| fasta | `fasta.lisle` | shared-seed LCG, cumulative selection |
| mandelbrot | `mandelbrot.lisle` | P4 bytes to a file arg, P1 on stdout |
| binary-trees | `binary-trees.lisle` | array-encoded trees (no recursion) |
| k-nucleotide | `k-nucleotide.lisle` | record-as-table counts, stdin |
| pidigits | `pidigits.lisle` | Gibbons spigot on native bigints |
| regex-redux | `regex-redux.lisle` | in-language NFA regex engine |
| reverse-complement | `reverse-complement.lisle` | IUB complement, 60-char wrap |

## Verification

Each task has an independent Python reference in `refs/<task>.py`
implementing the same algorithm, validated against the shootout's
published outputs. `check_5a.sh` and `check_5b.sh` diff every task
against its reference byte-for-byte (small parameters); all 22 checks
pass. Reports: `agents/batch-a.md`, `agents/batch-b.md`.

## Performance

`run_bench.py` runs each task twice (verification parameters, then
timing parameters) in a **parallel worker pool** (one process per task),
and times Lisle against the CPython reference on the same machine.
A run of `python3 benchmarks/run_bench.py` (N=100–300 range) produced:

| task | lisle s | cpython s | lisle/cpython |
| --- | --- | --- | --- |
| binary-trees | 2.18 | 0.10 | 22× |
| fannkuch-redux | 1.76 | 0.05 | 36× |
| fasta | 0.09 | 0.02 | 6× |
| k-nucleotide | 0.05 | 0.01 | 5× |
| mandelbrot | 1.99 | 0.04 | 45× |
| n-body | 0.80 | 0.04 | 18× |
| pidigits | 0.06 | 0.01 | 5× |
| regex-redux | 0.36 | 0.02 | 23× |
| reverse-complement | 0.04 | 0.01 | 3× |
| spectral-norm | 10.75 | 0.35 | 30× |

The interpreter is a tree-walking closure compiler in Python, so the
gap to CPython is interpreter overhead (typically 5–45×); the C
entries on the shootout's hardware sit two to three orders of
magnitude below both, which is the expected price of a
correctness-first bootstrap. The compiled path (`lisle irun`, see the
Throstle fixed point) shares this runtime; native code generation is
future work.
