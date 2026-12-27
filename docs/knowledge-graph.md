# Composable Multi-Paper Scientific Knowledge Graph & Revision Engine

Strictly additive, zero-dependency implementation of composable multi-paper scientific knowledge graphs for OpenSciLang (`knowledge/schema.json`, `knowledge/graphs/*.json`, `tools/knowledge_graph.py`, `tests/test_knowledge_graph.py`).

---

## 1. Core Architectural Invariants (`knowledge/schema.json`)

1. **Explicit variables & historical-to-modern mappings**: Every variable carries `symbol`, `meaning`, `unit`, `historical_symbol`, and `modern_symbol`.
2. **Assumption provenance tracking**: Every assumption record is explicitly tagged with `provenance` in `{"stated_in_source", "derived", "introduced_in_modeling"}` and a non-empty `source_locator`.
3. **Strict separation of `cites` vs `depends_on`**:
   - `depends_on` encodes logical/modeling dependencies only (`relation` in `{"derives_from", "approximates", "requires_assumption", "measures_via", "transfers_structure_from"}`) and is verified acyclic (DAG).
   - `cites` encodes bibliographic references to primary sources (`target_kind: "source"`) or historical/contrast cross-references to other nodes (`target_kind: "node"`).
   - A node ID may never appear in both `depends_on` and `cites` on the same node, and `revise` strictly traverses `depends_on` edges only — ensuring bibliographic citations never trigger false invalidation.
4. **Live on-disk kernel/audit binding**: Every node with `status: "verified_in_rattle"` must carry a `rattle_link` (`path` under `kernel/` + explicit `symbols`), verified live on disk; all `repo_links` are verified to exist inside the repository without path traversal.
5. **Preserved disputes & failure records**: Failed domains, counterexamples, and open disputes remain first-class records instead of being silently dropped.

---

## 2. Seven Computable Multi-Paper Graphs (`knowledge/graphs/`)

| Graph | Nodes | `depends_on` | `cites` (source / node) | Verified Links (`rattle` / `repo`) | Core Scientific Structure |
|---|---:|---:|---:|---:|---|
| `pendulum.json` | `14` | `17` | `25 / 2` | `0 / 0` | Galileo (1638) -> Huygens (1673) -> Nelson & Olsson (1986) -> OpenStax §15.4: separates nonlinear EOM, small-angle `T0`, exact AGM elliptic period, `L_center = L_top + R` adapter, finite-sphere `L_eff = L_center + 2R^2/(5 L_center)`, and discrepancy ledger. |
| `oscillator_rlc_transfer.json` | `18` | `19` | `18 / 4` | `4 / 8` | Exact force-voltage isomorphism `(m, c, k, x, F) <-> (L, R, 1/C, q, V)` linked to merged `kernel/hooke`, `kernel/parallel`, `kernel/kirchhoff`, and pinned `kernel/` DC circuit, plus Coulomb dry-friction & Hookean yield-limit breakdown counterexamples. |
| `cross_kernel_composition.json` | `14` | `6` | `14 / 5` | `8 / 14` | Connects merged kernels & audits across 4 domains: Coulomb (1785) total torsion vs `289/288` micrometer-only trap; Newton (1701) cooling vs Stefan-Boltzmann $T^4$ vs 1D Heat FTCS; Einstein (1905) vs Galilean velocity (`pq <= 65`); ESR `x^x` & PySR halo DF symbolic-regression audits. |
| `gas_laws.json` | `12` | `12` | `17 / 2` | `1 / 6` | Boyle (1662) -> ideal gas law -> van der Waals (1873): the premises behind `PV = const`, linked to `kernel/boyle` and `contributions/boyle-source`, and the pressure at which a real gas departs from Boyle by 1%. |
| `cooling_laws.json` | `16` | `16` | `24 / 8` | `0 / 15` | Newton (1701) -> Dulong & Petit (1817) -> Stefan (1879) -> Lienhard (2024): which premises are needed to infer the ambient temperature, and which to infer the heat-transfer coefficient, from three readings. |
| `kepler_orbits.json` | `14` | `17` | `15 / 5` | `1 / 20` | Kepler (1619) -> Newton two-body (Prop. XV & LX) -> Gauss secular rings & `kernel/kepler`: separates shared-center, negligible-mass, isolated-two-body, and integer-box rounding premises, showing what survives each revision. |
| `dc_network_laws.json` | `18` | `21` | `27 / 11` | `3 / 43` | Ohm (1827/1841) -> Kirchhoff (1845) -> OpenStax §9.4/§10.2 -> `kernel/`, `kernel/parallel`, `kernel/kirchhoff`: separates steady KCL, electrostatic KVL, linear Ohmic conduction, `S = A / L` to terminal `Delta V = I R` calibration, equipotential vs two-rail busbars & Rayleigh-Carson reciprocity, and `u16`/tick quantization limits. |

