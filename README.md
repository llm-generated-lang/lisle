# Lisle

Lisle is a small, pure, strict functional programming language that is
**branchless** and **loopless**. A Lisle program text contains no
conditional constructs and no loop constructs, and it cannot express
recursion — not by writing it, and not by smuggled indirection. Every
conforming Lisle program terminates.

The name: lisle is a fine, smooth thread. Lisle programs are threads
pulled straight — no knots (branches), no tangles (loops).

```lisle
-- fizzbuzz.lisle
fn label(n) =
  pick(mod(n, 15) == 0, "FizzBuzz",
  pick(mod(n, 3) == 0, "Fizz",
  pick(mod(n, 5) == 0, "Buzz", intToStr(n))))

main = io.print(join(map(label, range(1, 101)), "\n"))
```

```
$ bin/lisle run examples/fizzbuzz.lisle | head -3
1
2
Fizz
```

---

## 1. What "branchless" and "loopless" mean in Lisle

This section is the normative definition. Everything else in this
document follows from it.

### 1.1 Branchless

**Definition.** The Lisle grammar contains no conditional forms. There
is no `if`, no `case`/`match`/`switch`/`when`, no guard, no ternary
operator, and no short-circuit operator. The tokens `if`, `then`,
`else`, `elif`, `case`, `of`, `match`, `switch`, `when`, `unless`,
`cond`, `guard` and the symbols `&&`, `||`, `?` are not part of the
grammar; the lexer and parser reject them with an error that names the
branchless alternative.

**Definition.** *Selection is a value operation, not a control
operation.* A program selects between values; it never selects between
computations. The selection forms are:

* **`pick(cond, a, b)`** — the primitive selection. `cond` must be a
  `Bool`. **Both `a` and `b` are always evaluated**; the pick only
  chooses which value to keep. There is no jump anywhere in the
  execution of a pick.
* **Indexing** — `options[i]` selects from a list of precomputed
  options.
* **`get(rec, key, default)`** — selects from a record by name, with a
  total fallback.
* **Eager `and` / `or`** — logical operators on Bools. Both operands
  are always evaluated; neither short-circuits.

Because evaluation never diverges on a condition, `pick` composes
freely — including over `Task` values (effects), where both arms are
*constructed* and only one is *executed* (see §6).

**Enforcement.** Parse-time. There is nothing to write a branch with.
In particular the error messages teach the idiom:

```
$ lisle run bad.lisle
bad.lisle:1:8: error: Lisle is branchless: 'if' is not in the grammar.
Compute both values and select with pick(cond, a, b), or index into a
list of options.
    main = if 1 < 2 then "a" else "b"
           ^
```

**A conforming program** computes the values it might need and then
selects among them with `pick`, indexing, or record lookup. Deep
`pick` chains are Lisle's `switch`; lookup tables are Lisle's dispatch.

**The boundary.** `pick` evaluates both arms. Therefore both arms must
be *total* on every input: a program that writes
`pick(ok, r.value, r.error)` where the failing record has no `error`
field is wrong, and fails at run time. Lisle makes the safe style easy:
`Result` records always carry all three fields (`ok`, `value`,
`error`), and `get`/`atOr`/`unwrapOr` provide defaults. *What the
boundary is not:* Lisle does not transform or optimize picks into
jumps, and it does not statically prove arm totality — a pick arm that
itself fails at run time fails, in both arms' presence, exactly as the
semantics say.

### 1.2 Loopless

**Definition.** The grammar contains no loop forms: no `while`, no
`for`, no `until`, no `loop`, no `break`/`continue`, no `goto`. The
tokens `while`, `for`, `until`, `loop`, `foreach`, `break`,
`continue`, `return`, `goto`, `do`, `end`, `begin`, `try`, `catch`,
`throw`, `raise`, `fix`, `rec`, `self`, `this`, `var`, `mut`, `set`,
`yield` are rejected at the lexer, again with the loopless alternative
in the message.

**Definition.** *All iteration in program text is delegation.* A Lisle
program never states "go back to step 1". Repetition happens in
exactly two places:

