# `kernel/coulomb_io` — Stage 2/3 Dual-Profile Verified Coulomb (1785) Torsion-Balance Inverse-Square Law, Power-Law Discrimination, Finite-Sphere Dipole Image Residual, & Zero-Point Gate (`Refs #25`)

Self-contained, strictly additive Stage 2/3 Rattle/AnTT implementation for Featured Task `#25` (`coulomb-source`), closing the verification gap explicitly noted in merged `contributions/coulomb-source/three-trials-exponent.json` (*"内核中没有静电模块，拟议契约只是文字描述，没有编写 Rattle 代码，也没有经过 AnTT 检查"*) in real compiled machine code with **two distinct proved x86-64 ELF executables** built from the **exact same verified core, specs, and proofs**:

- `//.../app:coulomb_io` (`proved = True, fallback = False, o3 = False`) -> `evidence/rattle/coulomb-io/coulomb_io.elf` (`83,888` B)
- `//.../app:coulomb_io.o3` (`proved = True, fallback = False, o3 = True, whole_program = True`) -> `evidence/rattle/coulomb-io/coulomb_io_o3.elf` (`63,520` B, `24.3%` smaller)

Both binaries share the **exact same `RattleTheorem` digest** (`5b35af871e96c74afecfe159b330ddec51d367cfacd4c59835d700df769cdd0d`), have zero axioms (`0` `axiom` / `Prim.Axiom`), zero `PT_INTERP` dynamic loaders, `#[never_panics]` with `Guarantee.antt` `claim = refl`, and emit **byte-for-byte identical output** on both build (WSL2) and bare-metal x86-64-v3 Linux hosts.

---

## 1. Primary Historical Source & Physical Pillars

Primary source verified in `contributions/coulomb-source/three-trials-exponent.json`:
- **C.-A. Coulomb**, *Premier Mémoire sur l'Électricité et le Magnétisme*, *Mémoires de l'Académie royale des sciences*, 1785 vol. (printed 1788; Paris: Chez Bachelier 1789 offprint collection, pp. 573–576; Internet Archive `mmoiressurllectr00coul`):
  - p. 573 records the three torsion-balance trials (silver wire `28 pouces`, lever arm `R = 4 pouces = 48 lignes`, pith-ball diameter `2–3 lignes`, i.e. radius `a = 1.0–1.5 lignes`):
    - Trial 1: micrometer `0°`, separation `36°` -> total torsion `τ₁ = 36°`.
    - Trial 2: micrometer `126°`, separation `18°` -> total torsion `τ₂ = 144°`.
    - Trial 3: micrometer `567°`, separation `8.5°` -> total torsion `τ₃ = 575.5°` (Coulomb p. 574 rounds to `576°` and compares `8.5°` against `9° = 18°/2`).
  - Footnote 1 (p. 574) warns that zero-point position is only known to `2–3°` and recommends pre-twisting the suspension wire by `30–40°` on Trial 1 so zero-point error does not bias the reading (un-pretwisted Trial 1 suffers `3°/36° = 8.33% > 5%`).
  - Footnote 3 (pp. 575–576) notes the chord (`2R sin(θ/2)`) vs arc and `cos(θ/2)` lever-arm corrections.

This kernel unifies all four analytical & metrology pillars of `#25` directly in anti-cheating `native.Rat` ($\mathbb{Q}$) specifications (`core/specs/Lib.antt`) and zero-axiom constructive proofs (`core/proofs/Lib.antt`):

