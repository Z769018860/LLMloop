# LLMloop — Certified Periodic Loop Acceleration

A reproducible Python research prototype for **certified integer-loop state
summarization without per-iteration symbolic unfolding**.

Current modules include a JSON SPath transition IR, restricted scalar C CFG
extraction, bounded whole-function array/pointer/calloc analysis, certified
periodic acceleration, guarded SCC recurrences, whole-graph bounded verification
and affine termination rankings. The JSON-compatible Python API supports editor
and service integration. Unsupported semantics return explicit UNKNOWN/error
results. This is not a universal C analyzer or a complete LoopSCC reimplementation.

Start with the [v0.7 verification/API guide](docs/VERIFICATION_API.md),
[bounded C memory guide](docs/C_MEMORY_FRONTEND.md), and
[SCC proof obligations](docs/SMT_SCC.md). Sections below describe the successive
modules and their individual proof boundaries; mathematical integer memory
analysis and fixed-width scalar analysis remain separate modes.

## Signed overflow in C (experimental)

On Linux x86-64 with Clang 19 and Python 3.12, install the optional checker and export a query.

~~~bash
python -m pip install -e '.[overflow,exp]'
llmloop-overflow input.c --dump query.smt2
z3 query.smt2
~~~

The standalone checker follows signed-overflow and shift checks in Clang IR from
`main`. It reports TRUE only for an unreachable error relation. A SAT result
may be spurious under the memory abstraction and returns UNKNOWN. Translation
failures may leave no query. Use a fresh output path.

The [experiment and replay guide](experiments/v111/README.md) also covers the
two-stage benchmark runner with a shared process budget, ablations, limitations
and per-case comparisons against archived Ultimate and CBMC runs.

## Original scalar C source frontend

~~~bash
llmloop-c examples/alternating.c --input n=5 --check-range 0:20
llmloop-c examples/two_phase.c --input n=5 --check-range 0:20
~~~

This C parser supports only initialized scalar int locals, scalar int arguments,
one while loop, a straight-line body or a two-way p==0 conditional and integer
assignments. Unsupported C AST constructs are rejected; signed overflow and
pointer/memory semantics are **not** verified. Source-to-IR equivalence holds
only for executions without undefined behavior under these restrictions.

## Original periodic accelerator features

- Symbolic *simultaneous* affine phase updates with persistent variables
- Exact full-period transition matrices and binomial closed forms when the
  augmented full-cycle matrix is unipotent
- Symbolic verification of each phase-equality invariant across all cycles
- Exact first-exit iteration bound for monotone constant progress per phase,
  including cases where progress occurs only once per period
- Restricted triangular nested-loop composition with shared phase and state,
  avoiding the common bug of resetting an inner-loop phase each outer iteration
- Optional OpenAI-compatible LLM full-cycle formula proposals, verified as
  universal symbolic identities before use
- CLI, independent bounded interpreter, unit tests and GitHub Actions CI

## Install

Python >=3.10:

~~~bash
python -m pip install -e '.[test]'
pytest -q
llmloop analyze examples/alternating.json --input n=5 --check-range 0:40
llmloop analyze examples/progress_every_two.json --input n=100
llmloop analyze examples/nested_triangular.json --input n=4 --check-range 0:20
~~~

Export JSON with the --output report.json option.

For an **optional** LLM proposal, set OPENAI_API_KEY and run:

~~~bash
llmloop analyze examples/alternating.json --llm-model YOUR_MODEL
~~~

You may specify --llm-url for an OpenAI-compatible endpoint. The candidate
is rejected unless it matches the exact full-cycle transition for every
possible integer state. LLM assertions are never trusted as proofs.

## Three demonstrators

1. **Alternating loop**: each iteration increments i, updates p=1-p,
   and adds 1 or 3 to x. With i=0 and condition i<n, the exact trip
   count is n when n>=0. The final x is 4*floor(n/2)+(n mod 2).
2. **Two-step progress**: i advances only on every second iteration.
   A simple loop bound n is wrong; the exact number of iterations is 2*n.
3. **Triangular nested**: outer iterations j=1..n, with j inner steps,
   operating on one globally persistent x,p state. The total inner
   steps equal n(n+1)/2. Phase p is **not reset** at an outer boundary.

## Soundness boundary

All updates are over **unbounded mathematical integers**; C signed-overflow
and bit-vector semantics are NOT modeled. Each phase is visited in its
given deterministic cyclic order. The phase optional guard must be an
equality (e.g. p == 0) established algebraically for all cycle indices.
State updates must be affine (linear in mutable state, plus expressions of
immutable parameters). The full-cycle augmented affine matrix B must
satisfy (B-I)^d=0 for some finite d.

Under these checks, the binomial matrix formula

    B^q = sum_{j=0}^{d-1} binomial(q,j)*(B-I)^j

is an exact identity for any integer q>=0. Phase prefixes yield the exact
state at every residue. For the supported termination guard, the chosen
variable must make nonnegative **constant** progress on each phase in
the exit direction, and strictly positive progress each cycle. The
residue-wise minimum first-crossing formula is therefore exact.

Triangular nested-loop composition is valid only when the only side
effects are repeated uses of that same body transformer, with no
intervening outer-state mutations, and with nonnegative inner lengths.
Outer-iteration count is a nonnegative stable parameter symbol.

Concrete checks are an independent *finite regression oracle* and are
not substituted for the symbolic algebraic proof.

## JSON IR

Ordinary loop:

~~~json
{
  "kind": "loop",
  "parameters": ["n"],
  "state": {"i": 0, "x": 0},
  "phases": [{"updates": {"i": "i + 1", "x": "x + 2"}}],
  "guard": {"var": "i", "op": "<", "bound": "n"}
}
~~~

Each update is simultaneous and omitted variables remain unchanged.
Only safe arithmetic expressions with whitelisted syntax are accepted.
For triangular nested loops, see examples/nested_triangular.json.

The program outputs an explicit **EXACT_AFFINE_PERIODIC** or
**EXACT_TRIANGULAR_COMPOSITION** status, symbolic cycle map, closed-form
residue maps, a trip expression when applicable, and certificate metadata.
Unsupported inputs exit with code 2 and a **UNKNOWN** message.

## Relationship to the literature

Inspired by (but **not a reimplementation of**) LoopSCC (ICSE 2026),
MALICE (ICML 2026), Exact Loop Bound Analysis (PLDI 2025), and QCP.
The IR and its mathematical proof boundary are documented above.
Research extensions include an actual C frontend, variable-dependent
phase graphs, array/heap summaries, SMT-verifiable certificates,
general nested-loop composition, ranking functions, and comparative
performance evaluation. None of these are claimed complete.

License to be selected by repository owner.


---

## New in 0.2.0: finite-control SPath graph and compositional analysis

This new, independent analysis module generalizes the earlier fixed alternating
phase examples to a **complete deterministic finite-control SPath graph** with
Tarjan SCC detection, a transient prefix and a reachable periodic SCC. Its
quasi-unipotent macro acceleration, symbolic first-exit iteration formula,
parameterized nested composition and conservatively verified invariants are
implemented in Python/SymPy. The module fails closed on unsupported loops.

