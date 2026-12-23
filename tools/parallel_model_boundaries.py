"""Check the resistor exercise in Issue #20 and three limits of the ideal rule.

The nodal solver injects a known current and checks both directions of each
loaded four-terminal measurement on the same two-rail network. The arithmetic
checks distinguish product wrap, sum wrap and truncation of conductance.
Python 3.11+ standard library only. No Rattle or AnTT build is run.
"""

from __future__ import annotations

import argparse
from collections.abc import Iterable
from dataclasses import dataclass
from fractions import Fraction
from itertools import product
import json
import sys
from typing import Any


# Only the report combines nested records with display strings and numbers.
Record = dict[str, Any]
NEAR, FAR = ("A1", "B1"), ("A2", "B2")
DIAGONAL, CROSS = ("A1", "B2"), ("A2", "B1")
U16_MOD = 1 << 16
U16_MAX = U16_MOD - 1


def require(condition: bool, message: str) -> None:
    """Explicit invariant check preserved under `python3 -O`."""
    if not condition:
        raise ValueError(message)


def frac_record(value: Fraction) -> Record:
    """Serialize an exact Fraction with numerator, denominator, text, and float preview."""
    return {
        "num": value.numerator,
        "den": value.denominator,
        "exact": str(value),
        "approx": round(float(value), 6),
    }


def solve_linear_fraction(matrix: list[list[Fraction]], rhs: list[Fraction]) -> list[Fraction]:
    """Solve `A x = b` exactly over Q using Gaussian elimination with pivoting."""
    n = len(rhs)
    require(all(len(row) == n for row in matrix), "matrix must be square")
    aug = [row + [value] for row, value in zip(matrix, rhs, strict=True)]

    for col in range(n):
        pivot = max(range(col, n), key=lambda row: abs(aug[row][col]))
        require(aug[pivot][col] != 0, "singular nodal conductance matrix")
        aug[col], aug[pivot] = aug[pivot], aug[col]
        pivot_val = aug[col][col]
        aug[col] = [entry / pivot_val for entry in aug[col]]
        for row in range(n):
            if row == col or aug[row][col] == 0:
                continue
            factor = aug[row][col]
            aug[row] = [aug[row][k] - factor * aug[col][k] for k in range(n + 1)]

    solution = [aug[i][n] for i in range(n)]
    for i in range(n):
        residual = sum(matrix[i][j] * solution[j] for j in range(n)) - rhs[i]
        require(residual == 0, f"nonzero linear residual at row {i}: {residual}")
    return solution


def _union_find_collapse(nodes: tuple[str, ...], zero_edges: list[tuple[str, str]]) -> dict[str, str]:
    parent = {node: node for node in nodes}

    def find(node: str) -> str:
        while parent[node] != node:
            parent[node] = parent[parent[node]]
            node = parent[node]
        return node

    for u, v in zero_edges:
        ru, rv = find(u), find(v)
        if ru != rv:
            # Deterministic canonical representative in original node order.
            if nodes.index(ru) <= nodes.index(rv):
                parent[rv] = ru
            else:
                parent[ru] = rv
    return {node: find(node) for node in nodes}


@dataclass(frozen=True)
class NodalSolution:
    potentials: dict[str, Fraction]
    edge_currents: dict[str, Fraction]
    i_src: Fraction
    v_src: Fraction
    power_in: Fraction
    max_kcl_residual: Fraction
    power_residual: Fraction
    kcl_nodes_checked: int

    def voltage(self, pos: str, neg: str) -> Fraction:
        return self.potentials[pos] - self.potentials[neg]

    def transfer(self, pos: str, neg: str) -> Fraction:
        """Loaded four-terminal transresistance with zero meter current."""
        return self.voltage(pos, neg) / self.i_src

    @property
    def driving_point(self) -> Fraction:
        return self.v_src / self.i_src