1. **Total-Torsion Contract (`tau = mic + d`) & Exact / `±5%` Inverse-Square Checks**:
   - Enforces `total_torsion mic d = mic + d` inside the kernel itself so callers cannot accidentally pass micrometer-only angles (`mic`) without separation (`d`).
   - `ValidTorsionPair mic1 d1 mic2 d2`: `0 < d1`, `0 < d2`, `mic1 + d1 <= 65535`, `mic2 + d2 <= 65535` (excludes zero-separation `1/0` singularities via `zero_d_excluded` and guarantees overflow-free `u64` arithmetic).
   - `CoulombExactRat`: $\tau_2 \equiv_{\mathbb{Q}} \tau_1 (d_1 / d_2)^2$ directly in `native.Rat` (proves `coulomb_exact_sym`, `coulomb_exact_trans`, and `coulomb_exact_implies_within_tol5`).
   - `CoulombWithinTol5Rat`: $|\tau_2 - \tau_{2,\text{pred}}| \le_{\mathbb{Q}} \tau_{2,\text{pred}} / 20$ (`±5%`) directly in `native.Rat`.
   - **Micrometer-Only Trap Witness (`witness_micrometer_only_trap_289_288`)**: On Coulomb's Trials 2–3 in exact half-degrees (`(mic2=252, d2=36)` vs `(mic3=1134, d3=17)`), omitting `+ d` yields $1134 \cdot 17^2 / (252 \cdot 36^2) = 289 / 288$ (`+0.347%`, a false pass!), whereas true total torsion $\tau = \text{mic} + d$ yields $1151 \cdot 17^2 / (288 \cdot 36^2) = 332,639 / 373,248$ (`-10.88%`, formally rejected at `±5%`). Independent PR `#527` also identified this `289/288` trap; here it is formally proved in zero-axiom AnTT and mechanically enforced by the compiled ELFs (`use_mic_only` negative control fails `RattleTheorem`).
2. **Strict Power-Law Exponent Discrimination (`1 < n < 3`) for Closer Pairs (`d2 < d1`)**:
   - `SteeperThanInvRRat`: $\tau_1 (d_1 / d_2) <_{\mathbb{Q}} \tau_2$ (refutes $1/r$).
   - `ShallowerThanInvR3Rat`: $\tau_2 <_{\mathbb{Q}} \tau_1 (d_1 / d_2)^3$ (refutes $1/r^3$).
   - **Proved Bracketing Theorem (`coulomb_exact_closer_brackets_power_law`)**: Every exact inverse-square closer pair automatically satisfies BOTH `SteeperThanInvRRat` and `ShallowerThanInvR3Rat`. Even raw Trial 3 (`witness_coulomb_1785_trial3_raw`), while rejected at `±5%` (`-10.88%`), formally proves `1 < n < 3` (empirical exponent `n ≈ 1.92`).