---

## 3. Zero-Dependency CLI Operations (`tools/knowledge_graph.py`)

All subcommands use Python 3 standard library only, emit deterministic sorted JSON, produce byte-identical output under `python3 -B -I` and `python3 -B -I -O`, contain zero bare `assert` statements, and return exit code `64` on CLI usage errors.

```bash
# 1. Validate schema, DAG acyclicity, cites/depends_on separation, and live repo/Rattle links:
python3 -B -I tools/knowledge_graph.py validate --all

# 2. Compute exact minimal invalidated vs reusable closure (proving cites-only preservation):
python3 -B -I tools/knowledge_graph.py revise --graph pendulum --drop pendulum.assumption.small_angle
python3 -B -I tools/knowledge_graph.py revise --graph oscillator_rlc_transfer --drop osc.assumption.linear_viscous_damping
python3 -B -I tools/knowledge_graph.py revise --graph gas_laws --drop gas.assumption.dilute
python3 -B -I tools/knowledge_graph.py revise --graph cooling_laws --drop cooling.assumption.uniform_interior
python3 -B -I tools/knowledge_graph.py revise --graph kepler_orbits --drop kepler.assumption.isolated_two_body
python3 -B -I tools/knowledge_graph.py revise --graph dc_network_laws --drop dc.assumption.equipotential_busbars

# 3. "4th researcher" pendulum composer (enforces L_center = L_top + R, separates error budgets):
python3 -B -I tools/knowledge_graph.py query-pendulum --l-top 0.15 --bob-radius 0.05 --theta0-deg 45 --g 9.80665 --tol 0.01

# 4. Compare |Delta y| on the stated experimental grids:
python3 -B -I tools/knowledge_graph.py discriminate --list-pairs
python3 -B -I tools/knowledge_graph.py discriminate --pair oscillator_viscous_vs_dry_friction
```

### Verified Highlights

- **Assumption revision (`revise`)**:
  - Dropping `pendulum.assumption.small_angle` invalidates `4/14` nodes (`assumption.small_angle`, `approx.small_angle`, `formula.small_period`, `discrepancy.large_angle`) while preserving `10/14` nodes including `pendulum.eom`, `pendulum.formula.exact_agm`, `pendulum.correction.finite_sphere`, and `cites`-only `pendulum.bib.huygens_cycloid_note`.
  - Dropping `osc.assumption.linear_viscous_damping` (e.g. substituting Coulomb dry friction) invalidates `5/18` nodes (`linear_viscous_damping`, `mech.linear_ode`, `force_voltage_isomorphism`, `linear_superposition`, `constant_q_exponential_decay`) while preserving `13/18` nodes including Newton-II energy balance, Hooke spring & series compliance, all electrical RLC nodes, and `cites`-only `osc.counterexample.coulomb_dry_friction`.
- **Pendulum composition (`query-pendulum`)**:
  - The query requires each length divided by gravity to be in the normal finite floating-point range. Subnormal values can erase a physically significant difference in periods.
  - The query uses the same dependency closure as `revise`. When the point-mass premise fails, the finite-sphere correction supplies its own AGM formula at the effective length. The discrepancy node depends on the point-mass comparison and disappears with that comparison. At zero radius, the sphere adapter and its dependents are inapplicable regardless of tolerance.
  - A Rattle link checks the path and named symbols. The dynamic RLC loop is derived using the additional constitutive laws. Its link documents a resistive KVL premise.
  - At `L_top = 0.15 m, R = 0.05 m, theta0 = 45 deg, tol = 1%`: omitting `L_top + R` causes `13.3975%` error, omitting finite-sphere inertia causes `1.2270%` error (`+1.2423%` period increase), and omitting large-angle elliptic curvature causes `3.8437%` error (`+3.9973%` period increase) (combined exact period `0.944754 s` vs naive raw `0.777079 s`, `-17.75%`); AGM matches the 12-term Legendre series to `2.92e-12`.
