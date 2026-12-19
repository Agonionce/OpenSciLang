# Newton Parallelogram of Displacements/Forces Rattle/AnTT Kernel (`openscilang_newton`)

Isolated, zero-axiom Rattle/AnTT verification kernel formalizing 2D signed vector
composition for Newton's *Principia*, Book I, Axioms, or Laws of Motion, Corollary I
(Latin 1687/1713/1726 `ABDC` vertex order `D = B + C - A`; Motte 1729 English
translation Vol. 1, printed p. 21, Wikisource `djvu/65`, Pl. I, Fig. I — noting
Motte's `ABCD` vertex label slip while still defining `AC` parallel to `BD` and
diagonal `AD`).

This package is isolated under `kernel/newton/` and leaves the five SHA-256-pinned
DC-circuit files in `kernel/` unmodified.

## Anti-Cheating Specification Design

`specs/Lib.antt` defines 2D signed vector geometry directly in `RattleIntegers.Integer.ℤ`
(the exact mathematical type underlying Rattle's signed `i16`/`i32`/`i64` contracts):

- Componentwise resultant and difference:
  `resultant_x vx wx = vx +ℤ wx`, `resultant_y vy wy = vy +ℤ wy`,
  `diff_x vx wx = vx -ℤ wx`, `diff_y vy wy = vy -ℤ wy`
- Latin `ABDC` fourth vertex: `parallelogram_vertex_{x,y} a b c = b +ℤ c -ℤ a`
- Exact quadratic forms: `norm_sq x y = x*x + y*y`, `dot vx vy wx wy = vx*wx + vy*wy`,
  `cross vx vy wx wy = vx*wy - vy*wx`
- Resultant squared norm defined directly from components WITHOUT expanding the
  law-of-cosines cross term:
  `resultant_norm_sq vx vy wx wy = norm_sq (resultant_x vx wx) (resultant_y vy wy)`
- Initial-velocity inertial displacement model: `side_disp u a t = t*(u + a)` and
  `joint_disp u a b t = t*(u + a + b)`
- Predicates: `orthogonal = (dot ≡ pos 0)`, `collinear = (cross ≡ pos 0)`.

## Proved Theorems (`proofs/Lib.antt`, Zero Axioms)

All theorems are machine-checked inside `RattleTheorem` with `proved = True` and
no `axioms` attribute in `BUILD.bazel` (bridged to `native.Int.ℤ` via a proved
ring-and-order isomorphism `to_ni`):

1. **Vector addition algebra & Latin `ABDC` vertex shift**:
   `resultant_x_comm`, `resultant_y_comm`, `resultant_x_assoc`, `resultant_y_assoc`,
   `parallelogram_vertex_shift_x`, `parallelogram_vertex_shift_y`
   (`D - A = (B - A) + (C - A)`).
2. **Exact squared-norm law of cosines & parallelogram law**:
   - `resultant_norm_sq_expand`: `|v + w|^2 = |v|^2 + |w|^2 + 2*(v·w)`
   - `diff_norm_sq_expand`: `|v - w|^2 = |v|^2 + |w|^2 - 2*(v·w)`
   - `parallelogram_law`: `|v + w|^2 + |v - w|^2 = 2*(|v|^2 + |w|^2)`
3. **Pythagorean orthogonality (unconditional biconditional)**:
   - `pythagoras_iff_orthogonal`: `|v + w|^2 = |v|^2 + |w|^2 ↔ v·w = 0`
4. **Lagrange's identity & Cauchy-Schwarz (weak + strict non-collinear)**:
   - `lagrange_identity`: `|v|^2 * |w|^2 = (v·w)^2 + (v×w)^2`
   - `cauchy_schwarz_le`: `(v·w)^2 ≤ |v|^2 * |w|^2`
   - `cauchy_schwarz_strict_noncollinear`: `v×w ≠ 0 → (v·w)^2 < |v|^2 * |w|^2`
5. **Triangle inequality & strict scalar-addition failure for non-collinear vectors**:
   - For any non-negative scalar magnitudes `mv, mw` with `mv^2 = |v|^2` and `mw^2 = |w|^2`:
     - `scalar_sum_ge_resultant`: `|v + w|^2 ≤ (mv + mw)^2`
     - `scalar_sum_strictly_exceeds_noncollinear`: `v×w ≠ 0 → |v + w|^2 < (mv + mw)^2`
   - Concrete witnesses (`refl` / `omega`):
     - `witness_3_4_5`: `(3, 0) + (0, 4) = (3, 4)` gives `25 = 5^2 < 49 = (3 + 4)^2`
     - `witness_oblique_29_ne_17`: `(3, 0) + (2, 2) = (5, 2)` gives `29 ≠ 17 = 9 + 8`
     - `witness_opposing_cancellation`: `(3, 0) + (-3, 0) = (0, 0)` gives `0 < 36 = (3 + 3)^2`
6. **Initial-rest drift premise** (formalizing `contributions/newton-source/initial-rest.json`):
   - `initial_drift_gap`: `side_disp u a t + side_disp u b t = joint_disp u a b t + t * u`
   - `initial_rest_iff_parallelogram`: for `t ≠ 0`, `side_a + side_b = joint ↔ u = 0`
7. **Signed fixed-width overflow bounds**:
   - `prod_i16_bound` proves all seven `#[total]` functions in `src/lib.rt` never
     overflow for full `i16` inputs (`-32768 ..= 32767`), documenting why `norm_sq`
     and `dot_product` require `i64`: `(-32768)^2 + (-32768)^2 = 2,147,483,648 = i32::MAX + 1`.

## Real-Compiler Verification & Negative Controls

Pinned upstream compiler: `anthropics/rattle@3237c1496bb7566637d2bacf51c67d8c984d4e56`
(`rattle/build/rattle` SHA-256 `f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0`,
Bazel `9.3.1`, `--define=checked=off`, zero axioms).

| Run | Exit | Outcome | Pinpointed `RattleTheorem` Obligation |
|---|---|---|---|
| `positive` | `0` | Passed | All 7 `#[total]` functions & theorems proved; `RattleTyping` passed (`1.502s`) |
| `drop_y_component` | `1` | Rejected | `norm_sq` (`src/lib.rt:32`, line 37 `returns`, missing `y64 * y64`) |
| `drop_cross_term` | `1` | Rejected | `resultant_norm_sq` (`src/lib.rt:58`, line 61 `returns`, drops `2*v.w`) |
| `wrong_dot_sign` | `1` | Rejected | `resultant_norm_sq` (`src/lib.rt:58`, line 61 `returns`, `-2*v.w` = `|v-w|^2`) |
| `scalar_sum_conflation` | `1` | Rejected | `resultant_norm_sq` (`src/lib.rt:58`, line 61 `returns`, cross-axis `49 != 25`) |
| `i32_overflow_narrow` | `1` | Rejected | `norm_sq` (`src/lib.rt:32`, line 37 `overflow_add-result`, `i32` overflow at `2^31`) |

Sanitized logs, mutant sources, receipt, report, and `SHA256SUMS` live in
[`evidence/rattle/newton-classics/`](../../evidence/rattle/newton-classics/README.md).

## Running Locally

Offline exact integer oracle and static checks (any OS, Python 3 stdlib only):

```bash
python3 -I kernel/newton/negative_control_newton.py --python-only
```

Full Rattle build and 5-mutant negative control (x86-64 Linux with AVX2 and a
clean bootstrapped `anthropics/rattle@3237c149` checkout):

```bash
python3 -I kernel/newton/verify_newton.py /path/to/rattle
python3 -I kernel/newton/negative_control_newton.py /path/to/rattle --output /path/to/out
```

## Scope, TCB, and Disclosure

- **Model scope**: Exact 2D Euclidean coordinate geometry in signed integers (`ℤ`,
  `i16` inputs) and inertial linear superposition (`side_disp`, `joint_disp`).
  Physical superposition of impulses/forces (Newton's Law II) is a modeling
  premise, not deduced from pure geometry; nonlinear resistance (e.g., quadratic
  drag) and continuous curved trajectories are outside this algebraic kernel.
- **Trusted Computing Base (non-exhaustive)**: Verification trusts the Rattle
  compiler, AnTT proof checker and `checked_logic`, Bazel build rules, Rust/LLVM
  toolchain, host OS/CPU, and the correspondence between `specs/Lib.antt` and
  Newton's Corollary I premises (see upstream `rattle/docs/THREAT_MODEL.md`). This
  library build (`rattle_library`) checks theorems and typing; it does not emit
  a standalone executable verdict ELF.
- **AI assistance**: Code, AnTT proofs, scripts, and documentation were authored
  with AI assistance and checked against the real bootstrapped Rattle compiler
  and independent Python exact-integer tests.
