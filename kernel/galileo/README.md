# Galileo Odd-Number Law Rattle/AnTT Kernel (`openscilang_galileo`)

Isolated, zero-axiom Rattle/AnTT verification kernel for Galileo's odd-number law
(*Dialogues Concerning Two New Sciences*, Third Day, Naturally Accelerated Motion,
Theorem II, Proposition II, Corollary I, and Sagredo's Fig. 49 argument; Crew &
de Salvio 1914 English translation, Wikisource `Third_Day` raw lines 236–249,
printed pp. 209–212).

This package is isolated under `kernel/galileo/` and leaves the five SHA-256-pinned
DC-circuit files in `kernel/` unmodified.

## Anti-Cheating Specification Design

`specs/Lib.antt` defines uniform-acceleration kinematics directly from first
principles without embedding any odd-number formula (`2*k + 1` or `2*n - 1`):

- Exact rational displacement in `native.Rat`:
  `disp_rat v0 a t = nat v0 *ℚ nat t +ℚ (1 // 2) *ℚ (nat a *ℚ (nat t *ℚ nat t))`
- Interval displacement over `[t0, t0 + dt]`:
  `interval_disp_rat v0 a t0 dt = disp_rat v0 a (t0 + dt) -ℚ disp_rat v0 a t0`
- Equal-step displacement `[k*dt, (k+1)*dt]` (`k = 0, 1, 2, ...`):
  `step_disp_rat v0 a dt k = interval_disp_rat v0 a (k * dt) dt`
- Piecewise non-constant acceleration from rest (`a1` on `[0, dt]`, `a2` on `[dt, 2*dt]`):
  `piecewise_second_rat a1 a2 dt = disp_rat (a1 * dt) a2 dt`
- Exact denominator-cleared doubled representation in `ℕ` (`doubled_disp`,
  `interval_doubled_disp`, `step_doubled_disp`, `piecewise_second_doubled`)
  plus single-step discrete integrators (`euler_left_doubled`, `euler_right_doubled`,
  `trapezoid_doubled`) and the premise conjunction `galileo_premises`.

## Proved Theorems (`proofs/Lib.antt`, Zero Axioms)

All theorems are machine-checked inside `RattleTheorem` with `proved = True` and
no `axioms` attribute in `BUILD.bazel`:

1. **Exact `native.Rat` ↔ doubled-`ℕ` bridge**: `disp_rat_doubled`,
   `interval_disp_rat_doubled`, `step_disp_rat_doubled`, `piecewise_second_rat_doubled`.
