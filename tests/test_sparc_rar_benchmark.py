"""Independent-reference unit tests for the SPARC RAR 10-model benchmark."""
from __future__ import annotations

import contextlib
from dataclasses import replace
import decimal
import io
import json
import math
from pathlib import Path
import re
import sys
import unittest

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools import sparc_rar_benchmark as bench

# Independent reference fixtures transcribed from arXiv:2301.04368v2 (Table 1 p. 8 & Table B1 p. 15).
# Tuple fields: (rank, task_id, formula, C, prob, params, dl, sum_diff, y0, s_low, s_high, yx_inf,
#   sing_kind, sing_x, sing_expr, sing_y, sing_boost, in_sparc, in_wide, sub_int, y_1e12,
#   flags=(s_nm_y, w_nm_y, s_sub, w_sub, s_nm_b, w_nm_b, super_newt, phys, mond),
#   metrics=(min_boost, yx_max, dex_m1, dex_mf))
_XC_R2 = math.log(0.99) / math.log(0.64)
REFERENCE_MODELS: dict[int, tuple] = {
    r[0]: r
    for r in (
        (1, "sparc-rar-1", "th0*(|th1+x|^th2+x)", 9, 9.3e-1, (0.84, -0.02, 0.38), (-1279.1, 14.5, 14.0, -1250.6), 0.0, 0.18996373, 0.0, 1.0, 0.84, "cusp", 0.02, "0.02", 0.84 * 0.02, 0.84, True, True, "≈ (0.019999569626, 0.020000430422) and x > 14.49371460", 0.18996373, (True, True, True, True, True, True, False, False, False), (0.84, 0.902888, 0.955553, 0.980314)),
        (2, "sparc-rar-2", "||th1|^x+th0|^th2+x", 9, 6.4e-2, (-0.99, 0.64, 0.36), (-1279.9, 12.5, 19.6, -1247.9), 0.1, 0.19054607, 0.0, 1.0, 1.0, "cusp", _XC_R2, "ln(0.99)/ln(0.64)", _XC_R2, 1.0, True, True, "none (y >= x globally)", 0.19054607, (True, True, False, False, True, True, True, False, False), (1.0, 1.015235, 0.855896, 0.880550)),
        (3, "sparc-rar-3", "|th0|^(|th1-x|^th2-th3)", 9, 2.0e-3, (-140.0, 0.02, 0.14, 0.89), (-1276.4, 12.5, 19.5, -1244.4), 0.0, 0.21430198, 0.0, "+inf", "+inf", "cusp", 0.02, "0.02", 140.0 ** (-0.89), (140.0 ** (-0.89)) / 0.02, True, True, "≈ (0.019999936072, 0.020000063934)", 0.21430198, (True, True, True, True, True, True, False, False, False), (0.615058, 1.341331, 1.090916, 1.115677)),
        (4, "sparc-rar-4", "|th0*(th1+x)|^th2+x", 9, 1.4e-4, (0.35, -0.02, 0.34), (-1268.9, 14.5, 12.7, -1241.7), 0.0, 0.18506885, 0.0, 1.0, 1.0, "cusp", 0.02, "0.02", 0.02, 1.0, True, True, "none (y >= x globally)", 0.18506885, (True, True, False, False, True, True, True, False, False), (1.0, 1.044326, 0.879832, 0.904593)),
        (5, "sparc-rar-5", "|th0-|th1-x|^th2|^th3", 9, 1.0e-5, (-0.30, 0.02, 0.42, 2.14), (-1271.1, 12.5, 19.5, -1239.1), 0.0, 0.22050891, 0.0, 0.8988, 0.0, "cusp", 0.02, "0.02", 0.30 ** 2.14, (0.30 ** 2.14) / 0.02, True, True, "x > 9.819373", 0.22050891, (True, True, True, True, True, True, False, False, False), (0.729648, 0.729648, 0.299823, 0.324583)),
        (6, "sparc-rar-6", "sqrt(x)*exp(|th0+x|^th1/2)", 9, 1.5e-9, (-0.02, 0.36), (-1257.9, 17.5, 10.0, -1230.3), -0.1, 0.0, 0.5, "+inf", "+inf", "cusp", 0.02, "0.02", math.sqrt(0.02), math.sqrt(0.02) / 0.02, True, True, "(9.302347, 29.971259)", 1.13e-06, (True, True, True, True, True, True, False, False, False), (0.969808, 1.175320, 0.070023, 0.069941)),
        (7, "sparc-rar-7", "(|th0|^x/x)^th1+x", 9, 2.4e-10, (1.87, -0.52), (-1250.6, 14.5, 7.6, -1228.5), 0.0, 0.0, 0.52, 1.0, 1.0, "none", None, None, None, None, False, False, "none (y > x globally)", 5.8e-07, (False, False, False, False, False, False, True, True, False), (1.0, 1.000000, 0.044545, 0.046161)),
        (8, "sparc-rar-8", "sqrt(|th0+x|)+th1*x", 8, 1.8e-10, (-1.8e-3, 0.72), (-1245.6, 12.9, 4.5, -1228.2), 0.0, 0.04242641, 0.0, 1.0, 0.72, "cusp", 0.0018, "0.0018", 0.72 * 1.8e-3, 0.72, False, True, "≈ (0.001799746056, 0.001800254088) and x > 12.753302", 0.04242641, (False, True, True, True, False, True, False, False, False), (0.843653, 0.843653, 0.073970, 0.074052)),
        (9, "sparc-rar-9", "|th0+x^(-1/4)|^th1", 8, 9.6e-11, (-0.22, -2.14), (-1251.1, 14.3, 9.2, -1227.6), 0.0, 0.0, 0.535, 0.0, 0.0, "pole", 0.22 ** (-4), "0.22^(-4)", "+inf", "+inf", False, False, "(9.338655, 38.120019) and x > 960.831370", 3.8e-07, (False, False, True, True, True, True, False, False, False), (0.947909, 1.171900, 0.068757, 0.068675)),
        (10, "sparc-rar-10", "(sqrt(x)+1/x)^th0+x", 9, 8.2e-11, (-0.53,), (-1248.3, 16.1, 4.8, -1227.4), 0.0, 0.0, 0.53, 1.0, 1.0, "none", None, None, None, None, False, False, "none (y > x globally)", 4.4e-07, (False, False, False, False, False, False, True, True, False), (1.005045, 1.005045, 0.044818, 0.064110)),
        (0, "mls-rar-unit", "x/(1-exp(-sqrt(x)))", None, None, (1.0,), None, None, 0.0, 0.5, 1.0, 1.0, "none", None, None, None, None, False, False, "none (y > x globally)", 1e-06, (False, False, False, False, False, False, True, True, True), (1.000308, 1.000308, 0.0, 0.025382)),
        (-1, "mls-rar-fit", "x/(1-exp(-sqrt(x/1.13)))", 9, 6.7e-26, (1.13,), (-1212.8, 16.1, 3.9, -1192.7), -0.1, 0.0, 0.5, 1.0, 1.0, "none", None, None, None, None, False, False, "none (y > x globally)", 1.06e-06, (False, False, False, False, False, False, True, True, True), (1.000497, 1.000497, 0.025382, 0.0)),
    )
}

REFERENCE_TABLE_B1_CES: dict[tuple[int, str], tuple] = {
    (c[0], c[1]): c
    for c in (
        (1, "s_low", (1.0, 0.0, 0.5), "0 (all theta)", "0.5", 1e-10),
        (2, "s_low", (-1.0, math.exp(-1.0), 0.5), "0 (all theta)", "0.5", 1e-10),
        (2, "s_high", (0.0, 0.5, -1.0), "1 (|th1|<=1)", "+inf", 50.0),
        (3, "s_low", (2.0, 0.0, -1.0, 0.0), "0 (all theta)", "-inf", 0.02),
        (4, "s_low", (1.0, 0.0, 0.5), "0 (all theta)", "0.5", 1e-10),
        (4, "s_high", (0.0, 1.0, 2.0), "2 (th2>=1)", "1.0", 1e6),
        (5, "s_low", (1.0, 1.0, 1.0, 0.5), "0 (all theta)", "0.5", 0.01),
        (5, "s_high", (0.0, 0.0, -1.0, 1.0), "0 (th2<0)", "-1.0", 1e6),
        (6, "s_low", (0.0, -1.0), "0.5 (all theta)", "-inf", 0.01),
        (7, "s_low", (0.0, 1.0), "-1 (th1>=-1)", "1.0", 1e-8),
        (8, "s_low", (0.0, 1.0), "0 (all theta)", "0.5", 1e-10),
        (8, "s_high", (1.0, 0.0), "1 (all theta)", "0.5", 1e10),
        (9, "s_high", (0.0, -2.0), "0 (all theta)", "0.5", 1e6),
    )
}


def _dpow(s: decimal.Decimal, e: decimal.Decimal) -> decimal.Decimal:
    return decimal.Decimal(1) if e == 0 else (decimal.Decimal(0) if s == 0 else (e * s.ln()).exp())


def _dec_eval_model(rank: int, x: decimal.Decimal, params: tuple[float, ...]) -> decimal.Decimal:
    """Independent high-precision Decimal evaluator for all 10 ESR models and both MLS baselines."""
    p = [decimal.Decimal.from_float(float(v)) for v in params]
    if rank == 1:
        return p[0] * (_dpow(abs(p[1] + x), p[2]) + x)
    if rank == 2:
        bx = decimal.Decimal(0) if p[1] == 0 else (x * abs(p[1]).ln()).exp()
        return _dpow(abs(bx + p[0]), p[2]) + x
    if rank == 3:
        return ((_dpow(abs(p[1] - x), p[2]) - p[3]) * abs(p[0]).ln()).exp()
    if rank == 4:
        return _dpow(abs(p[0] * (p[1] + x)), p[2]) + x
    if rank == 5:
        return _dpow(abs(p[0] - _dpow(abs(p[1] - x), p[2])), p[3])
    if rank == 6:
        return x.sqrt() * (decimal.Decimal("0.5") * _dpow(abs(p[0] + x), p[1])).exp()
    if rank == 7:
        return x if p[0] == 0 else (p[1] * (x * abs(p[0]).ln() - x.ln())).exp() + x
    if rank == 8:
        return abs(p[0] + x).sqrt() + p[1] * x
    if rank == 9:
        return _dpow(abs(p[0] + decimal.Decimal(1) / x.sqrt().sqrt()), p[1])
    if rank == 10:
        return _dpow(x.sqrt() + decimal.Decimal(1) / x, p[0]) + x
    return x / (decimal.Decimal(1) - (-(x / p[0]).sqrt()).exp())


