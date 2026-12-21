# Stage 2/3 Flagship: Verified Whole-Rod Multi-Step 1D Heat Diffusion PDE Solver (`heat_pde_io` & `heat_pde_io.o3`)

Additive Rattle/AnTT package delivering the repository's first verified **whole-rod multi-step 1D heat-diffusion PDE solver** compiled into **dual proved x86-64-v3 Linux executables** (`heat_pde_io` at `o3=False` and `heat_pde_io.o3` at `o3=True, whole_program=True`) from the exact same source, specifications, and zero-axiom proofs. Directly addresses [docs/flagship.md](../../docs/flagship.md) Stages 2–3 and the specification/numerical boundaries documented in PR `#476` (without modifying any existing repository files).

## What Is Proved (Zero Axioms, `native.Rat` Specifications)

1. **Strict Physical CFL (`StrictCflStableRat`)** in [core/specs/Lib.antt](core/specs/Lib.antt):
   - Requires `0 < alpha`, `0 < dt`, `0 < dx`, and `(alpha * dt) / (dx^2) <= 1/2` directly in `native.Rat` (`ℚ`), proving strict positivity `0 < r` (`strict_cfl_pos_r`) and explicitly rejecting degenerate `r = 0` (`alpha = 0` or `dt = 0`).
2. **Full `u32` Fixed-Point Temperatures + Verified Round-Half-to-Even (`RoundHalfEvenRat`)**:
   - Uses exact `u64` intermediate arithmetic (`max numerator <= 65,025 * (2^32 - 1) < 2^49 << 2^64`) supporting full `u32` scales (`S = 10^6, 10^7, 10^9`, up to `u32::MAX`) with zero overflow.
   - Proves `RoundHalfEvenRat` (`|exact - rounded| <= 1/2` and midpoint tie-to-even `IsEven rounded`) directly in `native.Rat`, plus uniqueness (`round_even_unique`), which removes the specific ties-up spike-growth example in [#476](https://github.com/Ephemeral6/OpenSciLang/pull/476). The even-grid replay samples one parity only.
   - **Scope of the source comment at `core/src/lib.rt` lines 12–13.** At `r = 1/4` each interior value of `u[j] = j(N − j)` loses exactly half a tick before rounding. For odd N all entries are even, so the profile remains fixed. A different profile `[0,1,2,1,2,1,0]` becomes `[0,1,2,2,2,1,0]`. The sum grows from 7 to 8 and the sum of squares from 11 to 14. These observations are consistent with both the pointwise bound and the maximum principle.
3. **Unconditional Whole-Rod Multi-Step PDE Evolution (`advance_rod_steps`)**:
   - Operates on a fixed 65-slot buffer (`2 <= n_intervals <= 64`, `1 <= steps <= 1024`) inside a verified spatial + temporal ping-pong double loop.
   - Validates initial homogeneous Dirichlet boundary coherence (`init[0] == 0 && init[n_intervals] == 0`) and enforces `u[0] = 0, u[n_intervals] = 0` (and canonical zeroing of inactive tail slots `j > n_intervals`) at every step, eliminating the unverified caller-coherence boundary of single-node `heat_io`.
   - Proves unconditionally in `ensures`:
     - Exact equivalence to `rod_evolve_fixed`,
     - Whole-rod Dirichlet boundary invariant (`RodDirichletZero`),
     - **Global whole-rod discrete maximum principle across all `steps` steps** (`RodBoundedByInitMax`),
     - **Whole-rod multi-step `l_∞` rational FTCS error bound** `|u^M_fixed[j] - u^M_rat[j]| <= M / 2` ULP for every node `j` (`RodErrWithinSteps`).
4. **Dual-Profile Verified Streaming Executables** ([app/BUILD.bazel](app/BUILD.bazel), [app/src/main.rt](app/src/main.rt)):
   - Both `heat_pde_io` (`o3 = False`) and `heat_pde_io.o3` (`o3 = True, whole_program = True`) are built with `proved = True, fallback = False`, zero axioms, `#[never_panics]`, and an independent [app/proofs/Guarantee.antt](app/proofs/Guarantee.antt) claim.
   - Input wire frame (266 bytes): `[alpha: u8, dt: u8, dx: u8, n_intervals: u8, steps: u16 LE, init[0..65]: 65 x u32 LE]`.
   - Output wire frame (261 bytes): `[status: u8, out[0..65]: 65 x u32 LE]`.
   - Exit codes: `0` clean EOF on 266-byte boundary, `1` read error or 1..265 truncated trailing bytes, `2` stdout write error.

## Commands

```bash
# Offline pin check, anti-cheating audit, and exact Fraction corpus oracle (portable, -O safe):
python3 -B -I kernel/heat_pde_io/verify_heat_pde_io.py --python-only
python3 -B -I -O kernel/heat_pde_io/verify_heat_pde_io.py --python-only

# Full dual-profile build, replay, benchmark, and 8 RattleTheorem negative controls (inside isolated Rattle checkout):
python3 -B -I kernel/heat_pde_io/verify_heat_pde_io.py /path/to/rattle --output /path/to/evidence --benchmark

# Live dual-ELF replay and unit tests (x86-64 Linux with AVX2):
OPENSCILANG_REPLAY_HEAT_PDE_IO=1 python3 -B -m unittest tests/test_heat_pde_io.py -v
```

## Trusted Computing Base (TCB) & Scope Caveats

- Formal guarantees hold modulo the Rattle compiler (`anthropics/rattle@3237c1496bb7566637d2bacf51c67d8c984d4e56`), AnTT proof checker, Linux x86-64 syscall semantics, and x86-64-v3 CPU execution (`avx2` + BMI1 `tzcnt` in both ELFs, BMI2 `mulx` in `heat_pde_io_o3.elf`; both binaries are static `ET_DYN` ELFs with zero `PT_INTERP` and zero libc). Upstream Apache-2.0 stdlib attribution notices ship in [evidence/rattle/heat-pde-io/NOTICE.txt](../../evidence/rattle/heat-pde-io/NOTICE.txt).
- Continuum PDE modeling assumptions (1D homogeneous rod, constant positive diffusivity, continuum limit of FTCS) lie outside the discrete fixed-point theorem; discretization error against the analytical sine solution is measured separately in [evidence/rattle/heat-pde-io/README.md](../../evidence/rattle/heat-pde-io/README.md).
- Drafted with AI assistance and verified directly via isolated Rattle/AnTT builds, 8 `RattleTheorem` negative controls, and dual-host (WSL2 + bare-metal Linux AVX2) execution.
