# `kernel/pendulum_io` — Stage 2/3 Dual-Profile Verified Multi-Paper Pendulum Adapter, Rational AGM Elliptic-Integral Brackets, & Finite-Sphere Inertia (`Galileo 1638`, `Huygens 1673`, `Nelson & Olsson 1986`, `OpenStax Vol. 1 §15.4`)

Self-contained, strictly additive Stage 2/3 Rattle/AnTT implementation of the multi-paper Pendulum composition problem with **two distinct proved x86-64 ELF executables** built from the **exact same verified core, specs, and proofs**:

- `//.../app:pendulum_io` (`proved = True, fallback = False, o3 = False`) -> `evidence/rattle/pendulum-io/pendulum_io.elf` (`83,896` B)
- `//.../app:pendulum_io.o3` (`proved = True, fallback = False, o3 = True, whole_program = True`) -> `evidence/rattle/pendulum-io/pendulum_io_o3.elf` (`63,528` B, `24.3%` smaller)

Both binaries share the **exact same `RattleTheorem` digest** (`ad83d4854ce94bf1a58547bc4ce050918b7d55b6ce2b629fc726c4cb4fdd17d5`), have zero axioms (`0` `axiom` / `Prim.Axiom`), zero `PT_INTERP` dynamic loaders, `#[never_panics]` with `Guarantee.antt` `claim = refl`, and emit **byte-for-byte identical output** on both build (WSL2) and bare-metal x86-64-v3 Linux hosts.

---

## 1. Multi-Paper Physical Structure & Anti-Cheating `native.Rat` Specifications

Synthesizes four classic pendulum references into one machine-checked rational contract (`core/specs/Lib.antt`, zero-axiom proofs in `core/proofs/Lib.antt`):
- **G. Galilei** (*Discorsi e dimostrazioni matematiche intorno a due nuove scienze*, 1638, First Day): approximate circular-arc isochronism ($T_0 = 2\pi\sqrt{L/g}$).
- **C. Huygens** (*Horologium Oscillatorium*, 1673, Parts I & IV): circular-arc period growth with amplitude and exact center of oscillation for a suspended rigid sphere ($L_{\text{eff}} = L_c + \frac{2}{5}\frac{R^2}{L_c}$).
- **R. A. Nelson & M. G. Olsson** (*The pendulum — Rich physics from a simple system*, *Am. J. Phys.* 54(2), pp. 112–121, 1986): exact complete elliptic-integral period via Gauss AGM ($T_{\text{AGM}}/T_0 = \frac{2}{\pi} K(\sin\frac{\theta_0}{2}) = 1/\operatorname{AGM}(1, \cos\frac{\theta_0}{2})$), pivot-to-COM vs string-top length distinction, and finite spherical bob moment of inertia $I = m L_c^2 + \frac{2}{5} m R^2$.
- **OpenStax** (*University Physics Volume 1*, Section 15.4: "Pendulums" — simple & physical pendulums): small-angle approximation ($<15^\circ$) and compound pendulum period.

Every predicate is written directly in `native.Rat` ($\mathbb{Q}$) without pre-cleared integer formulas:

1. **Domain Admissibility & Mandatory Length Adapter (`L_center = L_top + R`)**:
   - `ValidPendulumInput l_top r tn td tol`: $0 < L_{\text{top}}$, $L_{\text{top}} + R \le 65535$, $0 < \text{td}$, $\theta_0 = \text{tn}/\text{td} \le_{\mathbb{Q}} 157/100 < \pi/2$ ($89.954^\circ$), and $1 \le \text{tol} \le 10000$ (relative tolerance $\varepsilon = 1/\text{tol}$, from $100\%$ down to $0.01\%$).
   - `l_center = l_top + r` is enforced structurally inside every function; `AdapterOptionalRat` checks $\frac{L_{\text{center}}}{L_{\text{top}}} \le_{\mathbb{Q}} (1 + 1/\text{tol})^2$ (equivalently $T_0(L_{\text{center}})/T_0(L_{\text{top}}) \le 1 + \varepsilon$), while `AdapterRequiredRat` is its strict complement (proved mutually exclusive via `adapter_optional_disjoint_required`, with exhaustiveness checked empirically across all `57,230` valid corpus frames in `replay_pendulum_io.py`).