Examples (after `pip install -e '.[test]'`):

```bash
llmloop-graph examples/three_scc.json --input n=20 --check-range 0:20
llmloop-graph examples/sign_flip.json --input n=100000000
llmloop-graph examples/nested_graph.json --input n=20 --check-range 0:20
llmloop-graph examples/three_scc.c --c --control p --values 0,1,2,3 --input n=20
```

Candidate invariants can be checked offline via `--invariant 'i >= 0'
--parameter-min n=0`; optional `--llm-invariants-model MODEL` requests
LLM proposals but **never trusts them without algebraic checking**. Models
are not called by default.

**Scope:** all code above uses mathematical unbounded integers, control-only
finite branch guards and affine scalar updates. Array/pointer semantics,
nonlinear paths, arbitrary data-dependent phase selection, unrestricted nested
loops and signed-C overflow reasoning remain unsupported. The tool is **not**
a drop-in copy of LoopSCC or QCP. See [detailed proof/IR documentation](docs/SPGRAPH.md)
and [upstream sources and reproducibility](docs/UPSTREAMS.md).

---

## v0.3: data-dependent oscillatory SCC / exact threshold acceleration

The independently implemented threshold oscillator no longer requires the
branch-selected control variable to belong to a manually enumerated finite
domain. For loops of the restricted form x<T ? x+=a : x-=b, with positive
a,b and branch-wise constant accumulator updates, it infers the inductive
interval [T-b,T+a-1] and computes exact branch counts, transition formulas
and monotone first-exit iterations without unrolling.

**Run:**

~~~bash
llmloop-oscillation examples/oscillation_threshold.json --input n=1000000
llmloop-oscillation-c examples/oscillation_threshold.c --input n=1000000
pytest -q tests/test_oscillation.py
~~~

Original LoopSCC source has now been identified on GitHub. For upstream
repository links, reproduction, and licensing caveats, read
[docs/UPSTREAMS.md](docs/UPSTREAMS.md).
For the arithmetic soundness argument and precise supported class, read
[docs/OSCILLATION.md](docs/OSCILLATION.md).

This remains a limited mathematical-integer prototype and is NOT a
complete LoopSCC reproduction or a general C verifier. Its partial C
frontend does not prove absence of signed overflow.


---

## v0.4 — General Z3 SPath may-graph + certified SCC/LLM candidates

`llmloop-smt` constructs existential SPath successor relations using Z3,
extracts Tarjan SCCs, proves inductive invariants, checks hypothesized
periodic macro-effects and phase boundaries, and **only** accelerates SCCs
when the finite-control phase graph is independently certified to be
functional. Nonfunctional SCCs remain MAY-transition graphs and do not
produce fabricated exact bounds. The restricted nested-loop composition
uses these proven functional summaries without resetting inner state.

```bash
python -m pip install -e '.[test,smt]'
llmloop-smt examples/smt_functional.json --proposals examples/smt_proposals.json --input n=15
llmloop-smt examples/smt_nonfunctional.json --invariant 'x >= 0 and x <= 6'
llmloop-smt examples/smt_nested.json --invariant 'p >= 0 and p <= 1' --input n=6
```

See [docs/SMT_SCC.md](docs/SMT_SCC.md) for proof obligations, limitations,
opt-in LLM invocation, C frontend, and original LoopSCC comparison.
This remains a restricted mathematical-integer research prototype.


## v0.5: sequential/nested branch CFG extraction and invariant template synthesis

The --c-cfg frontend expands a bounded number of paths from nested if/else
blocks and multiple sequential conditionals. Later conditions are substituted
through prior assignments. --synthesize-invariants generates threshold
intervals, monotone accumulator bounds, and preserved pairwise differences;
every candidate must pass Z3 initiation, path-coverage and consecution checks.

~~~bash
llmloop-smt examples/smt_sequential_cfg.c --c-cfg --parameter-bounds '{"n":[0,100]}' --synthesize-invariants
llmloop-smt examples/smt_nonfunctional.json --synthesize-invariants
~~~

See docs/CFG_AND_INVARIANTS.md. This is a bounded path-explosion frontend and
incomplete template search, not a general C CFG analyzer or abstract interpreter.


For bounded automatic cycle discovery, use `llmloop-smt examples/smt_functional.json --invariant 'p >= 0 and p <= 1' --synthesize-cycles`. Each affine cycle relation is accepted only after the universal Z3 cycle verifier succeeds. The search is incomplete and does not imply loop termination.


## v0.6 bounded C memory and integer-semantics frontends

`llmloop-smt FILE.c --c-memory` handles initialized fixed-size int arrays,
pointer aliases/offsets, bounds/lifetime guards, fixed-size `calloc` and
`free`, plus nested loops that can be statically unrolled within the chosen
`--max-unroll`. It rejects uninitialized arrays and unsupported allocation
semantics. See docs/C_MEMORY_FRONTEND.md.

`--c-int-bits 8|16|32|64` enables signed fixed-width semantics with overflow
checks for the scalar SPath frontend. `--bv-wrap-bits` instead requests raw
modular wraparound. Both disable the affine accelerator until a suitable
source-to-summary equivalence certificate exists.
The bit-vector and memory modes are not yet combined because pointers require
a separate mathematical-integer offset sort.


For multiple sequential loops and interleaved updates, the memory frontend also
offers `--c-memory --bounded-function`. It symbolically unrolls the whole
function from initialized local state as one transition, preserving array and
pointer updates across loops. This mode is exact only within its configured
unroll/path bounds; it is not an unbounded-loop summary.


For non-functional cyclic SPath graphs, `--synthesize-scc-relations` emits
guarded disjunctive one-step recurrence families with explicit SCC entry,
internal and exit edges. The generated SMT-LIB relations preserve branching;
they do not claim closed-form acceleration for arbitrary SCCs.


Use `--synthesize-scc-analysis` to classify cyclic SCCs by combining guarded
one-step recurrence relations with the existing universally checked affine
cycle search. The report distinguishes a whole-SCC certified cycle from a
recurrence-only result and from incomplete/unknown cases; it never treats a
cycle certificate as a termination proof.


A guarded SCC recurrence can be composed for a bounded number of steps using
`--compose-scc scc_0 --scc-steps 4`. The generated SMT-LIB formula preserves
all path alternatives at every step rather than inventing a single execution
schedule; `--scc-from-initial` can anchor the first state to the IR initial
state. This remains bounded relational composition, not unbounded acceleration.


Use `--compose-scc-exit scc_0 --scc-steps 1 --scc-from-initial` to check a
bounded path that remains inside an SCC for the requested number of transitions
and then reaches a defined external path or safely exits the loop guard. This
does not prove termination or summarize the downstream component.


## v0.7: whole-graph verification, ranking certificates and integration API

