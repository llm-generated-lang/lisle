# Writing Lisle programs

This guide teaches the two idioms that replace branching and looping,
then walks through real patterns. Read the README §1 first for the
normative definitions.

## 1. Selection without branches

### 1.1 pick — the conditional

`pick(cond, a, b)` computes **both** `a` and `b`, then keeps one.
There is no jump. Think "mask select", not "if".

```lisle
fn signStr(n) = pick(n < 0, "negative", pick(n > 0, "positive", "zero"))
```

Two consequences to internalize:

1. **Both arms must be total.** A pick arm that faults, faults.
   Prefer total accessors in arms: `get(rec, "k", d)`, `atOr(xs, i, d)`,
   `unwrapOr(r, d)`.
2. **Never put effects in a pick arm.** `pick(c, io.print("a"),
   io.print("b"))` *executes only one* (tasks are constructed, not run)
   — but `pick(c, log("a"), log("b"))` where `log` is a function *call*
   computes both. Build tasks in arms; call functions outside them.

### 1.2 pick chains — the switch

A ladder of picks is Lisle's multi-way branch. Order matters most
specific first:

```lisle
fn label(n) =
  pick(mod(n, 15) == 0, "FizzBuzz",
  pick(mod(n, 3) == 0, "Fizz",
  pick(mod(n, 5) == 0, "Buzz", intToStr(n))))
```

### 1.3 Lookup tables — dispatch

Select data by index or key instead of by testing:

```lisle
let dayNames = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
fn dayName(i) = dayNames[i]

let limits = {warn = 80, crit = 95}
fn limitFor(level) = get(limits, level, 100)
```

For dispatching on many cases, compute a *code* (an Int or a Str key)
with one expression, then index or `get`.

### 1.4 Results — handling failure

Fallible operations return Result records. Test with `.ok`; use
`unwrapOr` when a default will do. All three fields always exist, so
`r.error` is safe to mention in either arm of a pick.

```lisle
main =
  let r = io.readFile("notes.txt")
  in io.bind(r, fn(res) =>
       io.print(pick(res.ok, res.value, "error: " + res.error)))
```

## 2. Iteration without loops

### 2.1 The fold is the loop

A `while` loop with mutable state becomes a `fold` with a state
record. The state is a value; the step function returns the next
state.

```lisle
-- while-style: accumulate a sum and a count
fn step(acc, x) = {acc | total = acc.total + x, n = acc.n + 1}
let stats = fold(step, {total = 0, n = 0}, xs)
```

### 2.2 map/filter for the common shapes

```lisle
let names    = map(fn(u) => u.name, users)
let adults   = filter(fn(u) => u.age >= 18, users)
let total    = fold(fn(a, u) => a + u.score, 0, users)
let ranked   = sortBy(users, fn(u) => -u.score)
```

### 2.3 Bounded generation

Anything you would write as `for i in 0..n-1` is `range(0, n)`.
Seeded iteration (PRNGs, numeric recurrences) is `iterate`:

```lisle
fn nextRand(s) = mod(s * 1103515245 + 12345, 2147483648)
let rands = iterate(100, seed, nextRand)
```

### 2.4 Early exit is foldUntil

```lisle
fn step(acc, x) = {stop = x == 0, value = pick(x == 0, acc, acc + 1)}
let beforeZero = foldUntil(step, 0, xs)
```

The combinator still walks a finite list; "stop early" is selection,
not a loop in your program.

### 2.5 Recursion → iteration

Whenever you would recurse, ask *what shrinks*. If it is an integer
counter, `fold` over `range`. If it is a tree, keep a worklist:

```lisle
-- count all nodes of a tree held as {children = [...], ...}, level by level
fn countNodes(root) =
  fold(tick, 1, breadthAll(root))
```

For tree-shaped data, either carry an explicit stack in the fold state
(a list of pending nodes) or — for full binary trees of known depth —
index an array-encoded tree: node `i` has children `2*i+1` and
`2*i+2`, and a `fold` over the indices visits everything.

## 3. State machines and interactive programs

`term.session(step, init)` gives you one event at a time; all state
lives in the value you thread through `step`:

```lisle
fn step(state, ev) =
  pick(ev.kind == "key" and ev.name == "ctrl-q",
       {state = state, stop = true, out = ""},
       {state = state, stop = false, out = render(state)})
main = term.session(step, initial)
```

Record updates (`{s | field = v}`) are how state changes. Undo is a
list of past states.

## 4. Style notes

* Name the two arms of a pick when they get long: bind with `let`
  first, then pick between the *names*.
* Prefer `sortBy` with a key function over hand-rolled ordering.
* Integer money, integer indexes: keep floats where floats are honest.
* `show` is for debugging; use `intToStr`/`fixed`/`numToStr` in
  output.
* The checker's error messages quote the cycle (`a -> b -> a`) — read
  it as a call chain to break with a fold.

## 5. Standard library quick reference

Selection: `pick(c, a, b)`
Lists: `len at atOr setAt map mapI filter fold scan foldUntil zip
append concat rev range repeat iterate sort sortBy elem findOr
findIndexOr all any sum minOf maxOf take drop slice`
Strings: `join split splitLines chars sub startsWith endsWith contains
indexOf replace trim padStart padEnd upper lower codeOf codeStr
charWidth utf8Bytes strFromUtf8`
Numbers: `numToStr intToStr intToBase strToInt parseFloat fixed
floatOf intOf abs min max clamp sqrt pow floor ceil round`
Records: `get keys has recSet recMerge`
Results: `ok fail isOk unwrapOr errOf`
Misc: `show typeOf halt`
Modules:
* `io`: `args` (constant), `print write eprint ewrite`, `readFile
  writeFile readBytes writeBytes readStdin`, `mtime`, `run`, `exit`,
  `seq bind map each pure`
* `term`: `session(step, init)`

## 6. Running and testing programs

```
bin/lisle run prog.lisle -- args...
bin/lisle check prog.lisle
bin/lisle ir prog.lisle -o prog.ir.json
bin/lisle irun prog.ir.json
```

Program arguments arrive as `io.args` (a list of strings, everything
after `--`).