3. **Finite-Sphere Conducting-Ball Dipole Image-Charge Residual Bound**:
   - For two equal conducting spheres of radius $a$ at center-to-center chord separation $s > 2a$ carrying equal charges, the exact capacitance series $c_{11} + c_{12}$ yields leading attractive image-charge force deficit $F_{\text{spheres}} / F_{\text{point}} = 1 - 4 (a/s)^3 + O((a/s)^5)$ (leading coefficient **`4`**, verified both analytically and against `three-trials-exponent.json`'s exact `csum` capacitance series).
   - `SpheresNonOverlap a s`: `0 < s` and `2 * a < s` (rejects touching/overlapping spheres via `overlapping_spheres_excluded`).
   - `ImageResidual1PctRat`: $4 (a / s)^3 \le_{\mathbb{Q}} 1 / 100$ directly in `native.Rat` (separates Trial 1/2 `0.05%–0.40%` pass from Trial 3 `a = 1.0, s = 7.1 -> 1.12%` and `a = 1.5, s = 7.1 -> 3.77%` fail).
4. **Zero-Point Uncertainty Gate (Coulomb 1785 Footnote 1, p. 574)**:
   - `ZeroPoint5PctRat`: $\text{zero\_err} / \tau_1 \le_{\mathbb{Q}} 1 / 20$ directly in `native.Rat`.
   - `witness_coulomb_1785_trials_1_2_no_pretwist` proves un-pretwisted Trial 1 (`tau1 = 36°`, `zero_err = 3° -> 8.33%`) fails the 5% gate, while `witness_coulomb_1785_pretwisted_passes` proves Footnote 1's pre-twisted setup (`mic1 = 36°, d1 = 36°, tau1 = 72° -> 4.17%`) passes.

---

## 2. Wire Protocol (`14 B -> 33 B`, `288` frames/batch)

- **Input frame (14 bytes, little-endian `<7H`)**:
  `[mic1: u16, d1: u16, mic2: u16, d2: u16, a_rad: u16, s_sep: u16, zero_err: u16]`
  (All angles share a common integer scale, e.g., half-degrees so `8.5° = 17` and `575.5° = 1151`, and lengths `(a_rad, s_sep)` share a common integer scale, e.g., `0.1 lignes` so `a = 1.0 -> 10`, `s = 7.1 -> 71`.)
- **Output frame (33 bytes, little-endian `<B4Q`)**:
  `[flags: u8, prod1: u64, prod2: u64, img_num: u64, img_den: u64]`
  - `prod1 = tau1 * d1^2` (`0` if invalid torsion), `prod2 = tau2 * d2^2` (`0` if invalid torsion), `img_num = 400 * a_rad^3`, `img_den = s_sep^3`.
  - Bit `0x01`: `ValidTorsionPair` (`d1 > 0, d2 > 0, mic1 + d1 <= 65535, mic2 + d2 <= 65535`)
  - Bit `0x02`: `CoulombExactRat` ($\tau_2 = \tau_1 (d_1 / d_2)^2$)
  - Bit `0x04`: `CoulombWithinTol5Rat` ($|\tau_2 - \tau_{2,\text{pred}}| \le \tau_{2,\text{pred}} / 20$)
  - Bit `0x08`: `SteeperThanInvRRat` ($d_2 < d_1 \land \tau_1 (d_1 / d_2) < \tau_2$)
  - Bit `0x10`: `ShallowerThanInvR3Rat` ($d_2 < d_1 \land \tau_2 < \tau_1 (d_1 / d_2)^3$)
  - Bit `0x20`: `SpheresNonOverlap` ($0 < s \land 2 a < s$)
  - Bit `0x40`: `ImageResidual1PctRat` ($4 (a / s)^3 \le 1 / 100$)
  - Bit `0x80`: `ZeroPoint5PctRat` ($\text{zero\_err} / \tau_1 \le 1 / 20$)
- **Streaming I/O contract (`app/specs/Lib.antt` + `app/proofs/Guarantee.antt`)**:
  - `IN_BUF = 4032` bytes (`288 x 14`), `OUT_BUF = 9504` bytes (`288 x 33`), carry `rem <= 13`.
  - Clean EOF on exact frame boundary -> exit `0` (`IsDone`).
  - Read error or trailing `1..13` truncated bytes -> exit `1` (`ReadFailed ⊎ Truncated`).
  - Write error (e.g. `/dev/full`) -> exit `2` (`WriteFailed`).
  - Exact `u64` arithmetic proved overflow-free over the full `u16` domain (`65535^4 = 18,445,618,199,572,250,625 < 2^64 - 1`), eliminating `u32` wraparound (`5000 * 1000^2 = 5e9 > 2^32`, `400 * 1000^3 = 4e11 > 2^32`) and IEEE-754 `f32`/`f64` rational-division traps (`witness_f64_exact_r2_and_r3_tie`: `400*(391/340)^2 = 529` and `8000*(7980/7600)^3 = 9261`).

---

## 3. Verification & Usage

```bash
# Offline source pins, zero-axiom anti-cheating audit, and exact Fraction corpus oracle:
python3 -B -I kernel/coulomb_io/verify_coulomb_io.py --python-only

# Full offline + evidence test suite (Windows & Linux):
python3 -B -m unittest -v tests/test_coulomb_io.py

# Live dual-ELF replay on x86-64-v3 Linux (AVX2, BMI1, BMI2):
OPENSCILANG_REPLAY_COULOMB_IO=1 python3 -B -m unittest -v tests/test_coulomb_io.py

# Full Rattle rebuild + 8 RattleTheorem negative controls + benchmark (requires bootstrapped anthropics/rattle@3237c149):
python3 -B -I kernel/coulomb_io/verify_coulomb_io.py /path/to/rattle --output /tmp/coulomb_ev --benchmark
```

## 4. TCB & AI-Assistance Disclosure

- **Trusted Computing Base**: Rattle compiler (`anthropics/rattle@3237c1496bb7566637d2bacf51c67d8c984d4e56`), AnTT kernel, LLVM/Cranelift code generator, Bazel action sandbox, Linux kernel syscall interface (`read`/`write`), and host x86-64-v3 hardware. The formal proof covers the discrete rational/integer torsion-balance model, leading `4*(a/s)^3` conducting-sphere image-charge residual, zero-point gate, and streaming byte I/O; it does not prove continuous electrostatics, full multi-term sphere capacitance series, wire linearity, or non-x86-64 architectures.
- **AI-Assistance Disclosure**: Specifications, zero-axiom proofs, streaming implementation, replay/benchmark harnesses, and documentation were authored with AI assistance and mechanically checked by `RattleTheorem`, `RattleVerdict --no-fallback --checked-logic`, independent `fractions.Fraction` replay on two x86-64-v3 Linux hosts, and 8 negative controls.