- `--verify-steps K --assertion 'EXPR'` checks all initial-state SPath executions
  across SCC boundaries and emits state/input/path witnesses for failures.
- `--ranking 'EXPR'` or `--synthesize-ranking` proves natural-valued affine
  descent on every defined transition; this can establish termination of
  branching SCCs without claiming an exact closed form.
- `llmloop.api.analyze_request` accepts JSON-compatible IR or bounded C requests
  and returns structured reports for editor/web/service adapters, without
  remote LLM calls.
- Fixed aliased memory compound stores, short circuit memory checks, calloc
  element-size validation and excessive array initializers.

See [verification statuses, proof obligations and API](docs/VERIFICATION_API.md).
General C semantics, arbitrary unbounded nested memory summaries and general
piecewise-affine closed forms remain outside the implemented proof boundary.


## v0.8: preserve C intermediate evaluations before signed-overflow checking

Signed scalar C mode now bypasses algebraic simplification and retains executed
RHS/condition evaluations even when a later assignment overwrites them. Short
circuit and conditional-expression checks follow the evaluated branch. The API
accepts `frontend: "ordered_scalar"` and `int_bits`; unsupported option combinations
fail explicitly. See [supported semantics and validation](docs/ORDERED_C.md).


## v0.9: unbounded counted memory, general affine powers and typed integer kernel

- Canonical nested `for` loops over static arrays/aliases/fixed calloc objects
  now have compositional matrix summaries with no iteration-unroll bound,
  including interleaved outer state updates and affine index-dependent RHSs.
- General affine recurrence powers can include exponential and coupled effects;
  base/successor identities are checked, including finite singular transients.
- A typed concrete C integer reference kernel models promotions, usual arithmetic
  conversions, literals/casts, division/remainder, shifts and lazy operators for
  explicit LP64/ILP32/LLP64 ABIs.
- `llmloop-symbolic` and `analyze_request` expose all three modes.

See [exact support boundaries and reproduction](docs/UNBOUNDED_AND_INTEGER.md).
The memory/recurrence summaries remain mathematical-integer results; the integer
reference kernel is not complete symbolic C verification. Unsupported general
branching, nonlinear recurrences, dynamic memory or integer syntax remain UNKNOWN.


## v0.10: dynamic sweeps, exact polynomial lifting and typed SMT expressions

- Symbolic-length arrays and canonical dynamic indices such as `i*m+j` now have
  pointwise unbounded Lambda summaries. Overlapping pointer-offset aliases,
  sequential rebinding, free/double-free/use-after-free and optional single-width
  source-intermediate overflow checks are modeled with universal SMT obligations.
- Finite polynomial recurrence lifts prove closure before matrix acceleration;
  nonlinear terms are never silently truncated.
- Typed C integer expressions now support domain-wide SMT definedness/assertion
  proofs with promotions and usual conversions, not only concrete evaluation.
- API and `llmloop-symbolic --c-sweep` expose the new modes. Recurrence expressions
  with variable/zero divisors are rejected before simplification can hide poles.

See [proof obligations, supported syntax, statuses and reproduction](docs/DYNAMIC_SWEEPS_AND_SYMBOLIC_INTEGERS.md).
These modes do not claim arbitrary C verification or universal recurrence solving.


## v0.11: C typed execution, repeated private allocation and cross-cell scans

- `--c-typed` connects actual mixed-width C scalar declarations, casts and
  assignments to the typed SMT engine, retaining guarded intermediate checks.
  Loops are accepted only when exit is proved for the entire input domain
  within an explicit analysis budget.
- `--c-private` proves balanced nonescaping calloc/free templates before folding
  repeated private objects into resettable cells and unbounded counted summaries.
- `--c-scan` handles backward finite-window cross-cell dependencies through
  companion-matrix closed forms, with optional single-width source safety checks.
- Mathematical C frontends reject unmodeled storage/qualifiers instead of treating
  static locals as fresh state.

See [source syntax, proof obligations, examples and remaining boundaries](docs/TYPED_C_PRIVATE_HEAP_AND_SCANS.md).

## v0.12: certified periodic branch schedules

`periodic_recurrence` now proves that exactly one branch is enabled at each
counter residue, then combines an induction-certified full-cycle power with the
correct partial prefix. This gives closed forms for all nonnegative iteration
counts, including singular cycles, without unrolling. Overlapping or incomplete
guards and unproved schedules return `UNKNOWN`.

```sh
python -m llmloop.symbolic_cli examples/periodic_recurrence.json
```

See [periodic recurrence contracts](docs/PERIODIC_RECURRENCES.md). This mode uses
mathematical integers and counter/immutable-parameter guards; arbitrary
state-dependent branching and unified unbounded C integer/memory verification
remain unsupported.

## v0.13: inductive state-dependent branch guards and C source integration

Periodic summaries now accept checked cyclic `phase_invariants` and immutable
parameter bounds. They prove the initial phase, unique branch selection, and
successor phase universally, allowing guards on mutable state without trusting
candidate annotations. The new `periodic_scalar` C frontend preserves sequential
branch assignments and returns a closed function-result expression.

```sh
python -m llmloop.symbolic_cli examples/state_guarded_periodic.c \
  --c-periodic --phase-invariants '["sign > 0", "sign < 0"]'
```

See [inductive phase contracts and C syntax](docs/INDUCTIVE_PHASES_AND_C.md).
This frontend uses mathematical integers; machine overflow and arbitrary
nonperiodic schedules remain outside its certificate.

## v0.14: nonperiodic guarded closed forms and reproducible experiments

`guarded_recurrence` checks supplied Piecewise closed-form candidates by universal
trajectory induction, without a periodic branch schedule. It proves initial
values, complete/exclusive branch selection and every enabled successor.
Incorrect candidates return `UNKNOWN` with a failed obligation and a concrete
counterexample when available. `guarded_scalar` / `--c-guarded` brings the same
proof to canonical counted-for C source while preserving assignment order.

```sh
python -m llmloop.symbolic_cli examples/guarded_saturation.c \
  --c-guarded --closed-forms '{"x":"Min(i,limit)"}' \
  --parameter-bounds '{"limit":[0,null]}'
python scripts/run_symbolic_experiments.py --output experiments/v014
```

[Contracts and experiment protocol](docs/GUARDED_RECURRENCES_AND_EXPERIMENTS.md),
[actual results](experiments/v014/report.md), and
[implemented fragments versus remaining work](docs/FEATURE_STATUS.md) are
tracked in the repository. Candidate synthesis, general escaping heaps, and
unified unbounded C integer/memory verification remain incomplete.

## v0.15: unroll-free heterogeneous C integer loop certificates

`typed_recurrence` / `--c-typed-loop` now verifies supplied scalar loop-state
candidates using actual ABI-aware C integer semantics. It checks promotions,
assignment narrowing/wrap, all executed intermediate operations, the index and
exit condition, and the typed return. Successful reports certify machine integer
safety and counted-loop termination for the declared domain without unrolling.