def solve_nodal_kcl(
    nodes: tuple[str, ...],
    edges: list[tuple[str, str, str, Fraction]],
    src_pos: str,
    src_neg: str,
    i_src: Fraction,
) -> NodalSolution:
    """Inject +I and -I at distinct nodes, grounding the negative terminal.

    Zero-ohm rails join nodes before the solve. Check KCL again from the
    individual edge currents, including at ground, and sum all Joule losses.
    """
    require(src_pos in nodes and src_neg in nodes, "unknown source terminal")
    require(i_src > 0, "source current must be positive")
    zero_edges = []
    pos_edges = []
    for name, u, v, r in edges:
        require(u in nodes and v in nodes, f"unknown terminal in edge {name}")
        require(r >= 0, f"negative resistance in edge {name}")
        if r == 0:
            zero_edges.append((u, v))
        else:
            pos_edges.append((name, u, v, r))

    rep = _union_find_collapse(nodes, zero_edges)
    supply, ground = rep[src_pos], rep[src_neg]
    require(supply != ground, "drive requires distinct nodes after collapsing shorts")
    injected = dict.fromkeys(rep.values(), Fraction(0))
    injected[supply], injected[ground] = i_src, -i_src
    free = [node for node in injected if node != ground]
    idx = {node: i for i, node in enumerate(free)}
    matrix = [[Fraction(0) for _ in free] for _ in free]
    for _, u, v, r in pos_edges:
        conductance = Fraction(1, r)
        for a, b in ((rep[u], rep[v]), (rep[v], rep[u])):
            if a != ground:
                matrix[idx[a]][idx[a]] += conductance
                if b != ground:
                    matrix[idx[a]][idx[b]] -= conductance

    solution = solve_linear_fraction(matrix, [injected[node] for node in free])
    volts = dict(zip(free, solution, strict=True))
    volts[ground] = Fraction(0)
    potentials = {node: volts[rep[node]] for node in nodes}
    residuals = injected.copy()
    currents = {}
    loss = Fraction(0)
    for name, u, v, r in pos_edges:
        current = (potentials[u] - potentials[v]) / r
        currents[name] = current
        residuals[rep[u]] -= current
        residuals[rep[v]] += current
        loss += r * current**2

    max_residual = max(map(abs, residuals.values()))
    power_in = volts[supply] * i_src
    require(max_residual == 0, f"KCL failed at drive {src_pos},{src_neg}: {residuals}")
    require(power_in == loss, f"Joule balance failed at drive {src_pos},{src_neg}: {power_in - loss}")
    return NodalSolution(
        potentials, currents, i_src, volts[supply], power_in, max_residual,
        power_in - loss, len(injected),
    )


def ideal_parallel(r1: Fraction, r2: Fraction) -> Fraction:
    require(r1 > 0 and r2 > 0, "ideal_parallel expects positive resistances")
    return Fraction(r1 * r2, r1 + r2)


def busbar_edges(r1: Fraction, r2: Fraction, r: Fraction) -> list[tuple[str, str, str, Fraction]]:
    """Top rail A1--r--A2, bottom rail B1--r--B2, branches A1--R1--B1 and A2--R2--B2."""
    return [
        ("top_rail", "A1", "A2", r),
        ("bot_rail", "B1", "B2", r),
        ("R1", "A1", "B1", r1),
        ("R2", "A2", "B2", r2),
    ]


def _drive_record(solution: NodalSolution) -> Record:
    return {
        "I_src_A": frac_record(solution.i_src),
        "V_src_V": frac_record(solution.v_src),
        "power_W": frac_record(solution.power_in),
        "kcl_residual_A": str(solution.max_kcl_residual),
        "power_residual_W": str(solution.power_residual),
        "kcl_nodes_checked": solution.kcl_nodes_checked,
    }


def _branch_record(solution: NodalSolution) -> Record:
    i1, i2 = solution.edge_currents["R1"], solution.edge_currents["R2"]
    return {
        **_drive_record(solution),
        "I1_A": frac_record(i1),
        "I2_A": frac_record(i2),
        "I1_over_I2": frac_record(i1 / i2),
        "V_R1_V": frac_record(solution.voltage(*NEAR)),
        "V_R2_V": frac_record(solution.voltage(*FAR)),
    }


def _reciprocal_record(
    solution: NodalSolution, drive: tuple[str, str], sense: tuple[str, str],
) -> Record:
    return {
        **_drive_record(solution),
        "drive": list(drive),
        "sense": list(sense),
        "V_sense_V": frac_record(solution.voltage(*sense)),
        "loaded_transresistance_ohm": frac_record(solution.transfer(*sense)),
        "driving_point_ohm": frac_record(solution.driving_point),
    }