- **Experiment design (`discriminate`)**:
  - Optima are over the returned grids. A smaller step may yield a better setting. The sigma values bound the standard uncertainty of the final contrast. To infer per-reading precision, propagate the uncertainties and covariances of the individual readings.
  - The oscillator uses a clipped sliding-amplitude envelope. Actual sticking requires a static friction model.
  - `pendulum_small_vs_exact`: peaks at `60 deg` (`|Delta T| = 0.1468 s`, `6.82%`).
  - `pendulum_point_vs_sphere`: peaks at `R/L_center = 0.25` (`L_eff/L_center = 1.025`, `|Delta T| = 0.0111 s`, `1.23%`).
  - `cooling_newton_vs_stefan_boltzmann`: peaks at `1000 C` (`29.15x` radiative ratio, `302.50 K` backward geometric error).
  - `coulomb_r2_vs_r1_vs_r3`: peaks at `d1 = 36 deg, d2 = 9 deg` (`ratio = 4.0`, `0.94% <= 1%` dipole image residual, `75%` worst-case separation from `1/r`).
  - `oscillator_viscous_vs_dry_friction`: zero separation at `n = 1` by calibration, peaking strictly at the clipped-envelope cutoff `n* = 10` (`A_dry = 0` vs `A_visc = 0.3487 m`).

### Example: when does Boyle's `PV = const` fail?

`gas_laws.json` lists four premises for Boyle's law: constant temperature (Boyle 1662 p. 61), a sealed amount of air (p. 66), absolute pressure `D = B + C` (p. 60) and a dilute gas. Dropping `gas.assumption.dilute` invalidates `3/12` nodes: the premise, the ideal gas law and Boyle's law. The 1/80 check on Boyle's table in `kernel/boyle` stays reusable, and so does van der Waals's equation, which only cites the ideal gas law. `tests/test_gas_laws_graph.py` checks the closures and the numbers below.

At 0 C, the gas root of the van der Waals equation puts the 1% departure of `PV` from its low-pressure value at `9.99 atm` for N2 and `1.89 atm` for CO2 (OpenStax Chemistry 2e, Table 9.3). Van der Waals's own constants (1873, pp. 67-69, pressures in metres of mercury) give `9.64 m` (`12.7 atm`) for air and `1.19 m` for CO2. Hydrogen reaches `+1%` at `14.48 m`, since its `PV` rises with pressure. Over Boyle's range, 29 1/8 to 117 9/16 inches of mercury, the model lowers `PV` by `0.24%` for air and `0.30%` for N2. Boyle's table, read with its printed `D` column, instead rises by up to `1.23%` and ends `0.91%` higher, so non-ideality does not explain his residuals. CO2 would fall by `1.6%` to `1.9%`, outside the kernel's 1/80 bound.

These numbers come from the model, not from measurements. Van der Waals says his air constants overstate the compressibility (p. 67). Boyle did not record the temperature.

### Example: which cooling inference survives?

Three equally spaced readings give an ambient temperature, `Ta = (T0 T2 - T1^2) / (T0 + T2 - 2 T1)`, and a decay rate that is usually turned into a heat-transfer coefficient `h`. `cooling_laws.json` keeps the premises of the two inferences apart. Each row is one `revise` call, and `tests/test_cooling_graph.py` checks the closures and the numbers.

| Dropped `cooling.assumption.*` | Ambient | `h` | Numerical check |
|---|---|---|---|
| `uniform_interior` | kept | lost | Slab with `Bi = 2`, late readings: ambient `20.00 C` (true `20 C`), but `h` is `0.580` of the true value |
| `constant_coefficient` | lost | lost | Dulong and Petit's vacuum law, enclosure at `0 C`, readings 10 minutes apart: inferred ambient `73.5 C` from an excess of 240 degrees, `1.05 C` from 20 degrees |
| `single_mode` | lost | lost | The same slab read too early (`Fo = 0.1, 0.35, 0.6`): inferred ambient `-262.1 C` |
| `fixed_ambient` | lost | lost | See entry 3B of the [linked contribution](../contributions/cooling-attack/identifiability-quantization-and-kernel-audit.json) |