```sh
python -m llmloop.symbolic_cli examples/typed_unbounded_loop.c \
  --c-typed-loop --closed-forms '{"byte":"(250+i)%256","total":"i"}' \
  --parameter-bounds '{"n":[-3,1000000000]}' --inputs '{"n":1000000000}'
```

See [typed-loop proof obligations and limits](docs/TYPED_UNBOUNDED_RECURRENCES.md)
and [the reproducible v0.15 experiments](experiments/v015/report.md). This is a
scalar-loop certificate; nested typed loops, arbitrary candidate discovery, and
unified unbounded typed heap-memory verification remain incomplete.

## v0.16: compositional typed nesting and proof symbol hygiene

`typed_nested` / `--c-typed-nested` composes checked entry-relative summaries for
nested and sequential scalar for loops, including outer-index-dependent inner
bounds and interleaved state updates. It preserves the typed integer safety and
termination obligations at every layer without iteration-count unrolling.

```sh
python -m llmloop.symbolic_cli examples/typed_nested_loop.c \
  --c-typed-nested --loop-summaries-file examples/typed_nested_summaries.json \
  --parameter-bounds '{"n":[0,1000],"m":[0,1000]}' --inputs '{"n":5,"m":7}'
```

This release also fixes a single-loop proof-symbol collision involving parameters
named `counter_<index>` by using fresh SMT symbols, with a rejecting regression
for an incorrect candidate. See [contracts and the correction](docs/COMPOSITIONAL_TYPED_NESTING.md)
and [the v0.16 experiment report](experiments/v016/report.md). Heap memory,
arbitrary loop exits and general candidate discovery remain outside this mode.

## v0.17: typed finite memory joined with nested-loop proofs

`typed_memory` / `--c-typed-memory` verifies local integer arrays and fixed-size
successful malloc/calloc sites with immutable same-type pointer aliases in the
same ABI-aware compositional loop proof. It checks symbolic address formation,
bounds, per-cell initialization, alias liveness/free rules and actual typed
integer intermediates. Scoped private allocation cycles can be composed inside
nested loops without iteration-count unfolding.

```sh
python -m llmloop.symbolic_cli examples/typed_memory_loop.c \
  --c-typed-memory --loop-summaries-file examples/typed_memory_summaries.json \
  --parameter-bounds '{"n":[-3,1000000000]}' --inputs '{"n":1000000000}'
```

See [the finite-memory model and assumptions](docs/TYPED_FINITE_MEMORY.md) and
[the v0.17 experiment report](experiments/v017/report.md). Heap success is assumed,
leak freedom is not proved, and general escaping/dynamic heaps remain unsupported.
The report also preserves the observed absence of a sanitizer diagnostic for a
canceled overflow fixture, rather than treating that absence as proof of safety.


## v0.18: automatic candidates verified against original typed C

`--auto-summaries` (API `loop_summaries: "auto"`) generates trajectories for
supported triangular polynomial, saturation, nested scalar and static finite-cell
loops. Each candidate must pass the existing ABI-aware original-source proof;
mathematical extraction alone never certifies C safety. Supplied and automatic
summaries can be mixed per loop.

```sh
python -m llmloop.symbolic_cli examples/typed_nested_loop.c \
  --c-typed-nested --auto-summaries \
  --parameter-bounds '{"n":[0,1000],"m":[0,1000]}' --inputs '{"n":5,"m":7}'
```

See [discovery scope and proof separation](docs/AUTOMATIC_VERIFIED_SUMMARIES.md)
and [v0.18 experiments](experiments/v018/report.md). General coupled/branching
trajectory discovery, escaping dynamic heaps and arbitrary C control flow remain
outstanding. Unsupported or unproved cases return `UNKNOWN`.


## v0.19: periodic coupled automatic summaries

Automatic mode now handles coupled swaps/rotations, drifting accumulators and
supported finite polynomial or static-cell permutations. It searches for a
triangular matrix block, certifies its power and reconstructs residue-class
trajectories. Every candidate still requires the original typed-C proof.

```sh
python -m llmloop.symbolic_cli examples/typed_coupled_rotation.c \
  --c-typed-nested --auto-summaries \
  --parameter-bounds '{"n":[0,1000000]}' --inputs '{"n":999999}'
```

See [the exact block method and remaining limits](docs/PERIODIC_COUPLED_DISCOVERY.md)
and [v0.19 experiments](experiments/v019/report.md). General coupled/branching
systems and dynamic escaping heaps remain open.


## v0.20: counter-threshold branch summaries

Automatic mode now derives additive polynomial summaries for one counter-based
threshold branch, including comparison boundaries, missing `else`, interleaved
statements, multiple coordinates and supported static-cell/nested combinations.
Polynomial prefix identities are checked, then the original typed C guards,
intermediates, memory and termination are independently verified.

```sh
python -m llmloop.symbolic_cli examples/typed_counter_phases.c \
  --c-typed-nested --auto-summaries \
  --parameter-bounds '{"n":[0,1000],"threshold":[-1000,1000]}' \
  --inputs '{"n":10,"threshold":3}'
```

See [the counter-threshold contract](docs/COUNTER_THRESHOLD_DISCOVERY.md) and
[v0.20 experiments](experiments/v020/report.md). General state-dependent branching,
dynamic escaping heaps and arbitrary C control flow remain outstanding.


## v0.21: original CFG and failure-aware dynamic finite heaps

`--c-typed-cfg-heap` (API `frontend: "typed_cfg_heap"`) adds a separate bounded
complete-exit verifier for state-dependent branching, while/do/for, early return,
break/continue, switch fallthrough and goto. Variable-length allocations,
mutable pointer aliases, repeated allocation instances and heap escape across
local blocks share the original typed integer/memory proof. Allocation failure
is modeled by default.

```sh
python -m llmloop.symbolic_cli examples/typed_cfg_heap.c \
  --c-typed-cfg-heap --parameter-bounds '{"n":[1,3],"select":[0,2]}' \
  --max-steps 128 --inputs '{"n":3,"select":1}'
```

A certificate requires every declared-domain execution to return within budgets;
unfinished paths yield `UNKNOWN`. This is distinct from unbounded closed-form
certificates. See [semantics, failure policy and finite limits](docs/TYPED_CFG_DYNAMIC_HEAP.md)
and [v0.21 experiments](experiments/v021/report.md). General branch closed forms,
linked heap graphs, interprocedural escape and arbitrary unbounded C remain open.

This release also stabilizes fractional-prefix SMT obligations by exact integral/residual floor normalization; original C intermediate safety predicates remain checked.


## v0.22: direct calls and interprocedural heap escape

`--c-typed-cfg-calls` (API `typed_cfg_calls`) adds bounded, explicitly sequenced
helper calls with typed parameter/return conversions, shared heap aliases and
pointer returns. Callee stack objects expire at frame exit; heap pointers can
survive and be read/freed by callers. Allocation failure remains enabled by
default, including null pointers returned by helpers.