1. **Iteration combinators** — `map`, `filter`, `fold`, `scan`,
   `foldUntil`, `iterate`, `repeat`, `range`, and their siblings, are
   host primitives. Each one iterates over a *finite structure* whose
   length is known before iteration begins. A fold step may not add
   iterations to the fold it belongs to; it may only start *new*,
   *finite* iterations over structures it already holds.
2. **The host event loop** — `term.session(step, init)` drives an
   interactive program: the *host* reads events (keys, resizes, EOF)
   and calls the program's pure `step` function once per event. The
   program text contains no loop; the environment owns the
   repetition, and it ends when the user quits or the stream closes.

**Definition (recursion).** There is no recursion. Function
definitions may not call themselves, and — because a "clever" indirect
cycle is still a loop — the checker computes the program's **invocation
graph** and rejects any cycle:

* Nodes are top-level definitions (`fn`, `let`, `main`).
* Edge `A -> B` when `B` *may be invoked* while `A` runs: by a direct
  call in `A`'s body, or because a function defined in `A` (or named by
  `A`) is passed to an iteration combinator such as `map` or `fold`
  (its callee will be invoked during `A`).

```
lisle:1:1: error: loop detected: even -> odd -> even. Lisle is loopless:
functions may not call themselves or each other in a cycle (here
indirectly, through a function passed to a combinator such as map or
fold). Restructure the computation as a fold over a finite structure —
a list, a range, or a string; see 'Iteration without loops' in the README.
    fn even(n) = pick(n == 0, true, odd(n - 1))
    ^
```

This catches the indirect forms, not just the obvious ones — including
`fn evil(x) = map(evil, [x])` and recursion routed through a let-bound
lambda. Lambdas that are never invoked do not create edges, so
dead code cannot produce false positives.

**Definition (values).** `let`-defined values may not depend on
themselves, even across calls (`let a = b` / `let b = f(1)` where `f`
reads `a` is a **value cycle** and is rejected). Demanding a value
terminates.

**The termination guarantee.** A conforming Lisle program terminates.
Argument: the invocation graph is finite and acyclic, so calls are
well-founded (induction over the graph); each iteration combinator
performs a number of steps fixed by its finite input; each primitive
operation terminates. Hence every evaluation is finite. The guarantee
is subject to the runtime being correct and to physical resources
(integers are unbounded, lists are finite but may be large).

**The boundary.** *What loopless does not mean:* it does not mean
"cheap". Building a list and folding over it is how Lisle loops, and
that is materialized in memory. It does not mean "non-interactive":
`term.session` is a loop, owned by the host, and the program text has
none. And it does not mean the checker can see the future: the
invocation analysis is precise for the function discipline of §5, but
it is deliberately conservative about *dead* lambdas (ignored) versus
*invoked* ones (counted) — it errs on the side of reporting a cycle.

---

## 2. Program shape and layout

A program is one or more `.lisle` files. A file is a sequence of
definitions at column 1; expressions may continue on indented lines.

```lisle
-- a function definition
fn add(a, b) = a + b

-- a value definition (evaluated on first use, then memoized)
let answer = 42

-- the entry point: required, exactly once, must evaluate to a Task
main = io.print("answer: " + intToStr(answer))
```

* `fn name(p1, p2) = expr` — function. Bodies are single expressions.
* `let name = expr` — value. Function-valued lets (bound to a lambda)
  are allowed and callable.
* `main = expr` — entry point; must be a `Task`.
* Comments run from `--` to end of line.
* Inside `( )`, `[ ]`, `{ }` layout is free.
* Definitions may appear in any order (forward references are fine),
  subject to the acyclicity conditions of §1.2.

---

## 3. Values

| Type | Written as | Notes |
| --- | --- | --- |
| Int | `42`, `-7`, `0xFF`, `1_000_000` | arbitrary precision |
| Float | `3.5`, `1e9`, `2E-2` | IEEE 754 double |
| Bool | `true`, `false` | no truthiness anywhere |
| Str | `"héllo\n"` | Unicode code points; escapes `\n \t \r \0 \" \\ \e \u{...}` |
| List | `[1, 2, 3]` | immutable; 0-based indexing; `[a, b]` pairs |
| Record | `{name = "x", qty = 2}` | immutable, ordered fields; update `{r | qty = 9}` |
| Unit | `()` | the "nothing yet" value |
| Task | *(opaque)* | reified effect, §6 |
| Function | `fn(x) => x + 1` | *not data* — see §5 |