The 1817 and 1879 radiation laws stay reusable in every row, because they contradict Newton's premise and do not depend on it. The linear radiation formula also falls with `fixed_ambient`, because its coefficient scales as `Ta^3`. The 1817 vacuum table fits both laws, so it cannot choose between them.

Dependencies are joint requirements. The engine cannot express "either forced flow or a small excess justifies a constant `h`". Dropping `small_excess` alone therefore removes only the linear radiation formula. If radiation matters and the excess is large, drop `constant_coefficient`. The numerical checks use the published laws without noise. They are not new measurements.

A good one-term fit does not certify the inferred ambient, which depends on the second difference of the readings. For a slab at `Bi = 0.1` read at `Fo = 0.50, 0.55, 0.60`, the formula returns `-580.1 C` without any noise. Readings at `Fo = 1, 1.5, 2` return `19.97 C`.

### Example: which premises does Kepler's `T^2 / a^3 = const` need?

`kepler_orbits.json` separates four premises behind Kepler's harmonic third law — a shared central body, negligible orbiting mass (`m << M`), isolated Newtonian two-body attraction, and bound elliptical orbits — plus the `u64` integer-box rounding assumption on `kernel/kepler` (`T <= 3300, a <= 1900`, tolerance `1/200`). `tests/test_kepler_orbits_graph.py` verifies every revision closure and quantitative check:

- Dropping `kepler.assumption.negligible_orbiting_mass` (or `same_central_body`) invalidates `4/14` nodes (`harmonic_ratio`, `box_rounding_verdict`, `principia_phenomenon_iv`, and the premise itself), while keeping `newton_two_body`, `newton_mass_correction`, `gauss_secular_rings`, and the cited Rattle kernel `integer_rattle_kernel` reusable.
- Dropping `kepler.assumption.isolated_two_body` invalidates `7/14` nodes (the bare two-body branch and its comparison), while leaving `gauss_secular_rings` reusable: adding the interior circular rings of Jupiter (`954.8 ppm`) and Saturn (`285.9 ppm`) shifts Neptune's predicted `T^2 / a^3` from `-13.7 ppm` (bare two-body) to `-1369.8 ppm`, cutting the JPL Table 2a residual (`-1240.7 ppm`) by `9.5x` to `+129.1 ppm`, and matching the Earth-Moon barycenter (`+34.0` vs. `+34.3 ppm`) within `0.3 ppm`.
- Dropping `kepler.assumption.negligible_input_rounding` invalidates only `box_rounding_verdict` (`2/14` nodes): scaling real JPL Table 1 pairs into `(3300, 1900)` causes `9/28` false rejections (and rejects an exact Keplerian pair at axis ratio `3.7662`, rounding the inner orbit to `(452, 504)`), without impugning the proved integer arithmetic in `kernel/kepler`.

### Example: which DC circuit and parallel-busbar laws survive?

`dc_network_laws.json` separates five orthogonal premises — steady nodal charge conservation (`d(rho)/dt = 0`, no intermediate shunt), electrostatic loop closure (`dPhi_B/dt = 0`), isothermal linear Ohmic elements, equipotential connecting rails (`R_bus = 0`), and unbounded exact arithmetic — plus the historical-to-modern passive-element adapter (`whole_circuit_to_element`) from Ohm's whole-circuit `S = A / (L_int + L_ext)` (`+20%` external terminal overestimate when `A = 3/2, L_int = 1/2, L_ext = 5/2`). `tests/test_dc_network_laws_graph.py` verifies all six revision closures and exact `Fraction` checks:

- Dropping `dc.assumption.steady_charge_conservation` (`8/18` invalidated) keeps electrostatic `kvl_loop`, whereas dropping `dc.assumption.electrostatic_loop_closure` (`8/18` invalidated) keeps topological `kcl_node` and `cites`-only `inductive_faraday_loop` (a `1 Wb/s` solenoid inside `100 + 900 Ohm` makes two ideal open-circuit voltmeters on the same nodes read `+1/10 V` and `-9/10 V`, and two `10 MOhm` voltmeters read `+100009/1000018 V` and `-900009/1000018 V`, with `V_1 - V_2 = 1 V` in both cases; `-10/327 V` in Loop 1 of unbalanced `w = (10, 21, 15, 30, 5) Ohm` spoofs `I_5 = 0`). Dropping `dc.assumption.linear_ohmic_elements` (`7/18` invalidated) preserves **both** `kcl_node` and `kvl_loop`, while dropping `dc.adapter.whole_circuit_to_element` (`6/18` invalidated) additionally preserves `wheatstone_bridge_balance` (`w_1 / w_2 = w_3 / w_4` cancels battery droop `I_b r_b` and unit scale; flipping the Loop-2 galvanometer sign on `w_2 = 21` at `E = 2 V, r_b = 1 Ohm` creates the `-30/3203 V` false residual).
- Dropping `dc.assumption.equipotential_busbars` invalidates only ideal two-terminal parallel reduction and its `u16` approximation (`3/18` nodes), while keeping `kcl_node`, `kvl_loop`, `series_sum`, `wheatstone_bridge_balance`, `two_rail_busbar_network`, `rayleigh_carson_reciprocity`, and all three cited Rattle kernels (`kernel/`, `kernel/parallel`, `kernel/kirchhoff`). For positive branches `R_1 = 3 Ohm, R_2 = 6 Ohm` (`R_p = 2 Ohm`) with `r = 1/2 Ohm` rails (`D = 10 Ohm`), driving-point resistance splits into `21/10 Ohm` (near end `A1,B1`), `12/5 Ohm` (far end `A2,B2`), and `91/40 Ohm` (diagonal `A1,B2`) with current ratios `7/3` vs `13/7`, while four-terminal transfer stays strictly reciprocal (`9/5 Ohm` ladder, `71/40 Ohm` diagonal, `Z_trans < R_p < R_in(A1,B1)` under near-end drive with open far port `I_port2 = 0` for `R_1, R_2, r > 0`, collapsing to `0 = 0 = 0` at single short `R_1 = 0, R_2 = 1, r = 1` and to `2 Ohm` at `r = 0`; Issue #20 `3, 5, 1 Ohm` gives inputs `21/10, 5/2, 12/5 Ohm` and reciprocal transfers `3/2` and `7/5 Ohm`).
- Dropping `dc.assumption.unbounded_exact_arithmetic` invalidates only `quantized_u16_parallel` (`2/18` nodes) — where fixed-width `u16` wraparound on `[1, 65535]^2` destroys the correctness guarantee (turning `(256, 256)` and `(1000, 8192)` into `0`, `(32768, 32769)` with product `1,073,774,592 > 65535` into `32768 / 1 = 32768 Ohm >= min(R_1, R_2)`, `(363, 65174)` into `65202 Ohm > max(R_1, R_2)`, and `32,768` pairs into zero divisors, even though exactly 3 unordered double-wrapped `u16` pairs `(810, 64800) -> 800 Ohm`, `(1599, 63960) -> 1560 Ohm`, and `(21846, 43692) -> 14564 Ohm` accidentally match exact `R_p < min(R_1, R_2)`), and `S = 65536` floored conductance ticks (`10` of `14` boundary pairs with `R_2 > 65535`) give `g_2 = 0` whenever `R_2 > S` (`(1000, 65537) -> 1008 Ohm > 1000 Ohm`, collapsing `(65536, 65537..65550)` to `65536 Ohm`) — without touching the widened/rational Rattle contracts (`255 * (255 + 255) = 130,050 V` in `kernel/`, and `kernel/parallel`'s 3-domain `ParallelRatPair`: `(0, 0)` excluded, single short `0`, positive `1/req = 1/r1 + 1/r2` with `req < min(r1, r2)`).

---

## 4. Scope, Limitations, & AI-Assistance Disclosure

- **Scope & Limitations**: `tools/knowledge_graph.py` performs deterministic structural graph validation, exact transitive closure over `depends_on`, IEEE-754 double-precision AGM/RK4 physics calculations, and live existence/symbol checks on repository `.antt` files. It does not invoke the Rattle/AnTT theorem prover (`rattle_build_executed: false`) and does not model unmodeled environmental residuals in the pendulum solver (buoyancy, air drag, wire mass/stretch, pivot compliance are flagged qualitatively).
- **Follow-up review**. OpenAI Codex assisted with the dependency, units and evidence corrections and added regression tests.
- **AI-Assistance Disclosure**: Schema, graphs, CLI engine, tests, and documentation were authored with AI assistance and verified mechanically via `tests/test_knowledge_graph.py` and full repository test suites.