```sh
python -m llmloop.symbolic_cli examples/typed_cfg_calls.c \
  --c-typed-cfg-calls --function calls_heap \
  --parameter-bounds '{"n":[1,3]}' --max-steps 256 --inputs '{"n":3}'
```

See [call positions, frame semantics and limits](docs/TYPED_CFG_DIRECT_CALLS.md)
and [v0.22 experiments](experiments/v022/report.md). This supports bounded direct
call escape, not arbitrary recursion, linked heap graphs or unbounded proof.


## v0.23: bounded recursive closure

`--allow-recursion` enables direct/self/mutual recursion in the typed call
frontend. Unexpanded calls become failing depth-frontier obligations. A
certificate requires every frontier to be proved unreachable and every actual
execution to return safely within the shared budgets; a cutoff never supplies
a safe return value. Matching internal forward prototypes are now accepted.

```sh
python -m llmloop.symbolic_cli examples/typed_recursive_calls.c \
  --c-typed-cfg-calls --function recursive_heap --allow-recursion \
  --max-call-depth 4 --max-steps 512 --max-paths 64 \
  --parameter-bounds '{"n":[0,3]}' --inputs '{"n":3}'
```

See [bounded recursive closure and remaining limits](docs/BOUNDED_RECURSIVE_CALLS.md)
and [v0.23 evidence](experiments/v023/report.md). General recursive summaries,
linked heap graphs and arbitrary unbounded proofs remain open.

## v0.24: single eager direct-call expressions

The typed call frontend now accepts expressions such as
`return n * factorial(n - 1)` and calls in `if`/`switch` conditions when surrounding
operands are stable scalars. Typed return conversions and intermediate overflow
checks are preserved. Multiple calls, lazy contexts and sibling memory reads
remain unsupported. See the [expression contract](docs/EAGER_CALL_EXPRESSIONS.md)
and [v0.24 experiment report](experiments/v024/report.md).

## v0.25: finite typed pointer cells

The bounded CFG and call frontends can now store pointers in local arrays and
heap tables, select/update cells by dynamic indices, and preserve object identity
through typed helper parameters and pointer returns. Up to three levels of
indirection are admitted; pointer-cell initialization, target/storage lifetime,
null, bounds and double-free checks remain mandatory. `calloc` zero bytes are
not silently treated as typed null pointers. See the
[pointer-cell contract](docs/TYPED_POINTER_CELLS.md),
[example](examples/typed_pointer_cells.c) and
[v0.25 experiments](experiments/v025/report.md).

## v0.26: bounded struct-linked heap graphs

Named allocated records now support typed integer and pointer members, linked
lists, finite cycles and cross-helper ownership/alias updates in the bounded CFG
frontends. Original member operations retain initialization, overflow and lifetime
checks; all allocation outcomes and complete exits must be proved. Concrete ABI
layouts are reported. Record arrays/by-value records and unbounded heap-shape
summaries remain unsupported. See the [contract](docs/BOUNDED_STRUCT_HEAP.md),
[list example](examples/typed_struct_list.c) and
[v0.26 experiments](experiments/v026/report.md).

## v0.27: real Clang adapter

`--c-clang` / API `frontend:"clang"` now ingest inline C or project files through a
real Clang compiler, including compilation databases, macros/headers, typed AST,
implicit conversions, compiler-owned record layouts and LLVM CFG/IR with optional
UBSan instrumentation. `CLANG_FRONTEND_READY` explicitly means ingestion rather
than proof; existing proof frontends are unchanged. See the
[adapter guide](docs/CLANG_ADAPTER.md), [sample project](examples/clang_project/demo.c),
[actual export](experiments/v027/clang_demo.json) and
[experiment report](experiments/v027/report.md).

## v0.28: Clang scalar proof bridge

`--c-clang-proof` / API `frontend:"clang_proof"` now normalize an admitted typed
scalar Clang AST into existing CFG, nested-loop or recurrence proof kernels.
Macros/typedefs/project headers are resolved by Clang; shadowed locals use declaration
identity; intermediate UB and wrong formulas remain proof failures. Million-count
and nested/modular examples can use induction without iteration unfolding.
The compiler/normalizer are trusted frontend components, not a verified compiler
or general LLVM/KLEE backend. See the [contract](docs/CLANG_SCALAR_PROOF.md),
[project](examples/clang_proof_project/count.c),
[actual proof](experiments/v028/clang_proof_demo.json) and
[experiments](experiments/v028/report.md).

## v0.30: Clang finite-memory and direct-call proofs

The Clang proof bridge now connects admitted arrays/pointers to the finite-memory
induction kernel, and direct helpers/finite linked-record heaps to the bounded
call kernel. Allocation failure, frame lifetimes, source integer intermediates
and recursion frontiers retain their existing checks. Compiler-owned record
layouts must match the proof model before success. Unsupported adjusted array
parameters, physical pointer casts and packed/bitfield records fail closed.
See [contracts and examples](docs/CLANG_MEMORY_CALLS.md) and
[local experiments](experiments/v030/report.md). This does not complete general
C normalization, arbitrary branching closed forms or unbounded escaping heaps.

## v0.31: inductive escaping-list heap summaries

`--c-clang-proof --clang-proof-config '{"backend":"list"}'` now proves an
admitted fresh prepend-list builder, either returning the live head or folding
and freeing the constructed chain. An indexed shape summary replaces per-node
materialization; allocation failures are modeled as every possible successful
prefix. Original typed payload, accumulator and index operations are checked,
including million-count examples and integer/heap negative controls.
See [contracts and examples](docs/UNBOUNDED_LIST_HEAP.md) and
[experiments](experiments/v031/report.md). General heap shapes, arbitrary caller
composition and general branching closed-form synthesis remain unsupported.

## v0.32: interprocedural fresh-list ownership summaries

`--c-clang-proof --clang-proof-config '{"backend":"list_calls"}'` connects a
checked list-building helper to its unique caller owner. The caller can return
the live head, fold/free it locally, or transfer it to a checked consumer helper.
Every allocation-failure prefix is preserved without per-node expansion.
Scalar bindings require identical types; helper locals are renamed and callee
return conversions are applied before caller conversions.

See [three-function example](examples/clang_list_calls.c),
[composition contract](docs/INTERPROCEDURAL_LIST_HEAP.md) and
[v0.32 experiments](experiments/v032/report.md). Clang ingestion does not imply
complete C verification: the [coverage and remaining requirements](docs/C_COVERAGE.md)
distinguish compiler acceptance, normalization, safety proofs and closed forms.
General shapes, arbitrary interprocedural aliases and general branch synthesis
remain open; KLEE is intentionally not integrated.

## v0.33: sequenced calls in expressions and loop headers

The `calls` Clang proof backend and `typed_cfg_calls` now retain calls inside
short-circuit `&&`/`||`, conditional expressions, sequenced comma expressions,
nested arguments and loop conditions/increments. Discarded values and integer
casts retain their original operation checks. Loop continuation labels preserve
`for` increments, `do` conditions and the nearest enclosing loop's `continue`.