def _solve_busbar(
    r1: Fraction, r2: Fraction, r: Fraction, v: Fraction,
) -> tuple[NodalSolution, NodalSolution, NodalSolution, NodalSolution]:
    """Solve and check the four drives before formatting any measurements."""
    nodes = ("A1", "A2", "B1", "B2")
    edges = busbar_edges(r1, r2, r)
    rp = ideal_parallel(r1, r2)
    d = r1 + r2 + 2 * r

    # Use the two path currents to set each excitation. The grounded nodal
    # solve only sees four edges and the current injected at the drive pair.
    ladder_current = v / r1 + v / (r2 + 2 * r)
    diagonal_current = v / (r1 + r) + v / (r2 + r)
    lad = solve_nodal_kcl(nodes, edges, *NEAR, ladder_current)
    lad_rev = solve_nodal_kcl(nodes, edges, *FAR, ladder_current)
    diag = solve_nodal_kcl(nodes, edges, *DIAGONAL, diagonal_current)
    diag_rev = solve_nodal_kcl(nodes, edges, *CROSS, diagonal_current)
    require(lad.v_src == diag.v_src == v, "path currents disagree with nodal drive voltages")

    # Rayleigh-Carson reciprocity concerns signed transfer on one unchanged
    # circuit. The two ladder driving points can differ on that same circuit.
    trans = lad.transfer(*FAR)
    sense = diag.transfer(*CROSS)
    require(trans == lad_rev.transfer(*NEAR) == r1 * r2 / d, "ladder reciprocity failed")
    require(sense == diag_rev.transfer(*DIAGONAL) == (r1 * r2 - r**2) / d, "diagonal reciprocity failed")

    # Reflecting left to right exchanges R1 and R2 at a fixed drive.
    rl, rl_swap = lad.driving_point, lad_rev.driving_point
    rd, rd_swap = diag.driving_point, diag_rev.driving_point
    require(rl == r1 * (r2 + 2 * r) / d, "near driving point mismatch")
    require(rl_swap == r2 * (r1 + 2 * r) / d, "far driving point mismatch")
    require(rl - rl_swap == 2 * r * (r1 - r2) / d, "ladder position effect mismatch")
    require(rd == rd_swap == (r1 + r) * (r2 + r) / d, "diagonal driving point mismatch")
    gap = rd - (rl + rl_swap) / 2
    require(rd - sense == r, "diagonal drive minus sense must recover one rail")
    require(gap == trans - sense == r**2 / d, "drive and transfer gaps disagree")
    i1_lad, i2_lad = lad.edge_currents["R1"], lad.edge_currents["R2"]
    i1_diag, i2_diag = diag.edge_currents["R1"], diag.edge_currents["R2"]
    require(i1_lad / i2_lad == (r2 + 2 * r) / r1, "ladder current ratio mismatch")
    require(i1_diag / i2_diag == (r2 + r) / (r1 + r), "diagonal current ratio mismatch")
    if r > 0:
        require(trans < rp < rl and gap > 0, "positive-rail bounds failed")
        if r1 < r2:
            require(rl < rl_swap and 1 < i1_diag / i2_diag < r2 / r1, "branch ordering failed")
    else:
        require(trans == sense == rl == rd == rp, "zero-rail limit failed")

    return lad, lad_rev, diag, diag_rev


def analyze_busbar_case(
    r1_in: int | Fraction,
    r2_in: int | Fraction,
    r_in: int | Fraction,
    v_in: int | Fraction,
) -> Record:
    """Set the forward drive to v_in, then exchange ports at the same current.

    R1 and R2 stay in circuit. The ideal high-impedance voltmeter adds no
    edge. R_trans_A2B2 and R_sense_A2B1 are loaded four-terminal
    transresistances, each the indicated signed voltage divided by I_src.
    """
    r1, r2, r, v = map(Fraction, (r1_in, r2_in, r_in, v_in))
    require(r1 > 0 and r2 > 0 and r >= 0 and v > 0, "expected r1,r2,v > 0 and r >= 0")
    lad, lad_rev, diag, diag_rev = _solve_busbar(r1, r2, r, v)
    rp = ideal_parallel(r1, r2)
    rl, rl_swap = lad.driving_point, lad_rev.driving_point
    rd, rd_swap = diag.driving_point, diag_rev.driving_point
    trans, sense = lad.transfer(*FAR), diag.transfer(*CROSS)
    return {
        "inputs": {
            "R1_ohm": str(r1),
            "R2_ohm": str(r2),
            "r_rail_ohm": str(r),
            "V_src_V": str(v),
        },
        "ideal_parallel_ohm": frac_record(rp),
        "ladder_feed_A1_B1": {
            **_branch_record(lad),
            "R_lad_ohm": frac_record(rl),
            "R_lad_rel_error_pct": round(float((rl / rp - 1) * 100), 6),
            "R_trans_A2B2_ohm": frac_record(trans),
            "R_trans_rel_error_pct": round(float((trans / rp - 1) * 100), 6),
            "R_lad_swapped_ohm": frac_record(rl_swap),
            "R_lad_commutativity_diff_ohm": frac_record(rl - rl_swap),
            "strict_bracket_holds": trans < rp < rl,
            "reciprocal": _reciprocal_record(lad_rev, FAR, NEAR),
        },
        "diagonal_feed_A1_B2": {
            **_branch_record(diag),
            "R_diag_ohm": frac_record(rd),
            "R_diag_rel_error_pct": round(float((rd / rp - 1) * 100), 6),
            "R_diag_swapped_ohm": frac_record(rd_swap),
            "commutative": rd == rd_swap,
            "R_sense_A2B1_ohm": frac_record(sense),
            "R_diag_minus_mean_ladder_ohm": frac_record(rd - (rl + rl_swap) / 2),
            "V_A2_minus_V_B1_V": frac_record(diag.voltage(*CROSS)),
            "reciprocal": _reciprocal_record(diag_rev, CROSS, DIAGONAL),
        },
    }


