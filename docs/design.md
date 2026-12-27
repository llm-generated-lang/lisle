# Lisle design notes

Why the language looks the way it does. The normative definitions live
in the README §1; this file records the reasoning.

## One sentence

Make "branchless and loopless" a *property of program text that a
machine can check*, by removing the syntax that branches and loops and
confining selection and repetition to forms whose termination is
obvious.

## The two load-bearing decisions

### 1. Selection is a value operation

`pick(c, a, b)` evaluates both arms and chooses a value. This is the
only way to choose, which has three consequences the design leans on:

* Effects cannot hide behind conditions. Because arms are always
  evaluated, `pick` is safe to compose over `Task` values (both arms
  are *constructed*, one is *executed*) — effects and selection never
  interact.
* "Both arms total" becomes a real obligation, answered with total
  accessors (`get`, `atOr`, `unwrapOr`) and Results that always carry
  all their fields.
* The grammar needs no conditional machinery at all: `if` and friends
  are not merely discouraged, they do not exist.

### 2. Functions are not data

The termination argument for looplessness is: acyclic invocation graph
+ finite iteration + terminating primitives. That argument is only
*checkable* if the invocation graph is computable. First-class
functions in arbitrary data make it uncomputable (a closure can carry
a call back to its own definer from inside a structure built by
another function).

So Lisle allows functions to appear in exactly three positions —
callee, let-binding, combinator function-argument — and rejects them
everywhere else. Given that, the checker can compute exactly which
functions may be invoked during any definition, and cycle detection is
a graph walk with the offending path in the error message.

The cost is real: no dispatch tables of functions, no combinator
libraries. The payment is the guarantee. In practice, dispatch by
*code + pick chain* and iteration by *builtin combinators* cover the
subprojects (editor key handling, parser token dispatch, benchmark
kernels) without strain.

## Iteration is delegation

A Lisle program never says "repeat". Combinators own repetition, each
bound by a finite input; the host owns interactive repetition
(`term.session`). Programs that needed recursion — a tree walk, a
spigot algorithm — are restructured as folds over explicit worklists
or array encodings, which is more verbose and *also more inspectable*:
the bound is visible in the program text.

## Effects as values

Reifying effects as `Task` values keeps the core total and pure —
evaluation order is only ever observable at `main`'s task — and makes
the eager-pick semantics uniform. The task API (`seq/bind/map/each/
pure` plus constructors) is small on purpose.

## The IR

The IR (JSON, position-annotated, name-resolved, slot-explicit) exists
so that a compiler *written in Lisle* can hand its output to a VM
*implemented in the bootstrap* without the bootstrap's parser. It is
deliberately boring: no optimizations, one-to-one with the source
tree. Throstle's fixed point (compiling itself) is the proof that the
surface language is fully captured by the IR layer.

## Implementation notes (post-bootstrap)

Throstle (the self-hosting compiler) validates every design decision
above at scale: its lexer is a fold with one pending-character slot;
its parser is a shunting-yard fold emitting a flat arena (children at
lower indices than parents, so the checker and the emitter are single
forward folds); its checker is one fold with a scope stack; its
emitter is one fold building each node's JSON from its children's.
The parser carries the frame layout (`defstart`/`scope+`/`bind`
markers with slots), so the emitted IR is self-contained and the VM
never touches the reference parser.

Two recurring implementation lessons, both consequences of eager
`pick`: (1) every arm must be *total* — guarded reads go through
`get(x, "f", dflt)` and Result records carry all their fields;
(2) state-changing work cannot hide in an arm of a dispatch pick —
helpers that transform state must be selected, not merely evaluated,
which is why the parser's closers are selected via `frameToken` before
the arms run. The invocation-graph check flagged every accidental
recursion in the compiler's own source during development — the
toolchain polices itself.

## Known limits

* The checker's used-lambda analysis is precise for the function
  discipline but conservative at the margins (a lambda used only
  inside another lambda counts as used if its definer is used).
* Value-cycle detection includes references inside *used* lambdas,
  which can (rarely) reject a demand that would in fact terminate.
* The interpreter is a tree-walking closure compiler in Python:
  correctness over speed. Benchmarks are sized accordingly and the
  IR VM shares the same runtime.
* Floats are IEEE doubles via the host; `fixed` rounds half-to-even,
  `round` likewise. Money arithmetic in examples is integer.