Multiple calls in operands without a specified order require a checked
scalar-only pure call graph and stable arguments; observable sibling effects
remain UNKNOWN. Purity never replaces arithmetic, lifetime, complete-exit or
recursion-frontier checks. Original, Clang-normalized and expanded C are compared
with the typed model, including independent unsafe UBSan controls.
See the [example](examples/clang_sequenced_calls.c),
[source contract](docs/SEQUENCED_CALL_EXPRESSIONS.md) and
[v0.33 experiments](experiments/v033/report.md). Finite heap/CFG/call limits
remain explicit; this does not establish general C/LLVM semantics or arbitrary
heap/branch summaries. KLEE is not integrated.

## v0.34: unbounded owned-chain reversal and helper pipelines

The `list` and `list_calls` Clang backends now check in-place reversal of the
constructed chain, including repeated reversal helpers before returning the
head or consuming it. A disjoint reversed-prefix/unprocessed-suffix invariant
checks link updates, unchanged allocation identities/payloads and termination.
The fold uses the resulting traversal order, retaining intermediate C overflow
checks even when the final mathematical sum is unchanged.

There is no represented-node or traversal-iteration cutoff. Up to eight source
reversal stages compose with the existing failure-prefix and ownership rules;
arbitrary graph updates/aliases remain unsupported. See the
[four-function example](examples/clang_list_reverse_calls.c),
[mutation contract](docs/OWNED_LIST_REVERSAL.md) and
[v0.34 evidence](experiments/v034/report.md). The test extra caps pytest below
9.2 after reproducing a worker-exit incompatibility with the current fork plugin;
the full test workflow retains process isolation.

## v0.35: borrowed pointwise payload mutation

The `list`/`list_calls` backends now check complete in-place payload maps with a
nonescaping borrowed cursor, including void helpers with immutable scalar
arguments. Maps and reversals compose in source order while preserving node
identity, ownership and unchanged links. Each map retains all previous payload
store conversions, and unsafe intermediate arithmetic is rejected even when a
later map overwrites its result.

There is no represented-node or traversal-iteration bound. The shared source
budget admits eight map/reversal stages. Automatic discovery still has limits
for modular folds; supplied candidates pass the same original typed-source
checks. See the [Clang example](examples/clang_list_payload_map.c),
[ownership and arithmetic contract](docs/OWNED_LIST_PAYLOAD_MAPS.md) and
[v0.35 experiments](experiments/v035/report.md). General graph/alias contracts,
arbitrary branch discovery and full C/LLVM semantics remain open; no KLEE.

## v0.36: eager expressions and integer conversions in list-map calls

Borrowed map helpers now accept pure scalar argument expressions and different
integer parameter types. Every actual is independently checked before entering
the helper, even when the chain is empty or the formal is unused. Parameter
conversions and short-circuit guards remain in the typed witness; hygienic
simultaneous bindings preserve caller names and record fields.

The builder's identity-only argument contract is unchanged. Modular sums may
need supplied candidates, which still pass independent original-source proofs.
See the [Clang example](examples/clang_list_argument_conversions.c),
[eager argument contract](docs/EAGER_LIST_ARGUMENTS.md) and
[v0.36 experiments](experiments/v036/report.md). General alias/call/graph and
complete C/LLVM requirements remain open; no KLEE.

## v0.46: checked scalar-state list consumers

Owned-chain consumers now support up to eight initialized integer states and
sixteen ordered assignments per node. Typed source induction checks coupled
prefix histories, nonzero initializers, feedback assignments, state/return
conversions, all allocation prefixes and complete consumption. Exact replayable
integer-valued polynomial audits and bounded residue partitions supplement SMT
successor checks; source safety remains independent. General heap/call contracts
and complete C/LLVM remain open.

See [the contract and runnable example](docs/STATEFUL_LIST_CONSUMERS.md),
[v0.46 evidence](experiments/v046/report.md), or run
`python scripts/check_list_stateful_native.py --output /tmp/stateful.json`.

## v0.45: checked scalar builder arguments

List builders now accept eagerly checked pure scalar expressions, retaining
formal parameter conversions and the caller's exact parameter domain. Converted
signed-int counts control allocation-prefix outcomes; proposed count bounds need
an independent proof before they can constrain the fold. Empty chains, failed
allocations and unused formals cannot erase argument undefinedness. The unique
owned prepend-chain contract remains required; general heap/call contracts and
complete C/LLVM are still open.

See [the contract and runnable example](docs/CHECKED_LIST_BUILDERS.md),
[v0.45 evidence](experiments/v045/report.md), or run
`python scripts/check_list_builders_native.py --output /tmp/builders.json`.

## v0.44: checked scalar consumer arguments and weighted list folds

Owned-list consumers now accept up to sixteen eagerly checked pure scalar
arguments with actual C parameter conversions. The checked additive step retains
the complete current-payload/scalar expression, and the scalar return retains
its operations and callee/caller conversions. Empty chains and allocation
failure cannot erase undefined unused arguments or invalid return expressions.
List-fold integer casts avoid redundant modular reductions while keeping
the original safety predicates; other kernels retain their original converter. General builder arguments, aliases, arbitrary
stateful consumers and complete C/LLVM remain open.

See the [contract and runnable example](docs/WEIGHTED_LIST_CONSUMERS.md),
[v0.44 evidence](experiments/v044/report.md), or run
`python scripts/check_list_consumers_native.py --output /tmp/consumers.json`.

## v0.43: source-bound unsigned division functional induction

The original unsigned-32 divider now has an independent functional induction
certificate on the full nonzero-divisor domain. Actual prefix/fast-return,
initialization, loop-step, rank and final-return expressions are checked; no
algorithm semantics are assigned from a function name. Forty queries, complete
counter coverage and an exact polynomial audit connect packed C words to a final
Euclidean quotient theorem. Intermediate SAT/UNKNOWN remains an unproved lemma,
not a program counterexample.

The optional strategy declares one total 30000 ms deadline and keeps the 5000 ms
per-query cap; the unchanged 5000 ms direct baseline remains separate. See the
[contract](docs/SOURCE_BOUND_DIVISION_INDUCTION.md) and
[experiments](experiments/v043/report.md), or run
`python scripts/check_division_bv.py --strategy induction --compare-baseline --controls --output /tmp/division.json`.

## v0.42: pure bit-vector scalar CFG and direct-call certificates

Explicit `bv_cfg`/`bv_calls` Clang modes now check bounded scalar control flow
with pure QF_BV safety, reachability and complete-return queries. Widened signed
overflow checks, original-width shift guards, scoped locals, lazy direct calls
and explicit analysis frontiers preserve the typed C contract. Query SMT-LIB
is exported for replay. Builtin helper parameters and subtotal names are also
freshened against user function names.