def benchmark_section() -> Record:
    """Replicate the project exercise in Issue #20 using OpenStax §10.2. 3 || 5 at 15 V."""
    r1, r2, v = Fraction(3), Fraction(5), Fraction(15)
    rp = ideal_parallel(r1, r2)
    rs = r1 + r2
    i1, i2 = v / r1, v / r2
    i_tot = i1 + i2
    v_series_same_i = i_tot * rs
    i_series_same_v = v / rs
    ratio = rs / rp

    require(rp == Fraction(15, 8), "benchmark R_p mismatch")
    require(rp < min(r1, r2), "benchmark strict monotonicity failed")
    require(i1 == 5 and i2 == 3 and i_tot == 8, "benchmark current mismatch")
    require(v_series_same_i == 64 and i_series_same_v == Fraction(15, 8), "benchmark series comparison mismatch")
    require(ratio == Fraction(64, 15) and ratio >= 4, "benchmark AM-HM ratio mismatch")
    require(i1 * r1 == v and i2 * r2 == v, "benchmark equal voltage failed")

    return {
        "citation": "Inputs from OpenSciLang Issue #20. Rule from OpenStax, University Physics Volume 2 (2016), §10.2, Figs. 10.11 and 10.14, Eq. 10.3.",
        "inputs": {"R1_ohm": 3, "R2_ohm": 5, "V_V": 15},
        "equal_quantity": "potential drop V1 = V2 = 15 V",
        "I1_A": str(i1),
        "I2_A": str(i2),
        "I_total_A": str(i_tot),
        "R_p_ohm": frac_record(rp),
        "R_p_lt_min_branch": rp < min(r1, r2),
        "R_s_ohm": frac_record(rs),
        "series_same_V_current_A": frac_record(i_series_same_v),
        "series_same_I_voltage_V": frac_record(v_series_same_i),
        "R_s_over_R_p": frac_record(ratio),
    }


def busbar_section() -> Record:
    issue20 = analyze_busbar_case(3, 5, 1, 15)
    matched = analyze_busbar_case(4, 4, 1, 12)
    zero_sense = analyze_busbar_case(1, 1, 1, 4)
    neg_sense = analyze_busbar_case(1, 1, 2, 6)
    limit_r0 = analyze_busbar_case(3, 5, 0, 15)

    require(zero_sense["diagonal_feed_A1_B2"]["R_sense_A2B1_ohm"]["num"] == 0, "expected 0 Ohm sense resistance")
    require(neg_sense["diagonal_feed_A1_B2"]["R_sense_A2B1_ohm"]["exact"] == "-1/2", "expected -1/2 Ohm sense resistance")
    require(limit_r0["ladder_feed_A1_B1"]["R_lad_ohm"]["exact"] == "15/8", "r=0 ladder limit failed")
    require(limit_r0["ladder_feed_A1_B1"]["R_trans_A2B2_ohm"]["exact"] == "15/8", "r=0 transfer limit failed")
    require(limit_r0["diagonal_feed_A1_B2"]["R_diag_ohm"]["exact"] == "15/8", "r=0 diagonal limit failed")
    require(limit_r0["diagonal_feed_A1_B2"]["R_sense_A2B1_ohm"]["exact"] == "15/8", "r=0 sense limit failed")
    require(matched["ladder_feed_A1_B1"]["I1_over_I2"]["exact"] == "3/2", "matched ladder hogging ratio failed")
    require(matched["diagonal_feed_A1_B2"]["I1_over_I2"]["exact"] == "1", "matched diagonal symmetry failed")

    grid_checked = 0
    for r1, r2, r in product(range(1, 13), range(1, 13), range(1, 5)):
        _solve_busbar(Fraction(r1), Fraction(r2), Fraction(r), Fraction(12))
        grid_checked += 1
    require(grid_checked == 576, "incomplete busbar grid")

    return {
        "distinct_from_single_lead": (
            "Looking only into (A1,B1), the circuit reduces to R1 in parallel with R2 + 2r "
            "(matching rational-closure.json §VI after relabeling the branches and setting lead resistance to 2r; "
            "the two complete source-to-return paths still share the drive voltage). "
            "The four-node comparison adds opposite-end and diagonal feeds together with their reciprocal "
            "four-terminal sense pairs, which neither rational-closure.json §VI nor kernel/parallel_io's lead_r models."
        ),
        "measurement": (
            "R_trans_A2B2_ohm = (V_A2 - V_B2)/I_src with drive (A1,B1). "
            "R_sense_A2B1_ohm = (V_A2 - V_B1)/I_src with drive (A1,B2). "
            "Both are loaded four-terminal transresistances. R1 and R2 remain connected. "
            "The ideal high-impedance voltmeter draws zero current. "
            "Each reciprocal drive uses the same I_src, with the drive and sense pairs exchanged."
        ),
        "issue20_r1_3_5_1": issue20,
        "matched_control_4_4_1_12V": matched,
        "sense_zero_1_1_1_4V": zero_sense,
        "sense_negative_1_1_2_6V": neg_sense,
        "limit_control_r0_3_5_0_15V": limit_r0,
        "closed_form_grid_checked": grid_checked,
        "nodal_solver_grid_checked": grid_checked,
        "reciprocity_pairs_in_grid": 2 * grid_checked,
        "nodal_solves_in_grid": 4 * grid_checked,
    }


