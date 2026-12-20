# `kernel/newton_io` — Stage 2/3 Dual-Profile Verified 2D Signed Vector Composition, Parallelogram Law, Exact Scalar-Addition Gap, & Initial-Rest Drift (`Refs #8`)

Self-contained, strictly additive Stage 2/3 Rattle/AnTT implementation for Featured Task `#8` (`newton-source`), directly addressing the Stage-3 executable gap noted in merged `contributions/newton-source/rattle-parallelogram-kernel.json` (*"未构建独立可执行的 verdict ELF 二进制"*) and formalizing the historical editions and initial-rest premises of merged `contributions/newton-source/{latin-editions,latin-1687-premises,motte-corollary-i,initial-rest}.json` in real compiled machine code with **two distinct proved x86-64 ELF executables** built from the **exact same verified core, specs, and proofs** (zero edits to existing `kernel/newton/`):

- `//.../app:newton_io` (`proved = True, fallback = False, o3 = False`) -> `evidence/rattle/newton-io/newton_io.elf` (`83,816` B)
- `//.../app:newton_io.o3` (`proved = True, fallback = False, o3 = True, whole_program = True`) -> `evidence/rattle/newton-io/newton_io_o3.elf` (`63,520` B, `24.2%` smaller)

Both binaries share the **exact same `RattleTheorem` digest** (`83f896493f02669ea643d996f5e91382960ca5d9dd7606b00670730516222586`), have zero axioms (`0` `axiom` / `postulate` / `Prim.Axiom`), zero `PT_INTERP` dynamic loaders, `#[never_panics]` with `Guarantee.antt` `claim = refl`, and emit **byte-for-byte identical output** on both build (WSL2) and bare-metal x86-64-v3 Linux hosts.

---

## 1. Primary Historical Sources & Anti-Cheating Signed-$\mathbb{Z}$ Specifications

Primary sources verified in merged `contributions/newton-source/`:
- **I. Newton**, *Philosophiae Naturalis Principia Mathematica* — Latin 1st ed. (London: Joseph Streater, 1687, pp. 13–14), 2nd ed. (Cambridge, 1713, p. 13), and 3rd ed. (1726, pp. 14–15), Book I, *Axiomata, sive Leges Motus*, **Corol. I** (cyclic parallelogram vertex order `ABDC`, $D = B + C - A$, `latin-editions.json` & `latin-1687-premises.json`).
- **I. Newton**, *The Mathematical Principles of Natural Philosophy*, trans. Andrew Motte (London, 1729, Vol. 1, p. 21, Pl. I, Fig. I, **Corollary I**, `motte-corollary-i.json` & `initial-rest.json`).

Every physical predicate, flag bit (`newton_flags_spec`), and exact squared invariant in `core/specs/Lib.antt` is stated directly in signed integers `RattleIntegers.Integer.ℤ` without pre-expanding algebraic identities, and all theorems are proved with zero axioms in `core/proofs/Lib.antt` via a ring-and-order isomorphism `to_ni : ℤ → native.Int.ℤ`:

1. **Vector Algebra & Latin `ABDC` Vertex Shift (`latin-editions.json`)**:
   - `resultant_x_comm`, `resultant_y_comm`, `resultant_x_assoc`, `resultant_y_assoc` prove commutativity and associativity of 2D impulse composition.
   - `parallelogram_vertex_shift_x` and `parallelogram_vertex_shift_y` prove that under the Latin 1687/1713/1726 cyclic `ABDC` convention ($D = B + C - A$), $D - A = (B - A) + (C - A)$ cleanly (avoiding Motte's non-cyclic `ABCD` lettering).
2. **Anti-Cheating Law of Cosines & Parallelogram Law**:
   - `resultant_norm_sq` and `diff_norm_sq` are specified directly as `(vx + wx)^2 + (vy + wy)^2` and `(vx - wx)^2 + (vy - wy)^2` (never mentioning `2 * dot`), while the runtime evaluates `norm_sq(v) + norm_sq(w) ± 2 * dot_product(v, w)`, forcing Rattle to discharge `resultant_norm_sq_expand`, `diff_norm_sq_expand`, and `parallelogram_law` ($|v+w|^2 + |v-w|^2 = 2(|v|^2 + |w|^2)$).
3. **Exact Angle Trichotomy & Pythagorean Biconditional**:
   - `pythagoras_iff_orthogonal` ($|v+w|^2 = |v|^2 + |w|^2 \leftrightarrow v \cdot w = 0$), `acute_iff_super_pythagorean` ($|v|^2 + |w|^2 < |v+w|^2 \leftrightarrow v \cdot w > 0$), `obtuse_iff_sub_pythagorean` ($|v+w|^2 < |v|^2 + |w|^2 \leftrightarrow v \cdot w < 0$), and `angle_trichotomy` (`Orthogonal ⊎ Acute ⊎ Obtuse`).
4. **Lagrange's Identity, Cauchy-Schwarz, & Exact `StrictScalarAddGap` Biconditional**:
   - `lagrange_identity` proves $|v|^2 |w|^2 = (v\cdot w)^2 + (v \times w)^2$, yielding `collinear_iff_cauchy_schwarz_eq`, `cauchy_schwarz_le`, `cauchy_schwarz_strict_noncollinear`, `scalar_sum_ge_resultant`, and `scalar_sum_strictly_exceeds_noncollinear`.
   - `strict_scalar_add_gap_iff` proves the **exact biconditional** over all non-negative scalar norms $m_v, m_w$ with $m_v^2 = |v|^2, m_w^2 = |w|^2$:
     $$|v + w|^2 < (m_v + m_w)^2 \iff (v \times w \neq 0) \lor (v \cdot w < 0).$$
     Evaluating this exact algebraic criterion in `i64` eliminates IEEE-754 `f64` `sqrt` catastrophic cancellation on near-collinear large vectors such as `(32767, 1) + (32766, 1)`.
5. **2D Initial-Rest Inertial Drift Gap (`initial-rest.json`)**:
   - `drift_gap_norm_sq` is specified directly from the physical side and joint displacements $(t(u+v) + t(u+w)) - t(u+v+w)$ (retaining $v$ and $w$ in the spec), while `drift_gap_sq_u64(ux, uy, t)` evaluates $(t u_x)^2 + (t u_y)^2$ in $O(1)$ and proves invariance over all impulses `(vx, vy, wx, wy)` via `initial_drift_gap`, `drift_gap_norm_sq_eq_tu`, `initial_rest_iff_parallelogram`, and `drift_gap_zero_iff_rest` ($t > 0 \implies (|\text{drift\_gap}|^2 = 0 \leftrightarrow u_x = 0 \land u_y = 0)$).
6. **Five Proved `pub` Witnesses in `core/proofs/Lib.antt`**:
   - `witness_3_4_5`: `(3, 0) + (0, 4)` -> $|v+w|^2 = 25 < 49 = (3+4)^2$.
   - `witness_oblique_29_ne_17`: `(3, 0) + (2, 2)` -> $|v+w|^2 = 29 \neq 17 = 3^2 + (2\sqrt{2})^2$ (`latin-editions.json`).
   - `witness_opposing_cancellation`: `(3, 0) + (-3, 0)` -> $|v+w|^2 = 0 < 36 = (3+3)^2$.
   - `witness_initial_drift_u10`: `u = (1, 0), v = (2, 0), w = (0, 4), t = 1` -> `drift_gap_norm_sq = 1`, `resultant_norm_sq = 20` (`initial-rest.json` §III).
   - `witness_near_collinear_f64_trap`: `v = (32767, 1), w = (32766, 1)` -> `cross = 1` and `StrictScalarAddGap` holds (whereas IEEE-754 `f64` collapses $\sqrt{|v+w|^2}$ to $\sqrt{|v|^2} + \sqrt{|w|^2}$).
7. **Full `i16 -> i64 -> u64` Overflow Safety**:
   - `prod_i16_bound`, `sq_bound_2p30`, and `sq_bound_2p31` prove zero overflow across the entire signed `i16` domain `[-32768, 32767]`, including `norm_sq(-32768, -32768) = 2^31 = i32::MAX + 1`, `resultant_norm_sq(-32768,-32768,-32768,-32768) = 2^33` (wraps to `0` in `u32`), `cross_sq <= 2^62 < i64::MAX`, and `drift_gap_sq <= 2^61 < i64::MAX`.

---

## 2. Wire Protocol (`14 B -> 33 B`, `288` frames/batch)

- **Input frame (14 bytes, little-endian `<7h`, signed two's-complement `i16`)**:
  `[vx, vy, wx, wy, ux, uy, t]` (decoded without wrapping casts via `decode_i16_le`).
- **Output frame (33 bytes, little-endian `<B4Q`)**:
  `[flags: u8, res_norm_sq: u64, diff_norm_sq: u64, cross_sq: u64, drift_gap_sq: u64]`
  - On invalid duration (`t <= 0`): `flags == 0x00` and all four `u64` payloads are `0`.
  - Bit `0x01`: `ValidDuration` (`t > 0`)
  - Bit `0x02`: `OrthogonalValid` (`t > 0 ∧ dot == 0`)
  - Bit `0x04`: `AcuteValid` (`t > 0 ∧ dot > 0`)
  - Bit `0x08`: `ObtuseValid` (`t > 0 ∧ dot < 0`)
  - Bit `0x10`: `CollinearValid` (`t > 0 ∧ cross == 0`)
  - Bit `0x20`: `CcwOrientedValid` (`t > 0 ∧ cross > 0`)
  - Bit `0x40`: `InitialRestValid` (`t > 0 ∧ ux == 0 ∧ uy == 0`)
  - Bit `0x80`: `StrictScalarAddGapValid` (`t > 0 ∧ (cross != 0 ∨ dot < 0)`)
- **Streaming I/O contract (`app/specs/Lib.antt` + `app/proofs/Guarantee.antt`)**:
  - `IN_BUF = 4032` bytes (`288 x 14`), `OUT_BUF = 9504` bytes (`288 x 33`), carry `rem <= 13`.
  - Clean EOF on exact 14-byte boundary -> exit `0` (`IsDone`); read error or `1..13` trailing bytes -> exit `1` (`ReadFailed ⊎ Truncated`); write error (`/dev/full`) -> exit `2` (`WriteFailed`).

---

## 3. Verification & Usage

```bash
# Offline source pins, zero-axiom anti-cheating audit, 31,250 initial-rest grid, & 65,792 corpus oracle:
python3 -B -I kernel/newton_io/verify_newton_io.py --python-only

# Full offline + evidence test suite (Windows & Linux):
python3 -B -m unittest -v tests/test_newton_io.py

# Live dual-ELF replay on x86-64-v3 Linux (AVX2, BMI1, BMI2):
OPENSCILANG_REPLAY_NEWTON_IO=1 python3 -B -m unittest -v tests/test_newton_io.py

# Full Rattle rebuild + 9 RattleTheorem negative controls + benchmark (requires bootstrapped anthropics/rattle@3237c149):
python3 -B -I kernel/newton_io/verify_newton_io.py /path/to/rattle --output /tmp/newton_ev --benchmark
```

---

## 4. TCB & AI-Assistance Disclosure

- **Trusted Computing Base**: Rattle compiler (`anthropics/rattle@3237c1496bb7566637d2bacf51c67d8c984d4e56`), AnTT kernel, LLVM/Cranelift code generator, Bazel action sandbox, Linux kernel syscall interface (`read`/`write`), and x86-64-v3 host hardware (`avx2`, `bmi1`, `bmi2`). The formal proof covers exact 2D signed integer vector composition, inertial linear superposition, initial-rest drift, and the 14-byte -> 33-byte streaming I/O protocol; nonlinear drag (e.g., quadratic drag), anisotropic resistance, continuous non-collinear force histories (`contributions/newton-source/latin-1687-premises.json`), relativistic velocity composition, and non-x86-64 architectures lie outside the proved scope.
- **AI-Assistance Disclosure**: Specifications, zero-axiom proofs, streaming implementation, replay/benchmark harnesses, and documentation were authored with AI assistance and mechanically checked by `RattleTheorem`, `RattleVerdict --no-fallback --checked-logic`, independent exact-integer replay on two x86-64-v3 Linux hosts, and 9 negative controls.