Equality `==` / `!=` is structural on Int, Float, Bool, Str, List,
Record (and Unit). Ordering `< <= > >=` exists for Bool, Int, Float,
Str and List (lexicographic); comparing other types is a run-time
error. Int/Float mix freely in arithmetic and comparison. `div`/`mod`
are integer operations (`mod` takes the sign of the divisor: `-7 mod 3
== 2`); `/` always produces a Float.

---

## 4. Expressions and operators

```
expr  := letExpr | lambda | seqExpr
seq   := or ( ">>" or )*            -- sequence tasks; value is the last
or    := and ( "or" and )*          -- eager, both sides evaluated
and   := cmp ( "and" cmp )*         -- eager, both sides evaluated
cmp   := add ( cmlop add )?         -- comparisons do not chain
add   := mul ( ("+"|"-") mul )*
mul   := unary ( ("*"|"/"|"div"|"mod") unary )*
unary := "-" unary | "not" unary | postfix
postfix := atom ( call | "[i]" | ".field" )*
atom  := literal | name | "(" expr ")" | list | record | lambda
```

* `+` adds numbers and concatenates strings and lists.
* `let x = e1, y = x + 1 in body` — sequential bindings; successive
  indented `let` lines are the same thing.
* `let` does not shadow: every name in a scope is unique (params,
  locals, top-level, builtins, modules). Reb is a new name.
* Record update `{r | f = e, g = h}` copies `r` with fields replaced
  or added.
* `>>` sequences two tasks (`a >> b` runs `a`, then `b`, value of
  `b`); it is `io.seq`.

---

## 5. Functions: first-class in exactly two places

Lisle's function model is the load-bearing wall of the loopless
guarantee, so it is strict:

* Functions may be **called** (by name, by let-bound name, or as a
  direct lambda) and **passed as the function argument of a builtin
  combinator** (`map`, `fold`, `io.bind`, `term.session`, …).
* Functions may be **bound** by `let` (including top-level).
* Everything else is rejected at check time: a function may not be
  stored in a list or record, returned as a value, passed to a user
  function, or compared. Hence:

> Functions are not data. Iteration and selection are the only
> higher-order powers, and they belong to the built-in combinators.

This is what makes the invocation graph of §1.2 exactly computable,
which is what makes "every program terminates" checkable.

Lambdas capture their lexical scope: `map(fn(x) => x + k, xs)` where
`k` is a local or parameter is fine.

---

## 6. Effects: tasks

The core language is pure. Effects are **reified as `Task` values**
that a program builds (purely!) and the host executes. Because tasks
are data, `pick` on tasks is safe: both arms are constructed, one is
run.

```lisle
main =
  let textR = io.readFile("data.txt")        -- Task (Result Str)
  in io.bind(textR, fn(r) =>                 -- run it; bind the result
       pick(r.ok,
            io.print("read " + intToStr(len(r.value)) + " chars"),
            io.eprint("failed: " + r.error)))
```

* `main` must evaluate to a `Task`.
* Fallible operations return **`Result` records**:
  `{ok = true, value = v, error = ""}` or
  `{ok = false, value = (), error = msg}` — all three fields always
  present, so both arms of a pick can read them. Constructors
  `ok(v)`, `fail(msg)`; helpers `isOk`, `unwrapOr`, `errOf`.
* `io.args` is a constant list of the program's arguments (everything
  after `--` on the command line).
* Final value semantics: a `Result` with `ok = false` prints the error
  to stderr and exits 1; an `Int` becomes the exit code; anything else
  exits 0.

---

## 7. Iteration without loops — the standard combinators