def _u16_witness(a: int, b: int) -> Record:
    """Compare an exact sum and a u16 sum using the same u16 product."""
    wraps, n = divmod(a * b, U16_MOD)
    total = a + b
    d = total % U16_MOD
    true = Fraction(a * b, total)
    wide = Fraction(n, total)
    lower = Fraction(min(a, b), 2)
    if wraps:
        require(wide < true / 2 < lower, "widened-sum bound failed")
    result: Record = {
        "R1_ohm": a,
        "R2_ohm": b,
        "true_product": a * b,
        "product_fits_u16": wraps == 0,
        "wrapped_product_mod_65536": n,
        "sum": total,
        "wrapped_sum_mod_65536": d,
        "wrap_count_floor": wraps,
        "true_R_p_ohm": frac_record(true),
        "lower_bound_min_half_ohm": frac_record(lower),
        "wrapped_R_exact_ohm": frac_record(wide),
        "wrapped_R_floor_ohm": n // total,
        "violates_lower_bound": n // total < lower,
        "exact_wrapped_violates_lower_bound": wide < lower,
        "pure_u16_division_by_zero": d == 0,
    }
    if d:
        result["pure_u16_exact_ohm"] = frac_record(Fraction(n, d))
        result["pure_u16_floor_ohm"] = n // d
    return result