2. **Sufficiency (Galileo's odd-number law)**:
   - `galileo_odd_law_doubled` and `galileo_odd_law_rat`: from rest (`v0 = 0`) with
     constant `a` and equal step `dt`, `Δs_k = (2*k + 1) * Δs_0` (0-indexed).
   - `galileo_odd_law_ordinal_rat`: 1-indexed Corollary I form (`1 ≤ n → Δs_{n-1} = (2*n - 1) * Δs_0`).
   - `galileo_premises_suffice_doubled`, `galileo_premises_suffice_piecewise_rat`.
3. **Premise 1 failure (non-zero initial velocity, `v0 > 0`)**:
   - `nonzero_v0_gap_doubled`, `nonzero_v0_gap_rat`: exact gap
     `Δs_k + 2*k*v0*dt = (2*k + 1)*Δs_0` in `ℚ`.
   - `nonzero_v0_breaks_odd_law`, `nonzero_v0_breaks_odd_law_rat`: strict failure
     `Δs_k < (2*k + 1)*Δs_0` whenever `0 < v0`, `0 < dt`, `0 < k`.
   - `rest_iff_odd_law_doubled`: exact biconditional `Δs_k = (2*k + 1)*Δs_0 ↔ v0 = 0`
     for `0 < dt`, `0 < k`.
4. **Premise 2 failure (unequal time steps, `dt1 ≠ dt2`)**:
   - `unequal_dt_longer_gap`, `unequal_dt_shorter_gap`: exact algebraic gap
     `a * |dt2 - dt1| * (dt2 + 3*dt1)`.
   - `equal_dt_iff_three_to_one`: for `0 < a`, `Δs_2 = 3*Δs_1 ↔ dt1 = dt2`.
   - `unequal_dt_witness_1_8_rat`: concrete `1:8` rational witness on `[0, 1]` and `[1, 3]`.
5. **Premise 3 failure (non-constant acceleration / drag, `a1 ≠ a2`)**:
   - `piecewise_acc_decel_gap`, `piecewise_acc_accel_gap`: exact gap `|a2 - a1| * dt^2`.
   - `constant_acc_iff_three_to_one`: for `0 < dt`, `Δs_2 = 3*Δs_1 ↔ a1 = a2`.
   - `decel_still_monotone`: for `0 < a1`, `0 < dt`, `Δs_1 < Δs_2` still holds even when
     `a2 = 0`, proving that monotonicity checks cannot detect deceleration/drag failure.
6. **Discretization boundary**:
   - `trapezoid_exact_doubled`: single-step trapezoidal integration equals analytical
     `step_doubled_disp` for arbitrary `v0, a, dt, k`.
   - `left_euler_underestimates`, `right_euler_overestimates`,
     `right_euler_natural_ratios` (right-Euler produces `1:2:3:4` from rest).
7. **Fixed-width overflow bounds**:
   - Exact `u32` / `u64` safety proofs for all six `#[total]` functions in `src/lib.rt`,
     including why `odd_step_doubled` requires `u64` (`511 * 255^3 = 8,473,082,625 > u32::MAX`).

## Real-Compiler Verification & Negative Controls

Pinned upstream compiler: `anthropics/rattle@3237c1496bb7566637d2bacf51c67d8c984d4e56`
(`rattle/build/rattle` SHA-256 `f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0`,
Bazel `9.3.1`, `--define=checked=off`, zero axioms).

| Run | Exit | Outcome | Pinpointed `RattleTheorem` Obligation |
|---|---|---|---|
| `positive` | `0` | Passed | All 6 `#[total]` functions & theorems proved; `RattleTyping` passed |
| `wrong_odd_factor` | `1` | Rejected | `odd_step_doubled` (`src/lib.rt:40`, line 45 `returns`, `2*k+2` vs `step_doubled_disp`) |
| `drop_v0_term` | `1` | Rejected | `doubled_displacement` (`src/lib.rt:11`, line 17 `returns`, missing `2*v0*t`) |
| `allow_nonzero_v0` | `1` | Rejected | `galileo_premises_hold` (`src/lib.rt:79`, line 82 `returns`, SMT witness `v0=1`) |
| `left_euler_drift` | `1` | Rejected | `trapezoid_step_doubled` (`src/lib.rt:64`, line 72 `returns`, SMT witness `2 != 3`) |
| `u32_overflow_narrow` | `1` | Rejected | `odd_step_doubled` (`src/lib.rt:40`, line 45 `overflow_mul-result`, `< 2^32`) |

Sanitized logs, mutant sources, receipt, report, and `SHA256SUMS` live in
[`evidence/rattle/galileo-classics/`](../../evidence/rattle/galileo-classics/README.md).

## Running Locally

Offline exact-`Fraction` oracle and static checks (any OS, Python 3 stdlib only):

```bash
python3 -I kernel/galileo/negative_control_galileo.py --python-only
```

Full Rattle build and 5-mutant negative control (x86-64 Linux with AVX2 and a
clean bootstrapped `anthropics/rattle@3237c149` checkout):

```bash
python3 -I kernel/galileo/verify_galileo.py /path/to/rattle
python3 -I kernel/galileo/negative_control_galileo.py /path/to/rattle --output /path/to/out
```

## Scope, TCB, and Disclosure

- **Model scope**: Exact discrete non-negative parameters (`ℕ` / `u8` inputs,
  non-negative `v0, a, dt`, constant piecewise acceleration on two equal steps).
  Continuous ODE drag models (e.g., linear air resistance `dv/dt = g - k*v`
  with transcendental `exp(-k*t)`) are not formalized inside this algebraic kernel;
  `piecewise_acc_decel_gap` models step-to-step acceleration decrease algebraically.
- **Trusted Computing Base (non-exhaustive)**: Verification trusts the Rattle
  compiler, AnTT proof checker and `checked_logic`, Bazel build rules, Rust/LLVM
  toolchain, host OS/CPU, and the correspondence between `specs/Lib.antt` and
  Galileo's physical premises (see upstream `rattle/docs/THREAT_MODEL.md`). This
  library build (`rattle_library`) checks theorems and typing; it does not emit
  a standalone executable verdict ELF.
- **AI assistance**: Code, AnTT proofs, scripts, and documentation were authored
  with AI assistance and checked against the real bootstrapped Rattle compiler
  and independent Python exact-rational tests.
