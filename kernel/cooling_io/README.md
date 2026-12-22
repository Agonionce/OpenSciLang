# `kernel/cooling_io` — Stage 2/3 Dual-Profile Verified Newton's Law of Cooling, Multi-Step Explicit Euler Stability, & Stefan-Boltzmann $T^4$ Radiative Departure (`Refs #27`)

Self-contained, strictly additive Stage 2/3 Rattle/AnTT implementation for Featured Task `#27` (`cooling-attack`), closing the `cooling-attack` verification gap in real compiled machine code with **two distinct proved x86-64 ELF executables** built from the **exact same verified core, specs, and proofs**:

- `//.../app:cooling_io` (`proved = True, fallback = False, o3 = False`) -> `evidence/rattle/cooling-io/cooling_io.elf` (`83,816` B)
- `//.../app:cooling_io.o3` (`proved = True, fallback = False, o3 = True, whole_program = True`) -> `evidence/rattle/cooling-io/cooling_io_o3.elf` (`63,520` B, `24.2%` smaller)

Both binaries share the **exact same `RattleTheorem` digest** (`43abce58b5b7e6f4f340c1d95d1e1ab4ecda234c4a90487e07c65809240fd71d`), have zero axioms (`0` `axiom` / `Prim.Axiom`), zero `PT_INTERP` dynamic loaders, `#[never_panics]` with `Guarantee.antt` `claim = refl`, and emit **byte-for-byte identical output** on both build (WSL2) and bare-metal x86-64-v3 Linux hosts.

---

## 1. Primary Historical Source & Physical Pillars

Primary source verified in `contributions/cooling-attack/three-sample-radiation.json` and `contributions/cooling-attack/primary-scan-and-bounds.json`:
- **I. Newton (anonymous)**, *Scala graduum caloris. Calorum descriptiones & signa*, *Philosophical Transactions* Vol. 22 (1701), pp. 824–829, DOI `10.1098/rstl.1700.0082`:
  - p. 828 states the excess cooling law in uniform wind: excesses above thermometer-measured ambient heat (*excessus calorum ... supra calorem atmosphaerae*) form a geometric progression when cooling times form an arithmetic progression.
  - pp. 824–827 tabulate the geometric scale $P = 12 \cdot 2^{g-1}$ (`12, 24, 48, 96, 192` at integer $g = 1..5$); p. 826 prints Sn `72/70`, Bi `81`, Pb `96 vel 97 / 95`, and Regulus `146` parts (confirmed directly on the 1701 print scan PDF, correcting OCR `145`).
- Modern pure-element melting points (RSC) used in the radiative iron-slab reconstruction (`three-sample-radiation.json` §IV, $\varepsilon = 0.8$, $T_a = 10\,^\circ\text{C}$, $\sigma = 5.67 \times 10^{-8}\text{ W/(m}^2\cdot\text{K}^4)$): Sn `231.928 °C` (`232 °C`), Bi `271.406 °C`, Pb `327.462 °C` (`327 °C`), Sb `630.628 °C` (`631 °C`).

This kernel unifies all four analytical pillars of `#27` in anti-cheating `native.Rat` ($\mathbb{Q}$) specifications (`core/specs/Lib.antt`) and zero-axiom constructive proofs (`core/proofs/Lib.antt`):