def _wrapped_sum_partition() -> dict[str, int]:
    """Count all a <= b < M with a + b >= M, M = 65536.

    For fixed a and positive d = a+b-M, max(1,2a-M) <= d <= a-1.
    If a*d >= M then n = ab mod M < a*d. Count the entire tail at
    once. For the remaining pairs compare the quotient by cross-products.
    """
    m = U16_MOD
    zero_distinct = zero_equal = zero_over_zero = 0
    positive = checked = above_max = above_min = floor_above_min = 0
    for a in range(1, m):
        b = m - a
        if a <= b:
            require((a + b) % m == 0, "zero divisor count failed")
            zero_distinct += a < b
            zero_equal += a == b
            zero_over_zero += ((a * b) % m == 0)
        start = max(1, 2 * a - m)
        positive += a - start
        for d in range(start, min(a, U16_MAX // a + 1)):
            b = m + d - a
            n = (a * b) % m
            checked += 1
            above_min += n > a * d
            floor_above_min += n // d > a
            if n > b * d:
                require(d == 1 and n // d > b, "above-maximum quotient requires sum 65537")
                above_max += 1

    require((zero_distinct, zero_equal) == (32767, 1), "zero-divisor partition mismatch")
    require(zero_over_zero == 128, "zero-over-zero unordered count mismatch")
    require(positive == (m // 2) * (m // 2 - 1), "positive wrapped denominator count failed")
    require((above_min, floor_above_min) == (172638, 172438), "above-minimum counts failed")
    require(above_max == 8001, "above-maximum count failed")
    return {
        "zero_denominator_distinct_unordered": zero_distinct,
        "zero_denominator_equal_unordered": zero_equal,
        "zero_over_zero_unordered": zero_over_zero,
        "nonzero_over_zero_unordered": (zero_distinct + zero_equal) - zero_over_zero,
        "positive_denominator_unordered": positive,
        "pairs_checked_individually": checked,
        "pairs_below_min_by_bound": positive - checked,
        "exact_above_min_unordered": above_min,
        "floor_above_min_unordered": floor_above_min,
        "above_max_unordered": above_max,
    }


def u16_wrap_section(grid_max: int = 512) -> Record:
    # The smallest maximum and sum both occur at (256,256), by
    # b² >= ab and (a+b)² >= 4ab for a <= b. The least possible a is 2.
    require(255**2 < U16_MOD == 256**2, "equal-pair threshold failed")
    require(U16_MAX < U16_MOD == 2 * 32768, "smallest factor threshold failed")

    wrapping = unordered = exact_zero = floor_zero = max_wraps = 0
    exact_violations = floor_violations = 0
    for a, b in product(range(1, grid_max + 1), repeat=2):
        wraps, n = divmod(a * b, U16_MOD)
        if wraps == 0:
            continue
        total = a + b
        smaller = min(a, b)
        floor = n // total
        wrapping += 1
        unordered += a <= b
        exact_zero += n == 0
        floor_zero += floor == 0
        max_wraps = max(max_wraps, wraps)
        # Cross-multiply the exact ratios. No floats or per-pair gcds.
        require(2 * n < a * b, "wrapped numerator reached half the true product")
        exact_violations += 2 * n < smaller * total
        floor_violations += 2 * floor < smaller

    require(exact_violations == floor_violations == wrapping, "widened-sum violation count failed")
    return {
        "universal_theorem": (
            "For 1 <= a <= b < 65536 and ab = k*65536 + n with k >= 1, "
            "n < 65536 <= k*65536. Thus 2n < ab and n/(a+b) < R_p/2 < a/2. "
            "With both operations reduced modulo 65536, let d = (a+b) mod 65536. "
            "For d > 0 the rational result is n/d and the integer result is n // d. "
            "For d = 0 division is undefined (32,768 unordered pairs, including 128 with n = 0)."
        ),
        "scope_vs_kernel_parallel": (
            "kernel/parallel uses u8 inputs. kernel/parallel_io widens both operations to u64."
        ),
        "min_equal_max_sum_witness": _u16_witness(256, 256),
        "min_r1_witness": _u16_witness(2, 32768),
        "min_r1_3_witness": _u16_witness(3, 21846),
        "nonzero_insidious_witness": _u16_witness(300, 300),
        "denominator_wrap_note": _u16_witness(1, 65535),
        "pure_u16": {
            "partition": _wrapped_sum_partition(),
            "zero_over_zero": _u16_witness(32768, 32768),
            "above_min_below_max": _u16_witness(2, 65535),
            "above_both": _u16_witness(363, 65174),
            "below_both": _u16_witness(65535, 65535),
        },
        "grid_stats": {
            "grid_range": f"[1..{grid_max}]^2",
            "ordered_pairs_total": grid_max**2,
            "unordered_pairs_total": grid_max * (grid_max + 1) // 2,
            "wrapping_ordered_pairs": wrapping,
            "wrapping_unordered_pairs": unordered,
            "zero_wrapped_exact_ordered": exact_zero,
            "zero_wrapped_floor_ordered": floor_zero,
            "nonzero_wrapped_floor_ordered": wrapping - floor_zero,
            "violates_min_half_floor_ordered": floor_violations,
            "violates_min_half_exact_ordered": exact_violations,
            "max_wrap_count_in_grid": max_wraps,
        },
    }


def _conductance_witness(r1: int, r2: int, scale: int) -> Record:
    g1 = scale // r1
    g2 = scale // r2
    g_tot = g1 + g2
    r_true = ideal_parallel(Fraction(r1), Fraction(r2))
    out: Record = {
        "S": scale,
        "R1_ohm": r1,
        "R2_ohm": r2,
        "g1": g1,
        "g2": g2,
        "g_total": g_tot,
        "rem": scale % r1,
        "division_by_zero": g_tot == 0,
        "true_R_p_ohm": frac_record(r_true),
        "widened_product_over_sum": {"num": r1 * r2, "den": r1 + r2, "exact": str(r_true)},
    }
    if g_tot:
        rq_exact = Fraction(scale, g_tot)
        rq_floor = scale // g_tot
        out["R_q_exact_ohm"] = frac_record(rq_exact)
        out["R_q_floor_ohm"] = rq_floor
        out["exact_ge_R1"] = rq_exact >= r1
        out["exact_gt_R1"] = rq_exact > r1
        out["floor_ge_R1"] = rq_floor >= r1
        out["floor_gt_R1"] = rq_floor > r1
    return out


def _check_conductance(scale: int, pairs: Iterable[tuple[int, int]]) -> dict[str, int]:
    """Check all three equivalences for 1 <= R1 <= S, R2 >= 1."""
    checked = ghosts = exact_ge = floor_ge = exact_gt = floor_gt = 0
    exceptions = 0
    for r1, r2 in pairs:
        g1, rem = divmod(scale, r1)
        g2 = scale // r2
        total = g1 + g2
        # Compare S/total with the integer R1 by cross-multiplication.
        threshold = r1 * total
        floor = scale // total
        vanished = r2 > scale
        if not (
            (scale >= threshold) == (floor >= r1) == (g2 == 0) == vanished
            and (scale > threshold) == (vanished and rem > 0)
            and (floor > r1) == (vanished and rem >= g1)
        ):
            exceptions += 1
        checked += 1
        ghosts += g2 == 0
        exact_ge += scale >= threshold
        floor_ge += floor >= r1
        exact_gt += scale > threshold
        floor_gt += floor > r1

    require(exceptions == 0, f"S={scale}: {exceptions} exceptions in {checked} pairs")
    return {
        "pairs_checked": checked,
        "g2_zero_pairs": ghosts,
        "exact_ge_R1_pairs": exact_ge,
        "exact_gt_R1_pairs": exact_gt,
        "floor_ge_R1_pairs": floor_ge,
        "floor_gt_R1_pairs": floor_gt,
        "theorem_exceptions": exceptions,
    }


def conductance_quantization_section() -> Record:
    scale = 1000
    rows = range(1, 201)
    grid = _check_conductance(scale, ((a, b) for a in rows for b in range(a, 1051)))
    band = _check_conductance(scale, (
        (a, b) for a in range(1, scale + 1)
        for b in sorted({a, 998, 999, 1000, 1001, 1050}) if b >= a
    ))
    q16 = _check_conductance(65536, (
        (a, b) for a in (1, 10, 100, 1000, 65536) for b in (65535, 65536, 65537) if b >= a
    ))

    # Independent row count. Under g2 = 0 the floor rises iff g1 also
    # fits at R1 + 1, i.e. floor(S/R1) stays constant on that step.
    divisors = sum(scale % a == 0 for a in rows)
    drops = sum(scale // a > scale // (a + 1) for a in rows)
    require((divisors, drops) == (13, 58), "row count mismatch")
    require(grid["pairs_checked"] == 190100 and grid["g2_zero_pairs"] == 10000, "grid size mismatch")
    require(grid["exact_gt_R1_pairs"] == (len(rows) - divisors) * 50, "strict rational count failed")
    require(grid["floor_gt_R1_pairs"] == (len(rows) - drops) * 50, "strict floor count failed")
    grid["strict_exact_rows"] = len(rows) - divisors
    grid["strict_floor_rows"] = len(rows) - drops
    band["divisors_of_1000_count"] = sum(scale % a == 0 for a in range(1, scale + 1))
    require(band["pairs_checked"] == 5994 and q16["pairs_checked"] == 14, "boundary size mismatch")
    require(band["divisors_of_1000_count"] == 16, "divisor count mismatch")

    # Named witnesses across all three failure modes + exact controls.
    w_s1000_valid = _conductance_witness(300, 1000, 1000)
    w_s1000_ghost = _conductance_witness(300, 1001, 1000)
    w_s1000_silent = _conductance_witness(250, 1001, 1000)
    w_q16_valid = _conductance_witness(1000, 65536, 65536)
    w_q16_ghost = _conductance_witness(1000, 65537, 65536)
    w_q16_10 = _conductance_witness(10, 65537, 65536)
    w_fake_short = _conductance_witness(1, 1000, 1000)
    w_div_zero = _conductance_witness(1001, 1001, 1000)
    w_harmonic_dual = _conductance_witness(120, 360, 1000)

    require(not w_s1000_valid["exact_ge_R1"] and w_s1000_ghost["floor_gt_R1"], "S=1000 witness mismatch")
    require(w_s1000_silent["exact_ge_R1"] and not w_s1000_silent["exact_gt_R1"], "silent vanish mismatch")
    require(not w_q16_valid["exact_ge_R1"] and w_q16_ghost["floor_gt_R1"], "Q16 1000 witness mismatch")
    require(w_q16_10["exact_gt_R1"] and w_q16_10["R_q_floor_ohm"] == 10, "Q16 10 witness mismatch")
    require(w_fake_short["R_q_floor_ohm"] == 0, "fake short witness mismatch")
    require(w_div_zero["division_by_zero"], "div-zero witness mismatch")
    require(
        w_harmonic_dual["g_total"] == 10
        and w_harmonic_dual["R_q_floor_ohm"] == 100
        and w_harmonic_dual["true_R_p_ohm"]["exact"] == "90",
        "harmonic dual witness mismatch",
    )

    return {
        "theorem_statement": (
            "Let S >= 1, 1 <= R1 <= S and R2 >= 1 be integers. Set gi = S // Ri, "
            "rem = S % R1, R_q_exact = S/(g1+g2) and R_q_floor = S // (g1+g2). "
            "R_q_exact >= R1 <=> R_q_floor >= R1 <=> g2 == 0 <=> R2 > S. "
            "R_q_exact > R1 <=> R2 > S and rem > 0. "
            "R_q_floor > R1 <=> R2 > S and rem >= g1."
        ),
        "theorem_proof": (
            "S - R1*(g1+g2) = rem - R1*g2, with 0 <= rem < R1. "
            "If g2 >= 1 this is negative. Otherwise R_q_exact = R1 + rem/g1 "
            "and R_q_floor = R1 + rem // g1. Here g1 >= 1."
        ),
        "verification_stats": {
            "S_1000_exhaustive_R1_1_200_R2_R1_1050": grid,
            "S_1000_full_R1_1_1000_boundary_band": band,
            "S_65536_boundary_spot_checks": q16["pairs_checked"],
            "S_65536_boundary": q16,
        },
        "failure_mode_1_ghost_open": {
            "S1000_rem_eq_g1_39_1001": _conductance_witness(39, 1001, 1000),
            "S1000_rem_lt_g1_38_1001": _conductance_witness(38, 1001, 1000),
            "S1000_valid_300_1000": w_s1000_valid,
            "S1000_ghost_300_1001": w_s1000_ghost,
            "S1000_silent_vanish_250_1001": w_s1000_silent,
            "Q16_valid_1000_65536": w_q16_valid,
            "Q16_ghost_1000_65537": w_q16_ghost,
            "Q16_exact_gt_floor_eq_10_65537": w_q16_10,
        },
        "failure_mode_2_fake_short": w_fake_short,
        "failure_mode_3_total_conductance_zero": w_div_zero,
        "harmonic_inversion_dual_120_360": w_harmonic_dual,
    }


def build_report() -> Record:
    return {
        "task": "parallel-model",
        "source": "resistors",
        "kind": "counterexample",
        "rattle_build_executed": False,
        "scope": "Python 3.11+ standard library. All checks use integers and Fraction. Decimals are for display.",
        "benchmark": benchmark_section(),
        "busbar_two_rail": busbar_section(),
        "u16_product_wraparound": u16_wrap_section(512),
        "conductance_quantization": conductance_quantization_section(),
    }


def format_text_report(report: Record) -> str:
    b = report["benchmark"]
    bb = report["busbar_two_rail"]
    i20 = bb["issue20_r1_3_5_1"]
    lad = i20["ladder_feed_A1_B1"]
    diag = i20["diagonal_feed_A1_B2"]
    uw = report["u16_product_wraparound"]
    gs = uw["grid_stats"]
    pure = uw["pure_u16"]
    sums = pure["partition"]
    cq = report["conductance_quantization"]
    stats = cq["verification_stats"]
    grid = stats["S_1000_exhaustive_R1_1_200_R2_R1_1050"]
    band = stats["S_1000_full_R1_1_1000_boundary_band"]
    q16 = stats["S_65536_boundary"]
    lines = [
        "OpenSciLang Issue #20 (parallel-model)",
        f"rattle_build_executed: {str(report['rattle_build_executed']).lower()}",
        "",
        "1. Project exercise, 3 and 5 Ohm across 15 V",
        f"   Parallel currents {b['I1_A']} + {b['I2_A']} = {b['I_total_A']} A, "
        f"R_p = {b['R_p_ohm']['exact']} Ohm. Series gives {b['R_s_ohm']['exact']} Ohm.",
        "",
        "2. Two 1 Ohm rails, both resistors connected, ideal high-impedance meter",
        f"   Ladder inputs {lad['R_lad_ohm']['exact']} and {lad['R_lad_swapped_ohm']['exact']} Ohm, "
        f"diagonal input {diag['R_diag_ohm']['exact']} Ohm.",
        "   Loaded four-terminal transresistances, forward and reciprocal (Ohm)",
        f"   (A1,B1) <-> (A2,B2)    {lad['R_trans_A2B2_ohm']['exact']} = "
        f"{lad['reciprocal']['loaded_transresistance_ohm']['exact']}",
        f"   (A1,B2) <-> (A2,B1)    {diag['R_sense_A2B1_ohm']['exact']} = "
        f"{diag['reciprocal']['loaded_transresistance_ohm']['exact']}",
        f"   {bb['nodal_solver_grid_checked']} triples, {bb['nodal_solves_in_grid']} nodal solves, "
        f"{bb['reciprocity_pairs_in_grid']} reciprocal pairs. KCL and power residuals are zero.",
        "",
        "3. Product modulo 65536",
        f"   Wide sum on {gs['grid_range']}, {gs['wrapping_ordered_pairs']} ordered wraps "
        f"({gs['wrapping_unordered_pairs']} unordered). All give less than half the true R_p.",
        f"   {gs['zero_wrapped_exact_ordered']} exact zeros, {gs['zero_wrapped_floor_ordered']} zero floors, "
        f"{gs['nonzero_wrapped_floor_ordered']} positive floors.",
        f"   Pure u16, unordered zero divisors = {sums['zero_denominator_distinct_unordered']} distinct "
        f"+ {sums['zero_denominator_equal_unordered']} equal.",
        f"   Of {sums['positive_denominator_unordered']} positive wrapped sums, "
        f"{sums['above_max_unordered']} quotients exceed both branches.",
        f"   (2,65535) gives {pure['above_min_below_max']['pure_u16_floor_ohm']} Ohm < 65535 Ohm. "
        f"(363,65174) gives {pure['above_both']['pure_u16_floor_ohm']} Ohm > 65174 Ohm.",
        "",
        "4. Conductance in integer ticks, gi = S // Ri",
        "   For 1 <= R1 <= S, floor > R1 iff R2 > S and S % R1 >= S // R1.",
        f"   At S=1000 the strict counts are {grid['strict_exact_rows']} x 50 (exact) "
        f"and {grid['strict_floor_rows']} x 50 (floor).",
        "   sample                pairs    g2=0   exact>R1   floor>R1   exceptions",
    ]
    for name, row in (("S=1000 grid", grid), ("S=1000 boundary", band), ("S=65536 boundary", q16)):
        lines.append(
            f"   {name:<18} {row['pairs_checked']:>8} {row['g2_zero_pairs']:>7} "
            f"{row['exact_gt_R1_pairs']:>10} {row['floor_gt_R1_pairs']:>10} {row['theorem_exceptions']:>12}"
        )
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="emit deterministic JSON report")
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", newline="\n")
    report = build_report()
    if args.json:
        sys.stdout.write(json.dumps(report, indent=2, sort_keys=True, ensure_ascii=False) + "\n")
    else:
        sys.stdout.write(format_text_report(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
