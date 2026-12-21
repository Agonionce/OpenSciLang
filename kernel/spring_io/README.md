# `kernel/spring_io` — Stage 2/3 Dual-Profile Verified Series/Parallel Linear Spring Composition, Energy Conservation, `u8` Compliance Admissibility, & Eccentric Rigid-Bar Equilibrium (`Refs #19`)

Self-contained, strictly additive Stage 2/3 Rattle/AnTT implementation for Featured Task `#19` (`spring-compose`), closing the verification gap explicitly noted in merged `contributions/spring-compose/compliance-sum.json` (*"拟议的 spring_series、stretch 未写入 kernel，尚未在 Rattle/AnTT 中构建或证明"*) in real compiled machine code with **two distinct proved x86-64 ELF executables** built from the **exact same verified core, specs, and proofs** (zero file overlap with open Stage-2 PR `#448` `kernel/spring/`):

- `//.../app:spring_io` (`proved = True, fallback = False, o3 = False`) -> `evidence/rattle/spring-io/spring_io.elf` (`83,880` B)
- `//.../app:spring_io.o3` (`proved = True, fallback = False, o3 = True, whole_program = True`) -> `evidence/rattle/spring-io/spring_io_o3.elf` (`63,520` B, `24.3%` smaller)

Both binaries share the **exact same `RattleTheorem` digest** (`b132c7fe5c2c50f36a34402fc8b04002bdd681debac873c9e31c8905bf2ba648`), have zero axioms (`0` `axiom` / `Prim.Axiom`), zero `PT_INTERP` dynamic loaders, `#[never_panics]` with `Guarantee.antt` `claim = refl`, and emit **byte-for-byte identical output** on both build (WSL2) and bare-metal x86-64-v3 Linux hosts.

---

## 1. Primary Historical Sources & Anti-Cheating `native.Rat` Specifications