def _dec_log_slope(rank: int, x: float, params: tuple[float, ...]) -> float:
    with decimal.localcontext() as ctx:
        ctx.prec = 60
        xd, hd = decimal.Decimal.from_float(float(x)), decimal.Decimal("1e-18")
        return float((_dec_eval_model(rank, xd * hd.exp(), params).ln() - _dec_eval_model(rank, xd * (-hd).exp(), params).ln()) / (2 * hd))


def _dec_deriv(rank: int, x: float, params: tuple[float, ...]) -> float:
    with decimal.localcontext() as ctx:
        ctx.prec = 60
        xd = decimal.Decimal.from_float(float(x))
        dx = xd * decimal.Decimal("1e-18")
        return float((_dec_eval_model(rank, xd + dx, params) - _dec_eval_model(rank, xd - dx, params)) / (2 * dx))


def _no_duplicate_keys(pairs: list[tuple[str, object]]) -> dict[str, object]:
    obj: dict[str, object] = {}
    for k, v in pairs:
        if k in obj:
            raise ValueError(f"Duplicate JSON key: {k!r}")
        obj[k] = v
    return obj


def _bisect_root(fn, lo: float, hi: float, iters: int = 80) -> float:
    flo, fhi = fn(lo), fn(hi)
    if not (flo * fhi < 0.0):
        raise ValueError(f"Bracket [{lo}, {hi}] does not change sign: {flo}, {fhi}")
    for _ in range(iters):
        mid = 0.5 * (lo + hi)
        if fn(mid) * flo <= 0.0:
            hi = mid
        else:
            lo, flo = mid, fn(mid)
    return 0.5 * (lo + hi)