| Combinator | Meaning |
| --- | --- |
| `range(a, b)` | `[a, a+1, …, b-1]` (finite) |
| `repeat(n, x)` | n copies of `x` |
| `iterate(n, x, step)` | `[x, step(x), …]`, exactly n values |
| `map(fn, xs)` / `mapI(fn, xs)` | transform (with index) |
| `filter(fn, xs)` | keep where predicate is `true` |
| `fold(fn, init, xs)` | left fold; `fn(acc, x) -> acc` |
| `scan(fn, init, xs)` | all intermediate accumulators |
| `foldUntil(fn, init, xs)` | `fn(acc, x) -> {stop, value}`; stops early — the bound is still the finite input |
| `all` / `any` | total predicates over the whole list |
| `zip`, `append`, `concat`, `rev`, `sort`, `sortBy`, `take`, `drop`, `slice`, `elem`, `findOr`, `findIndexOr`, `sum`, `minOf`, `maxOf` | structural operations |
| `len`, `at`, `atOr`, `setAt` | lists and strings (`at` faults out of bounds; `atOr` is total) |

Strings are sequences of code points: `chars`, `sub`, `split`,
`splitLines`, `join`, `indexOf` (a Result), `replace`, `trim`,
`padStart`/`padEnd`, `upper`/`lower`, `codeOf`/`codeStr`, `charWidth`
(0 combining / 1 / 2 East-Asian-wide), `utf8Bytes`/`strFromUtf8`
(for exact byte-level work).

The full stdlib table, with arities, lives in `lisle/sigs.py` and is
reproduced in `docs/guide.md` with worked examples.

---

## 8. The command-line interface

```
lisle run FILE [FILE...] [-- ARG...]   run a program
lisle check FILE [FILE...]             parse and check only
lisle ir FILE [FILE...] -o OUT         compile to IR JSON (see §9)
lisle irun IRFILE [-- ARG...]          run an IR file on the VM
lisle version / --help
```

Exit codes: `0` success · `1` run-time or data error · `2` usage,
parse, or check error. Diagnostics are `file:line:col: error: …` with
a caret under the offending character.

---

## 9. The IR and the self-hosting compiler

The reference implementation (this repository, `lisle/`) is the
bootstrap: lexer → parser → checker → closure compiler → execution,
plus the task engine.

The IR is the contract that lets the language grow past its reference
implementation: a JSON document (`{"lisleIr": 1, "defs": […]}`) with
position-annotated, name-resolved expression trees — the schema is
documented in `lisle/ir.py`. `lisle ir` produces it from the reference
front end; `lisle irun` executes it on the VM.

**Throstle** (`subprojects/compiler`) is a compiler for Lisle written
in Lisle itself. It parses the language, checks it, and emits the same
IR, which the bootstrap VM runs — so after bootstrapping, programs run
*without the reference parser at all*. Its fixed point is verified in
its own test suite: Throstle compiled by the interpreter compiles
Throstle; the IR-compiled Throstle compiles Throstle to the identical
IR.

---

## 10. Benchmarks

Ten CLBG tasks live in `benchmarks/`, each verified byte-for-byte
against an independent Python reference of the same algorithm
(`check_5a.sh`, `check_5b.sh` — 22 checks, all passing). Notable
ports: binary-trees is array-encoded (no recursion), regex-redux
carries an in-language NFA regex engine, pidigits runs Gibbons'
spigot on native bigints. `run_bench.py` executes all ten in a
parallel worker pool and times them against CPython on the same
machine — results in `benchmarks/README.md` (interpreter overhead
typically 5–45× vs CPython; correctness first).

## 11. Repository layout

```
bin/lisle              executable launcher
lisle/                 reference implementation (Python)
tests/                 language test suite (pytest)
examples/              hello, fizzbuzz, wordcount, receipt (+ golden/)
docs/guide.md          program-writing guide
docs/design.md         design notes and rationale
subprojects/
  compiler/            Throstle  — self-hosting compiler (submodule)
  editor/              Weftline  — full-screen terminal editor (submodule)
  compressor/          Feltmill — lossless (de)compressor (submodule)
  build/               Warpbeam — build tool (submodule)
benchmarks/            ten Benchmarks Game tasks in pure Lisle
```

Every subproject is a separate git repository linked as a submodule,
written entirely in Lisle under the constraints of §1, and tested
through the `lisle` CLI. Run everything with `./run_tests.sh`.

---

## 12. License

MIT — see `LICENSE`.