Original compiler-rt unsigned division now has a full nonzero-divisor source
safety and bounded complete-exit certificate at an explicit 512-step budget.
Independent quotient equivalence remains separate and may time out. See the
[contract](docs/BITVECTOR_SCALAR_CFG.md), [example](examples/clang_bv_cfg.c) and
[experiments](experiments/v042/report.md), or run
`python scripts/check_division_bv.py --compare-baseline --controls --output /tmp/division.json`.

## v0.41: declaration-checked Clang clz/ctz models

Six Clang leading/trailing-zero builtins now lower to checked typed helper
bodies after declaration identity, signature and target-width validation.
Original argument conversions, lazy evaluation and zero-input undefinedness
are retained. Independent per-bit specifications and native UBSan controls
cover LP64, ILP32 and LLP64 source models. The unsigned-division pilot now
reaches its loop analysis but remains UNKNOWN; CFG step-frontier diagnostics
explicitly distinguish a budget limit from source undefined behavior. See the
[contract](docs/CLANG_BIT_BUILTINS.md) and
[experiments](experiments/v041/report.md), or run
`python scripts/check_clang_bit_builtins.py --output /tmp/bit_builtins.json`.

## v0.40: checked compositional bit-vector value proofs

The original compiler-rt 64-bit popcount now has an independent functional
certificate within one total 5000 ms budget. Every byte identity and bound is
proved, the remaining word equation is translated exactly, and audited affine
div/mod normalization exposes a final linear equality. Failed intermediate
lemmas are not output counterexamples; a whole-query fallback uses only the
remaining time. Primary C source safety stays separate. See the
[method](docs/COMPOSITIONAL_BITVECTOR_CERTIFICATES.md),
[experiment evidence](experiments/v040/report.md), or run
`python scripts/check_popcount_functional.py --output /tmp/popcount_proof.json`.

## v0.39: compiler-checked local integer union views

Local 32/64-bit integer unions can now be written through a full-word member and
read through validated scalar fields. Typedef identities, nesting, offsets, size,
alignment and little-endian x86 representation are checked against Clang.
Initialization flags prevent placeholder zero storage from certifying an unread
object; partial writes, pointer escapes and unsupported layouts remain refused.
Original compiler-rt 64-bit parity and signed/unsigned comparison now use this
route. See the [contract](docs/CLANG_INTEGER_UNION_VIEWS.md) and
[experiments](experiments/v039/report.md). This does not implement general union
or byte-memory semantics.

## v0.38: prove external call evaluations unreachable

The calls backend now retains external declarations and arguments, then requires
the entire call evaluation to be unreachable. A reachable call yields an explicit
analysis frontier with a witness, without claiming source undefined behavior or
assuming a pure, returning or noreturn implementation. This admits original LLVM
abs/negate functions when the declared domain excludes their abort input.
See the [contract](docs/UNREACHABLE_EXTERNAL_CALLS.md) and
[experiments](experiments/v038/report.md). General external-call semantics remain open.

## v0.37: exact finite choices and a pinned compiler-rt pilot

The integer lift now simplifies small exhaustive integer choices and expands
only the actual finite shift selectors when recognized. Original shift/overflow
conditions remain; unknown choices use the previous rule. LLVM's original
32-bit leading/trailing-zero algorithms now pass the same safety-query budget.

A pinned LLVM 18.1.8 pilot preserves source bodies, headers, licensing and exact
upstream blob hashes. Its 13 selected public builtins form 15 declared domains,
including unsupported union/external/builtin cases. Source safety, independent
functional QF_BV queries and native comparisons are reported separately;
functional timeouts and unsupported rows remain explicit. A defined wrong
algorithm must fail the functional oracle, while UB and intended abort controls
stay distinct. See the [upstream corpus](benchmarks/llvm_compiler_rt/README.md),
[contract](docs/FINITE_CHOICES_AND_UPSTREAM_BENCHMARKS.md) and
[v0.37 evidence](experiments/v037/report.md). This is a small integer pilot,
not whole-library or complete C/LLVM coverage. No KLEE.

### Independent sequential threshold branches

Automatic typed-loop summaries also propose closed forms for two or three
independent additive counter-threshold `if` statements in a single loop. All
branch combinations must pass an algebraic independence check, and the original
typed-C verifier still checks every source operation. Interacting branches and
unproved cases remain `UNKNOWN`. See the [contract and native regression](docs/COUNTER_THRESHOLD_DISCOVERY.md).

## v0.47: supplied functions across translation units

`clang_proof` now supports `clang.linked_sources` with `calls`/`bv_calls`: each
C file is independently compiler-ingested, caller/provider C types are checked,
and static functions retain separate identities. Supplied bodies reach the
existing proof kernels; no external semantics are assumed. See the
[contract and command example](docs/CLANG_LINKED_TRANSLATION_UNITS.md),
[experiment report](experiments/v047/report.md), and
[remaining requirements](docs/C_COVERAGE.md). General C/LLVM, cross-unit records,
external contracts and native-linker/interposition semantics remain open.

## v0.48: checked records across C files

The `calls` bridge now checks compatible named-struct member graphs and every
participating unit’s Clang layout before admitting finite record heaps across
source files. Aliases, lifetimes and allocation failures retain the existing
bounded proof obligations. See the [contract and three-file example](docs/CLANG_LINKED_RECORDS.md)
and [experiment report](experiments/v048/report.md). General heaps, external
contracts and complete C/LLVM support remain open.

The same release uses [equivalent literal decision trees for bit counts](docs/BIT_COUNT_DECISION_MODELS.md),
with replayed all-word equivalence to prior helper bodies, separate source
safety and unchanged proof budgets. Earlier unsuccessful validation attempts
are retained in the experiment archive.

## v0.49: opt-in compiler-expanded snapshots

`clang.preprocess: true` expands each C file once and feeds that exact snapshot
to AST, layout and LLVM stages. Project-header and macro pointer declarations
can then retain checked source spellings; array/VLA entry obligations still
cause refusal. Defaults, finite memory/call limits and proof budgets are
unchanged. See [the contract](docs/CLANG_PREPROCESSED_SNAPSHOTS.md) and
[validation evidence](experiments/v049/report.md). General C/LLVM and arbitrary
heap/ownership support remain open.

The same release fixes ignored trailing parameter attributes: unmodeled
alignment promises now return UNKNOWN in both ingestion modes, including
reachable redeclaration chains, modeled allocator parameters and used typedef
chains whose attributes Clang's desugared spelling can hide.

## v0.50: checked ordinary array parameters

Ordinary `T p[]` and `T p[5]` parameters now adjust to the existing pointer
model after every original declaration is checked. Actual object bounds,
initialization and lifetime remain proof obligations; `static`/VLA/qualified
and multidimensional forms remain UNKNOWN. Literal `p[0].field` access also
uses existing checked record-member semantics. See [the contract and runnable
example](docs/CLANG_ARRAY_PARAMETERS.md) and [evidence](experiments/v050/report.md).
General heap ownership, broader C/LLVM and arbitrary recurrences remain open.

## v0.51: checked static array entry contracts

