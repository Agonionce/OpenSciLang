# Rattle kernel · Stage 2: 1D Homogeneous Rod Heat Diffusion (FTCS)

**Status: Rattle/AnTT library build (`openscilang_heat`, `proved = True`, zero axioms) PASSED on pinned `anthropics/rattle@3237c1496bb7566637d2bacf51c67d8c984d4e56`, and all 4 paired semantic negative-control mutants exited 1 in `RattleTheorem` on their exact expected proof obligations (`status = review_required`, exit code `2`).** Full receipts, control report, mutated sources, and sanitized diagnostics are recorded in [`evidence/rattle/heat-stage2/`](../../evidence/rattle/heat-stage2/README.md) (compiler SHA-256 `f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0`, Bazel `9.3.1`, matching upstream's `20261219T083506Z` clean source bootstrap). All parameter-grid CFL checks (5,229 triples), extreme-corner stencil evaluations (15,680 cases), analytical sine-mode convergence runs (using binary64 `math.sin`/`math.exp` for analytical PDE values and exact `fractions.Fraction` for discrete FTCS evolution and fixed-point/`f64` rounding comparisons), unstable CFL blow-up witness, and 4 semantic negative-control mutants are also independently verified in Python (`python3 kernel/heat/negative_control_heat.py --python-only`, with explicit runtime checks active even under `python3 -O`). Independent clean-host reproduction and human inspection of the saved diagnostics remain welcome.

This subpackage implements Stage 2 of [`docs/flagship.md`](../../docs/flagship.md) independently of Stage 1 (`kernel/velocity/`) and without modifying any of the five pinned DC-circuit files in [`kernel/`](../).

## Scope & mathematical problem

- **Continuous PDE** (1D homogeneous rod, constant thermal diffusivity $\alpha > 0$, length $L > 0$, time horizon $T > 0$):
  $$\frac{\partial u}{\partial t} = \alpha \frac{\partial^2 u}{\partial x^2}, \qquad x \in [0, L],\ t \in [0, T],$$
  with homogeneous Dirichlet boundary conditions $u(0, t) = u(L, t) = 0$.
- **Analytical benchmark** (fundamental Dirichlet sine mode, $L = 1$, $\alpha = 1$, $u(x, 0) = U_0 \sin(\pi x)$):
  $$u_{\text{exact}}(x, t) = U_0 e^{-\alpha (\pi / L)^2 t} \sin\!\left(\frac{\pi x}{L}\right).$$
- **Discrete explicit FTCS scheme** on a uniform spatial mesh $x_j = j \Delta x$ ($\Delta x = L / N > 0$) and time step $\Delta t$:
  $$r = \frac{\alpha \Delta t}{\Delta x^2} \in \mathbb{Q}, \qquad u_j^{n+1} = r u_{j-1}^n + (1 - 2 r) u_j^n + r u_{j+1}^n \quad (1 \le j \le N - 1), \qquad u_0^{n+1} = u_N^{n+1} = 0.$$
  For Dirichlet eigenmode $k \in \{1, \dots, N - 1\}$, $s_k = \sin^2(k \pi / (2 N)) \in [0, 1]$, the exact discrete amplification factor is $g(r, s_k) = 1 - 4 r s_k$.
- **Input encoding & caller assumptions**:
  - `alpha`, `dt` in `u8` (non-negative) and `dx` in `u8` (required `dx > 0`) encode integer diffusivity/mesh parameters whose exact rational Fourier number is $r = (\alpha \cdot \Delta t) / (\Delta x^2)$. The algebraic kernel accepts degenerate `alpha == 0` or `dt == 0` ($r = 0$, exact identity update $u_{\text{next}} = u_{\text{center}}$); strictly positive physical diffusivity $\alpha > 0$ and time step $\Delta t > 0$ are caller assumptions.
  - `u_left`, `u_center`, `u_right` in `u16` encode non-negative fixed-point nodal temperatures scaled by a caller-chosen factor $S$ (e.g. $S = 10{,}000$).
  - Out-of-domain or unstable parameters (`dx == 0` or $r > 1/2$) are rejected explicitly (`false` / `None`).
  - Physical applicability (1D homogeneity, strictly positive constant diffusivity and time step, validity of homogeneous Dirichlet boundaries, non-negative temperature shift, and continuum modeling error) is a caller assumption.

## Anti-cheating specification & proof architecture

1. **[`specs/Lib.antt`](specs/Lib.antt)** states the continuous/rational FTCS definitions directly in `native.Rat.ℚ` without smuggling integer shortcuts into `CflStableRat`:
   - `fourier_rat alpha dt dx = (alpha * dt) // (dx * dx)`
   - `CflStableRat alpha dt dx = (0 < dx) × (fourier_rat alpha dt dx ≤ℚ (1 // 2))` (kept `unfoldable` so `default_tactic` matches on the head symbol cleanly)
   - `ftcs_step_rat alpha dt dx ul uc ur = r *ℚ nat ul +ℚ (𝟙 -ℚ nat 2 *ℚ r) *ℚ nat uc +ℚ r *ℚ nat ur`
   - `HalfUlpClose exact rounded = abs (exact -ℚ nat rounded) ≤ℚ (1 // 2)`
   - `mode_amp_rat r s = 𝟙 -ℚ nat 4 *ℚ r *ℚ s`
   - Plus cleared-denominator natural-number definitions (`CflStableNat`, `ftcs_den`, `ftcs_num`, `ftcs_round_step`).
2. **[`proofs/Lib.antt`](proofs/Lib.antt)** proves the following without axioms (verified by `anthropics/rattle@3237c149` in [`evidence/rattle/heat-stage2/`](../../evidence/rattle/heat-stage2/README.md)):
   - **Pillar 1 (CFL equivalence)**: `cfl_rat_iff_nat` proves `CflStableRat alpha dt dx ↔ CflStableNat alpha dt dx` ($dx > 0 \land 2 \alpha \Delta t \le dx^2$).
   - **Pillar 2 (Exact stencil & discrete max/min principle)**: `ftcs_step_rat_eq_frac` proves `ftcs_step_rat ≡ ftcs_num // ftcs_den`; `ftcs_num_le_max`, `ftcs_num_ge_min`, `ftcs_rat_bounds` prove the discrete minimum/maximum principle in both $\mathbb{N}$ and $\mathbb{Q}$; `ftcs_step_symm` proves spatial symmetry; `ftcs_preserves_const` proves uniform-rod equilibrium preservation.
   - **Pillar 3 (Rounding accuracy & integer bounds)**: `round_half_ulp` and `ftcs_round_half_ulp` / `ftcs_round_half_ulp_rat` prove nearest-integer (ties up) rounding satisfies `HalfUlpClose` ($\le 1/2$ ULP in $\mathbb{Q}$); `ftcs_round_preserves_bounds`, `ftcs_round_min_max`, and `ftcs_round_u16_bound` prove the rounded integer step still obeys the discrete min/max principle and fits `u16`.
   - **Pillar 4 (Von Neumann stability, Nyquist blow-up, two-trajectory single-stencil contraction, & conditional accumulation)**:
     - `von_neumann_stable`: for all $0 \le r \le 1/2$ and $0 \le s \le 1$, $|1 - 4 r s| \le 1$.
     - `cfl_violation_amplifies`: for **every** $r > 1/2$, the continuous/large-$N$ Nyquist limit ($s = 1$) strictly amplifies: $|1 - 4 r| > 1$. (On a finite $N$-interval Dirichlet mesh, the highest discrete eigenmode has $s_{\max} = \sin^2((N - 1)\pi / (2 N)) = \cos^2(\pi / (2 N)) < 1$, so small-$N$ grids can still decay slightly above $r = 1/2$, e.g. $N = 2, r = 3/4 \implies g = -1/2$; $s_{\max} \to 1$ as $N \to \infty$.)
     - `ftcs_stencil_nonexpansive`: two-trajectory single-stencil $L_\infty$ contraction under $0 \le r \le 1/2$ ($\max(|u_l - v_l|, |u_c - v_c|, |u_r - v_r|) \le \varepsilon \implies |\text{FTCS}(u) - \text{FTCS}(v)| \le \varepsilon$).
     - `ftcs_round_step_err_step`: combines `ftcs_stencil_nonexpansive`, `ftcs_round_half_ulp_rat`, and `error_triangle_bound` to prove that one rounded interior step increases pointwise error by at most $1/2$ grid unit ($\le \varepsilon + 1/2$).
     - `error_triangle_bound` and `multistep_round_accum` / `multistep_half_ulp_bound`: generic 3-rational triangle inequality and conditional $M$-step induction ($e(0) \le 0 \land \forall n,\ e(n + 1) \le e(n) + 1/2 \implies e(M) \le M / 2$). Because `src/lib.rt` is a stateless single-node kernel rather than a mutable whole-grid time-marching loop, linking nodewise `ftcs_round_step_err_step` across an array time loop is verified in the Python benchmark and remains a caller/loop-level obligation.
   - **Overflow safety & non-vacuity**: `u8_mul_bound`, `u16_weight_mul_bound`, `weighted_pair_bound`, `weighted_triple_bound`, `weighted_round_num_bound`, and direct parameter-indexed `ftcs_pair_u32_bound` / `ftcs_num_u32_bound` / `ftcs_round_num_u32_bound` prove the worst-case biased numerator matches the exact attainable maximum `65025 * 65535 + 32512 = 4,261,445,887 < 2^32`; explicit witness lemmas target pass at `(1, 2, 2)` ($r = 1/2$) and `(1, 1, 2)` ($r = 1/4$) and fail at `(3, 1, 2)` ($r = 3/4$) and `(0, 0, 0)` ($dx = 0$).
3. **[`src/lib.rt`](src/lib.rt)** implements three `#[total]` functions with biconditional / exhaustive postconditions:
   - `cfl_stable(alpha: u8, dt: u8, dx: u8) -> bool` (`ensures { (result ≡ true) ↔ specs.CflStableRat alpha dt dx }` and `ensures cleared`)
   - `ftcs_interior_step(alpha, dt, dx, u_left, u_center, u_right) -> Option<u16>` linking `Some next` to `CflStableRat`, `HalfUlpClose`, `ftcs_round_step`, and discrete `[min, max]` preservation, and `None` to `¬ CflStableRat`
   - `step_dirichlet_node(is_boundary, alpha, dt, dx, u_left, u_center, u_right) -> Option<u16>` rejecting unstable parameters globally and enforcing `next ≡ 0` on Dirichlet boundary nodes.

## Analytical sine-mode benchmark & explicit error separation

Running `python3 kernel/heat/negative_control_heat.py --python-only` evaluates the fundamental sine mode $u(x, 0) = \sin(\pi x)$ on $L = 1$, $\alpha = 1$, $t \approx 0.05$, scale $S = 10{,}000$, separating three distinct error sources:

1. **Discretization error** $E_{\text{disc}} = \max_j |u_{\text{FTCS,exact}}(x_j, t_M) - u_{\text{exact}}(x_j, t_M)|$: scales cleanly as $O(\Delta x^2)$ ($\approx 4\times$ reduction per grid doubling: $4.0658\times$ and $3.9966\times$ at $r = 1/4$; $3.9437\times$ and $4.0658\times$ at $r = 1/2$).
2. **Fixed-point rounding error** (`u16` kernel, $S = 10{,}000$) vs. exact rational FTCS from the quantized initial condition: strictly satisfies the proved bound $M / (2 S)$ on every grid (and $(M + 1) / (2 S)$ including initial quantization).
3. **IEEE-754 binary64 (`f64`) rounding error** vs. exact rational FTCS from identical binary64 initial values: strictly satisfies the deterministic Higham bound $((1 + \gamma_3)^M - 1) U_0$ where $u_{\text{mach}} = 2^{-53}$, $\gamma_3 = 3 u_{\text{mach}} / (1 - 3 u_{\text{mach}}) \approx 3.331 \times 10^{-16}$, and exact dyadic $r \in \{1/4, 1/2\}$ have zero coefficient representation error.

| $r$ | $N$ | Steps $M$ | $t_{\text{final}}$ | Discretization err | Fixed-pt round err (bound $M / 2S$) | Fixed-pt total err | `f64` round err (bound) | `f64` total err |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `1/4` | 8 | 13 | 0.05078 | `1.968e-3` | `2.531e-4` (`6.50e-4`) | `1.709e-3` | `6.72e-17` (`4.33e-15`) | `1.968e-3` |
| `1/4` | 16 | 51 | 0.04980 | `4.840e-4` | `6.961e-4` (`2.55e-3`) | `2.710e-4` | `1.04e-16` (`1.70e-14`) | `4.840e-4` |
| `1/4` | 32 | 205 | 0.05005 | `1.211e-4` | `3.714e-3` (`1.025e-2`) | `3.596e-3` | `2.61e-16` (`6.83e-14`) | `1.211e-4` |
| `1/2` | 8 | 6 | 0.04688 | `7.761e-3` | `1.625e-4` (`3.00e-4`) | `7.721e-3` | `5.20e-17` (`2.00e-15`) | `7.761e-3` |
| `1/2` | 16 | 26 | 0.05078 | `1.968e-3` | `5.448e-4` (`1.30e-3`) | `1.509e-3` | `7.89e-17` (`8.66e-15`) | `1.968e-3` |
| `1/2` | 32 | 102 | 0.04980 | `4.840e-4` | `2.040e-3` (`5.10e-3`) | `1.585e-3` | `3.26e-16` (`3.40e-14`) | `4.840e-4` |

**Fixed-point precision limitations (disclosed explicitly):**
1. *Mesh-refinement accumulation trade-off:* On fixed `u16` scale $S = 10{,}000$, refining the spatial mesh $N$ reduces discretization error as $O(N^{-2})$ while increasing explicit step count $M \propto N^2$, causing fixed-point rounding accumulation $O(N^2 / S)$ to overtake spatial discretization error by $N = 32$ (`3.714e-3` rounding vs. `1.211e-4` discretization at $r = 1/4$). High-resolution explicit integration therefore requires wider fixed-point scale ($S \gg N^2$) or floating-point arithmetic (`f64` keeps rounding error at `2.61e-16`).
2. *Ties-up quantization stagnation:* Nearest-integer rounding with ties rounded upward (`(num + dx^2 / 2) / dx^2`) can freeze small amplitudes instead of decaying them to zero — for example, at $r = 1/4$ (`alpha = 1, dt = 1, dx = 2`), a single-unit interior peak `(u_left, u_center, u_right) = (0, 1, 0)` has exact rational update `1/2`, which rounds back to `1` indefinitely (still satisfying $\le 1/2$ ULP per step).

**Unstable CFL blow-up witness:** For `alpha = 3, dt = 1, dx = 2` ($r = 3/4 > 1/2$) on $N = 8$, mode $k = 7$ has discrete amplification factor $g(3/4, \sin^2(7\pi/16)) = -1.885819$; 12 exact rational FTCS steps amplify $\|u\|_\infty$ by **$2023.023\times$**, whereas `cfl_stable(3, 1, 2)` returns `false` and `ftcs_interior_step` returns `None`.

## Trust base audit (`anthropics/rattle@3237c149`)

Static inspection of the pinned upstream checkout confirms:
- Zero `axiom` declarations in `BUILD.bazel`, `specs/Lib.antt`, `proofs/Lib.antt`, `antt/lib/`, or `rattle/library/core/specs/`.
- `std.Univalence` is constructively proved via Cartesian cubical V-types, not postulated.
- Unsigned Rattle integer types (`u8`, `u16`, `u32`) are modeled as mathematical natural numbers `Prim.Native.Nat.ℕ` with range bounds; arithmetic, division, and narrowing `as u16` casts generate explicit proof obligations (`overflow_*`, `underflow_*`, `nonzero_div`, `cast`).
- Per upstream [`rattle/docs/THREAT_MODEL.md`](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL.md) and [`THREAT_MODEL_DETAILS.md`](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL_DETAILS.md), the trusted computing base is **not** limited to the AnTT kernel; it includes (non-exhaustively): AnTT's kernel, elaborator, cache, and native `nat` evaluator contract; Rattle's unverified front end (source-to-MIR lowering and contract parsing); MIR semantics, program-logic definitions, theorem statements, and standard-library contracts (`//bazel:checked_logic`); the driver, bootstrapped `rattle` executable, and linked AnTT/musl libraries; and Bazel build rules, caches, and SHA-256 (plus x86-64/Linux machine-model assumptions for whole-program executables). A library build alone also skips whole-program verdict checks.

## Paired negative controls

Run the Python exact-`Fraction` oracle, analytical sine-mode benchmark, and SHA-256 pin check (no Rattle checkout required):

```sh
python3 kernel/heat/negative_control_heat.py --python-only
```

With a clean bootstrapped `anthropics/rattle@3237c1496bb7566637d2bacf51c67d8c984d4e56` checkout on x86-64 Linux with AVX2:

```sh
python3 kernel/heat/verify_heat.py ../rattle
python3 kernel/heat/negative_control_heat.py ../rattle --output ../heat-control-run
```

Four targeted semantic mutants of `src/lib.rt` (each modifying 1–2 lines, compiling cleanly through MIR, and failing in `RattleTheorem` on its target obligation as recorded in [`evidence/rattle/heat-stage2/`](../../evidence/rattle/heat-stage2/README.md)) run against unchanged `specs/Lib.antt` and `proofs/Lib.antt`:

| Mutant | Mutation in `src/lib.rt` | Exact-oracle witness / divergence | Expected Rattle obligation |
| --- | --- | --- | --- |
| `relax_cfl` | `2u32 * r_num <= r_den` → `r_num <= r_den` | 746 false positives on 5,229-triple grid (e.g. `(3, 1, 2)`, $r = 3/4$) | `cfl_stable` return goal |
| `allow_zero_dx` | `if dx == 0 {` → `if dx == 0 && (alpha != 0 \|\| dt != 0) {` | 1 false positive at `(0, 0, 0)` (zero spacing, $0/0$) | `cfl_stable` return goal at `(0, 0, 0)` |
| `stencil_wrong_neighbor` | `r_num * (u_right as u32)` → `r_num * (u_left as u32)` | `(1, 1, 2, 0, 0, 100)` gives `0` instead of `25` | `ftcs_interior_step` return goal (`HalfUlpClose` & `ftcs_round_step`) |
| `break_dirichlet_bc` | `Some(0)` → `Some(u_center)` | Boundary node with `u_center = 100` returns `Some(100)` instead of `Some(0)` | `step_dirichlet_node` return goal (`cond is_boundary (next ≡ 0) ...`) |

Exit code summary: `0` for `--python-only` oracle & pin check; `2` (`review_required`) when the positive baseline passes and all 4 mutants exit nonzero; `3` (`review_required_subset`) for an explicit `--mutants` subset run; `1` for baseline/setup failure or `unexpected_mutant_success`; `64` (`EX_USAGE`) for CLI argument errors (never colliding with `2`/`3`). For exit `2` or `3`, an independent human reviewer must inspect the saved `.stderr` logs and `report.json` to confirm each failure is the expected proof obligation rather than a syntax, sandbox, or toolchain error.

## AI-assistance disclosure

This Stage 2 kernel subpackage (`kernel/heat/`), its AnTT specifications and proofs, its negative-control tooling, its analytical sine-mode benchmark, and its unit tests were drafted with AI assistance (Gemini) and verified against an exact Python `Fraction` oracle and a real clean-source-bootstrapped `anthropics/rattle@3237c1496bb7566637d2bacf51c67d8c984d4e56` compiler build (`evidence/rattle/heat-stage2/`). Independent human review of the recorded `review_required` diagnostics and clean-host reproduction remain essential.