2. **Exact Rational AGM Elliptic-Integral Brackets on $\theta_0 \in [0, 157/100] \subset [0, \pi/2)$**:
   - Across the entire quarter-circle $\theta_0 \in (0, \pi/2]$, the exact elliptic-integral ratio obeys strict analytic rational bounds:
     $$1 + \frac{\theta_0^2}{16} < \frac{T_{\text{AGM}}(\theta_0)}{T_0} < \frac{16}{16 - \theta_0^2}$$
     (upper-bound gap $16/(16 - \theta_0^2) - T_{\text{AGM}}/T_0$ peaks at $0.00199$ at $90^\circ$, while the full two-sided bracket width $16/(16 - \theta_0^2) - (1 + \theta_0^2/16)$ is $0.02812$ at $90^\circ$; undecided band at $1\%$ tolerance is $0.114^\circ$ wide, $22.805^\circ$–$22.918^\circ$; verified with `0` violations across all `57,230` valid corpus frames against live Gauss AGM in `replay_pendulum_io.py`).
   - `SmallAngleCertifiedRat`: $\frac{16}{16 - \theta_0^2} \le_{\mathbb{Q}} 1 + 1/\text{tol}$ (sound certification that true AGM error $\le \varepsilon$).
   - `SmallAngleRefutedRat`: $1 + 1/\text{tol} <_{\mathbb{Q}} 1 + \frac{\theta_0^2}{16}$ (sound refutation that true AGM error $> \varepsilon$).
   - Proved mutually exclusive (`small_angle_certified_disjoint_refuted`) alongside the bracket ordering theorem `agm_lower_le_upper` ($1 + \theta_0^2/16 \le_{\mathbb{Q}} \frac{16}{16 - \theta_0^2}$).
3. **Finite-Sphere Rotational Inertia (`I_cm = 2/5 m R^2`)**:
   - `eff_length_ratio_rat`: $\frac{L_{\text{eff}}}{L_c} = 1 + \frac{2}{5}\left(\frac{R}{L_c}\right)^2$ directly in `native.Rat`.
   - `PointMassValidRat`: $\frac{L_{\text{eff}}}{L_c} \le_{\mathbb{Q}} (1 + 1/\text{tol})^2$; `FiniteSphereRequiredRat` is its strict complement (proved mutually exclusive via `point_mass_disjoint_finite_sphere`, with exhaustiveness checked empirically across all `57,230` valid corpus frames in `replay_pendulum_io.py`).
4. **Sound Combined Error-Budget Certificate (`CombinedSmallPointCertifiedRat`)**:
   - Checks BOTH `SmallAngleCertifiedRat` and `PointMassValidRat` at half-tolerance $\varepsilon_{\text{half}} = \frac{1}{2\cdot\text{tol} + 1}$ (ensuring $(1 + \varepsilon_{\text{half}})^2 < 1 + 1/\text{tol}$, proved via `half_tol_sq_lt_tol`).
   - **Proved Compositional Soundness Theorem (`combined_certified_implies_both_and_product`)**: proves directly in zero-axiom `native.Rat` that `CombinedSmallPointCertifiedRat` implies `SmallAngleCertifiedRat`, `PointMassValidRat`, AND
     $$\frac{L_{\text{eff}}}{L_c} \cdot \left(\frac{16}{16 - \theta_0^2}\right)^2 <_{\mathbb{Q}} \left(1 + \frac{1}{\text{tol}}\right)^2,$$
     guaranteeing that total combined error (elliptic curvature + finite-sphere inertia) is strictly below $1/\text{tol}$, while catching compounding traps where each individual error passes $\varepsilon$ alone (e.g., `(165, 35, 314, 1000, 100)`: `+0.62%` small-angle + `+0.61%` point-mass -> `+1.23%` [`+1.234% > 1%`], verified on both live ELFs as `compounding_boundary_18deg_r35` in `replay_pendulum_io.py`).
5. **Five Proved `pub` Witnesses in `core/proofs/Lib.antt`**:
   - `witness_adapter_trap_500_25`: `(500, 25, 87, 1000, 100)` (`AdapterRequiredRat` + `CombinedSmallPointCertifiedRat` once `L_center = 525` is enforced).
   - `witness_large_angle_60deg`: `(1000, 5, 1047, 1000, 100)` (`AdapterOptionalRat` + `SmallAngleRefutedRat` at `~60°` + `PointMassValidRat`).
   - `witness_finite_sphere_short_bob`: `(150, 50, 87, 1000, 100)` (`R/L_c = 0.25` fails `1%` even at `~5°`: `AdapterRequiredRat` + `SmallAngleCertifiedRat` + `FiniteSphereRequiredRat`).
   - `witness_both_violated_45deg_short`: `(150, 50, 785, 1000, 100)` (`45°` + `R/L_c = 0.25`: `AdapterRequiredRat` + `SmallAngleRefutedRat` + `FiniteSphereRequiredRat`).
   - `witness_f64_exact_ties`: `(1000, 0, 4, 6, 35)` (`16/(16-(4/6)^2) == 36/35 == 1 + 1/35`, `SmallAngleCertifiedRat` while IEEE-754 `f64` overflows by `+2.22e-16`) paired with `(121, 23, 0, 1, 11)` (`144/121 == (1 + 1/11)^2`, `AdapterOptionalRat` while IEEE-754 `f64` overflows by `+2.22e-16`).

---