1. **Ambient-Subtracted Three-Sample Trichotomy** ($d_i = T_i - T_a$, $T_a < T_2 < T_1 < T_0$):
   - `GeometricAboveAmbientRat`: $(d_1 / d_0) \equiv (d_2 / d_1)$ in $\mathbb{Q}$ (exact constant-coefficient Newton cooling, e.g. Newton's 1701 printed `(192, 96, 48)` and the minimal three-sample witness `(4, 2, 1)` from `three-sample-radiation.json` §II).
   - `RadiativeAboveAmbientRat`: $(d_1 / d_0) <_{\mathbb{Q}} (d_2 / d_1)$ (high-temperature $T^4$ radiative or monotonically increasing $h_{\text{tot}}(T)$ cooling, where faster early cooling yields smaller initial retention fraction $d_1 / d_0 < d_2 / d_1$).
   - `SubGeometricAboveAmbientRat`: $(d_2 / d_1) <_{\mathbb{Q}} (d_1 / d_0)$ (contains all positive strictly-decreasing linear drops).
   - `LinearAboveAmbientNat`: $T_a \le T_2 < T_1 < T_0$ and $d_0 + d_2 \equiv 2 d_1$ (explicitly permits $d_2 = 0$, capturing `(4, 2, 0)` where linear decay hits ambient while geometric decay stays strictly positive).
   - **Proved Theorems**: `cooling_trichotomy` (exhaustive three-way partition), pairwise disjointness (`radiative_disjoint_geometric`, `geometric_disjoint_sub`, `radiative_disjoint_sub`), and the **AM-GM Separation Theorem** (`linear_implies_sub_geometric`, `linear_and_geometric_disjoint`, `linear_and_radiative_disjoint`) proving that no positive strictly-decreasing triple can satisfy both linear and geometric decay — directly violated by IEEE-754 `f64` at $(2^{28}+2, 2^{28}+1, 2^{28})$.
2. **Ambient-Shift Invariance (Error B)**:
   - `ambient_shift_invariant_geo` proves that shifting $(T_0, T_1, T_2, T_a) \mapsto (T_0 + s, T_1 + s, T_2 + s, T_a + s)$ for any $s \in \mathbb{N}$ (e.g., Celsius $\leftrightarrow$ Kelvin $+273$) preserves `GeometricAboveAmbientRat` identically (`witness_ambient_error_b_kelvin`: `(100, 60, 40) @ 20` and `(373, 333, 313) @ 293` are both geometric, while forgetting $T_a = 20$ misclassifies `(100, 60, 40) @ 0` as radiative).
3. **Exact Multi-Step Explicit Euler Induction in $\mathbb{Q}$ (Error C)**:
   - Defines `euler_iter_rat d r n = d * (1 - r)^n` directly in `native.Rat` and proves inductively for **all** $n \in \mathbb{N}$ under `EulerMonotoneRat` ($0 < k_{\text{num}} / k_{\text{den}} < 1$):
     - `euler_iter_pos`: strict positivity $0 <_{\mathbb{Q}} \Delta T_n$,
     - `euler_iter_strict_dec`: strict monotone decrease $\Delta T_{n+1} <_{\mathbb{Q}} \Delta T_n$,
     - `euler_iter_le_initial`: uniform bound $\Delta T_n \le_{\mathbb{Q}} \Delta T_0$,
     - `euler_iter_geometric_step`: exact discrete geometric progression $\Delta T_{n+1}^2 \equiv \Delta T_n \cdot \Delta T_{n+2}$.
   - `EulerOvershootOrDivergeRat` ($1 \le_{\mathbb{Q}} k_{\text{num}} / k_{\text{den}}$) flags `k*dt = 1` instant freeze, `1 < k*dt < 2` sign-flip oscillation (`witness_euler_overshoot_dt_1p5`: $d_0 = 80, k\Delta t = 3/2 \implies d_1 = -40 < 0$), a bounded two-cycle at `k*dt = 2`, and increasing amplitude for `k*dt > 2` (`witness_euler_diverge_dt_2p5`: $d_0 = 80, k\Delta t = 5/2 \implies d_4 = 405 > 80$).
   - **Boundary correction for the pinned sources.** The comments in `core/src/lib.rt` and `core/specs/Lib.antt` group the equality case with growth. At `r = 2` the excess evolves as `80, −80, 80`. The Boolean flag covers the broader range `r >= 1`. The legacy replay samples near 1.449 are below the radiative doubling point. At ambient 1000 K the factors at 1488 K and 1489 K straddle twice the small-excess limit. The additional tests check these two values separately from the historical corpus.
4. **Stefan-Boltzmann $T^4$ Radiative Departure**:
   - `rad_factor T Ta = (T^2 + Ta^2)(T + Ta)` vs small-excess limit `rad_small_excess_factor Ta = 4 * Ta^3` (in integer Kelvin `u16`).
   - `RadiativeDominatedRat`: $0 < T_a < T$ and $2 \le_{\mathbb{Q}} \text{rad\_factor}(T, T_a) / (4 T_a^3)$ directly in $\mathbb{Q}$.
   - Proves strict monotonicity (`rad_factor_strict_mono`), strict positivity of radiative amplification (`rad_factor_exceeds_small_excess`), `witness_iron_slab_1000c_radiative` ($1273\text{ K}$ vs $283\text{ K}$: $2,646,161,608 / 90,660,748 \approx 29.19\times$, matching the continuous $283.15\text{ K}$ ratio $29.15\times$), and `witness_tin_vs_50c_radiation` (Tin $505\text{ K}$ is $2.91\times \ge 2$ dominated; $50\,^\circ\text{C} = 323\text{ K}$ is $1.23\times < 2$ not dominated).

---

## 2. Wire Protocol (`24 B -> 33 B`, `168` frames/batch)

- **Input frame (24 bytes, little-endian `<4I4H`)**:
  `[t0: u32, t1: u32, t2: u32, ta: u32, k_num: u16, k_den: u16, t_k: u16, ta_k: u16]`
- **Output frame (33 bytes, little-endian `<B4Q`)**:
  `[flags: u8, d1_sq: u64, d0_d2: u64, rad_num: u64, rad_lim: u64]`
  - Bit `0x01`: `ValidExcessTriple` ($T_a < T_2 < T_1 < T_0$)
  - Bit `0x02`: `GeometricAboveAmbientRat` ($d_1/d_0 = d_2/d_1$)
  - Bit `0x04`: `RadiativeAboveAmbientRat` ($d_1/d_0 < d_2/d_1$)
  - Bit `0x08`: `SubGeometricAboveAmbientRat` ($d_2/d_1 < d_1/d_0$)
  - Bit `0x10`: `LinearAboveAmbientNat` ($T_a \le T_2 < T_1 < T_0 \land d_0 + d_2 = 2 d_1$)
  - Bit `0x20`: `EulerMonotoneRat` ($0 < k_{\text{num}}/k_{\text{den}} < 1$)
  - Bit `0x40`: `EulerOvershootOrDivergeRat` ($k_{\text{num}}/k_{\text{den}} \ge 1$)
  - Bit `0x80`: `RadiativeDominatedRat` ($0 < T_a < T \land \text{rad\_factor}(T, T_a)/(4 T_a^3) \ge 2$)
- **Streaming I/O contract (`app/specs/Lib.antt` + `app/proofs/Guarantee.antt`)**:
  - `IN_BUF = 4032` bytes (`168 x 24`), `OUT_BUF = 5544` bytes (`168 x 33`), carry `rem <= 23`.
  - Clean EOF on exact frame boundary -> exit `0` (`IsDone`).
  - Read error or trailing `1..23` truncated bytes -> exit `1` (`ReadFailed ⊎ Truncated`).
  - Write error (e.g. `/dev/full`) -> exit `2` (`WriteFailed`).
  - Exact `u64` arithmetic eliminates `u32` wraparound (`65536^2 = 2^32`, `4 * 1024^3 = 2^32`) and IEEE-754 `f32`/`f64` traps (Cassini-Fibonacci `F_45/F_44/F_43` & `F_46/F_45/F_44` where `d_0 d_2 - d_1^2 = ±1`, and AM-GM violation at `2^28`).

---

## 3. Verification & Usage

```bash
# Offline source pins, zero-axiom anti-cheating audit, and exact Fraction corpus oracle:
python3 -B -I kernel/cooling_io/verify_cooling_io.py --python-only

# Full offline + evidence test suite (Windows & Linux):
python3 -B -m unittest -v tests/test_cooling_io.py

# Live dual-ELF replay on x86-64-v3 Linux (AVX2, BMI1, BMI2):
OPENSCILANG_REPLAY_COOLING_IO=1 python3 -B -m unittest -v tests/test_cooling_io.py

# Full Rattle rebuild + 8 RattleTheorem negative controls + WSL2/Linux benchmark (requires bootstrapped anthropics/rattle@3237c149):
python3 -B -I kernel/cooling_io/verify_cooling_io.py /path/to/rattle --output /tmp/cooling_ev --benchmark
```

## 4. TCB & AI-Assistance Disclosure

- **Trusted Computing Base**: Rattle compiler (`anthropics/rattle@3237c1496bb7566637d2bacf51c67d8c984d4e56`), AnTT kernel, LLVM/Cranelift code generator, Bazel action sandbox, Linux kernel syscall interface (`read`/`write`), and host x86-64-v3 hardware. The formal proof covers the discrete rational/integer model and I/O byte stream; it does not prove continuous PDE/ODE physics, material property constancy, or non-x86-64 architectures.
- **AI-Assistance Disclosure**: Specifications, zero-axiom proofs, streaming implementation, replay/benchmark harnesses, and documentation were authored with AI assistance and mechanically checked by `RattleTheorem`, `RattleVerdict --no-fallback --checked-logic`, independent `fractions.Fraction` replay on two x86-64-v3 Linux hosts, and 8 negative controls.