Primary sources verified in merged `contributions/spring-compose/compliance-sum.json`:
- **R. Hooke**, *Lectures de Potentia Restitutiva, or of Spring* (London: John Martyn, 1678, pp. [1]–[4], *"Ut tensio, sic vis"*).
- **OpenStax**, *College Physics 2e*, Section 16.1 (*Hooke's Law: Stress and Strain Revisited*, $F = -kx$, units N/m).
- **Wikipedia**, *Series and parallel springs* (also cited in `compliance-sum.json` alongside Hooke 1678 and OpenStax *College Physics 2e* §16.1).

Independent textbook cross-reference for the harmonic series/parallel resistor isomorphism:
- **OpenStax**, *University Physics Volume 2*, Section 10.2 (*Resistors in Series and Parallel*).

Every predicate and every bit of `spring_flags_spec` is stated directly in `native.Rat` ($\mathbb{Q}$) (`core/specs/Lib.antt`) with zero-axiom proofs (`core/proofs/Lib.antt`):

1. **Strict Positive Domain (`ValidSpringSystem`)**:
   - $0 < k_1$, $0 < k_2$, $0 < F$, $0 < L \le 16383$, $0 \le a \le L$ (boundary exclusions proved via `zero_k1_excluded`, `zero_k2_excluded`, `zero_force_excluded`, `zero_beam_l_excluded`).
2. **Exact Harmonic Series Composition, Non-Closure of Integer Stiffness, & `u8` Compliance Admissibility**:
   - `series_compliance_rat k1 k2` $= 1/k_1 + 1/k_2$ and `series_stiffness_rat k1 k2` $= (1/k_1 + 1/k_2)^{-1}$ directly in `native.Rat` (never pre-cleared to $k_1 k_2 / (k_1 + k_2)$).
   - `series_stiffness_lt_min` proves $k_{\text{ser}} <_{\mathbb{Q}} \min(k_1, k_2)$ for all positive $k_1, k_2$.
   - `series_energy_conservation` proves $E_{\text{ser}} = \frac{F^2}{2 k_{\text{ser}}} \equiv_{\mathbb{Q}} \frac{F^2}{2 k_1} + \frac{F^2}{2 k_2}$ and `parallel_energy_conservation` proves $E_{\text{par}} = \frac{F^2}{2(k_1+k_2)} \equiv_{\mathbb{Q}} \frac{1}{2} k_1 x_{\text{par}}^2 + \frac{1}{2} k_2 x_{\text{par}}^2$ directly in $\mathbb{Q}$.
   - `SeriesStiffnessIntRat`: $\exists m \in \mathbb{N},\; k_{\text{ser}} \equiv_{\mathbb{Q}} m$ (captures `compliance-sum.json` §V's finding that `64,494` of `65,025` integer pairs in `1..255` have non-integer series stiffness).
   - `AdmissibleU8ComplianceRat`: $\exists c_1, c_2 \in [1, 255],\; 1000/k_i \equiv_{\mathbb{Q}} c_i$ (the replay sweep over `1..255` finds `{4, 5, 8, 10, 20, 25, 40, 50, 100, 125, 200, 250}`. The full `u16` stiffness domain also admits `500` and `1000`, giving compliance `2` and `1` mm/N respectively. These 14 values are the positive divisors of 1000 with quotient at most 255. The test rejects $k=1, 2$ whose compliances `1000, 500` overflow `u8`).
3. **AM-GM Series/Parallel Separation Bound (`>= 4`)**:
   - `series_parallel_ratio_ge_4` proves $\frac{x_{\text{ser}}}{x_{\text{par}}} = \frac{(k_1+k_2)^2}{k_1 k_2} \ge_{\mathbb{Q}} 4$ for all positive $k_1, k_2, F$ (quantifying `compliance-sum.json` §VI's stiffness-addition bug, where adding `200 + 500` or `100 + 250` understates series extension to `10/49` of the true value, a `4.9x` error).
   - `SeriesParallelRatioEq4Rat` checks exact ratio `4` in `native.Rat` (proved equivalent to $k_1 \equiv k_2$).
4. **Eccentric Rigid-Bar Moment Equilibrium & Tilt Deflection Excess (`compliance-sum.json` §VII)**:
   - For a massless rigid bar of length $L$ supported by spring 1 at $0$ and spring 2 at $L$ carrying load $F$ at distance $a \in [0, L]$ from spring 1: reaction forces $F_1 = F(L-a)/L$, $F_2 = F a/L$, spring extensions $x_1 = F_1/k_1$, $x_2 = F_2/k_2$, and load-point deflection $x_{\text{load}} = (1 - a/L) x_1 + (a/L) x_2$.
   - `eccentric_ge_parallel` proves $x_{\text{par}} \le_{\mathbb{Q}} x_{\text{load}}$ via Lagrange's exact identity $(k_1+k_2)(k_2(L-a)^2 + k_1 a^2) = k_1 k_2 L^2 + |a k_1 - (L-a) k_2|^2$: any bar tilt strictly increases load-point deflection over pure parallel translation!
   - `LevelBarLoadRat` ($x_1 \equiv_{\mathbb{Q}} x_2$, i.e., $a/L = k_2/(k_1+k_2)$), `BarTiltsSpring1Rat` ($x_2 <_{\mathbb{Q}} x_1$), and `BarTiltsSpring2Rat` ($x_1 <_{\mathbb{Q}} x_2$) are proved pairwise disjoint and jointly exhaustive (`bar_level_disjoint_tilt1`, `bar_level_disjoint_tilt2`, `bar_tilt1_disjoint_tilt2`, `bar_trichotomy_exhaustive`).
   - `LoadWithin10PctOfParallelRat` checks $x_{\text{load}} \le_{\mathbb{Q}} \frac{11}{10} x_{\text{par}}$ directly in `native.Rat`.
5. **Four Proved `pub` Witnesses in `core/proofs/Lib.antt`**:
   - `witness_compliance_200_500_level`: `(200, 500, 10, 5, 7)` (`AdmissibleU8ComplianceRat`, `¬ SeriesStiffnessIntRat`, `LevelBarLoadRat` at $a = 5/7$ where IEEE-754 `f64` gives $x_1 \neq x_2$, and `LoadWithin10PctOfParallelRat`).
   - `witness_compliance_200_500_midpoint`: `(200, 500, 10, 1, 2)` (`BarTiltsSpring1Rat` and `¬ LoadWithin10PctOfParallelRat`, since midpoint $x_{\text{load}} = 17.5$ mm $= 1.225 \times \frac{100}{7}$ mm).
   - `witness_equal_100_100_sharp`: `(100, 100, 10, 1, 2)` (`SeriesStiffnessIntRat`, `AdmissibleU8ComplianceRat`, `SeriesParallelRatioEq4Rat`, `LevelBarLoadRat`, `LoadWithin10PctOfParallelRat`).
   - `witness_f64_exact_ties`: `(15, 6, 10, 1, 7)` (exact $x_{\text{load}} = 2310/4410 = 11/21 = \frac{11}{10}(10/21)$, `LoadWithin10PctOfParallelRat` where IEEE-754 `f64` evaluates $0.523809523809524 > 0.5238095238095238 = 1.1 x_{\text{par}}$) paired with `(10, 15, 10, 3, 5)` (exact $k_{\text{ser}} = 6$, `SeriesStiffnessIntRat` where IEEE-754 `f64` evaluates $1/(1/10 + 1/15) = 5.999999999999999$).

---

## 2. Wire Protocol (`10 B -> 33 B`, `400` frames/batch)

- **Input frame (10 bytes, little-endian `<5H`)**:
  `[k1: u16, k2: u16, force: u16, load_a: u16, beam_l: u16]`
- **Output frame (33 bytes, little-endian `<B4Q`)**:
  `[flags: u8, k_ser_num: u64, k_ser_den: u64, x_load_num: u64, x_load_den: u64]`
  - On valid inputs: `k_ser_num = k1 * k2`, `k_ser_den = k1 + k2`, `x_load_num = force * (k2*(beam_l - load_a)^2 + k1*load_a^2)`, `x_load_den = k1 * k2 * beam_l^2`. On invalid inputs: all four `u64` fields are `0` and `flags == 0x00`.
  - Bit `0x01`: `ValidSpringSystem`
  - Bit `0x02`: `SeriesStiffnessIntRat`
  - Bit `0x04`: `AdmissibleU8ComplianceRat`
  - Bit `0x08`: `SeriesParallelRatioEq4Rat`
  - Bit `0x10`: `LevelBarLoadRat`
  - Bit `0x20`: `BarTiltsSpring1Rat`
  - Bit `0x40`: `BarTiltsSpring2Rat`
  - Bit `0x80`: `LoadWithin10PctOfParallelRat`
- **Streaming I/O contract (`app/specs/Lib.antt` + `app/proofs/Guarantee.antt`)**:
  - `IN_BUF = 4000` bytes (`400 x 10`), `OUT_BUF = 13200` bytes (`400 x 33`), carry `rem <= 9`.
  - Clean EOF on exact frame boundary -> exit `0` (`IsDone`); read error or `1..9` trailing bytes -> exit `1` (`ReadFailed ⊎ Truncated`); write error (`/dev/full`) -> exit `2` (`WriteFailed`).
  - Exact `u64` arithmetic proved overflow-free across the entire valid domain (max intermediate `10 * (16383 * 65535)^2 = 1.153e19 < 2^64`).

---

## 3. Verification & Usage

```bash
# Offline source pins, zero-axiom anti-cheating audit, and exact Fraction corpus oracle:
python3 -B -I kernel/spring_io/verify_spring_io.py --python-only

# Full offline + evidence test suite (Windows & Linux):
python3 -B -m unittest -v tests/test_spring_io.py

# Live dual-ELF replay on x86-64-v3 Linux (AVX2, BMI1, BMI2):
OPENSCILANG_REPLAY_SPRING_IO=1 python3 -B -m unittest -v tests/test_spring_io.py

# Full Rattle rebuild + 8 RattleTheorem negative controls + benchmark (requires bootstrapped anthropics/rattle@3237c149):
python3 -B -I kernel/spring_io/verify_spring_io.py /path/to/rattle --output /tmp/spring_ev --benchmark
```

## 4. TCB & AI-Assistance Disclosure

- **Trusted Computing Base**: Rattle compiler (`anthropics/rattle@3237c1496bb7566637d2bacf51c67d8c984d4e56`), AnTT kernel, LLVM/Cranelift code generator, Bazel action sandbox, Linux kernel syscall interface (`read`/`write`), and host x86-64-v3 hardware. The formal proof covers the discrete rational linear-spring composition, compliance admissibility, small-angle massless rigid-bar equilibrium, and streaming byte protocol; it does not model elastic yielding beyond proportional limit, spring mass/dynamics, large-rotation geometric nonlinearity of the bar, or non-x86-64 architectures.
- **AI-Assistance Disclosure**: Specifications, zero-axiom proofs, streaming implementation, replay/benchmark harnesses, and documentation were authored with AI assistance and mechanically checked by `RattleTheorem`, `RattleVerdict --no-fallback --checked-logic`, independent `fractions.Fraction` replay on two x86-64-v3 Linux hosts, and 8 negative controls.