## 2. Wire Protocol (`10 B -> 33 B`, `400` frames/batch)

- **Input frame (10 bytes, little-endian `<5H`)**:
  `[l_top: u16, r_bob: u16, theta_num: u16, theta_den: u16, tol_den: u16]`
  (Lengths `l_top`, `r_bob` share any common positive integer unit, e.g., millimeters; `theta0 = theta_num / theta_den` radians; relative tolerance `eps = 1 / tol_den`.)
- **Output frame (33 bytes, little-endian `<B4Q`)**:
  `[flags: u8, l_eff_num: u64, l_eff_den: u64, agm_hi_num: u64, agm_hi_den: u64]`
  - On valid inputs: `l_eff_num = 5*(l_top+r)^2 + 2*r^2`, `l_eff_den = 5*(l_top+r)^2` (so `l_eff_num / l_eff_den == L_eff / L_c` exact), `agm_hi_num = 16*theta_den^2`, `agm_hi_den = 16*theta_den^2 - theta_num^2` (so `agm_hi_num / agm_hi_den == 16 / (16 - theta0^2)` exact). On invalid inputs: all four `u64` fields are `0` and `flags == 0x00`.
  - Bit `0x01`: `ValidPendulumInput`
  - Bit `0x02`: `AdapterOptionalRat`
  - Bit `0x04`: `AdapterRequiredRat`
  - Bit `0x08`: `SmallAngleCertifiedRat`
  - Bit `0x10`: `SmallAngleRefutedRat`
  - Bit `0x20`: `PointMassValidRat`
  - Bit `0x40`: `FiniteSphereRequiredRat`
  - Bit `0x80`: `CombinedSmallPointCertifiedRat`
- **Streaming I/O contract (`app/specs/Lib.antt` + `app/proofs/Guarantee.antt`)**:
  - `IN_BUF = 4000` bytes (`400 x 10`), `OUT_BUF = 13200` bytes (`400 x 33`), carry `rem <= 9`.
  - Clean EOF on exact frame boundary -> exit `0` (`IsDone`).
  - Read error or trailing `1..9` truncated bytes -> exit `1` (`ReadFailed ⊎ Truncated`).
  - Write error (e.g. `/dev/full`) -> exit `2` (`WriteFailed`).
  - Exact `u64` arithmetic proved overflow-free over the full valid domain (largest intermediate `2 * r^2 * (2*tol + 1)^2 <= 3.436e18 < 2^64`, `>= 5.37x` headroom), eliminating `u32` wraparound (`2 * r^2 * tol^2` overflows `2^32` already at `r = 250, tol = 200`) and IEEE-754 `f32`/`f64` boundary misclassifications.

---

## 3. Verification & Usage

```bash
# Offline source pins, zero-axiom anti-cheating audit, and live Gauss AGM cross-check on all 65,792 frames:
python3 -B -I kernel/pendulum_io/verify_pendulum_io.py --python-only

# Full offline + evidence test suite (Windows & Linux):
python3 -B -m unittest -v tests/test_pendulum_io.py

# Live dual-ELF replay on x86-64-v3 Linux (AVX2, BMI1, BMI2):
OPENSCILANG_REPLAY_PENDULUM_IO=1 python3 -B -m unittest -v tests/test_pendulum_io.py

# Full Rattle rebuild + 8 RattleTheorem negative controls + benchmark (requires bootstrapped anthropics/rattle@3237c149):
python3 -B -I kernel/pendulum_io/verify_pendulum_io.py /path/to/rattle --output /tmp/pendulum_ev --benchmark
```

## 4. TCB & AI-Assistance Disclosure

- **Trusted Computing Base**: Rattle compiler (`anthropics/rattle@3237c1496bb7566637d2bacf51c67d8c984d4e56`), AnTT kernel, LLVM/Cranelift code generator, Bazel action sandbox, Linux kernel syscall interface (`read`/`write`), and host x86-64-v3 hardware. The formal proof covers the discrete rational measurement-adapter, rational AGM-bracket, finite-sphere parallel-axis inertia, half-tolerance compositional bound, and streaming byte protocol; it does not prove transcendental analytic bounds for $K(\sin(\theta_0/2))$ inside AnTT (which are compared in binary64 with an absolute allowance of `1e-14` on the period ratio across the `57,230` valid corpus frames in `replay_pendulum_io.py`), nor does it model unmodeled environmental residuals (buoyancy, air drag, wire mass/stretch, pivot compliance) or non-x86-64 architectures.
- **AI-Assistance Disclosure**: Specifications, zero-axiom proofs, streaming implementation, replay/benchmark harnesses, and documentation were authored with AI assistance and mechanically checked by `RattleTheorem`, `RattleVerdict --no-fallback --checked-logic`, independent `fractions.Fraction` + Gauss AGM replay on two x86-64-v3 Linux hosts, and 8 negative controls.