`calls` now proves constant `T p[static N]` entry requirements for minima 1..8
at every executed call, including contracts retained from header prototypes.
Live nonnull whole-object bases and actual element counts are checked before
the body, without reading cells or assuming the requirement. Guard SMT queries
are retained for replay. See [the contract and example](docs/CLANG_STATIC_ARRAY_CONTRACTS.md)
and [evidence](experiments/v051/report.md). Interior slices, VLA contracts,
general ownership and complete C/LLVM remain open.

The v0.51 audit also fixes erased runtime effects in unused variably modified
typedefs: selected declarations such as `typedef int A[n++];` now return UNKNOWN
instead of producing a scalar proof with the increment missing.

## v0.52 experiment continuation

The experiment-only continuation retains the v0.51 proof engine and adds an
exhaustive finite-capacity entry-contract grid and a fresh-process same-source
comparison of finite heaps versus owned-list induction. This is a comparison
of different backend contracts, not a LoopSCC on/off ablation. See the
[local runner](scripts/run_v052_experiments.py) and
[results and explicit remaining limits](experiments/v052/report.md).

## v0.53: bounded local variable-length arrays

The `calls` Clang bridge now retains local integer `T a[n]` declarations when
the extent is one unambiguous scalar parameter and runtime checks prove 1..8
elements. The object captures the extent once; `sizeof(a)` and access bounds
use that saved extent even after n changes. Formal conversions, initialization,
stack lifetime and static entry checks remain independent obligations.
See the [contract and example](docs/BOUNDED_LOCAL_VLA.md) and
[local validation](experiments/v053/report.md). General VLA expressions/layouts,
VLA parameters, static interior slices and full C/LLVM remain open.

## v0.54: scoped VLA lifetimes and initialized-local bounds

Local integer VLAs now support explicit nested blocks, structured loop bodies,
case blocks and for initializers. A bound can be one uniquely named visible
initialized local, with each declaration execution capturing its current value.
Loop re-entry creates fresh storage and initialization flags; scope exits,
break/continue and generated call-continuation edges expire the correct objects.
For-initializer arrays remain live for their entire loop.

See the [scope contract](docs/BOUNDED_LOCAL_VLA.md),
[example](examples/clang_scoped_vla.c) and [local evidence](experiments/v054/report.md).
Eight-cell/eight-object representation and existing execution budgets remain;
general bound expressions, VLA parameters, source goto/labels and arbitrary
heap/LLVM semantics remain unsupported.

Typed obligation queries and division induction/replay now use independent
solver contexts while retaining the same formulas and time limits. SAT witness
translation and fail-closed UNKNOWN behavior have dedicated regression controls.

## v0.55: pure typed VLA bound expressions

Local integer arrays now admit pure bounds such as `n+1`, `1U<<n`, `n+m`,
conditional expressions and primitive integer casts. Each declaration execution
evaluates the typed expression once, checks definedness/positivity/capacity,
and saves its extent for access and `sizeof`. Lazy arms retain C evaluation
rules; later changes to any bound operand do not resize the object.

See the [bound contract](docs/BOUNDED_LOCAL_VLA.md),
[example](examples/clang_vla_expression.c) and [local validation](experiments/v055/report.md).
Calls/effects, memory-reading bounds, general `sizeof`, typedef-name casts,
VLA parameters and multidimensional layouts remain open. Eight represented
cells per object, eight cumulative objects and existing proof budgets remain.

## v0.56: sizeof leaves and size-dependent local VLAs

Bounds now admit `sizeof` of primitive integer/data-pointer type names and
visible scalar, pointer or local integer-array identifiers. Scalar/pointer
sizes do not read operand values or follow pointees. Array sizes use the
declared object's saved extent, so `int b[sizeof(a)/sizeof(int)]` retains a's
original length after its bound variables change. Adjusted array formals retain
pointer size. Value and size-only references have separate trace metadata.

See the [contract](docs/BOUNDED_LOCAL_VLA.md),
[example](examples/clang_sizeof_vla_bound.c) and [local evidence](experiments/v056/report.md).
Complex sizeof operands, VM type-name evaluation, typedef-name sizes, VLA
parameters and general layouts remain unsupported. Existing storage, lifetime,
initialization, object/cell and proof budgets still apply. Native evidence also
retains an unused-overflow sanitizer coverage gap separately from source proofs.

## v0.57: unevaluated non-VM sizeof expression operands

Bounds now admit type-checked integer/data-pointer expression operands such as
`sizeof(n++)`, `sizeof(n=1/0)`, `sizeof(*p)` and `sizeof(a[i++])`. Their operations
are not executed: no increment/assignment, arithmetic definedness guard, pointer
formation or cell read is introduced. A separate type inference pass retains C
promotions, assignment result types, array decay, const/lvalue constraints and
ABI-dependent sizes, even in unexecuted declarations. Direct `sizeof(a)` keeps
the prior live-object/saved-VLA-extent rule.

See the [contract](docs/BOUNDED_LOCAL_VLA.md),
[example](examples/clang_unevaluated_sizeof.c) and [evidence](experiments/v057/report.md).
Calls, comma/string operands, VM/array type names, pointer-to-array forms, general
VLA parameters/layouts and effectful evaluated bounds remain unsupported. All
previous execution, representation and proof limits remain.


## v0.58: unevaluated comma and void-discard operands

`sizeof((n++, c))` now checks both operand types without executing either,
uses c's type without integer promotion, and produces a non-lvalue result.
A final array operand decays to a pointer, unlike direct `sizeof(array)`.
Plain `(void)` casts, nested discards and void/void conditionals are admitted
inside the same type-only fragment; a void final sizeof result stays refused.
Every discarded operand retains lexical/type/qualification constraints, even
in unexecuted declarations. Evaluated comma bounds and actual unsafe operations
remain excluded or checked under their existing contracts. Calls, strings,
VM type names and general VLA layouts remain open; budgets are unchanged.
See the [contract](docs/BOUNDED_LOCAL_VLA.md),
[example](examples/clang_sizeof_comma.c) and [evidence](experiments/v058/report.md).


## v0.59: source-checked typed proposal portfolio

The API now checks up to eight supplied, untrusted recurrence or nested-loop
trajectory proposals against the same original C source/domain/ABI. Only a
verified result is selected. An explicit bounded CFG fallback preserves complete
exit and original safety obligations, and is never labeled an accelerated
summary. Trial failures, unattempted candidates, source/context hashes and
timings are retained. The API never invokes a remote model; supplied fixtures
are not real LLM-gain evidence. See the [contract](docs/TYPED_SUMMARY_PORTFOLIO.md),
[example](examples/typed_summary_portfolio.json) and [evidence](experiments/v059/report.md).

The v0.59 regression audit also adds [checked word-step conservation normalization](docs/SOURCE_BOUND_DIVISION_INDUCTION.md): source/post-state equalities remain in each query, with audited Boolean products replacing a costly wide multiplication. Old failed attempts, normalization checks and unchanged solver deadlines are retained in the experiment evidence.