class TestSparcRarBenchmark(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.report = bench.run_benchmark()
        cls.all_rows = {r["rank"]: r for r in list(cls.report["esr_models"]) + list(cls.report["baselines"])}
        cls.spec_by_rank = {m.rank: m for m in list(bench.MODELS) + list(bench.BASELINES)}

    def _assert_rel_close(self, got: float, exp: float, rel_tol: float = 1e-9, msg: str = "") -> None:
        if exp == 0.0:
            self.assertEqual(got, 0.0, msg=msg)
        else:
            self.assertTrue(math.isclose(got, exp, rel_tol=rel_tol, abs_tol=0.0), msg=f"{msg}: {got!r} != {exp!r}")

    def _assert_row_matches_reference(self, rank: int, row: dict[str, object]) -> None:
        (_, tid, form, comp, prob, params, dl_ref, sdiff, y0, slo, shi, yxi, skind, sx, sexpr, sy, sb, in_s, in_w, sub_i, y12, flags, mets) = REFERENCE_MODELS[rank]
        spec = self.spec_by_rank[rank]
        self.assertEqual((row["task_id"], row["formula"], row["complexity"]), (tid, form, comp))
        self.assertIsNone(row["prob"]) if prob is None else self._assert_rel_close(row["prob"], prob, rel_tol=1e-9)
        self.assertEqual(len(row["params"]), len(params))
        for gp, ep in zip(row["params"], params, strict=True):
            self._assert_rel_close(gp, ep, rel_tol=1e-12)
        dl = row["dl_components"]
        if dl_ref is None:
            self.assertEqual(dl, {"residual": None, "function": None, "parameter": None, "total": None, "sum_diff": None})
        else:
            self.assertEqual((dl["residual"], dl["function"], dl["parameter"], dl["total"], dl["sum_diff"]), (*dl_ref, sdiff))

        an, fg = row["analytical"], row["finite_grid_diagnostics"]
        s_nm_y, w_nm_y, s_sub, w_sub, s_nm_b, w_nm_b, super_n, phys, mond = flags
        self.assertLess(abs(an["exact_y_zero"] - y0), 1e-8, msg=f"r{rank} exact_y_zero")
        self.assertEqual(
            (an["has_zero_baryon_floor"], an["exact_s_low"], an["exact_s_high"], an["exact_y_over_x_inf"], an["singularity_kind"],
             an["singularity_x"], an["singularity_expr"], an["singularity_in_sparc"], an["singularity_in_wide"],
             an["sub_newtonian_intervals"], an["global_monotonicity_proved"], an["global_boost_monotonicity_proved"],
             an["global_super_newtonian_proved"], an["passes_benchmark_global_physical_criteria"], an["passes_benchmark_strict_mond_criteria"]),
            (y0 > 0.0, slo, shi, yxi, skind, sx, sexpr, in_s, in_w, sub_i, phys, phys, super_n, phys, mond),
        )
        if rank in (2, 9):
            self.assertNotEqual(an["singularity_x"], round(an["singularity_x"], 8))
        for fld, exp in (("singularity_exact_y", sy), ("singularity_exact_boost", sb)):
            self._assert_rel_close(an[fld], exp, rel_tol=1e-14) if isinstance(exp, float) else self.assertEqual(an[fld], exp)

        self.assertEqual(
            (fg["sparc_grid_steps"], fg["sparc_sample_count"], fg["wide_grid_steps"], fg["wide_sample_count"],
             fg["sparc_non_monotone_y"], fg["wide_non_monotone_y"], fg["sparc_sub_newtonian"], fg["wide_sub_newtonian"],
             fg["sparc_non_monotone_boost"], fg["wide_non_monotone_boost"], fg["y_at_1e-12"]),
            (4000, 4004 if (skind == "cusp" and in_s) else 4001, 4000, 4004 if (skind == "cusp" and in_w) else 4001,
             s_nm_y, w_nm_y, s_sub, w_sub, s_nm_b, w_nm_b, y12),
        )
        self.assertEqual(fg["y_at_1e-12"], round(spec.eval_fn(1e-12, spec.params), 8))
        for k, exp_v in zip(("sparc_min_boost", "y_over_x_sparc_max", "max_dex_vs_mls_unit", "max_dex_vs_mls_fit"), mets, strict=True):
            self.assertLess(abs(fg[k] - exp_v), 1e-8, msg=f"r{rank} {k}")
        # Tight <1e-8 check on all 4 slopes against independent 60-digit Decimal slopes:
        for k, px in (("s_low_num_1e-8", 1e-8), ("s_high_num_1e4", 1e4), ("s_sparc_min", bench.SPARC_X_MIN), ("s_sparc_max", bench.SPARC_X_MAX)):
            indep = _dec_log_slope(rank, px, spec.params)
            self.assertLess(abs(fg[k] - round(indep, 6)), 1e-8, msg=f"r{rank} {k} reported")
            self.assertLess(abs(bench.model_log_slope(spec, px) - indep), 1e-8, msg=f"r{rank} {k} live")

    def test_all_twelve_models_and_grid_resolution(self) -> None:
        self.assertEqual((bench.G_REF_M_S2, bench.DEFAULT_GRID_STEPS), (1e-10, 4000))
        self.assertEqual(([m.rank for m in bench.MODELS], [b.rank for b in bench.BASELINES]), (list(range(1, 11)), [0, -1]))
        fgw = self.report["finite_grid_windows"]
        self.assertEqual((fgw["sparc_range"], fgw["wide_range"], fgw["sample_count"]), ([0.00832, 65.4], [1e-3, 1e2], {"smooth": 4001, "interior_cusp": 4004}))
        self.assertEqual(set(self.all_rows.keys()), set(REFERENCE_MODELS.keys()))
        for rank in REFERENCE_MODELS:
            self._assert_row_matches_reference(rank, self.all_rows[rank])

        for rank, lo, hi in ((1, bench.SPARC_X_MIN, bench.SPARC_X_MAX), (2, bench.SPARC_X_MIN, bench.SPARC_X_MAX), (8, bench.WIDE_X_MIN, bench.WIDE_X_MAX)):
            spec = self.spec_by_rank[rank]
            sx = spec.singularity_x
            assert sx is not None
            _, _, _, _, xs_c, _ = bench._scan_finite_grid(spec, lo, hi)
            self.assertEqual((len(xs_c), len(set(xs_c))), (4004, 4004))
            idx = xs_c.index(sx)
            self.assertEqual(xs_c[idx - 1 : idx + 2], [sx * (1.0 - 1e-7), sx, sx * (1.0 + 1e-7)])
        _, _, _, _, xs_pole, _ = bench._scan_finite_grid(self.spec_by_rank[9], 100.0, 1000.0)
        self.assertEqual(len(xs_pole), 4001)
        self.assertNotIn(self.spec_by_rank[9].singularity_x, xs_pole)

        # Full-grid independent literal comparison across EVERY point of SPARC & wide grids for all 12 models:
        def _dec_pt(rank: int, xv: float, p: tuple[float, ...]) -> float:
            with decimal.localcontext() as ctx:
                ctx.prec = 60
                return float(_dec_eval_model(rank, decimal.Decimal.from_float(xv), p))
        literal_models = {
            1: lambda x: _dec_pt(1, x, (0.84, -0.02, 0.38)) if abs(x - 0.02) < 1e-4 else 0.84 * (abs(-0.02 + x) ** 0.38 + x),
            2: lambda x: _dec_pt(2, x, (-0.99, 0.64, 0.36)) if abs(x - _XC_R2) < 1e-4 else abs((0.64 ** x) - 0.99) ** 0.36 + x,
            3: lambda x: _dec_pt(3, x, (-140.0, 0.02, 0.14, 0.89)) if abs(x - 0.02) < 1e-4 else 140.0 ** (abs(0.02 - x) ** 0.14 - 0.89),
            4: lambda x: _dec_pt(4, x, (0.35, -0.02, 0.34)) if abs(x - 0.02) < 1e-4 else abs(0.35 * (-0.02 + x)) ** 0.34 + x,
            5: lambda x: _dec_pt(5, x, (-0.30, 0.02, 0.42, 2.14)) if abs(x - 0.02) < 1e-4 else abs(-0.30 - abs(0.02 - x) ** 0.42) ** 2.14,
            6: lambda x: _dec_pt(6, x, (-0.02, 0.36)) if abs(x - 0.02) < 1e-4 else math.sqrt(x) * math.exp(0.5 * (abs(-0.02 + x) ** 0.36)),
            7: lambda x: ((1.87 ** x) / x) ** (-0.52) + x,
            8: lambda x: _dec_pt(8, x, (-1.8e-3, 0.72)) if abs(x - 0.0018) < 1e-4 else math.sqrt(abs(-1.8e-3 + x)) + 0.72 * x,
            9: lambda x: abs(-0.22 + x ** (-0.25)) ** (-2.14),
            10: lambda x: (math.sqrt(x) + 1.0 / x) ** (-0.53) + x,
            0: lambda x: x / (-math.expm1(-math.sqrt(x))),
            -1: lambda x: x / (-math.expm1(-math.sqrt(x / 1.13))),
        }
        for lo, hi in ((bench.SPARC_X_MIN, bench.SPARC_X_MAX), (bench.WIDE_X_MIN, bench.WIDE_X_MAX)):
            for rank, lit_fn in literal_models.items():
                spec = self.spec_by_rank[rank]
                _, _, _, _, xs_g, ys_g = bench._scan_finite_grid(spec, lo, hi)
                indep_ys: list[float] = []
                for x_pt, y_g in zip(xs_g, ys_g, strict=True):
                    ref_y = lit_fn(x_pt)
                    exp_g = _XC_R2 if (rank == 2 and x_pt == _XC_R2) else ref_y
                    self._assert_rel_close(spec.eval_fn(x_pt, spec.params), ref_y, rel_tol=1e-12)
                    self._assert_rel_close(y_g, exp_g, rel_tol=1e-12)
                    indep_ys.append(exp_g)
                if lo == bench.SPARC_X_MIN:
                    fg = self.all_rows[rank]["finite_grid_diagnostics"]
                    indep_metrics = {
                        "sparc_min_boost": min(y / x for x, y in zip(xs_g, indep_ys, strict=True)),
                        "y_over_x_sparc_max": lit_fn(bench.SPARC_X_MAX) / bench.SPARC_X_MAX,
                        "max_dex_vs_mls_unit": max(abs(math.log10(y / literal_models[0](x))) for x, y in zip(xs_g, indep_ys, strict=True)),
                        "max_dex_vs_mls_fit": max(abs(math.log10(y / literal_models[-1](x))) for x, y in zip(xs_g, indep_ys, strict=True)),
                    }
                    for k, indep_v in indep_metrics.items():
                        self.assertLess(abs(fg[k] - round(indep_v, 6)), 1e-8, msg=f"r{rank} indep {k}")

        # Sub-Newtonian detection threshold check:
        for factor, expected_sub in ((0.995, True), (0.9995, True), (1.0 - 1e-6, True), (1.0, False)):
            synth = replace(self.spec_by_rank[7], eval_fn=lambda x, _p, f=factor: f * x)
            _, _, sub_flag, min_b, _, _ = bench._scan_finite_grid(synth, 0.1, 10.0, steps=50)
            self.assertAlmostEqual(min_b, factor, places=12)
            self.assertEqual(sub_flag, expected_sub, msg=f"synthetic boost {factor}")

        self.assertEqual(bench._eval_r4(1.0, (-0.35, -0.02, 0.34)), bench._eval_r4(1.0, (0.35, -0.02, 0.34)))
        for x in (0.01, 1.0, 65.4, 1e4):
            self.assertEqual(bench._eval_r7(x, (-1.87, -0.52)), bench._eval_r7(x, (1.87, -0.52)))
        self.assertEqual((bench._eval_r7(2.0, (0.0, 1.0)), bench._eval_r7(2.0, (0.0, 0.0))), (2.0, 3.0))
        with self.assertRaises(ZeroDivisionError):
            bench._eval_r7(2.0, (0.0, -0.5))

    def test_logarithmic_base_grid_spacing(self) -> None:
        """Independently verify logarithmic base-grid spacing (before cusp augmentation)."""
        smooth, steps = self.spec_by_rank[7], bench.DEFAULT_GRID_STEPS
        for lo, hi in ((bench.SPARC_X_MIN, bench.SPARC_X_MAX), (bench.WIDE_X_MIN, bench.WIDE_X_MAX), (1e-5, 1e4)):
            _, _, _, _, xs, _ = bench._scan_finite_grid(smooth, lo, hi, steps=steps)
            self.assertEqual((len(xs), xs[0]), (steps + 1, lo))
            self._assert_rel_close(xs[-1], hi, rel_tol=1e-14)
            self._assert_rel_close(xs[steps // 2], math.sqrt(lo * hi), rel_tol=1e-14)
            self.assertNotAlmostEqual(xs[steps // 2], 0.5 * (lo + hi), places=2)
            exp_step = math.log(hi / lo) / steps
            for a, b in zip(xs, xs[1:]):
                self._assert_rel_close(math.log(b / a), exp_step, rel_tol=1e-11)
        _, _, _, _, xs_base, _ = bench._scan_finite_grid(smooth, bench.SPARC_X_MIN, bench.SPARC_X_MAX)
        cusp_pts = {_XC_R2 * (1.0 - 1e-7), _XC_R2, _XC_R2 * (1.0 + 1e-7)}
        _, _, _, _, xs_r2, _ = bench._scan_finite_grid(self.spec_by_rank[2], bench.SPARC_X_MIN, bench.SPARC_X_MAX)
        self.assertEqual([x for x in xs_r2 if x not in cusp_pts], xs_base)

    def test_rank2_overflow_free_eval_abs_base_invariance_and_regimes(self) -> None:
        for args, exp in (
            ((1.0, -0.5, 0.25), False), ((1.0, 0.5, 0.25), False), ((1.0, 0.5, 0.5000000000001), False),
            ((1.0, 1.0 + 3.0 * 2.0 ** -27, 1.0 + 2.0 ** -27), False), ((1.0, 0.25, 0.25), True),
        ):
            self.assertEqual(bench._r2_exact_cancellation(*args), exp)
        self.assertEqual(bench._eval_r2(1.0, (-(1.0 + 3.0 * 2.0 ** -27), 1.0 + 2.0 ** -27, -0.5)), 8193.0)

        with decimal.localcontext() as ctx:
            ctx.prec = 200
            exp_54_63 = float((decimal.Decimal(1) + decimal.Decimal(2) ** (-54)) ** (decimal.Decimal(2) ** 63))
            exp_s_pos = float(_dec_eval_model(2, decimal.Decimal.from_float(2.0 ** -5), (2.0 ** -58, 1.0 - 2.0 ** -53, 2.0 ** 114)))
            exp_s_neg = float(_dec_eval_model(2, decimal.Decimal.from_float(2.0 ** -6), (-(2.0 ** -58), 1.0 + 2.0 ** -52, 2.0 ** 114)))
        for x, p, exp, tol in (
            (1000.0, (sys.float_info.max, 2.0, 0.5), 1.3407808329526406e154, 1e-12),
            (1000.0, (sys.float_info.max, -2.0, -0.001), 1000.4917510369838, 1e-12),
            (2.0 ** -54, (0.0, 2.0, 2.0 ** 54), 2.0, 1e-14), (54.0, (1.0, -0.5, 2.0 ** 54), 54.0 + math.e, 1e-14),
            (54.0, (1.0, 0.5, 2.0 ** 63), exp_54_63, 1e-14), (1010.0, (-1.0, 0.5, -(2.0 ** 1019)), 1010.0 + math.exp(512.0), 1e-14),
            (1024.0, (1.0, 0.5, 2.0 ** 1023), 1024.0 + math.exp(0.5), 1e-14), (10.0, (2.0 ** -54, 1.0, 2.0 ** 54), 10.0 + math.e, 1e-14),
            (2.0, (-9215.000933105468, -96.00000095367432, -946022.0158781164), 1.7976917667323608e308, 1e-14),
            (2.0, (-9215.000183105469, 96.00000095367432, 500.0), 3.0000000004547474, 1e-14),
            (2.0 ** -5, (2.0 ** -58, 1.0 - 2.0 ** -53, 2.0 ** 114), exp_s_pos, 1e-14),
            (2.0 ** -6, (-(2.0 ** -58), 1.0 + 2.0 ** -52, 2.0 ** 114), exp_s_neg, 1e-14),
            (2.0 ** -200, (-1.0, 1.0 + 2.0 ** -50, 0.5), 2.350988701644575e-38, 1e-9),
            (1075.0, (-2.0 ** -1074, 0.5, -0.5), 2.0 ** 537.5, 1e-12),
            (1075.0, (2.0 ** -1074, 0.5, -0.5), (2.0 ** 537.0) / math.sqrt(1.5), 1e-12),
            (2.0, (-sys.float_info.max, 2.0 ** 512, 0.25), 2.0 + 2.0 ** (971.0 / 4.0), 1e-12),
            (2.0, (-(2.0 ** 1022 - 2.0 ** 969), 2.0 ** 511, 0.25), 2.0 + 2.0 ** (969.0 / 4.0), 1e-12),
            (1.0, (1.0, -2.0, -1.0), 1.0 + 1.0 / 3.0, 1e-14), (0.5, (-1.0, 2.0, -1.0), 0.5 + 1.0 / (math.sqrt(2.0) - 1.0), 1e-14),
            (2048.0, (1.0, -2.0, 0.25), 2.0 ** 512, 1e-12), (2048.0, (0.0, 0.5, -0.25), 2.0 ** 512, 1e-12),
            (10.0, (1.0, 0.5, -1.0), 10.0 + 1.0 / (1.0 + 2.0 ** -10), 1e-12),
        ):
            self._assert_rel_close(bench._eval_r2(x, p), exp, rel_tol=tol)

        for x, p, exp in (
            (3.0, (-8.0, 2.0, 0.01), 3.0), (1.0, (-2.0 ** -600, -2.0 ** -600, 0.001), 1.0),
            (1.5, (-27.0, 9.0, 0.5), 1.5), (2.0, (-(2.0 ** 1022), 2.0 ** 511, 0.25), 2.0),
            (10.0, (-1.0, 1.0, 0.0), 11.0), (10.0, (0.0, 0.0, 0.0), 11.0), (10.0, (2.0, 0.0, 3.0), 18.0),
            (2.0, (-(1.0 + 2.0 ** -26), 1.0 + 2.0 ** -27, -0.5), 134217730.0),
            (2048.0, (1.0, 2.0, -1.0), 2048.0), (2048.0, (1.0, 0.5, -1.0), 2049.0),
            (10000.0, (1.0, 0.5, 2.0 ** 100), 10001.0), (50.0, (-(1.0 + 2.0 ** -50), 0.5, 2.0 ** 100), 51.0),
        ):
            self.assertEqual(bench._eval_r2(x, p), exp)
        for x, p in (
            (3.0, (-8.0, 2.0, -1.0)), (1074.0, (-2.0 ** -1074, 0.5, -0.5)), (1.5, (-27.0, 9.0, -0.5)),
            (2.0, (-(2.0 ** 1022), 2.0 ** 511, -1.0)), (10.0, (-1.0, 1.0, -1.0)), (10.0, (0.0, 0.0, -1.0)),
        ):
            with self.assertRaises(ZeroDivisionError):
                bench._eval_r2(x, p)

        for x, p in ((2048.0, (1.0, 2.0, 0.25)), (50.0, (0.0, 0.5, -1.0)), (10.0, (1.0, 1.0, 2.0))):
            self.assertEqual(bench._eval_r2(x, p), bench._eval_r2(x, (p[0], -p[1], p[2])))
        for p, x, exp_s, tol in (
            ((1.0, 2.0, 0.0), 1e8, 1.0, 1e-6), ((2.0, 0.0, 3.0), 1e8, 1.0, 1e-6), ((0.0, 0.5, 1.0), 1e3, 1.0, 1e-6),
            ((-0.99, 0.64, 0.36), 1e8, 1.0, 1e-6), ((1.0, 2.0, 0.25), 500.0, 125.0 * math.log(2.0), 1e-3),
            ((0.0, 0.5, -1.0), 50.0, 50.0 * math.log(2.0), 1e-3), ((1.0, 0.5, -1.0), 1e8, 1.0, 1e-6),
            ((1.0, 2.0, -1.0), 1e3, 1.0, 1e-6), ((0.0, 2.0, -1.0), 1e3, 1.0, 1e-6), ((1.0, 1.0, 2.0), 1e8, 1.0, 1e-6),
        ):
            self.assertAlmostEqual(bench.log_slope(bench._eval_r2, p, x), exp_s, delta=tol)
        for c_diff in (1.01, 1.5, 2.0):
            self.assertEqual(bench.log_slope(bench._eval_r2, (-2.0, 2.0, c_diff), 1.0), 1.0)
            self.assertEqual(bench.log_slope(bench._eval_r2, (-2.0, -2.0, c_diff), 1.0), 1.0)
        for c_sing in (0.9, 1.0):
            with self.assertRaises(ValueError):
                bench.log_slope(bench._eval_r2, (-2.0, 2.0, c_sing), 1.0)
        # Identically zero inner base (B = 1, a = -1): y = x (s = 1) for c > 0; y = 1 + x (s = x/(1+x)) for c = 0; singular for c < 0.
        for x_iz in (0.01, 1.0, 100.0):
            self.assertEqual(bench._eval_r2(x_iz, (-1.0, 1.0, 0.5)), x_iz)
            self.assertEqual(bench.log_slope(bench._eval_r2, (-1.0, 1.0, 0.5), x_iz), 1.0)
            self.assertEqual(bench._eval_r2(x_iz, (-1.0, 1.0, 0.0)), 1.0 + x_iz)
            self.assertLess(abs(bench.log_slope(bench._eval_r2, (-1.0, 1.0, 0.0), x_iz) - x_iz / (1.0 + x_iz)), 1e-9)
        r2_cls = self.report["analytical_theorems"]["rank2_high_x_classification"]
        for req in (
            "B = |b| > 0 and B^x + a != 0", "(B > 1 and c > 0) or (0 < B < 1 and a == 0 and c < 0)",
            "Identically zero inner base (B = 1, a = -1, so B^x + a == 0 for all x > 0)",
            "y(x) = x with s(x) = 1 when c > 0", "y(x) = 1 + x with s(x) = x/(1 + x) (s_- = 0, s_+ = 1) when c = 0 under 0^0 = 1",
            "undefined when c < 0", "Isolated inner zero (B != 1, a < 0, x_0 = ln(-a)/ln(B) > 0)",
            "d/dx |B^x + a|^c = 0 so s(x_0) = 1 when c > 1", "nondifferentiable cusp when 0 < c <= 1",
        ):
            self.assertIn(req, r2_cls)

    def test_rank2_exact_analytical_cusp_identity(self) -> None:
        exp_dex_unit = abs(math.log10(_XC_R2 / (_XC_R2 / (-math.expm1(-math.sqrt(_XC_R2))))))
        exp_dex_fit = abs(math.log10(_XC_R2 / (_XC_R2 / (-math.expm1(-math.sqrt(_XC_R2 / 1.13))))))
        fg = self.all_rows[2]["finite_grid_diagnostics"]
        self.assertEqual(fg["sparc_min_boost"], 1.0)
        self.assertAlmostEqual(fg["max_dex_vs_mls_unit"], exp_dex_unit, places=6)
        self.assertAlmostEqual(fg["max_dex_vs_mls_fit"], exp_dex_fit, places=6)

        spec = self.spec_by_rank[2]
        _, _, s_sub, s_min_b, xs, ys = bench._scan_finite_grid(spec, bench.SPARC_X_MIN, bench.SPARC_X_MAX)
        idx = xs.index(_XC_R2)
        self.assertEqual((s_sub, s_min_b, ys[idx]), (False, 1.0, _XC_R2))
        self.assertGreater(bench._eval_r2(_XC_R2, spec.params), _XC_R2)
        self.assertEqual((ys[idx - 1], ys[idx + 1]), (bench._eval_r2(xs[idx - 1], spec.params), bench._eval_r2(xs[idx + 1], spec.params)))
        for x_pt, exp_y in (
            (0.02251, 0.034273576194821929), (0.02253, 0.034388258012197297),
            (xs[idx - 1], 0.023094285392076905), (xs[idx + 1], 0.023094289896672233),
        ):
            self._assert_rel_close(bench._eval_r2(x_pt, spec.params), exp_y, rel_tol=1e-12)
        for rank, exp_y15 in (
            (1, 2.2349419055703601), (2, 2.2666445325500617), (3, 2.2759292691457071), (4, 2.2995987717115471),
            (5, 2.3106026414237344), (6, 2.1782519378085770), (7, 2.2577588226744956), (8, 2.3040098038823054),
            (9, 2.2569445039119067), (10, 2.2133512095703654),
        ):
            self._assert_rel_close(self.spec_by_rank[rank].eval_fn(1.5, self.spec_by_rank[rank].params), exp_y15, rel_tol=1e-13)

    def test_asymptotic_slopes_and_rank9_post_pole_asymptote(self) -> None:
        self.assertAlmostEqual(self.all_rows[9]["finite_grid_diagnostics"]["s_high_num_1e4"], -107.0 / 240.0, places=5)
        self.assertAlmostEqual(self.all_rows[3]["finite_grid_diagnostics"]["s_high_num_1e4"], 0.14 * ((1e4 - 0.02) ** (-0.86)) * 1e4 * math.log(140.0), places=5)
        self.assertAlmostEqual(self.all_rows[6]["finite_grid_diagnostics"]["s_high_num_1e4"], 0.5 + 0.18 * ((1e4 - 0.02) ** (-0.64)) * 1e4, places=5)
        for rank in range(1, 11):
            an, fg = self.all_rows[rank]["analytical"], self.all_rows[rank]["finite_grid_diagnostics"]
            self.assertAlmostEqual(fg["s_low_num_1e-8"], an["exact_s_low"], delta=2e-3)
            if isinstance(an["exact_s_high"], float):
                val = bench.log_slope(self.spec_by_rank[9].eval_fn, self.spec_by_rank[9].params, 1e16) if rank == 9 else fg["s_high_num_1e4"]
                self.assertAlmostEqual(val, an["exact_s_high"], delta=1e-2)
            else:
                self.assertGreater(fg["s_high_num_1e4"], 2.5)
        r9_fn, r9_p, asym = self.spec_by_rank[9].eval_fn, self.spec_by_rank[9].params, 0.22 ** (-2.14)
        self.assertAlmostEqual(asym, 25.539681, places=5)
        self.assertTrue(r9_fn(1e5, r9_p) > r9_fn(1e8, r9_p) > asym)
        self.assertAlmostEqual(r9_fn(1e32, r9_p), asym, places=5)

    def test_exact_cusps_poles_sub_newtonian_crossings_and_rounding_sensitivity(self) -> None:
        with self.assertRaises(ValueError):
            _bisect_root(lambda x: x * x + 1.0, 0.0, 2.0)
        _diff = lambda r: (lambda x: self.spec_by_rank[r].eval_fn(x, self.spec_by_rank[r].params) - x)
        for fn, lo, hi, exp, places in (
            (_diff(1), 0.019999, 0.02, 0.019999569626, 10), (_diff(1), 0.02, 0.020001, 0.020000430422, 10),
            (_diff(1), 10.0, 20.0, 14.49371460, 7),
            (_diff(3), 0.019999, 0.02, 0.019999936072, 11), (_diff(3), 0.02, 0.020001, 0.020000063934, 11),
            (_diff(5), 5.0, 15.0, 9.819373, 5),
            (lambda x: 1.0 / (2.0 * x) - 0.18 * ((0.02 - x) ** (-0.64)), 0.019, 0.019999, 0.019566, 5),
            (_diff(6), 5.0, 15.0, 9.302347, 5), (_diff(6), 20.0, 40.0, 29.971259, 5),
            (_diff(8), 0.001799, 0.0018, 0.001799746056, 11), (_diff(8), 0.0018, 0.001801, 0.001800254088, 11),
            (_diff(8), 10.0, 20.0, 12.753302, 5),
            (_diff(9), 5.0, 15.0, 9.338655, 5), (_diff(9), 30.0, 50.0, 38.120019, 5), (_diff(9), 500.0, 2000.0, 960.831370, 5),
        ):
            self.assertAlmostEqual(_bisect_root(fn, lo, hi), exp, places=places)
        self.assertAlmostEqual(math.log(0.994) / math.log(0.64), 0.013485, places=5)
        self.assertAlmostEqual(math.log(0.986) / math.log(0.64), 0.031592, places=5)
        r8_b = lambda x: self.spec_by_rank[8].eval_fn(x, self.spec_by_rank[8].params) / x
        self.assertTrue(r8_b(0.0035) < r8_b(0.0036) and r8_b(0.0037) < r8_b(0.0036))
        r9_fn, r9_p, xp9 = self.spec_by_rank[9].eval_fn, self.spec_by_rank[9].params, 0.22 ** (-4)
        for eps in (1e-3, 1e-7):
            for sgn in (-1.0, 1.0):
                self._assert_rel_close(r9_fn(xp9 * (1.0 + sgn * eps), r9_p), (0.055 * eps) ** (-2.14), rel_tol=1e-2)
        self._assert_rel_close(bench._eval_r9(math.nextafter(xp9, -math.inf), r9_p), 7.215392324188e36, rel_tol=1e-10)
        self._assert_rel_close(bench._eval_r9(math.nextafter(xp9, math.inf), r9_p), 3.255596845499e36, rel_tol=1e-10)
        self._assert_rel_close(bench._eval_r9(16.0, (0.22, -2.14)), 0.72 ** (-2.14), rel_tol=1e-14)
        with self.assertRaises(ZeroDivisionError):
            bench._eval_r9(16.0, (-0.5, -2.14))
        self.assertEqual((bench._eval_r9(16.0, (-0.5, 0.0)), bench._eval_r9(16.0, (-0.5, 2.0))), (1.0, 0.0))

    def test_non_fitted_parameter_sign_regimes_and_extreme_small_x_stability(self) -> None:
        """Exercise non-fitted parameter signs (Ranks 1-10), extreme-small-x stability, and cancellation paths."""
        x_dy, x_amp, c_amp = 1.0 + 2.0 ** -40, 2.0 ** -54, 2.0 ** 54
        for fn, x, p, exp, tol in (
            (bench._eval_r1, 0.02, (0.84, 0.02, 0.38), 0.84 * (0.04 ** 0.38 + 0.02), 1e-14),
            (bench._eval_r1, x_dy, (1.0, -1.0, 0.5), 2.0 ** -20 + x_dy, 1e-14),
            (bench._eval_r1, 1e200, (1e-200, 0.0, 2.0), 1e200, 1e-12), (bench._eval_r1, x_amp, (1.0, 1.0, c_amp), math.e, 1e-12),
            (bench._eval_r3, 0.02, (-140.0, -0.02, 0.14, 0.89), 140.0 ** (0.04 ** 0.14 - 0.89), 1e-14),
            (bench._eval_r3, 1e-12, (2.0, 1.0, 1.0, 1.0), math.exp(-1e-12 * math.log(2.0)), 1e-14),
            (bench._eval_r3, x_amp, (2.0, 1.0, c_amp, 0.0), 2.0 ** (1.0 / math.e), 1e-12),
            (bench._eval_r4, 0.5, (0.35, 0.02, 0.34), abs(0.35 * 0.52) ** 0.34 + 0.5, 1e-14),
            (bench._eval_r4, 1e-200, (1e-200, 0.0, 0.25), 1e-100, 1e-12), (bench._eval_r4, 1e200, (1e200, 0.0, 0.6), 1e240, 1e-12),
            (bench._eval_r4, x_amp, (1.0, 1.0, c_amp), math.e, 1e-12),
            (bench._eval_r5, 0.02, (-0.30, 0.02, 0.42, -2.14), 0.30 ** (-2.14), 1e-14),
            (bench._eval_r5, 0.5, (-0.30, -0.02, 0.42, 2.14), (0.30 + 0.52 ** 0.42) ** 2.14, 1e-14),
            (bench._eval_r5, 1e-310, (1.0, 1.0, 1.0, 0.5), math.sqrt(1e-310), 1e-12),
            (bench._eval_r5, 1e-310, (1.0, 1.0, 2.0, 0.5), math.sqrt(2.0 * 1e-310), 1e-11),
            (bench._eval_r5, 1e-200, (0.0, 0.0, 2.0, 0.25), 1e-100, 1e-12), (bench._eval_r5, 1e200, (0.0, 0.0, 2.0, 0.25), 1e100, 1e-12),
            (bench._eval_r5, 2.0, (1.0, 0.0, 1e-80, 0.01), 0.1579094986211548, 1e-12),
            (bench._eval_r5, 2.0, (1.0, 0.0, 1e-300, 0.01), math.exp(0.01 * (math.log(1e-300) + math.log(math.log(2.0)))), 1e-12),
            (bench._eval_r5, 2.0, (1.0, 0.0, -300.0, 2.0 ** 300), math.exp(-1.0), 1e-14),
            (bench._eval_r5, 2.0, (-1.0, 0.0, -300.0, 2.0 ** 300), math.e, 1e-14),
            (bench._eval_r5, 2.0, (1.0, 0.0, -300.5, 2.0 ** 300), math.exp(-1.0 / math.sqrt(2.0)), 1e-14),
            (bench._eval_r5, 1.5, (0.0, 0.0, 2.0 ** -60, 2.0 ** 60), 1.5, 1e-14),
            (bench._eval_r6, 1.0 / 1420.0, (0.0, -1.0), 5.9284065593259319e306, 1e-13),
            (bench._eval_r6, 0.5, (0.02, 0.36), math.sqrt(0.5) * math.exp(0.5 * (0.52 ** 0.36)), 1e-14),
            (bench._eval_r6, x_amp, (1.0, c_amp), math.sqrt(x_amp) * math.exp(0.5 * math.e), 1e-12),
            (bench._eval_r7, 10.0, (1.87, 0.52), ((1.87 ** 10.0) / 10.0) ** 0.52 + 10.0, 1e-14),
            (bench._eval_r8, 0.5, (-0.0018, -0.72), math.sqrt(0.4982) - 0.36, 1e-14),
            (bench._eval_r8, 1e308, (1e308, 0.0), math.sqrt(2.0) * 1e154, 1e-14),
            (bench._eval_r8, 1.0, (2.0 ** -54, -1.0), 2.7755575615628914e-17, 1e-14),
            (bench._eval_r8, 1.0, (-(2.0 ** -54), -1.0), -2.7755575615628914e-17, 1e-14),
            (bench._eval_r8, 1.0, (2.0 ** -100, -1.0), 2.0 ** -101, 1e-14),
            (bench._eval_r9, 1.0, (-1.0 + 2.0 ** -30, 2.0), 2.0 ** -60, 1e-12),
            (bench._eval_r9, 1.0, (2.0 ** -55, 2.0 ** 55), math.e, 1e-12),
            (bench._eval_r10, 1e-310, (-0.53,), 5.011872336272722e-165, 1e-9),
        ):
            self._assert_rel_close(fn(x, p), exp, rel_tol=tol)

        for fn, x, p, exp in (
            (bench._eval_r3, 1.0, (0.0, 0.0, 1.0, 0.0), 0.0), (bench._eval_r3, 2.0, (0.0, 0.0, 2.0, 4.0), 1.0),
            (bench._eval_r3, 1e-300, (0.0, 0.0, 1.5, 0.0), 0.0), (bench._eval_r3, 0.25, (0.0, 0.0, 0.5, 0.5), 1.0),
            (bench._eval_r5, 2.0, (4.0, 0.0, 2.0, 0.01), 0.0), (bench._eval_r5, 2.0, (4.0, 0.0, 2.0, 0.0), 1.0),
            (bench._eval_r7, 0.5, (0.25, 1e90), 1.5), (bench._eval_r7, 1e308, (100.0, 1e-308), 1e308),
            (bench._eval_r7, 1e-308, (100.0, 1e-100), 1.0), (bench._eval_r8, 1.0, (0.0, -1.0), 0.0),
            (bench._eval_r10, 1e300, (-0.53,), 1e300),
        ):
            self.assertEqual(fn(x, p), exp)
        for fn, x, p in (
            (bench._eval_r3, 1.0, (0.0, 0.0, 1.0, 2.0)), (bench._eval_r3, 1e-300, (0.0, 0.0, 1.5, 5e-324)),
            (bench._eval_r3, 0.25, (0.0, 0.0, 0.5, math.nextafter(0.5, 1.0))), (bench._eval_r5, 2.0, (4.0, 0.0, 2.0, -1.0)),
            (bench._eval_r5, 0.0, (2.0, 4.0, 0.5, -1.0)), (bench._eval_r5, 0.5, (0.0, 0.5, -1.0, 0.0)), (bench._eval_r5, 0.5, (0.0, 0.5, 2.0, -1.0)),
        ):
            with self.assertRaises(ZeroDivisionError):
                fn(x, p)
        with self.assertRaises(OverflowError):
            bench._eval_r7(0.5, (math.nextafter(0.25, 1.0), 1e80))

        self.assertAlmostEqual(bench.model_log_slope(self.spec_by_rank[10], 1e-310), 0.53, delta=1e-9)
        self.assertAlmostEqual(bench.model_log_slope(self.spec_by_rank[7], 1e-310), 0.52, delta=1e-7)
        self.assertAlmostEqual(bench.log_slope(bench._eval_r5, (1.0, 1.0, 1.0, 0.5), 1e-310), 0.5, delta=1e-6)
        self.assertAlmostEqual(bench.log_slope(bench._eval_r5, (1.0, 0.0, -300.0, 2.0 ** 300), 2.0), 300.0, delta=1e-5)
        self.assertAlmostEqual(bench.log_slope(bench._eval_r5, (0.0, 0.0, 2.0 ** -60, 2.0 ** 60), 1.5), 1.0, delta=1e-9)
        self.assertAlmostEqual(bench.log_slope(bench._eval_r6, (1.0, c_amp), x_amp), 0.5 + 0.5 * math.e, delta=1e-4)
        self.assertAlmostEqual(bench.log_slope(bench._eval_r4, (1e200, 0.0, 0.6), 1e200), 0.6, delta=1e-6)
        self._assert_rel_close(bench.dy_rank10(1e-310), 2.6562923382245428e145, rel_tol=1e-9)
        self._assert_rel_close(bench.dy_rank7(1e-310), 3.280978191297005e148, rel_tol=1e-9)
        self.assertEqual((bench.dy_rank10(1e300), bench.dy_rank7(1e300), bench.dy_rank7(1e308, 1.0, 2.0), bench.dy_rank7(2.0, 1.0, 2.0)), (1.0, 1.0, 1.0, 0.75))
        for x_t in (0.1, 2.0):
            self._assert_rel_close(bench.dy_rank10(x_t, 0.5), _dec_deriv(10, x_t, (0.5,)), rel_tol=1e-12)

    def test_table_b1_all_13_counterexamples_and_explicit_status_classification(self) -> None:
        th = self.report["analytical_theorems"]
        ces = th["table_b1_counterexamples"]
        self.assertEqual(len(ces), 13)
        seen: set[tuple[int, str]] = set()
        for ce in ces:
            key = (ce["rank"], ce["limit"])
            self.assertIn(key, REFERENCE_TABLE_B1_CES)
            seen.add(key)
            _, _, params, claim, actual, px = REFERENCE_TABLE_B1_CES[key]
            self.assertEqual((ce["table_b1_claim"], ce["actual_limit"], ce["refutes_b1"]), (claim, actual, True))
            self._assert_rel_close(ce["probe_x"], px, rel_tol=1e-12)
            self.assertEqual(len(ce["params"]), len(params), msg=f"CE {key} param length")
            for gp, ep in zip(ce["params"], params, strict=True):
                self._assert_rel_close(gp, ep, rel_tol=1e-12)
            # Tight <1e-8 check against independently recomputed 60-digit Decimal slope:
            indep_s = _dec_log_slope(ce["rank"], ce["probe_x"], params)
            self.assertLess(abs(ce["probe_slope"] - round(indep_s, 6)), 1e-8, msg=f"CE {key} reported")
            self.assertLess(abs(bench.log_slope(self.spec_by_rank[ce["rank"]].eval_fn, params, ce["probe_x"]) - indep_s), 1e-8)
        self.assertEqual(seen, set(REFERENCE_TABLE_B1_CES.keys()))

        cls_by_rank = {c["rank"]: c for c in th["table_b1_classifications"]}
        for rank, cnt in ((1, 1), (2, 2), (3, 1), (4, 2), (5, 2), (6, 1), (7, 1), (8, 2), (9, 1)):
            self.assertEqual((cls_by_rank[rank]["status"], cls_by_rank[rank]["counterexample_count"]), ("disproved_by_counterexample", cnt))
        self.assertEqual(cls_by_rank[10]["status"], "proved_exact")
        self.assertEqual((cls_by_rank[10]["analytical_derivation"]["s_low_formula"], cls_by_rank[10]["analytical_derivation"]["s_high_formula"]), ("min(-t, 1)", "max(t/2, 1)"))
        self.assertEqual(
            cls_by_rank[10]["analytical_derivation"]["log_derivative_identity"],
            "s(x) = (x + u^t * t * (x^(3/2)/2 - 1) / (x^(3/2) + 1)) / (x + u^t) with u = sqrt(x) + 1/x",
        )
        self.assertIn("(x^(3/2)/2 - 1) / (x^(3/2) + 1)", cls_by_rank[10]["analytical_derivation"]["proof_summary"])
        r10_probes = cls_by_rank[10]["numerical_corroboration"]["regime_probes"]
        self.assertEqual(
            [(r["params"], r["expected_s_low"], r["expected_s_high"]) for r in r10_probes],
            [([-2.0], 1.0, 1.0), ([-1.0], 1.0, 1.0), ([0.5], -0.5, 1.0), ([2.0], -2.0, 1.0), ([3.0], -3.0, 1.5)],
        )
        def _r10_exact_slope(t_val: float, x_val: float) -> float:
            with decimal.localcontext() as ctx:
                ctx.prec = 80
                td, xd = decimal.Decimal.from_float(t_val), decimal.Decimal.from_float(x_val)
                x32 = xd * xd.sqrt()
                ut = _dpow(xd.sqrt() + decimal.Decimal(1) / xd, td)
                return float((xd + ut * td * (decimal.Decimal("0.5") * x32 - 1) / (x32 + 1)) / (xd + ut))
        for r in r10_probes:
            self.assertEqual(len(r["params"]), 1)
            t_val = float(r["params"][0])
            for fld, px in (("probe_s_low_1e-8", 1e-8), ("probe_s_high_1e8", 1e8)):
                exact_s = _r10_exact_slope(t_val, px)
                self.assertEqual(math.copysign(1.0, r[fld]), math.copysign(1.0, exact_s), msg=f"r10 {fld} sign t={t_val}")
                self.assertLess(abs(r[fld] - round(exact_s, 6)), 1e-8, msg=f"r10 {fld} value t={t_val}")
        r10 = self.spec_by_rank[10].eval_fn
        for t in (-2.0, -1.0, 0.0, 1.0, 2.0, 3.0):
            self.assertAlmostEqual(bench.log_slope(r10, (t,), 1e-8), min(-t, 1.0), delta=1e-3)
            self.assertAlmostEqual(bench.log_slope(r10, (t,), 1e8), max(0.5 * t, 1.0), delta=1e-3)
            for x in (0.05, 1.0, 12.0):
                ut = (math.sqrt(x) + 1.0 / x) ** t
                self.assertAlmostEqual((x + ut * t * (0.5 * (x ** 1.5) - 1.0) / (x ** 1.5 + 1.0)) / (x + ut), bench.log_slope(r10, (t,), x), places=6)

        self.assertEqual({c["rank"]: c["status"] for c in bench.classify_table_b1_rows(ces, exact_proofs={})}[10], "unclassified")
        self.assertEqual({c["status"] for c in bench.classify_table_b1_rows([], exact_proofs={})}, {"unclassified"})
        forged_r9 = {
            "rank": 9, "limit": "s_high", "params": [-0.22, -2.14], "table_b1_claim": "0 (all theta)", "actual_limit": "-inf",
            "probe_x": 440.0, "probe_slope": round(bench.log_slope(self.spec_by_rank[9].eval_fn, (-0.22, -2.14), 440.0), 6),
            "refutes_b1": True, "reason": "forged near-pole probe",
        }
        for bad_ces, bad_proofs in (
            ([ces[0], ces[0]], {}), ([ces[0], {**ces[0], "reason": "dup"}], {}), (ces, {1: bench.TABLE_B1_EXACT_PROOFS[10]}),
            ([], {10: replace(bench.TABLE_B1_EXACT_PROOFS[10], regime_checks=bench.TABLE_B1_EXACT_PROOFS[10].regime_checks[:4])}),
            ([{"rank": 1, "limit": "s_low"}], {}), ([{**ces[0], "refutes_b1": False}], {}), ([{**ces[0], "probe_slope": 0.0}], {}), ([forged_r9], {}),
        ):
            with self.assertRaises(ValueError):
                bench.classify_table_b1_rows(bad_ces, exact_proofs=bad_proofs)

    def test_exact_closed_form_monotonicity_proofs_and_summary_probabilities(self) -> None:
        proofs = {p["rank"]: p for p in self.report["analytical_theorems"]["global_monotonicity_proofs"]}
        self.assertEqual(set(proofs.keys()), {7, 10})
        x7, x10 = bench.exact_min_x_rank7(), bench.exact_min_x_rank10()
        self.assertAlmostEqual(x7, 3.813075492519385, places=10)
        self.assertAlmostEqual(bench.dy_rank7(x7), 0.890356688751864, places=10)
        self.assertAlmostEqual(x10, 3.049508598879798, places=10)
        self.assertAlmostEqual(bench.dy_rank10(x10), 0.968966213457257, places=10)
        self.assertEqual((proofs[7]["analytical_lower_bound"], proofs[7]["exact_min_derivative"], proofs[7]["exact_min_derivative_x"]), (0.753109, 0.890357, 3.813075))
        self.assertEqual((proofs[10]["analytical_lower_bound"], proofs[10]["exact_min_derivative"], proofs[10]["exact_min_derivative_x"]), (0.735, 0.968966, 3.049509))
        self.assertAlmostEqual(proofs[7]["numerical_corroboration"]["wide_log_grid_min_derivative"], 0.890357, delta=1e-5)
        self.assertAlmostEqual(proofs[10]["numerical_corroboration"]["wide_log_grid_min_derivative"], 0.968966, delta=1e-5)

        # Direct independent central-difference + 60-digit Decimal derivative checks across full domain (kills dy_rank7 sign flip on 6<x<10):
        probe_xs = (0.05, 0.5, 1.0, 3.0495085989, 3.8130754925, 8.0, 25.0, 200.0)
        for rank, x_star, dy_fn in ((7, x7, bench.dy_rank7), (10, x10, bench.dy_rank10)):
            h = 1e-6
            self.assertAlmostEqual((dy_fn(x_star + h) - dy_fn(x_star - h)) / (2.0 * h), 0.0, delta=1e-9)
            spec = self.spec_by_rank[rank]
            for x in probe_xs:
                dx = x * 1e-6
                fd_dy = (spec.eval_fn(x + dx, spec.params) - spec.eval_fn(x - dx, spec.params)) / (2.0 * dx)
                got_dy = dy_fn(x)
                self.assertAlmostEqual(got_dy, fd_dy, places=6, msg=f"r{rank} fd x={x}")
                self._assert_rel_close(got_dy, _dec_deriv(rank, x, spec.params), rel_tol=1e-12, msg=f"r{rank} dec x={x}")
                self.assertGreater(got_dy, proofs[rank]["analytical_lower_bound"])
        self.assertAlmostEqual(bench.dy_rank7(8.0), 0.94317579025, places=10)

        s = self.report["summary"]
        self.assertEqual(
            (s["total_esr_models"], s["benchmark_global_physical_criteria_pass_ranks"], s["benchmark_strict_mond_criteria_pass_ranks"],
             s["table_b1_disproved_ranks"], s["table_b1_proved_exact_ranks"], s["table_b1_unclassified_ranks"]),
            (10, [7, 10], [], list(range(1, 10)), [10], []),
        )
        self._assert_rel_close(s["printed_floor_models_prob_sum"], 0.99615000018, rel_tol=1e-11)
        self._assert_rel_close(s["printed_top10_prob_sum"], 0.996150002098, rel_tol=1e-12)
        self._assert_rel_close(s["passing_phys_posterior_weight"], 3.22e-10, rel_tol=1e-9)

    def test_validation_and_cli_json_matches_independent_references(self) -> None:
        # Exact analytic log_slope for _eval_r3 subnormals + ValueError for generic subnormal/overflow lambdas:
        for p_r3, x_r3, exp_s in (
            ((0.5, 0.0, -2.0, 0.0), 0.0306, 2.0 * math.log(2.0) / (0.0306 ** 2)),
            ((0.5, 0.0, 1.0, 0.0), 1060.0, -1060.0 * math.log(2.0)),
            ((0.5, 0.0, 1.0, 0.0), 1074.0, -1074.0 * math.log(2.0)),
        ):
            self._assert_rel_close(bench.log_slope(bench._eval_r3, p_r3, x_r3), exp_s, rel_tol=1e-12)
        for fn_u, x_u in ((lambda x, _p: 2.0 ** (-x), 1060.0), (lambda x, _p: 2.0 ** (-x), 1074.0), (lambda x, _p: 2.0 ** x, 1000.0)):
            with self.assertRaises(ValueError):
                bench.log_slope(fn_u, (), x_u)

        for fn, p, x, kw in (
            (bench._eval_r1, (0.84, -0.02, 0.38), 0.0, {}), (bench._eval_r1, (0.0, -0.02, 0.38), 1.0, {}),
            (bench._eval_r10, (-0.53,), 1.0, {"h": 0.0}), (bench._eval_r2, (-0.99, 0.64, 0.36), 0.03, {"h": 2e-16}),
            (bench._eval_r2, (-0.99, 0.64, 0.36), 0.03, {"h": 0.05}), (bench._eval_r3, (0.0, 0.0, 1.5, 0.0), 1e-300, {}),
            (bench._eval_r2, (-1.001, 1.001, 1.0), 1.0, {}), (bench._eval_r2, (-1.000001, 1.000001, 0.9), 1.0, {}),
            (bench._eval_r1, (1.0, -1.0, 0.9), 1.0, {}), (bench._eval_r3, (2.0, 1.0, 0.9, 0.5), 1.0, {}),
            (bench._eval_r4, (1.0, -1.0, 0.9), 1.0, {}), (bench._eval_r5, (-0.3, 1.0, 0.9, 2.0), 1.0, {}),
            (bench._eval_r5, (0.5, 1.0, 0.5, 0.9), 0.75, {}), (bench._eval_r6, (-1.0, 0.9), 1.0, {}),
            (bench._eval_r8, (-1.0, 0.72), 1.0, {}), (bench._eval_r9, (-0.5, -2.0), 16.0, {}),
        ):
            with self.assertRaises(ValueError):
                bench.log_slope(fn, p, x, **kw)
        with self.assertRaises(ValueError):
            bench.audit_model(replace(bench.MODELS[9], params=(0.0,)))

        unit_mls = bench.BASELINES[0]
        self.assertEqual(bench.evaluate_physical_criteria(unit_mls), (True, True))
        self.assertEqual(bench.evaluate_physical_criteria(replace(unit_mls, exact_s_low=0.505)), (True, False))
        for fld, bad in (("exact_y_over_x_inf", 0.84), ("exact_y_zero", 1e-4), ("singularity_kind", "cusp"),
                         ("global_monotonicity_proved", False), ("global_boost_monotonicity_proved", False), ("global_super_newtonian_proved", False)):
            self.assertEqual(bench.evaluate_physical_criteria(replace(unit_mls, **{fld: bad})), (False, False))

        for rank in (1, 2, 6, 9):
            spec = self.spec_by_rank[rank]
            sx = spec.singularity_x
            assert sx is not None
            for probe in (sx, sx * (1.0 - 5e-7), sx * (1.0 + 5e-7)):
                with self.assertRaises(ValueError):
                    bench.model_log_slope(spec, probe)
        u_hc = 0.02 - 0.019999
        self.assertAlmostEqual(bench.model_log_slope(bench.MODELS[0], 0.019999), 0.019999 * (-0.38 * (u_hc ** -0.62) + 1.0) / ((u_hc ** 0.38) + 0.019999), delta=1e-3)
        # Analytic log-slope accuracy even at h=1e-12 across extreme small x and SPARC interior:
        m7 = bench.MODELS[6]
        for x_p, ref_s in (
            (1e-113, 0.52),
            (1e-60, 0.52),
            (0.018819569241357137, 0.018819569241357137 * bench.dy_rank7(0.018819569241357137) / m7.eval_fn(0.018819569241357137, m7.params)),
        ):
            self._assert_rel_close(bench.model_log_slope(m7, x_p, h=1e-12), ref_s, rel_tol=1e-12, msg=f"r7 analytic h=1e-12 x={x_p}")
            self._assert_rel_close(bench.model_log_slope(m7, x_p), ref_s, rel_tol=1e-12, msg=f"r7 analytic default x={x_p}")
        for spec in list(bench.MODELS) + list(bench.BASELINES):
            for x_chk in (0.15, 2.5, 25.0):
                self._assert_rel_close(bench.model_log_slope(spec, x_chk, h=1e-12), _dec_log_slope(spec.rank, x_chk, spec.params), rel_tol=1e-11, msg=f"analytic r{spec.rank} x={x_chk}")

        buf_txt, buf_json = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(buf_txt):
            self.assertEqual(bench.main([]), 0)
        cli_lines = buf_txt.getvalue().splitlines()
        hdr_idx = next(i for i, ln in enumerate(cli_lines) if ln.startswith("Rk |"))
        cli_ranks: list[int] = []
        for ln in cli_lines[hdr_idx + 2 :]:
            if not ln.strip():
                break
            cols = [c.strip() for c in ln.split("|")]
            rank = 0 if cols[0] == "M1" else (-1 if cols[0] == "MF" else int(cols[0]))
            cli_ranks.append(rank)
            ref = REFERENCE_MODELS[rank]
            comp_r, dl_r, y0, slo, shi, yxi, skind, sx, flags, mets = ref[3], ref[6], ref[8], ref[9], ref[10], ref[11], ref[12], ref[13], ref[21], ref[22]
            self.assertEqual(
                cols[1:],
                ["—" if comp_r is None else str(comp_r), "—" if dl_r is None else f"{dl_r[3]:.1f}", f"{y0:.4f}", f"{slo:.3f}", str(shi), str(yxi),
                 "none" if sx is None else f"{skind}@{sx:.4g}", str(flags[0]), str(flags[2]), str(flags[4]),
                 f"{mets[2]:.4f}", f"{mets[3]:.4f}", "PASS" if flags[7] else "FAIL"],
            )
        self.assertEqual(cli_ranks, [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 0, -1])

        with contextlib.redirect_stdout(buf_json):
            self.assertEqual(bench.main(["--json"]), 0)
        raw = buf_json.getvalue()
        self.assertNotIn("NaN", raw)
        self.assertNotIn("Infinity", raw)
        parsed = json.loads(raw, object_pairs_hook=_no_duplicate_keys)
        parsed_rows = {r["rank"]: r for r in list(parsed["esr_models"]) + list(parsed["baselines"])}
        for rank in REFERENCE_MODELS:
            self._assert_row_matches_reference(rank, parsed_rows[rank])

    def test_published_contribution_json_matches_run_benchmark(self) -> None:
        contrib_path = ROOT / "contributions" / "sparc-rar-2" / "sparc-rar-ten-model-benchmark.json"
        raw_bytes = contrib_path.read_bytes()
        self.assertLessEqual(len(raw_bytes), 128 * 1024)
        self.assertFalse(raw_bytes.startswith(b"\xef\xbb\xbf"))
        raw_text = raw_bytes.decode("utf-8")
        for forbidden in ("NaN", "Infinity", "C:\\\\", "D:\\\\", "/Users/", "/home/"):
            self.assertNotIn(forbidden, raw_text)

        payload = json.loads(raw_text, object_pairs_hook=_no_duplicate_keys)
        self.assertEqual((payload["task"], payload["source"], payload["kind"]), ("sparc-rar-2", "src-sparc-rar-2", "counterexample"))
        draft = payload["draft"]
        summary_text, artifact, evidence_text = draft["summary"], draft["artifact"], "\n".join(draft["evidence"])
        self.assertTrue(summary_text.strip() and artifact.strip() and draft["evidence"] and draft["limitations"])

        # Verdict counts across summary, artifact, and evidence (kills 9/10 -> 8/10 anywhere) + probabilities & minima:
        s = self.report["summary"]
        n_dis, n_prv, n_unc = len(s["table_b1_disproved_ranks"]), len(s["table_b1_proved_exact_ranks"]), len(s["table_b1_unclassified_ranks"])
        n_phys, n_mond = len(s["benchmark_global_physical_criteria_pass_ranks"]), len(s["benchmark_strict_mond_criteria_pass_ranks"])
        for needle, hay in (
            (f"{n_dis}/10 Table B1 rows are disproved", summary_text), (f"{n_phys}/10 ESR models", summary_text),
            (f"{n_mond}/10 satisfy strict MOND", summary_text), (f"P={s['passing_phys_posterior_weight']:.2e}", summary_text),
            (f"**{n_dis}/10 (Ranks 1–9)**", artifact), (f"**{n_prv}/10 (Rank 10)**", artifact),
            (f"**{n_unc}/10** are `unclassified`", artifact), (f"**{n_phys}/10** ESR pass", artifact),
            (f"**{n_mond}/10** satisfy strict MOND", artifact), (f"{n_dis}/10 rows (Ranks 1-9) disproved_by_counterexample", evidence_text),
            (f"{n_unc}/10 unclassified", evidence_text), (str(s["printed_floor_models_prob_sum"]), artifact),
            (str(s["printed_top10_prob_sum"]), artifact),
        ):
            self.assertIn(needle, hay)
        for m in re.finditer(r"(\d+)/10\s+(?:Table B1 rows|rows|\(Ranks)", summary_text + "\n" + artifact + "\n" + evidence_text):
            self.assertEqual(int(m.group(1)), n_dis)
        for mp in self.report["analytical_theorems"]["global_monotonicity_proofs"]:
            for val in (f"{mp['exact_min_derivative_x_full']:.15f}", f"{mp['exact_min_derivative_full']:.15f}", f"{mp['analytical_lower_bound']:.3f}"):
                self.assertIn(val, artifact)

        def _parse_md_table(prefix: str) -> list[list[str]]:
            lines = artifact.splitlines()
            idx = next(i for i, ln in enumerate(lines) if ln.strip().startswith(prefix))
            rows, j = [], idx + 2
            while j < len(lines) and lines[j].strip().startswith("|"):
                rows.append([c.strip() for c in re.split(r"(?<!\\)\|", lines[j].strip()[1:-1])])
                j += 1
            return rows

        def _parse_num(tok: str) -> float:
            tok = tok.strip().strip("$`").strip()
            if tok == "e^{-1}":
                return math.exp(-1.0)
            m = re.fullmatch(r"([+-]?\d+(?:\.\d+)?)\s*\\times\s*10\^\{([+-]?\d+)\}", tok)
            if m:
                return float(m.group(1)) * (10.0 ** int(m.group(2)))
            m = re.fullmatch(r"10\^\{?([+-]?\d+)\}?", tok)
            if m:
                return 10.0 ** int(m.group(1))
            if "/" in tok:
                a, b = tok.split("/", 1)
                return float(a) / float(b)
            return float(tok)

        _parse_tuple = lambda cell: tuple(_parse_num(p) for p in cell.strip().strip("$").strip()[1:-1].split(",") if p.strip())

        # 1. Rank 2 classification predicates + 6-row regime table (condition, s_+, AND lim y/x):
        self.assertIn("(B > 1 and c > 0) or (0 < B < 1 and a == 0 and c < 0)", summary_text)
        self.assertIn("(B > 1 and c > 0) or (0 < B < 1 and a == 0 and c < 0)", evidence_text)
        self.assertIn(r"\mathbf{(B > 1 \text{ and } c > 0) \;\text{ or }\; (0 < B < 1 \text{ and } a = 0 \text{ and } c < 0)}", artifact)
        r2_rows = _parse_md_table("| Regime ($B =")
        self.assertEqual(len(r2_rows), 6)
        cond_b0 = r"$1$ (if $a\neq 0$ or $c\ge 0$; undefined for $a=0, c<0$)"
        expected_r2_rows = (
            (r"$(B > 1 \text{ and } c > 0)$ **or** $(0 < B < 1 \text{ and } a = 0 \text{ and } c < 0)$", r"$\exp(c x\ln B)$", r"$+\infty$", r"$+\infty$"),
            (r"$0 < B < 1, a \neq 0$ (any $c$, including $c < 0$ where $c\ln B > 0$)", r"$\|a\|^c + x$", "$1$", "$1$"),
            (r"$0 < B < 1, a = 0, c > 0$ **or** $B > 1, c < 0$ (any $a$)", r"$x + e^{cx\ln B}$", "$1$", "$1$"),
            (r"$B = 1$ ($a \neq -1$ or $c \ge 0$) **or** $c = 0$ (any $B > 0$)", r"$\|1+a\|^c + x$ (or $1 + x$)", "$1$", "$1$"),
            (r"**Singular/edge**: $B = 0$", r"$\|a\|^c + x$", cond_b0, cond_b0),
            (r"**Singular/edge**: $B = 1, a = -1, c < 0$", r"$0^c + x$ (undefined)", "—", "—"),
        )
        for i, exp_quad in enumerate(expected_r2_rows):
            self.assertEqual((r2_rows[i][0], r2_rows[i][1], r2_rows[i][2], r2_rows[i][3]), exp_quad, msg=f"Rank 2 regime row {i}")

        # Verify signed DL rounding offsets in artifact against computed dl_components["sum_diff"]:
        self.assertIn(
            f"signed rounding offsets `{self.all_rows[2]['dl_components']['sum_diff']:+.1f}` (Rank 2), "
            f"`{self.all_rows[6]['dl_components']['sum_diff']:+.1f}` (Rank 6), and "
            f"`{self.all_rows[-1]['dl_components']['sum_diff']:+.1f}` (fitted MLS)",
            artifact,
        )

        # 2. Table 1 (12 rows: published formula, exact parameter arity & values, complexity, prob, DL):
        expected_t1_formulas = {
            1: r"$\theta_0(\|\theta_1 + x\|^{\theta_2} + x)$", 2: r"$\|\|\theta_1\|^x + \theta_0\|^{\theta_2} + x$",
            3: r"$\|\theta_0\|^{\|\theta_1 - x\|^{\theta_2} - \theta_3}$", 4: r"$\|\theta_0(\theta_1 + x)\|^{\theta_2} + x$",
            5: r"$\|\theta_0 - \|\theta_1 - x\|^{\theta_2}\|^{\theta_3}$", 6: r"$\sqrt{x}\exp(\|\theta_0 + x\|^{\theta_1}/2)$",
            7: r"$(\|\theta_0\|^x / x)^{\theta_1} + x$", 8: r"$\sqrt{\|\theta_0 + x\|} + \theta_1 x$",
            9: r"$\|\theta_0 + x^{-1/4}\|^{\theta_1}$", 10: r"$(\sqrt{x} + 1/x)^{\theta_0} + x$",
            0: r"$x / (1 - e^{-\sqrt{x}})$ (unit MLS control, not in Table 1)", -1: r"$x / (1 - e^{-\sqrt{x/1.13}})$ (RAR IF, Table 1 rounded fit)",
        }
        t1_rows = _parse_md_table("| Rk | Formula (Table 1, p. 8)")
        self.assertEqual(len(t1_rows), 12)
        seen_t1_ranks: set[int] = set()
        for cells in t1_rows:
            rank = 0 if cells[0] == "M1" else (-1 if cells[0] == "MF" else int(cells[0]))
            seen_t1_ranks.add(rank)
            row = self.all_rows[rank]
            self.assertEqual(cells[1], expected_t1_formulas[rank], msg=f"Table 1 formula rank {rank}")
            md_params = _parse_tuple(cells[2])
            self.assertEqual(len(md_params), len(row["params"]), msg=f"Table 1 param arity rank {rank}")
            for gp, ep in zip(md_params, row["params"], strict=True):
                self._assert_rel_close(gp, ep, rel_tol=1e-12)
            self.assertEqual(cells[3], "—") if row["complexity"] is None else self.assertEqual(int(cells[3]), row["complexity"])
            self.assertEqual(cells[4], "—") if row["prob"] is None else self._assert_rel_close(_parse_num(cells[4]), row["prob"], rel_tol=1e-12)
            dl_tot = row["dl_components"]["total"]
            self.assertEqual(cells[5], "—") if dl_tot is None else self.assertEqual(_parse_num(cells[5]), dl_tot)
        self.assertEqual(seen_t1_ranks, set(REFERENCE_MODELS.keys()))

        # 3. 12-row diagnostic table (all numerical & boolean columns, singularity, and sub-Newtonian crossing endpoints):
        sub_eps = {r: [float(tok) for tok in re.findall(r"\d+\.\d+", self.all_rows[r]["analytical"]["sub_newtonian_intervals"])] for r in REFERENCE_MODELS}
        mb = lambda r: self.all_rows[r]["finite_grid_diagnostics"]["sparc_min_boost"]
        expected_diag_sub_vals: dict[int, list[float]] = {
            1: [sub_eps[1][0], sub_eps[1][1], mb(1), sub_eps[1][2]], 2: [mb(2)], 3: [mb(3)], 4: [mb(4)],
            5: [sub_eps[5][0]], 6: [sub_eps[6][0], sub_eps[6][1]], 7: [], 8: [sub_eps[8][2]],
            9: [sub_eps[9][0], sub_eps[9][1], sub_eps[9][2]], 10: [], 0: [], -1: [],
        }
        diag_rows = _parse_md_table("| Rk | $y(0^+)$")
        self.assertEqual(len(diag_rows), 12)
        for cells in diag_rows:
            rank = 0 if cells[0] == "M1" else (-1 if cells[0] == "MF" else int(cells[0]))
            an, fg = self.all_rows[rank]["analytical"], self.all_rows[rank]["finite_grid_diagnostics"]
            self.assertEqual(
                [cells[1].strip("`"), cells[2].strip("`"), cells[3].strip("`"), cells[4].strip("`"),
                 cells[9].strip("`"), cells[10].strip("`"), cells[11].strip("*")],
                [f"{an['exact_y_zero']:.4f}", f"{an['exact_s_low']:.3f}", str(an["exact_s_high"]), str(an["exact_y_over_x_inf"]),
                 f"{fg['max_dex_vs_mls_unit']:.4f}", f"{fg['max_dex_vs_mls_fit']:.4f}",
                 "PASS" if an["passes_benchmark_global_physical_criteria"] else "FAIL"],
            )
            self.assertTrue(cells[5].startswith(an["singularity_kind"]))
            if an["singularity_x"] is not None:
                m_sx = re.search(r"`(\d+\.\d+)`", cells[5])
                self.assertIsNotNone(m_sx)
                assert m_sx is not None
                dec = len(m_sx.group(1).split(".", 1)[1])
                self.assertEqual(m_sx.group(1), f"{an['singularity_x']:.{dec}f}")
            for col, flag in ((6, fg["sparc_non_monotone_y"]), (7, fg["sparc_sub_newtonian"]), (8, fg["sparc_non_monotone_boost"])):
                self.assertTrue(cells[col].startswith("Yes" if flag else "No"))
            sub_toks = re.findall(r"\d+\.\d+", cells[7])
            self.assertEqual(len(sub_toks), len(expected_diag_sub_vals[rank]), msg=f"diag sub-Newtonian tokens r{rank}")
            for tok, ref_v in zip(sub_toks, expected_diag_sub_vals[rank], strict=True):
                dec = len(tok.split(".", 1)[1])
                self.assertEqual(tok, f"{ref_v:.{dec}f}", msg=f"diag sub-Newtonian r{rank} token {tok}")

        # Verify Rank 6 negative-derivative interval in both diag table and Section 4 prose against independent root:
        r6_root = _bisect_root(lambda x: 0.5 / x - 0.18 * ((0.02 - x) ** -0.64), 0.019, 0.01999)
        self.assertIn(f"Yes (`{r6_root:.5f}–0.02`)", next(c[6] for c in diag_rows if c[0] == "6"))
        self.assertIn(f"Rank 6 on `({r6_root:.6f}, 0.02)`", artifact)

        # Verify ALL numerical crossing endpoints in Section 4 prose against report intervals:
        m_sec4 = re.search(r"Sub-Newtonian crossings[^\n]+", artifact)
        self.assertIsNotNone(m_sec4)
        assert m_sec4 is not None
        sec4_toks = re.findall(r"\d+\.\d+", m_sec4.group(0))
        sec4_expected = [
            sub_eps[1][0], sub_eps[1][1], mb(1), self.all_rows[1]["analytical"]["singularity_x"], sub_eps[1][2],
            sub_eps[3][0], sub_eps[3][1], mb(3), sub_eps[5][0], sub_eps[6][0], sub_eps[6][1], mb(6),
            sub_eps[8][0], sub_eps[8][1], sub_eps[8][2],
            sub_eps[9][0], sub_eps[9][1], self.all_rows[9]["analytical"]["singularity_x"], sub_eps[9][2], 0.22 ** (-2.14),
        ]
        self.assertEqual(len(sec4_toks), len(sec4_expected))
        for tok, ref_v in zip(sec4_toks, sec4_expected, strict=True):
            dec = len(tok.split(".", 1)[1])
            self.assertEqual(tok, f"{ref_v:.{dec}f}", msg=f"Sec 4 crossing endpoint {tok}")

        # 4. 13-row Table B1 counterexample table (with strict parameter arity AND exact printed Table B1 condition):
        expected_b1_cells = {
            (1, "s_low"): r"`0` ($\forall\theta$)",
            (2, "s_low"): r"`0` ($\forall\theta$)",
            (2, "s_high"): r"`1` ($\|\theta_1\|\le 1$)",
            (3, "s_low"): r"`0` ($\forall\theta$)",
            (4, "s_low"): r"`0` ($\forall\theta$)",
            (4, "s_high"): r"`2` ($\theta_2\ge 1$)",
            (5, "s_low"): r"`0` ($\forall\theta$)",
            (5, "s_high"): r"`0` ($\theta_2<0$)",
            (6, "s_low"): r"`0.5` ($\forall\theta$)",
            (7, "s_low"): r"`-1` ($\theta_1\ge -1$)",
            (8, "s_low"): r"`0` ($\forall\theta$)",
            (8, "s_high"): r"`1` ($\forall\theta$)",
            (9, "s_high"): r"`0` ($\forall\theta$)",
        }
        ce_rows = _parse_md_table("| Rk | Lim | Witness")
        live_ces = self.report["analytical_theorems"]["table_b1_counterexamples"]
        self.assertEqual(len(ce_rows), len(live_ces))
        lim_map = {"$s_-$": "s_low", "$s_+$": "s_high"}
        for cells, live_ce in zip(ce_rows, live_ces, strict=True):
            ce_key = (live_ce["rank"], live_ce["limit"])
            self.assertEqual((int(cells[0]), lim_map[cells[1]], cells[4].strip("`")), (live_ce["rank"], live_ce["limit"], live_ce["actual_limit"]))
            self.assertEqual(cells[3], expected_b1_cells[ce_key], msg=f"Table B1 claim condition {ce_key}")
            md_ce_params = _parse_tuple(cells[2])
            self.assertEqual(len(md_ce_params), len(live_ce["params"]), msg=f"Table B1 CE param arity r{live_ce['rank']} {live_ce['limit']}")
            for gp, ep in zip(md_ce_params, live_ce["params"], strict=True):
                self._assert_rel_close(gp, ep, rel_tol=1e-12)
            m_cl = re.match(r"`([^`]+)`", cells[3])
            self.assertIsNotNone(m_cl)
            assert m_cl is not None
            self.assertEqual(float(m_cl.group(1)), bench._parse_claimed_slope(live_ce["table_b1_claim"]))
            p_left, p_right = cells[5].strip("$").split("\\to", 1)
            self._assert_rel_close(_parse_num(p_left), live_ce["probe_x"], rel_tol=1e-12)
            self.assertEqual(p_right.strip(), f"{live_ce['probe_slope']:+.4f}")
        self.assertIn("s(x) = (x + u^t * t * (x^(3/2)/2 - 1)/(x^(3/2)+1)) / (x + u^t)", artifact)


if __name__ == "__main__":
    unittest.main()
