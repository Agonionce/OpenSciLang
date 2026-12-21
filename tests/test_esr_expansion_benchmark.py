"""Unit tests for the unified 5-model ESR expansion history benchmark."""
from __future__ import annotations

from dataclasses import dataclass, replace
import json, math, re, subprocess, sys, unittest
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.esr_expansion_benchmark import (  # noqa: E402
    ESR_FITS, LCDM_BASELINES, OBS_GRID_POINTS, _PUBLISHED_SPECS,
    _derive_high_z_regime, _future_and_phantom, audit_fit,
    evaluate_log, exact_i3_stationary_extrema, exact_x_for_slope,
    is_strictly_positive_domain, lambert_w0, lambert_w0_from_log, run_benchmark,
)

EXPECTED_SOURCE = "arXiv:2211.11461v2 (Bartlett, Desmond & Ferreira, 2023-05-29, p. 9 Tables I & II)"
EXPECTED_UNITS = {"x": "1 + z (dimensionless)", "y": "H(z)^2 [km^2 s^-2 Mpc^-2]"}
EXPECTED_COEFF_ASSUMPTION = "Conditional on treating Table I-II rounded maximum-likelihood coefficients as exact."
EXPECTED_OBS_GRID = (
    "401-point uniform grid on adopted benchmark comparison window "
    "[0, z_obs_max] (CC [0, 2], Pantheon+ [0, 2.26]; raw ranges: CC 0.07<=z<=1.965, "
    "Pantheon+ ~0.001<=z<=2.26)"
)
EXPECTED_ROUNDING_NOTE = (
    "Display-rounding sensitivity checks on printed Table I-II ML coefficients; "
    "not statistical confidence intervals."
)


@dataclass(frozen=True)
class ReferenceFit:
    table: str
    model_key: str
    rank: int
    formula: str
    theta0: float
    theta1: float | None
    k_printed: int
    k_tree: int
    n_ops: int
    dl: tuple[float, float, float, float]
    dl_sum_residual: float
    mdl_diff: float
    unit_covariant: bool
    complexity_misprint: bool
    accelerates_at_z0: bool
    has_phantom: bool
    phantom_x_max: float | None
    high_z_class: str
    z_obs_max: float
    H0: float
    q0: float
    w0: float
    z_tr: float | None
    z_dec: float | None
    R_obs: float
    sampled_max: float
    obs_w_eff: float
    cmb_w_eff: float
    future_w_eff: float
    w_eff_min: float
    lg_cmb: float
    lg_bbn: float | None
    bbn_lglg_r: float | None
    bbn_lglg: float | None
    H_fut: float


# Independent primary-source & numerical reference fixtures for all 9 published fits
# (Table I-II of arXiv:2211.11461v2, treating printed rounded ML coefficients as exact).
REFERENCE_SPECS: dict[tuple[str, str], ReferenceFit] = {
    ("CC", "lcdm-cc"): ReferenceFit(
        table="Table I", model_key="lcdm", rank=39, formula="theta_0 + theta_1*x^3",
        theta0=3164.02, theta1=1481.71, k_printed=9, k_tree=9, n_ops=4,
        dl=(7.28, 12.48, 3.76, 23.51), dl_sum_residual=0.01, mdl_diff=0.0,
        unit_covariant=True, complexity_misprint=False, accelerates_at_z0=True,
        has_phantom=False, phantom_x_max=None, high_z_class="matter-x^3", z_obs_max=2.0,
        H0=68.159592134930, q0=-0.521589717870, w0=-0.681059811913,
        z_tr=0.622440085727, z_dec=None, R_obs=1.0, sampled_max=0.0,
        obs_w_eff=-0.073291778424, cmb_w_eff=-1.599978260991e-9, future_w_eff=-1.0, w_eff_min=-1.0,
        lg_cmb=0.0, lg_bbn=0.0, bbn_lglg_r=None, bbn_lglg=1.479586296423, H_fut=56.249622220954,
    ),
    ("Pantheon+", "lcdm-pantheon"): ReferenceFit(
        table="Table II", model_key="lcdm", rank=37, formula="theta_0 + theta_1*x^3",
        theta0=3591.09, theta1=1773.63, k_printed=9, k_tree=9, n_ops=4,
        dl=(701.85, 12.48, 8.81, 723.13), dl_sum_residual=0.01, mdl_diff=0.0,
        unit_covariant=True, complexity_misprint=False, accelerates_at_z0=True,
        has_phantom=False, phantom_x_max=None, high_z_class="matter-x^3", z_obs_max=2.26,
        H0=73.244248920990, q0=-0.504085022145, w0=-0.669390014763,
        z_tr=0.593912291562, z_dec=None, R_obs=1.0, sampled_max=0.0,
        obs_w_eff=-0.055213363587, cmb_w_eff=-1.517054926126e-9, future_w_eff=-1.0, w_eff_min=-1.0,
        lg_cmb=0.0, lg_bbn=0.0, bbn_lglg_r=None, bbn_lglg=1.480709055344, H_fut=59.925704000871,
    ),
    ("CC", "esr-expansion-i-2"): ReferenceFit(
        table="Table I", model_key="i-2", rank=2, formula="|theta_0|^(x^theta_1)",
        theta0=3982.43, theta1=0.22, k_printed=5, k_tree=5, n_ops=3,
        dl=(7.97, 5.49, 5.24, 18.70), dl_sum_residual=0.0, mdl_diff=-4.81,
        unit_covariant=False, complexity_misprint=False, accelerates_at_z0=True,
        has_phantom=False, phantom_x_max=None, high_z_class="stretched-exp-blowup", z_obs_max=2.0,
        H0=63.106497288314, q0=-0.088138778880, w0=-0.392092519253,
        z_tr=0.521044990393, z_dec=223.323636188238, R_obs=0.943261283657, sampled_max=0.074136224827,
        obs_w_eff=-0.225887351212, cmb_w_eff=1.838119632514, future_w_eff=-1.0, w_eff_min=-1.0,
        lg_cmb=2.255889883746, lg_bbn=156.8203580635, bbn_lglg_r=2.195402441134, bbn_lglg=2.536320373023, H_fut=1.0,
    ),
    ("Pantheon+", "esr-expansion-i-2"): ReferenceFit(
        table="Table II", model_key="i-2", rank=2, formula="|theta_0|^(x^theta_1)",
        theta0=5280.11, theta1=0.16, k_printed=9, k_tree=5, n_ops=3,
        dl=(705.11, 5.49, 8.41, 719.01), dl_sum_residual=0.0, mdl_diff=-4.12,
        unit_covariant=False, complexity_misprint=True, accelerates_at_z0=True,
        has_phantom=False, phantom_x_max=None, high_z_class="stretched-exp-blowup", z_obs_max=2.26,
        H0=72.664365406986, q0=-0.314263823215, w0=-0.542842548810,
        z_tr=9.568621972660, z_dec=10138.725684853114, R_obs=0.695237555510, sampled_max=0.304762444490,
        obs_w_eff=-0.447692909497, cmb_w_eff=0.402012138544, future_w_eff=-1.0, w_eff_min=-1.0,
        lg_cmb=-0.478804973071, lg_bbn=36.1406190991, bbn_lglg_r=1.557995587877, bbn_lglg=2.010851386143, H_fut=1.0,
    ),
    ("CC", "esr-expansion-i-3"): ReferenceFit(
        table="Table I", model_key="i-3", rank=3, formula="theta_0*|theta_1|^(-x)",
        theta0=1414.43, theta1=0.31, k_printed=5, k_tree=5, n_ops=4,
        dl=(7.57, 6.93, 5.58, 20.08), dl_sum_residual=0.0, mdl_diff=-3.43,
        unit_covariant=True, complexity_misprint=False, accelerates_at_z0=True,
        has_phantom=False, phantom_x_max=None, high_z_class="exponential-blowup", z_obs_max=2.0,
        H0=67.547593734750, q0=-0.414408509249, w0=-0.609605672832,
        z_tr=0.707675087144, z_dec=4.123025261433, R_obs=1.048711930663, sampled_max=0.048711930663,
        obs_w_eff=0.171182981503, cmb_w_eff=428.824154211581, future_w_eff=-1.0, w_eff_min=-1.0,
        lg_cmb=275.432615689032, lg_bbn=254319139.82709, bbn_lglg_r=8.405379046013, bbn_lglg=8.706409067438, H_fut=37.608908519126,
    ),
    ("Pantheon+", "esr-expansion-i-3"): ReferenceFit(
        table="Table II", model_key="i-3", rank=3, formula="theta_0*|theta_1|^(-x)",
        theta0=1694.95, theta1=0.32, k_printed=5, k_tree=5, n_ops=4,
        dl=(701.79, 6.93, 10.33, 719.05), dl_sum_residual=0.0, mdl_diff=-4.08,
        unit_covariant=True, complexity_misprint=False, accelerates_at_z0=True,
        has_phantom=False, phantom_x_max=None, high_z_class="exponential-blowup", z_obs_max=2.26,
        H0=72.778559686215, q0=-0.430282858406, w0=-0.620188572271,
        z_tr=0.755256998590, z_dec=4.265770995771, R_obs=1.034172389550, sampled_max=0.038318236595,
        obs_w_eff=0.238185254398, cmb_w_eff=417.172381930130, future_w_eff=-1.0, w_eff_min=-1.0,
        lg_cmb=267.842402888743, lg_bbn=247424997.57762, bbn_lglg_r=8.393443574685, bbn_lglg=8.694473596896, H_fut=41.169770463290,
    ),
    ("CC", "esr-expansion-i-5"): ReferenceFit(
        table="Table I", model_key="i-5", rank=5, formula="x^2*(theta_0 + x)",
        theta0=3881.85, theta1=None, k_printed=7, k_tree=7, n_ops=4,
        dl=(8.36, 9.70, 2.53, 20.60), dl_sum_residual=-0.01, mdl_diff=-2.91,
        unit_covariant=False, complexity_misprint=False, accelerates_at_z0=False,
        has_phantom=False, phantom_x_max=None, high_z_class="unit-locked-x^3-deficit", z_obs_max=2.0,
        H0=62.312518806416, q0=0.000128771392, w0=-0.333247485739,
        z_tr=None, z_dec=None, R_obs=0.899945898543, sampled_max=0.100054101457,
        obs_w_eff=-0.333075923137, cmb_w_eff=-0.259680704818, future_w_eff=-1.0 / 3.0, w_eff_min=-1.0 / 3.0,
        lg_cmb=-1.257536358951, lg_bbn=-1.5853807630, bbn_lglg_r=None, bbn_lglg=1.431363791297, H_fut=0.0,
    ),
    ("Pantheon+", "esr-expansion-ii-1"): ReferenceFit(
        table="Table II", model_key="ii-1", rank=1, formula="theta_0*x^x",
        theta0=5345.02, theta1=None, k_printed=5, k_tree=5, n_ops=4,
        dl=(706.18, 6.93, 5.11, 718.22), dl_sum_residual=0.0, mdl_diff=-4.91,
        unit_covariant=True, complexity_misprint=False, accelerates_at_z0=True,
        has_phantom=True, phantom_x_max=math.exp(-1.0), high_z_class="super-exp-x^x-blowup", z_obs_max=2.26,
        H0=73.109643686726, q0=-0.5, w0=-2.0 / 3.0,
        z_tr=0.454733217561, z_dec=1.904025198978, R_obs=1.967561487287, sampled_max=0.967561487287,
        obs_w_eff=1.370810218978, cmb_w_eff=2936.458508177223, future_w_eff=-1.0, w_eff_min=-1.0 - math.exp(-2.0) / 3.0,
        lg_cmb=1670.180781269444, lg_bbn=4499999991.45669, bbn_lglg_r=9.653212512951, bbn_lglg=9.954242510074, H_fut=73.109643686726,
    ),
    ("Pantheon+", "esr-expansion-ii-5"): ReferenceFit(
        table="Table II", model_key="ii-5", rank=5, formula="|theta_0|^(|theta_1|^x)",
        theta0=1898.47, theta1=1.14, k_printed=5, k_tree=5, n_ops=3,
        dl=(701.88, 5.49, 12.64, 720.02), dl_sum_residual=-0.01, mdl_diff=-3.11,
        unit_covariant=False, complexity_misprint=False, accelerates_at_z0=True,
        has_phantom=False, phantom_x_max=None, high_z_class="double-exp-blowup", z_obs_max=2.26,
        H0=73.907775522382, q0=-0.436209228869, w0=-0.624139485912,
        z_tr=0.632613119099, z_dec=2.723912433504, R_obs=1.276786579267, sampled_max=0.276786579267,
        obs_w_eff=0.647590455886, cmb_w_eff=1.6298607171443522e65, future_w_eff=-1.0, w_eff_min=-1.0,
        lg_cmb=7.359931327338272e62, lg_bbn=None, bbn_lglg_r=56904851.60800989, bbn_lglg=56904851.90903988, H_fut=43.571435597189,
    ),
}
_NUM_RE = re.compile(r"^([+-]?)(\d+)(?:\.(\d+))?(?:[eE]([+-]?\d+))?$")


class TestEsrExpansionBenchmark(unittest.TestCase):
    def _assert_close(self, actual: float, expected: float, rel_tol: float = 1e-6, abs_tol: float = 1e-5) -> None:
        self.assertTrue(
            math.isclose(actual, expected, rel_tol=rel_tol, abs_tol=abs_tol),
            f"expected {expected!r}, got {actual!r}",
        )

    def _assert_rendered_number(
        self,
        cell: str,
        actual: float,
        *,
        percent: bool = False,
        min_decimals: int = 0,
        min_sigfigs: int = 0,
    ) -> None:
        """Check rendered decimal/scientific cell against exact rounding, precision floor & half-unit tolerance."""
        raw = cell[:-1] if percent else cell
        if percent and not cell.endswith("%"):
            self.fail(f"expected percent cell, got {cell!r}")
        m = _NUM_RE.fullmatch(raw)
        if m is None:
            self.fail(f"unparseable numeric cell: {cell!r}")
        sign, intp, frac, exp_s = m.groups()
        target, parsed = (100.0 * actual if percent else actual), float(raw)
        if parsed != 0.0:
            self.assertEqual(parsed < 0.0, target < 0.0, f"sign mismatch: {cell!r} vs {target!r}")
        if sign == "-":
            self.assertLessEqual(target, 0.0, f"unexpected minus sign: {cell!r} vs {target!r}")
        d, exp = len(frac or ""), int(exp_s) if exp_s is not None else 0
        self.assertGreaterEqual(d, min_decimals, f"insufficient decimals ({d} < {min_decimals}) in {cell!r}")
        if min_sigfigs > 0:
            digits = f"{intp}{frac or ''}".lstrip("0")
            sigfigs = len(digits) if digits else d + 1
            self.assertGreaterEqual(
                sigfigs, min_sigfigs, f"insufficient significant figures ({sigfigs} < {min_sigfigs}) in {cell!r}"
            )
        half_ulp = 0.5 * (10.0 ** (exp - d))
        self.assertLessEqual(abs(parsed - target), half_ulp + 1e-12 * max(1.0, abs(target)), f"{cell!r} vs {target!r}")
        fmt = f".{d}e" if exp_s is not None else f".{d}f"
        self.assertEqual(format(parsed, fmt), format(target, fmt), f"rounded mismatch: {cell!r} vs {target!r}")

    def _assert_audit_matches_reference(self, item: dict[str, Any], ref: ReferenceFit) -> None:
        self.assertTrue(item["positive_for_all_x_gt_0"])
        for ikey, rattr in (
            ("table", "table"), ("model_key", "model_key"), ("rank", "rank"), ("formula", "formula"),
            ("high_z_regime", "high_z_class"), ("accelerates_at_z0", "accelerates_at_z0"),
            ("z_obs_max", "z_obs_max"), ("unit_covariant", "unit_covariant"),
            ("has_phantom_regime", "has_phantom"), ("complexity_misprint", "complexity_misprint"),
        ):
            self.assertEqual(item[ikey], getattr(ref, rattr), f"mismatch on {ikey}")
        self.assertEqual((item["dl_total"], item["sampled_max_rel_dev_grid"]), (ref.dl[3], "401-point uniform grid"))
        self._assert_close(item["function_dl_expected"], ref.k_tree * math.log(ref.n_ops), rel_tol=0.0, abs_tol=1e-9)
        bbn_atol = 1e-3 if ref.lg_bbn is not None and abs(ref.lg_bbn) >= 1e6 else 1e-6
        for ikey, rattr, rtol, atol in (
            ("dl_sum_residual", "dl_sum_residual", 0.0, 1e-12), ("dl_delta_vs_lcdm", "mdl_diff", 0.0, 1e-12),
            ("H0_km_s_Mpc", "H0", 1e-9, 1e-8), ("q0", "q0", 1e-9, 1e-9), ("w_eff_0", "w0", 1e-9, 1e-9),
            ("z_tr", "z_tr", 1e-9, 1e-9), ("z_dec", "z_dec", 1e-9, 1e-8),
            ("h_ratio_at_z_obs_max", "R_obs", 1e-9, 1e-9), ("w_eff_at_z_obs_max", "obs_w_eff", 1e-9, 1e-9),
            ("sampled_max_rel_dev", "sampled_max", 0.0, 1e-11), ("phantom_x_max", "phantom_x_max", 0.0, 1e-12),
            ("H_future_km_s_Mpc", "H_fut", 1e-9, 1e-8), ("w_eff_future", "future_w_eff", 0.0, 1e-12),
            ("w_eff_min", "w_eff_min", 0.0, 1e-12), ("log10_h_ratio_cmb_z1100", "lg_cmb", 1e-9, 1e-9),
            ("w_eff_cmb_z1100", "cmb_w_eff", 1e-9, 1e-11), ("log10_h_ratio_bbn_z1e9", "lg_bbn", 0.0, bbn_atol),
            ("bbn_z1e9_log10_log10_r", "bbn_lglg_r", 0.0, 1e-7), ("bbn_z1e9_log10_log10_y", "bbn_lglg", 0.0, 1e-7),
        ):
            expected = getattr(ref, rattr)
            if expected is None:
                self.assertIsNone(item[ikey], f"expected None for {ikey}")
            else:
                self.assertIsNotNone(item[ikey], f"expected float for {ikey}")
                self._assert_close(item[ikey], expected, rel_tol=rtol, abs_tol=atol)

    def test_all_nine_source_specs_and_reference_audits(self) -> None:
        self.assertEqual(OBS_GRID_POINTS, 401)
        all_specs = (*LCDM_BASELINES.values(), *ESR_FITS)
        self.assertEqual(len(all_specs), 9)
        seen: set[tuple[str, str]] = set()
        for spec in all_specs:
            key = (spec.dataset, spec.task_id)
            self.assertNotIn(key, seen)
            seen.add(key)
            ref = REFERENCE_SPECS[key]
            for attr, rattr in (
                ("table", "table"), ("model_key", "model_key"), ("rank", "rank"), ("formula", "formula"),
                ("theta0", "theta0"), ("theta1", "theta1"), ("complexity_printed", "k_printed"),
                ("complexity_tree", "k_tree"), ("n_unique_ops", "n_ops"), ("dl", "dl"),
                ("unit_covariant", "unit_covariant"), ("high_z_regime", "high_z_class"),
            ):
                self.assertEqual(getattr(spec, attr), getattr(ref, rattr))
            audit = audit_fit(spec)
            self._assert_audit_matches_reference(audit, ref)
            self.assertLessEqual(abs(audit["dl_sum_residual"]), 0.011)
            self.assertLessEqual(abs(audit["function_dl_expected"] - spec.dl[1]), 0.005)
        self.assertEqual(seen, set(REFERENCE_SPECS))

    def test_lcdm_acceleration_at_the_coasting_boundary(self) -> None:
        # 2 theta0 == theta1 at x=1. A logarithmic subtraction erases
        # the difference between the adjacent binary64 coefficients here.
        for matter, sign in ((math.nextafter(3100., 0.), -1), (3100., 0),
                             (math.nextafter(3100., math.inf), 1)):
            fit = replace(LCDM_BASELINES["CC"], theta0=1550., theta1=matter)
            row = audit_fit(fit)
            self.assertIs(row["accelerates_at_z0"], sign < 0)
            if sign == 0:
                self.assertEqual((row["q0"], row["z_tr"]), (0., 0.))
            else:
                self.assertGreater(sign * row["q0"], 0.)
                self.assertLess(sign * row["z_tr"], 0.)

    def test_exact_log_derivatives_and_roots(self) -> None:
        eps = 1e-6
        for spec in (*LCDM_BASELINES.values(), *ESR_FITS):
            for x in (0.25, 1.0, 2.5):
                ln_p, _ = evaluate_log(spec, x * (1.0 + eps))
                ln_m, _ = evaluate_log(spec, x * (1.0 - eps))
                self.assertAlmostEqual(
                    evaluate_log(spec, x)[1], (ln_p - ln_m) / math.log((1.0 + eps) / (1.0 - eps)), places=7
                )
            for target_s in (2.0, 6.0):
                x_star = exact_x_for_slope(spec, target_s)
                if x_star is not None:
                    self.assertAlmostEqual(evaluate_log(spec, x_star)[1], target_s, places=10)
        # i-5 slope inversion interior checks (2 < target_s < 3; covers both x <= theta0 and x > theta0)
        i5 = next(s for s in ESR_FITS if s.model_key == "i-5")
        for target_s, expected_x in (
            (2.5, i5.theta0),
            (2.25, i5.theta0 / 3.0),
            (8.0 / 3.0, 2.0 * i5.theta0),
            (32.0 / 11.0, 10.0 * i5.theta0),
        ):
            x_i5 = exact_x_for_slope(i5, target_s)
            self.assertIsNotNone(x_i5)
            self._assert_close(x_i5, expected_x, rel_tol=1e-13, abs_tol=1e-10)  # type: ignore[arg-type]
            ln_y_i5, s_i5 = evaluate_log(i5, expected_x)
            self._assert_close(ln_y_i5, 2.0 * math.log(expected_x) + math.log(i5.theta0 + expected_x), rel_tol=1e-13, abs_tol=1e-12)
            self.assertAlmostEqual(s_i5, target_s, places=14)
            self.assertAlmostEqual(evaluate_log(i5, x_i5)[1], target_s, places=12)  # type: ignore[arg-type]
        for mult, expected_s in ((2.0, 8.0 / 3.0), (10.0, 32.0 / 11.0)):
            x_hi = mult * i5.theta0
            ln_p_hi, _ = evaluate_log(i5, x_hi * (1.0 + eps))
            ln_m_hi, _ = evaluate_log(i5, x_hi * (1.0 - eps))
            self.assertAlmostEqual(
                expected_s, (ln_p_hi - ln_m_hi) / math.log((1.0 + eps) / (1.0 - eps)), places=7
            )
        # i-5 future-domain / low-x slope check (x = 0.05 < 0.1)
        ln_y_i5_low, s_i5_low = evaluate_log(i5, 0.05)
        self.assertAlmostEqual(ln_y_i5_low, 2.0 * math.log(0.05) + math.log(i5.theta0 + 0.05), places=12)
        self.assertAlmostEqual(s_i5_low, 2.0 + 0.05 / (i5.theta0 + 0.05), places=14)
        self.assertTrue(2.0 < s_i5_low < 2.0 + 1e-4)
        ln_p_low, _ = evaluate_log(i5, 0.05 * (1.0 + eps))
        ln_m_low, _ = evaluate_log(i5, 0.05 * (1.0 - eps))
        self.assertAlmostEqual(s_i5_low, (ln_p_low - ln_m_low) / math.log((1.0 + eps) / (1.0 - eps)), places=7)
        # Subnormal ii-1 target_s smoothly approaches 1/e via exp(W0(e*s) - 1)
        ii1 = next(s for s in ESR_FITS if s.model_key == "ii-1")
        x_ii1_sub = exact_x_for_slope(ii1, 1e-323)
        self.assertIsNotNone(x_ii1_sub)
        self.assertAlmostEqual(x_ii1_sub, math.exp(-1.0), places=14)  # type: ignore[arg-type]
        # Large ii-1 target_s (1e308) avoids e*target_s overflow via log-space Lambert W0
        x_ii1_huge = exact_x_for_slope(ii1, 1e308)
        self.assertIsNotNone(x_ii1_huge)
        self._assert_close(x_ii1_huge, 1.421181403307e305, rel_tol=1e-10, abs_tol=0.0)  # type: ignore[arg-type]
        self._assert_close(evaluate_log(ii1, x_ii1_huge)[1], 1e308, rel_tol=1e-12, abs_tol=0.0)  # type: ignore[arg-type]

    def test_r1_lcdm_log_space_no_overflow(self) -> None:
        expected_pins = {
            ("CC", 4e101): 709.143118365752,
            ("CC", 1e120): 836.231585583053,
            ("Pantheon+", 4e101): 709.3229498334643,
            ("Pantheon+", 1e120): 836.4114170507652,
        }
        for ds, base in LCDM_BASELINES.items():
            self.assertIsNotNone(base.theta1)
            for x in (4e101, 1e120, 1e300):
                ln_y, s = evaluate_log(base, x)
                self.assertEqual(s, 3.0)
                expected_ln_y = math.log(base.theta1) + 3.0 * math.log(x)  # type: ignore[arg-type]
                self._assert_close(ln_y, expected_ln_y, rel_tol=1e-14, abs_tol=1e-12)
                if (ds, x) in expected_pins:
                    self._assert_close(ln_y, expected_pins[(ds, x)], rel_tol=1e-12, abs_tol=1e-11)
            ln_y_small, s_small = evaluate_log(base, 1e-120)
            self._assert_close(ln_y_small, math.log(base.theta0), rel_tol=1e-14, abs_tol=1e-12)
            self.assertEqual(s_small, 0.0)

    def test_r2_subnormal_ii5_lcdm_log_inversion_and_constant_models(self) -> None:
        i2 = next(s for s in ESR_FITS if s.model_key == "i-2")
        i3 = next(s for s in ESR_FITS if s.model_key == "i-3")
        ii5 = next(s for s in ESR_FITS if s.model_key == "ii-5")
        lcdm = LCDM_BASELINES["CC"]
        c_ii5 = math.log(abs(ii5.theta0)) * math.log(abs(ii5.theta1))  # type: ignore[arg-type]

        # Subnormal ii-5 evaluation does not underflow s(1e-323) to 0.0
        ln_y_sub, s_sub = evaluate_log(ii5, 1e-323)
        self._assert_close(ln_y_sub, math.log(abs(ii5.theta0)), rel_tol=1e-14, abs_tol=1e-12)
        self.assertGreater(s_sub, 0.0)
        self.assertEqual(s_sub, 1e-323)

        # Subnormal ii-5 slope inversion avoids sequential-division underflow/precision loss
        for target_s in (1e-323, 2e-323):
            x_inv = exact_x_for_slope(ii5, target_s)
            self.assertIsNotNone(x_inv)
            self.assertGreater(x_inv, 0.0)  # type: ignore[arg-type]
            self._assert_close(x_inv, target_s / c_ii5, rel_tol=0.05, abs_tol=0.0)  # type: ignore[arg-type]
            self.assertEqual(x_inv, target_s)

        # Large ii-5 target_s exercises log-space Lambert W0 without overflow
        x_ii5_large = exact_x_for_slope(ii5, 1e300)
        self.assertIsNotNone(x_ii5_large)
        expected_large = lambert_w0_from_log(math.log(1e300) - math.log(math.log(ii5.theta0))) / math.log(ii5.theta1)  # type: ignore[arg-type]
        self._assert_close(x_ii5_large, expected_large, rel_tol=1e-12, abs_tol=0.0)  # type: ignore[arg-type]

        # Log-space LCDM slope inversion & forward/inverse subnormal round-trips (R1)
        lcdm_ext = replace(lcdm, theta0=1e300, theta1=1e-300)
        x_ext = exact_x_for_slope(lcdm_ext, 1.5)
        self.assertIsNotNone(x_ext)
        self._assert_close(x_ext, 1e200, rel_tol=1e-12, abs_tol=0.0)  # type: ignore[arg-type]
        self.assertAlmostEqual(evaluate_log(lcdm_ext, x_ext)[1], 1.5, places=12)  # type: ignore[arg-type]
        for target_s in (5e-324, 1e-323):
            x_tiny_s = exact_x_for_slope(lcdm, target_s)
            self.assertIsNotNone(x_tiny_s)
            expected_tiny_x = math.exp(
                (math.log(lcdm.theta0) - math.log(lcdm.theta1) + math.log(target_s) - math.log(3.0)) / 3.0  # type: ignore[arg-type]
            )
            self._assert_close(x_tiny_s, expected_tiny_x, rel_tol=1e-12, abs_tol=0.0)  # type: ignore[arg-type]
            ln_y_tiny, s_tiny = evaluate_log(lcdm, x_tiny_s)  # type: ignore[arg-type]
            self._assert_close(ln_y_tiny, math.log(lcdm.theta0), rel_tol=1e-14, abs_tol=1e-12)
            self.assertEqual(s_tiny, target_s)

        # Log-space i-2 slope inversion & subnormal forward/inverse round-trip (R1)
        i2_sq = replace(i2, theta0=3982.43, theta1=2.0)
        x_i2_sub = exact_x_for_slope(i2_sq, 1e-323)
        self.assertIsNotNone(x_i2_sub)
        self._assert_close(x_i2_sub, 7.720124384582568e-163, rel_tol=1e-11, abs_tol=0.0)  # type: ignore[arg-type]
        ln_y_i2_sub, s_i2_sub = evaluate_log(i2_sq, x_i2_sub)  # type: ignore[arg-type]
        self.assertEqual(ln_y_i2_sub, 5e-324)
        self.assertEqual(s_i2_sub, 1e-323)

        # Constant-model API consistency across ALL families (R2): s(x) == 0 everywhere
        for const_spec, expected_ln_y, expected_h_fut, expect_lglg_y in (
            (replace(ii5, theta1=1.0), math.log(abs(ii5.theta0)), math.sqrt(abs(ii5.theta0)), True),
            (replace(ii5, theta1=-1.0), math.log(abs(ii5.theta0)), math.sqrt(abs(ii5.theta0)), True),
            (replace(ii5, theta0=1.0), 0.0, 1.0, False),
            (replace(ESR_FITS[-1], theta0=0.25, theta1=1.0), math.log(0.25), 0.5, False),
            (replace(i2, theta1=0.0), math.log(abs(i2.theta0)), math.sqrt(abs(i2.theta0)), True),
            (replace(i2, theta0=1.0), 0.0, 1.0, False),
            (replace(i3, theta1=1.0), math.log(i3.theta0), math.sqrt(i3.theta0), True),
            (replace(i3, theta1=-1.0), math.log(i3.theta0), math.sqrt(i3.theta0), True),
            (replace(i3, theta0=0.25, theta1=1.0), math.log(0.25), 0.5, False),
        ):
            self.assertTrue(is_strictly_positive_domain(const_spec))
            ln_y_c, s_c = evaluate_log(const_spec, 10.0)
            self.assertEqual((ln_y_c, s_c), (expected_ln_y, 0.0))
            self.assertEqual(math.copysign(1.0, s_c), 1.0)
            self.assertIsNone(exact_x_for_slope(const_spec, 2.0))
            self.assertIsNone(exact_x_for_slope(const_spec, 6.0))
            self.assertEqual(_future_and_phantom(const_spec), (False, None, -1.0, expected_h_fut, -1.0))
            ca = audit_fit(const_spec)
            self.assertEqual((ca["z_tr"], ca["z_dec"], ca["high_z_regime"]), (None, None, "constant-de-sitter"))
            self._assert_close(ca["H_future_km_s_Mpc"], expected_h_fut, rel_tol=1e-12, abs_tol=1e-12)
            self.assertIsNotNone(ca["log10_h_ratio_bbn_z1e9"])
            self.assertTrue(math.isfinite(ca["log10_h_ratio_bbn_z1e9"]))
            self.assertIsNone(ca["bbn_z1e9_log10_log10_r"])
            if expect_lglg_y:
                self.assertIsNotNone(ca["bbn_z1e9_log10_log10_y"])
            else:
                self.assertIsNone(ca["bbn_z1e9_log10_log10_y"])

    def test_lambert_w0_small_and_overflow_safe_large_z(self) -> None:
        self.assertEqual(lambert_w0(0.0), 0.0)
        self.assertAlmostEqual(lambert_w0(math.e), 1.0, places=14)
        for z in (1e-8, 0.25, 1.0, 50.0, 100.0):
            w = lambert_w0(z)
            self.assertAlmostEqual(w * math.exp(w), z, places=12)
        for z in (100.1, 1e6, 1e160, 1e300):
            w = lambert_w0(z)
            self.assertTrue(math.isfinite(w) and w > 0.0)
            self.assertAlmostEqual(w + math.log(w), math.log(z), places=12)
        self.assertAlmostEqual(lambert_w0(1e160), 362.520533761498, places=9)
        w_log = lambert_w0_from_log(1.0 + math.log(1e308))
        self.assertAlmostEqual(w_log + math.log(w_log), 1.0 + math.log(1e308), places=12)
        for bad_z in (-1e-12, -1.0, math.nan, math.inf):
            self.assertRaises(ValueError, lambert_w0, bad_z)
        for bad_lz in (0.5, 1.0, math.nan, math.inf):
            self.assertRaises(ValueError, lambert_w0_from_log, bad_lz)

    def test_domain_guards_edge_cases_and_overflow_handling(self) -> None:
        i2, i3, i5, ii1, ii5 = (next(s for s in ESR_FITS if s.model_key == mk) for mk in ("i-2", "i-3", "i-5", "ii-1", "ii-5"))
        lcdm = LCDM_BASELINES["CC"]

        # Degenerate constant-slope cases: i-5(theta0=0) and pure-matter LCDM (theta0=0) -> s(x) == 3
        for deg, target_none in ((replace(i5, theta0=0.0), 2.5), (replace(lcdm, theta0=0.0), 1.5)):
            self.assertTrue(is_strictly_positive_domain(deg))
            self.assertIsNone(exact_x_for_slope(deg, target_none))
            self.assertIsNone(exact_x_for_slope(deg, 6.0))
            self.assertRaises(ValueError, exact_x_for_slope, deg, 3.0)
            da = audit_fit(deg)
            self.assertEqual((da["z_tr"], da["z_dec"], da["w_eff_future"]), (None, None, 0.0))
        self.assertEqual(evaluate_log(replace(i5, theta0=0.0), 2.0), (3.0 * math.log(2.0), 3.0))
        self.assertEqual(evaluate_log(replace(lcdm, theta0=0.0), 1e120), (math.log(lcdm.theta1) + 3.0 * math.log(1e120), 3.0))
        self.assertFalse(is_strictly_positive_domain(replace(i5, theta0=-1.0)))
        self.assertFalse(is_strictly_positive_domain(replace(lcdm, theta0=-1.0)))
        self.assertFalse(is_strictly_positive_domain(replace(lcdm, theta1=-1.0)))

        # Constant LCDM (theta0=1, theta1=0): y(x) == 1, s(x) == 0 everywhere
        lcdm_const = replace(lcdm, theta0=1.0, theta1=0.0)
        self.assertTrue(is_strictly_positive_domain(lcdm_const))
        self.assertEqual(evaluate_log(lcdm_const, 1e120), (0.0, 0.0))
        self.assertIsNone(exact_x_for_slope(lcdm_const, 1.5))
        self.assertRaises(ValueError, exact_x_for_slope, lcdm_const, 0.0)
        self.assertEqual(_future_and_phantom(lcdm_const), (False, None, -1.0, 1.0, -1.0))
        lc = audit_fit(lcdm_const)
        self.assertEqual(
            (lc["H0_km_s_Mpc"], lc["q0"], lc["w_eff_0"], lc["z_tr"], lc["z_dec"],
             lc["bbn_z1e9_log10_log10_r"], lc["bbn_z1e9_log10_log10_y"], lc["high_z_regime"]),
            (1.0, -1.0, -1.0, None, None, None, None, "constant-de-sitter"),
        )
        self.assertFalse(is_strictly_positive_domain(replace(lcdm, theta0=0.0, theta1=0.0)))

        # Underflowed (x <= 0) & overflowed positive roots raise OverflowError in exact_x_for_slope
        for spec_ovf, target_s in ((ESR_FITS[0], 1e-80), (replace(i3, theta1=1.0 - 1e-15), 1e300), (replace(i5, theta0=1e308), 2.9)):
            self.assertRaises(OverflowError, exact_x_for_slope, spec_ovf, target_s)

        # Negative parameter abs(theta) symmetry for i-2, i-3, and ii-5 (kinematics match; non-published MDL suppressed)
        mdl_keys = ("rank", "dl_total", "dl_delta_vs_lcdm", "dl_sum_residual")
        for orig, neg in (
            (i2, replace(i2, theta0=-3982.43)),
            (i3, replace(i3, theta1=-0.31)),
            (ii5, replace(ii5, theta0=-1898.47, theta1=-1.14)),
        ):
            self.assertTrue(is_strictly_positive_domain(neg))
            for x in (0.25, 1.0, 2.5, 1101.0):
                self.assertEqual(evaluate_log(neg, x), evaluate_log(orig, x))
            for s_t in (2.0, 6.0):
                self.assertEqual(exact_x_for_slope(neg, s_t), exact_x_for_slope(orig, s_t))
            orig_audit, neg_audit = audit_fit(orig), audit_fit(neg)
            for mk in mdl_keys:
                self.assertIsNotNone(orig_audit[mk])
                self.assertIsNone(neg_audit[mk])
            self.assertEqual(
                {k: v for k, v in neg_audit.items() if k not in mdl_keys},
                {k: v for k, v in orig_audit.items() if k not in mdl_keys},
            )

        # ii-5 with theta1 == 0: |theta0|^(0^x) == 1 > 0 for all x > 0 (ln_y = 0, s = 0)
        ii5_zero = replace(ii5, theta1=0.0)
        self.assertTrue(is_strictly_positive_domain(ii5_zero))
        self.assertFalse(is_strictly_positive_domain(replace(ii5, theta0=0.0, theta1=0.0)))
        for x_z in (0.25, 1.0, 1101.0, 1.0e9 + 1.0):
            self.assertEqual(evaluate_log(ii5_zero, x_z), (0.0, 0.0))
        self.assertIsNone(exact_x_for_slope(ii5_zero, 2.0))
        self.assertEqual(_future_and_phantom(ii5_zero), (False, None, -1.0, 1.0, -1.0))
        ln_y_base, _ = evaluate_log(LCDM_BASELINES["Pantheon+"], 1.0e9 + 1.0)
        a_zero = audit_fit(ii5_zero)
        self.assertEqual(
            (a_zero["H0_km_s_Mpc"], a_zero["q0"], a_zero["w_eff_0"], a_zero["z_tr"], a_zero["z_dec"],
             a_zero["bbn_z1e9_log10_log10_r"], a_zero["bbn_z1e9_log10_log10_y"], a_zero["high_z_regime"]),
            (1.0, -1.0, -1.0, None, None, None, None, "constant-de-sitter"),
        )
        self._assert_close(a_zero["log10_h_ratio_bbn_z1e9"], -0.5 * ln_y_base / math.log(10.0), rel_tol=0.0, abs_tol=1e-9)

        # Representable ii-5 BBN log10_h_ratio_bbn_z1e9 regression tests (exact finite when float64 fits)
        for t1_rep, expected_lg_r, expect_lglg_r in (
            (1.000000001, -10.668618, False),
            (1.000000003, 17.799819, True),
            (1.000000010, 36090.695836, True),
        ):
            ii5_mod = replace(ii5, theta1=t1_rep)
            ln_y_mod, _ = evaluate_log(ii5_mod, 1.0e9 + 1.0)
            exact_lg_r = 0.5 * (ln_y_mod - ln_y_base) / math.log(10.0)
            res_mod = audit_fit(ii5_mod)
            self.assertIsNotNone(res_mod["log10_h_ratio_bbn_z1e9"])
            self._assert_close(res_mod["log10_h_ratio_bbn_z1e9"], expected_lg_r, rel_tol=0.0, abs_tol=1e-5)
            self._assert_close(res_mod["log10_h_ratio_bbn_z1e9"], exact_lg_r, rel_tol=0.0, abs_tol=1e-9)
            self._assert_close(res_mod["bbn_z1e9_log10_log10_y"], math.log10(ln_y_mod / math.log(10.0)), rel_tol=0.0, abs_tol=1e-9)
            if expect_lglg_r:
                self._assert_close(res_mod["bbn_z1e9_log10_log10_r"], math.log10(exact_lg_r), rel_tol=0.0, abs_tol=1e-9)
            else:
                self.assertIsNone(res_mod["bbn_z1e9_log10_log10_r"])

        # Boundary tests right at float64 BBN overflow (finite at 1.000000701/705/708 vs None at 1.000000715)
        for t1_hi, expected_lg_r in (
            (1.000000701, 4.518121165753e304),
            (1.000000705, 2.466803366904e306),
            (1.000000708, 4.954696653897e307),
        ):
            res_hi = audit_fit(replace(ii5, theta1=t1_hi))
            self.assertIsNotNone(res_hi["log10_h_ratio_bbn_z1e9"])
            self.assertTrue(math.isfinite(res_hi["log10_h_ratio_bbn_z1e9"]))
            self._assert_close(res_hi["log10_h_ratio_bbn_z1e9"], expected_lg_r, rel_tol=1e-6, abs_tol=0.0)
            self._assert_close(
                res_hi["bbn_z1e9_log10_log10_r"],
                math.log10(res_hi["log10_h_ratio_bbn_z1e9"]),
                rel_tol=0.0,
                abs_tol=1e-9,
            )
            self._assert_close(
                res_hi["bbn_z1e9_log10_log10_y"],
                math.log10(math.log(abs(ii5.theta0)) / math.log(10.0)) + (1.0e9 + 1.0) * math.log10(t1_hi),
                rel_tol=0.0,
                abs_tol=1e-9,
            )
        res_ovf = audit_fit(replace(ii5, theta1=1.000000715))
        self.assertIsNone(res_ovf["log10_h_ratio_bbn_z1e9"])
        self._assert_close(res_ovf["bbn_z1e9_log10_log10_y"], 311.036106338, rel_tol=0.0, abs_tol=1e-6)
        self._assert_close(res_ovf["bbn_z1e9_log10_log10_r"], 310.735076342, rel_tol=0.0, abs_tol=1e-6)

        # Non-finite parameters, unknown model, ii-5 overflow boundary (x=5351 ok, 5352 OverflowError), & input guards
        for bad in (math.nan, math.inf, -math.inf):
            for s_bad in (replace(i2, theta0=bad), replace(i2, theta1=bad), replace(i5, theta0=bad)):
                self.assertFalse(is_strictly_positive_domain(s_bad))
        self.assertRaises(ValueError, is_strictly_positive_domain, replace(i5, model_key="unknown"))
        ln_y_5351, s_5351 = evaluate_log(ii5, 5351.0)
        self.assertTrue(math.isfinite(ln_y_5351) and math.isfinite(s_5351) and s_5351 > 1.6e308)
        for x_ovf in (5352.0, 1e9 + 1.0):
            self.assertRaises(OverflowError, evaluate_log, ii5, x_ovf)
        for bad_x in (0.0, -1.0, math.nan, math.inf):
            self.assertRaises(ValueError, evaluate_log, i2, bad_x)
        self.assertRaises(ValueError, exact_x_for_slope, i2, 0.0)
        for bad_spec in (replace(i2, theta1=-0.1), replace(i3, theta1=1.2), replace(ii5, theta1=0.9)):
            self.assertRaises(ValueError, _future_and_phantom, bad_spec)

        # R10 log-space overflow regressions: i-5 (t0=x=1e308) and ii-5 (t0=1.0001, t1=1.906, x=1101)
        ln_y_i5_big, s_i5_big = evaluate_log(replace(i5, theta0=1e308), 1e308)
        self._assert_close(ln_y_i5_big, 2128.2817731071, rel_tol=1e-12, abs_tol=1e-9)
        self.assertAlmostEqual(s_i5_big, 2.5, places=14)
        ln_y_i5_hi_t0, s_i5_hi_t0 = evaluate_log(replace(i5, theta0=1e308), 1.0)
        self._assert_close(ln_y_i5_hi_t0, math.log(1e308), rel_tol=1e-14, abs_tol=1e-12)
        self.assertEqual(s_i5_hi_t0, 2.0)
        ln_y_i5_hi_x, s_i5_hi_x = evaluate_log(replace(i5, theta0=1.0), 1e308)
        self._assert_close(ln_y_i5_hi_x, 3.0 * math.log(1e308), rel_tol=1e-14, abs_tol=1e-12)
        self.assertEqual(s_i5_hi_x, 3.0)

        ln_y_ii5_big, s_ii5_big = evaluate_log(replace(ii5, theta0=1.0001, theta1=1.906), 1101.0)
        self._assert_close(ln_y_ii5_big, 2.6018791146e304, rel_tol=1e-9, abs_tol=0.0)
        self._assert_close(s_ii5_big, 1.8477309386e307, rel_tol=1e-9, abs_tol=0.0)
        self.assertEqual(
            evaluate_log(replace(ii5, theta0=-1.0001, theta1=-1.906), 1101.0),
            (ln_y_ii5_big, s_ii5_big),
        )

        # ii-1 negative slope s(x) < 0 (phantom / NEC-violating regime) on x in (0, 1/e)
        for x_ph in (0.1, 0.2, 0.3):
            _, s_ph = evaluate_log(ii1, x_ph)
            self.assertTrue(s_ph < 0.0 and -1.0 + s_ph / 3.0 < -1.0)
        self.assertAlmostEqual(evaluate_log(ii1, math.exp(-1.0))[1], 0.0, places=14)
        self.assertLess(evaluate_log(ii1, math.exp(-1.0))[0], evaluate_log(ii1, 0.01)[0])
        self.assertAlmostEqual(-1.0 + evaluate_log(ii1, math.exp(-2.0))[1] / 3.0, -1.0 - math.exp(-2.0) / 3.0, places=14)

    def test_unit_rescaling_witnesses_and_covariance(self) -> None:
        ln_scale, scale = math.log(1.0e-4), 1.0e-4
        for dataset, model_key in (("CC", "i-2"), ("Pantheon+", "i-2"), ("Pantheon+", "ii-5")):
            spec = next(s for s in ESR_FITS if s.dataset == dataset and s.model_key == model_key)
            self.assertFalse(spec.unit_covariant)
            self.assertLess(evaluate_log(spec, 1.0)[0] + ln_scale, 0.0)
            self.assertGreater(evaluate_log(spec, 10.0)[0] + ln_scale, 0.0)
        i5 = next(s for s in ESR_FITS if s.model_key == "i-5")
        self.assertFalse(i5.unit_covariant)
        self._assert_close(math.exp(evaluate_log(i5, 1.0e9)[0] - 3.0 * math.log(1.0e9)), 1.0, rel_tol=1e-5, abs_tol=1e-5)

        for spec in (*LCDM_BASELINES.values(), *(s for s in ESR_FITS if s.model_key in ("i-3", "ii-1"))):
            self.assertTrue(spec.unit_covariant)
            rescaled = (
                replace(spec, theta0=spec.theta0 * scale, theta1=spec.theta1 * scale)
                if spec.model_key == "lcdm" and spec.theta1 is not None else replace(spec, theta0=spec.theta0 * scale)
            )
            for x in (0.5, 1.0, 2.5, 1101.0):
                ln_y, s = evaluate_log(spec, x)
                ln_y_r, s_r = evaluate_log(rescaled, x)
                self.assertAlmostEqual(ln_y_r, ln_y + ln_scale, places=11)
                self.assertAlmostEqual(s_r, s, places=11)

    def test_i3_both_stationary_points_and_rounding_sensitivity(self) -> None:
        expected_extrema = {
            "CC": {
                "max": (0.30215986, 1.00498774, 0.00498774), "min": (1.05669110, 0.98980067, 0.01019933),
                "z0": ("z=0", 0.0, 0.991021096503, 0.008978903497), "zobs": ("z=2", 2.0, 1.048711930663, 0.048711930663),
                "best": ("z=2", 2.0, 1.048711930663, 0.048711930663),
            },
            "Pantheon+": {
                "max": (0.18084212, 0.99979045, 0.00020955), "min": (1.22326631, 0.96168125, 0.038318746),
                "z0": ("z=0", 0.0, 0.993641968596, 0.006358031404), "zobs": ("z=2.26", 2.26, 1.034172389550, 0.034172389550),
                "best": ("interior_min", 1.223266313999, 0.961681254101, 0.038318745899),
            },
        }
        eps = 1e-4
        for ds, exp in expected_extrema.items():
            res = exact_i3_stationary_extrema(ds)
            self.assertEqual(res["dataset"], ds)
            self.assertEqual(res["z_obs_max"], exp["zobs"][1])
            spec, base = next(s for s in ESR_FITS if s.model_key == "i-3" and s.dataset == ds), LCDM_BASELINES[ds]
            lam, ratio_ab = -math.log(abs(spec.theta1)), base.theta0 / base.theta1  # type: ignore[arg-type,operator]
            for label, key, is_max in (("max", "interior_max", True), ("min", "interior_min", False)):
                pt = res[key]
                for fkey, fval in zip(("z", "h_ratio", "abs_rel_dev"), exp[label], strict=True):
                    self.assertAlmostEqual(pt[fkey], fval, places=6)
                x = 1.0 + pt["z"]
                self.assertAlmostEqual(lam * (x ** 3) - 3.0 * (x ** 2) + lam * ratio_ab, 0.0, places=10)
                self.assertAlmostEqual(evaluate_log(spec, x)[1], evaluate_log(base, x)[1], places=10)
                r_nbr = [math.exp(0.5 * (evaluate_log(spec, x + d)[0] - evaluate_log(base, x + d)[0])) for d in (-eps, eps)]
                self.assertTrue(pt["h_ratio"] > max(r_nbr) if is_max else pt["h_ratio"] < min(r_nbr))
            for ep_key, exp_key in (("z_0", "z0"), ("z_obs_max", "zobs")):
                ep, (loc_e, z_e, r_e, dev_e) = res["endpoints"][ep_key], exp[exp_key]
                self.assertEqual(ep["location"], loc_e)
                self.assertAlmostEqual(ep["z"], z_e, places=12)
                self.assertAlmostEqual(ep["h_ratio"], r_e, places=9)
                self.assertAlmostEqual(ep["abs_rel_dev"], dev_e, places=9)
            best_pt = res["exact_max_rel_dev"]
            loc_b, z_b, r_b, dev_b = exp["best"]
            self.assertEqual(best_pt["location"], loc_b)
            self.assertAlmostEqual(best_pt["z"], z_b, places=9)
            self.assertAlmostEqual(best_pt["h_ratio"], r_b, places=9)
            self.assertAlmostEqual(best_pt["abs_rel_dev"], dev_b, places=9)
        self.assertRaises(ValueError, exact_i3_stationary_extrema, "unknown")

        rs = run_benchmark()["rounding_sensitivity"]
        self.assertEqual(rs["note"], EXPECTED_ROUNDING_NOTE)
        for k, v in (("theta1_0.155_z_tr", 12.996127), ("theta1_0.160_z_tr", 9.568622), ("theta1_0.165_z_tr", 7.165707)):
            self.assertAlmostEqual(rs["II-2_theta1_range"][k], v, places=5)
        self.assertEqual(rs["I-3_theta1_0.3051"]["theta1"], 0.3051)
        self.assertAlmostEqual(rs["I-3_theta1_0.3051"]["h_ratio_z2"], 1.07407705, places=7)
        self.assertAlmostEqual(rs["I-3_theta1_0.3051"]["sampled_max_rel_dev"], 0.07407705, places=7)
        for k, v in (("theta1_1.135_log10_h_cmb", 5.8220507158e60), ("theta1_1.140_log10_h_cmb", 7.3599313273e62),
                     ("theta1_1.145_log10_h_cmb", 9.1090538781e64)):
            self._assert_close(rs["II-5_theta1_range"][k], v, rel_tol=1e-6, abs_tol=0.0)

    def test_json_contribution_table_consistency(self) -> None:
        def _reject_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
            obj: dict[str, Any] = {}
            for k, v in pairs:
                if k in obj:
                    raise ValueError(f"duplicate JSON key: {k!r}")
                obj[k] = v
            return obj

        def _reject_json_constant(token: str) -> Any:
            raise ValueError(f"non-standard JSON constant: {token!r}")

        self.assertRaises(ValueError, json.loads, '{"a": 1, "a": 2}', object_pairs_hook=_reject_duplicate_keys)
        for bad_const in ("NaN", "Infinity", "-Infinity"):
            self.assertRaises(ValueError, json.loads, f'{{"x": {bad_const}}}', parse_constant=_reject_json_constant)
        contrib_path = ROOT / "contributions" / "esr-expansion-i-2" / "esr-expansion-five-model-benchmark.json"
        doc = json.loads(
            contrib_path.read_text(encoding="utf-8"),
            object_pairs_hook=_reject_duplicate_keys,
            parse_constant=_reject_json_constant,
        )
        self.assertEqual(doc["kind"], "replication")
        report = run_benchmark()
        by_key = {(item["dataset"], item["task_id"]): item for item in [*report["baselines"], *report["models"]]}
        spec_by_key = {(s.dataset, s.task_id): s for s in (*LCDM_BASELINES.values(), *ESR_FITS)}

        def _norm(expr: str) -> str:
            s = re.sub(r"\s*([+\-^])\s*", r"\1", re.sub(r"\|([^|]+)\|", r"abs(\1)", expr.strip()))
            return re.sub(r"\s+", "", re.sub(r"(?<=[0-9a-zA-Z_)])\s+(?=[0-9a-zA-Z_(])", "*", s))

        self.assertNotEqual(_norm("abs(theta_0)^(x^theta_1)"), _norm("abs(theta_0)^(x*theta_1)"))
        tables: list[list[list[str]]] = []
        cur: list[list[str]] = []
        for line in doc["draft"]["artifact"].splitlines():
            if line.startswith("|"):
                cur.append([c.strip().replace("**", "").replace("`", "").strip() for c in line.strip().strip("|").split("|")])
            elif cur:
                tables.append(cur)
                cur = []
        if cur:
            tables.append(cur)
        self.assertEqual(len(tables), 2, "expected exactly 2 markdown tables (§2 and §4)")

        # §2 Primary-Source Table (exact header cells + 9 unique rows, rejecting duplicates & low precision)
        self.assertEqual(
            tables[0][0],
            [
                "Dataset", "Task ID", "Rank", "Formula y(x) = H(z)^2", "k (printed/tree)",
                "theta_0", "theta_1", "Residuals", "Function", "Parameter", "Total L(D)", "Delta L vs LCDM",
            ],
        )
        t2_rows = tables[0][2:]
        self.assertEqual(len(t2_rows), len(by_key), "unexpected row count in §2 table")
        t2_seen: set[tuple[str, str]] = set()
        for row in t2_rows:
            key = (row[0], row[1])
            self.assertNotIn(key, t2_seen, f"duplicate row in §2 table: {key}")
            t2_seen.add(key)
            spec, audit = spec_by_key[key], by_key[key]
            self.assertEqual((int(row[2]), _norm(row[3])), (spec.rank, _norm(spec.formula)))
            self.assertEqual(tuple(int(p.strip()) for p in row[4].split("/")), (spec.complexity_printed, spec.complexity_tree))
            self._assert_rendered_number(row[5], spec.theta0, min_decimals=2)
            if spec.theta1 is None:
                self.assertEqual(row[6], "-")
            else:
                self._assert_rendered_number(row[6], spec.theta1, min_decimals=2)
            for idx, val in enumerate((*spec.dl, audit["dl_delta_vs_lcdm"]), start=7):
                self._assert_rendered_number(row[idx], val, min_decimals=2)
        self.assertEqual(t2_seen, set(by_key))

        # Verify precision floor rejects coarse truncations (+0.0001 -> 0, +2.54e8 -> +3e8, +7.36e62 -> +7e62)
        self.assertRaises(AssertionError, self._assert_rendered_number, "0", 0.000128771392, min_decimals=4)
        self.assertRaises(AssertionError, self._assert_rendered_number, "+3e8", 254319139.82709, min_decimals=2, min_sigfigs=3)
        self.assertRaises(AssertionError, self._assert_rendered_number, "+7e62", 7.359931327338272e62, min_decimals=2, min_sigfigs=3)

        # §4 Unified Quantitative Benchmark Table (exact header cells + 9 unique rows with per-column precision floors)
        self.assertEqual(
            tables[1][0],
            [
                "Dataset", "Task ID", "H_0", "q_0", "w_eff(0)", "z_tr (q=0)", "z_DEC (w=+1)",
                "R(z_win)", "sampled_max_rel_dev (401-pt)", "log10 R(1100)", "log10 R(10^9)",
                "H(x->0+)", "Phantom (w<-1)",
            ],
        )
        t4_rows = tables[1][2:]
        self.assertEqual(len(t4_rows), len(by_key), "unexpected row count in §4 table")
        t4_seen: set[tuple[str, str]] = set()
        for row in t4_rows:
            key = (row[0], row[1])
            self.assertNotIn(key, t4_seen, f"duplicate row in §4 table: {key}")
            t4_seen.add(key)
            audit = by_key[key]
            for col, akey, pct, min_dec, min_sf in (
                (2, "H0_km_s_Mpc", False, 3, 0),
                (3, "q0", False, 4, 0),
                (4, "w_eff_0", False, 4, 0),
                (7, "h_ratio_at_z_obs_max", False, 4, 0),
                (8, "sampled_max_rel_dev", True, 2, 0),
                (9, "log10_h_ratio_cmb_z1100", False, 2, 3),
                (11, "H_future_km_s_Mpc", False, 2, 0),
            ):
                self._assert_rendered_number(row[col], audit[akey], percent=pct, min_decimals=min_dec, min_sigfigs=min_sf)
            for col, akey, min_dec in ((5, "z_tr", 4), (6, "z_dec", 2)):
                if audit[akey] is None:
                    self.assertEqual(row[col], "NONE")
                else:
                    self._assert_rendered_number(row[col], audit[akey], min_decimals=min_dec)
            if audit["log10_h_ratio_bbn_z1e9"] is None:
                for pat, akey in ((r"lg\(lg R\)=([0-9.eE+-]+)", "bbn_z1e9_log10_log10_r"),
                                  (r"lg\(lg y\)=([0-9.eE+-]+)", "bbn_z1e9_log10_log10_y")):
                    m = re.search(pat, row[10])
                    if m is None:
                        self.fail(f"missing {akey} in {row[10]!r}")
                    self._assert_rendered_number(m.group(1), audit[akey], min_decimals=2, min_sigfigs=3)
            else:
                self._assert_rendered_number(row[10], audit["log10_h_ratio_bbn_z1e9"], min_decimals=2, min_sigfigs=3)
            self.assertEqual(row[12].startswith("YES"), audit["has_phantom_regime"])
        self.assertEqual(t4_seen, set(by_key))

        # Prose checks: overflow thresholds, §3 analytical equations, exact i-3 extrema, window & BBN terminology
        artifact = doc["draft"]["artifact"]
        ii5 = next(s for s in ESR_FITS if s.model_key == "ii-5")
        ln_t0_5, ln_t1_5 = math.log(abs(ii5.theta0)), math.log(abs(ii5.theta1))  # type: ignore[arg-type]
        max_ln = math.log(sys.float_info.max)
        z_y_ovf = math.log(max_ln / ln_t0_5) / ln_t1_5 - 1.0
        z_h_ovf = math.log(2.0 * max_ln / ln_t0_5) / ln_t1_5 - 1.0
        x_s_ovf = (max_ln - math.log(ln_t0_5 * ln_t1_5)) / ln_t1_5
        for _ in range(30):
            x_s_ovf = (max_ln - math.log(ln_t0_5 * ln_t1_5) - math.log(x_s_ovf)) / ln_t1_5
        x_lny_ovf = (max_ln - math.log(ln_t0_5)) / ln_t1_5
        x_pow_ovf = max_ln / ln_t1_5
        for val, expected_str in (
            (z_y_ovf, "33.68"), (z_h_ovf, "38.97"),
            (x_s_ovf, "5351.58"), (x_lny_ovf, "5401.59"), (x_pow_ovf, "5417.02"),
        ):
            self.assertEqual(f"{val:.2f}", expected_str)
            self.assertIn(expected_str, artifact)
        ex_cc = report["i3_exact_extrema"]["CC"]
        ex_pp = report["i3_exact_extrema"]["Pantheon+"]
        cc_max_pct = f"{100.0 * ex_cc['exact_max_rel_dev']['abs_rel_dev']:.7f}%"
        pp_max_pct = f"{100.0 * ex_pp['exact_max_rel_dev']['abs_rel_dev']:.7f}%"
        self.assertEqual((cc_max_pct, pp_max_pct), ("4.8711931%", "3.8318746%"))
        for prose_snippet in (
            "adopted benchmark comparison windows",
            "0.07 <= z <= 1.965",
            "5.421%", "4.431%", "9.595%",
            "~0.001 <= z <= 2.26",
            "log10(Y) - log10(log10(R)) = log10(2) - log10(1 - Y_LCDM / Y)",
            "symbolic template closure under output rescaling",
            "ordinary likelihood Jacobian of a fixed physical model",
            "`i-2`: `ln y = ln|theta_0| x^theta_1`, `s = theta_1 ln y`, `x(s) = exp((ln s - ln theta_1 - ln ln|theta_0|)/theta_1)`",
            "`i-3` (`lambda = -ln|theta_1| > 0`): `ln y = ln theta_0 + lambda x`, `s = lambda x`, `x(s) = s/lambda`",
            "`i-5`: `ln y = 2 ln x + ln(theta_0 + x)`, `s = 2 + x/(theta_0 + x) in (2, 3)`, `x(s) = theta_0 (s - 2)/(3 - s)`",
            "`ii-1`: `ln y = ln theta_0 + x ln x`, `s = x(1 + ln x)`, `x(s) = exp(W_0(s e) - 1) = s / W_0(s e)`",
            "`ii-5`: `ln y = ln|theta_0| |theta_1|^x`, `s = ln|theta_1| x ln y`, `x(s) = W_0(s / ln|theta_0|) / ln|theta_1|`",
            cc_max_pct,
            pp_max_pct,
            f"z = {ex_cc['interior_max']['z']:.6f}",
            f"z = {ex_cc['interior_min']['z']:.6f}",
            f"z = {ex_pp['interior_max']['z']:.6f}",
            f"z = {ex_pp['interior_min']['z']:.6f}",
        ):
            self.assertIn(prose_snippet, artifact)

        # Verify CC [0.07, 1.965] 401-pt max deviations match prose
        cc_base = LCDM_BASELINES["CC"]
        for mk, expected_pct in (("i-2", "5.421%"), ("i-3", "4.431%"), ("i-5", "9.595%")):
            sp = next(s for s in ESR_FITS if s.model_key == mk and s.dataset == "CC")
            raw_cc_max = max(
                abs(math.exp(0.5 * (
                    evaluate_log(sp, 1.0 + 0.07 + (1.965 - 0.07) * i / (OBS_GRID_POINTS - 1))[0]
                    - evaluate_log(cc_base, 1.0 + 0.07 + (1.965 - 0.07) * i / (OBS_GRID_POINTS - 1))[0]
                )) - 1.0)
                for i in range(OBS_GRID_POINTS)
            )
            self.assertEqual(f"{100.0 * raw_cc_max:.3f}%", expected_pct)

        # Independent x = 4.0 slope check across all 9 models against §3 closed-form formulas
        x_chk = 4.0
        for spec in (*LCDM_BASELINES.values(), *ESR_FITS):
            _, s_eval = evaluate_log(spec, x_chk)
            k, t0, t1 = spec.model_key, spec.theta0, spec.theta1
            if k == "lcdm" and t1 is not None:
                s_formula = 3.0 * t1 * (x_chk ** 3) / (t0 + t1 * (x_chk ** 3))
            elif k == "i-2" and t1 is not None:
                s_formula = t1 * math.log(abs(t0)) * (x_chk ** t1)
            elif k == "i-3" and t1 is not None:
                s_formula = -math.log(abs(t1)) * x_chk
            elif k == "i-5":
                s_formula = 2.0 + x_chk / (t0 + x_chk)
            elif k == "ii-1":
                s_formula = x_chk * (1.0 + math.log(x_chk))
            elif k == "ii-5" and t1 is not None:
                s_formula = math.log(abs(t1)) * x_chk * math.log(abs(t0)) * (abs(t1) ** x_chk)
            else:
                self.fail(f"unhandled model_key: {k}")
            self._assert_close(s_eval, s_formula, rel_tol=1e-13, abs_tol=1e-13)

    def test_cli_text_and_strict_json_match_references_under_isolated_python(self) -> None:
        script = str(ROOT / "tools" / "esr_expansion_benchmark.py")
        spec_by_key = {(s.dataset, s.task_id): s for s in (*LCDM_BASELINES.values(), *ESR_FITS)}

        txt = subprocess.run([sys.executable, "-I", "-O", script], check=True, capture_output=True, text=True)
        lines = txt.stdout.splitlines()
        self.assertEqual(lines[0], EXPECTED_SOURCE)
        self.assertIn(EXPECTED_COEFF_ASSUMPTION, lines[1])
        sep_idx = next(i for i, ln in enumerate(lines) if ln.startswith("-" * 40))
        seen_cli: set[tuple[str, str]] = set()
        for ln in lines[sep_idx + 1 : sep_idx + 10]:
            cols = ln.split()
            self.assertEqual(len(cols), 12, f"unexpected CLI row: {ln!r}")
            key = (cols[0], cols[1])
            self.assertNotIn(key, seen_cli)
            seen_cli.add(key)
            ref = REFERENCE_SPECS[key]
            expected_cols = (
                f"{ref.H0:.3f}", f"{ref.q0:+.4f}", f"{ref.w0:+.4f}",
                "NONE" if ref.z_tr is None else f"{ref.z_tr:.4f}",
                "NONE" if ref.z_dec is None else f"{ref.z_dec:.2f}",
                f"{ref.R_obs:.4f}", f"{ref.sampled_max:.4f}", f"{ref.lg_cmb:+.3e}",
                f"{ref.H_fut:.2f}", "YES" if ref.has_phantom else "no",
            )
            self.assertEqual(tuple(cols[2:]), expected_cols, f"CLI row mismatch for {key}")
        self.assertEqual(seen_cli, set(REFERENCE_SPECS))
        m_bbn = re.search(r"II-5 BBN \(z=1e9\): lg\(lg R\)=([0-9.]+), lg\(lg y\)=([0-9.]+)", txt.stdout)
        if m_bbn is None:
            self.fail("missing II-5 BBN double-log footer line in CLI output")
        cli_lglg_r, cli_lglg_y = float(m_bbn.group(1)), float(m_bbn.group(2))
        self.assertEqual((f"{cli_lglg_r:.2f}", f"{cli_lglg_y:.2f}"), ("56904851.61", "56904851.91"))
        ii5_ref = REFERENCE_SPECS[("Pantheon+", "esr-expansion-ii-5")]
        self._assert_close(cli_lglg_r, ii5_ref.bbn_lglg_r, rel_tol=0.0, abs_tol=1e-7)  # type: ignore[arg-type]
        self._assert_close(cli_lglg_y, ii5_ref.bbn_lglg, rel_tol=0.0, abs_tol=1e-7)  # type: ignore[arg-type]
        for snippet in (
            EXPECTED_OBS_GRID,
            "CC i-3 exact extrema: interior max z=0.302160 (R=1.004988), interior min z=1.056691 (R=0.989801), exact max |R-1|=0.0487119 at z=2",
            "Pantheon+ i-3 exact extrema: interior max z=0.180842 (R=0.999790), interior min z=1.223266 (R=0.961681), exact max |R-1|=0.0383187 at interior_min",
            "Rounding sensitivity (not CIs): II-2 z_tr[12.996..7.166], I-3(0.3051) R(2)=1.0741, II-5 lgR(1100)[5.82e+60..9.11e+64]",
        ):
            self.assertIn(snippet, txt.stdout)

        def _reject_json_constant(token: str) -> Any:
            raise ValueError(f"non-standard JSON constant: {token!r}")

        js = subprocess.run([sys.executable, "-I", "-O", script, "--json"], check=True, capture_output=True, text=True)
        parsed = json.loads(js.stdout, parse_constant=_reject_json_constant)
        json.dumps(parsed, allow_nan=False)
        self.assertEqual(parsed, run_benchmark())
        self.assertEqual(parsed["source"], EXPECTED_SOURCE)
        self.assertEqual(parsed["units"], EXPECTED_UNITS)
        self.assertEqual(parsed["coefficient_assumption"], EXPECTED_COEFF_ASSUMPTION)
        self.assertEqual(parsed["obs_grid"], EXPECTED_OBS_GRID)
        self.assertEqual(parsed["rounding_sensitivity"]["note"], EXPECTED_ROUNDING_NOTE)
        self.assertEqual((len(parsed["baselines"]), len(parsed["models"])), (2, 7))
        seen_json: set[tuple[str, str]] = set()
        for item in [*parsed["baselines"], *parsed["models"]]:
            key = (item["dataset"], item["task_id"])
            self.assertNotIn(key, seen_json)
            seen_json.add(key)
            self._assert_audit_matches_reference(item, REFERENCE_SPECS[key])
            # Direct substitution of serialized z_tr and z_dec into s(1+z) == 2 and s(1+z) == 6
            spec = spec_by_key[key]
            if item["z_tr"] is not None:
                self.assertAlmostEqual(evaluate_log(spec, 1.0 + item["z_tr"])[1], 2.0, places=10)
            if item["z_dec"] is not None:
                self.assertAlmostEqual(evaluate_log(spec, 1.0 + item["z_dec"])[1], 6.0, places=10)
        self.assertEqual(seen_json, set(REFERENCE_SPECS))
        for ds, z_obs_max, z_max, z_min, best_loc in (
            ("CC", 2.0, 0.30215986, 1.05669110, "z=2"),
            ("Pantheon+", 2.26, 0.18084212, 1.22326631, "interior_min"),
        ):
            ex = parsed["i3_exact_extrema"][ds]
            self.assertEqual(ex["dataset"], ds)
            self.assertEqual(ex["z_obs_max"], z_obs_max)
            self.assertEqual(ex["endpoints"]["z_0"]["z"], 0.0)
            self.assertEqual(ex["endpoints"]["z_obs_max"]["z"], z_obs_max)
            self.assertEqual(ex["exact_max_rel_dev"]["location"], best_loc)
            self.assertAlmostEqual(ex["interior_max"]["z"], z_max, places=6)
            self.assertAlmostEqual(ex["interior_min"]["z"], z_min, places=6)
        self.assertAlmostEqual(parsed["rounding_sensitivity"]["I-3_theta1_0.3051"]["h_ratio_z2"], 1.074077, places=4)

    def test_i5_subnormal_slope_inversion(self) -> None:
        i5_base = next(s for s in ESR_FITS if s.model_key == "i-5")
        for t0 in (5e-324, 1.5e-323):
            spec = replace(i5_base, theta0=t0)
            x_root = exact_x_for_slope(spec, 2.5)
            self.assertEqual(x_root, t0)
            self.assertAlmostEqual(evaluate_log(spec, x_root)[1], 2.5, places=12)

    def test_r11_dynamic_high_z_regime_and_mdl_suppression(self) -> None:
        self.assertEqual(len(_PUBLISHED_SPECS), 9)
        i2, i3, i5, ii1, ii5 = (
            next(s for s in ESR_FITS if s.model_key == mk) for mk in ("i-2", "i-3", "i-5", "ii-1", "ii-5")
        )
        lcdm = LCDM_BASELINES["CC"]

        # Published specs keep their exact Table I-II rank/MDL metadata and derived regime
        for pub in _PUBLISHED_SPECS:
            res = audit_fit(pub)
            self.assertEqual(res["high_z_regime"], pub.high_z_regime)
            self.assertEqual(res["rank"], pub.rank)
            self.assertEqual(res["dl_total"], pub.dl[3])
            self.assertIsNotNone(res["dl_delta_vs_lcdm"])
            self.assertIsNotNone(res["dl_sum_residual"])

        # Modified i-2 (theta1 = 1.0): ordinary exponential 3982.43^x, NOT stretched-exp or published Table I fit
        i2_exp = audit_fit(replace(ESR_FITS[0], theta1=1.0))
        self.assertEqual(i2_exp["high_z_regime"], "exponential-blowup")
        self.assertIsNone(i2_exp["rank"])
        self.assertIsNone(i2_exp["dl_total"])
        self.assertIsNone(i2_exp["dl_delta_vs_lcdm"])
        self.assertIsNone(i2_exp["dl_sum_residual"])
        self.assertFalse(i2_exp["accelerates_at_z0"])
        self._assert_close(i2_exp["z_tr"], 2.0 / math.log(ESR_FITS[0].theta0) - 1.0, rel_tol=1e-12, abs_tol=1e-12)
        self._assert_close(i2_exp["z_dec"], 6.0 / math.log(ESR_FITS[0].theta0) - 1.0, rel_tol=1e-12, abs_tol=1e-12)

        # Modified i-2 (theta1 = 0.0): constant de Sitter, published MDL suppressed
        i2_const = audit_fit(replace(ESR_FITS[0], theta1=0.0))
        self.assertEqual(i2_const["high_z_regime"], "constant-de-sitter")
        self.assertIsNone(i2_const["rank"])
        self.assertIsNone(i2_const["dl_total"])
        self.assertIsNone(i2_const["dl_delta_vs_lcdm"])
        self.assertIsNone(i2_const["dl_sum_residual"])
        self.assertEqual((i2_const["z_tr"], i2_const["z_dec"]), (None, None))

        # Modified i-2 (theta1 = 2.0): super-exponential blowup, published MDL suppressed
        i2_super = audit_fit(replace(ESR_FITS[0], theta1=2.0))
        self.assertEqual(i2_super["high_z_regime"], "super-exponential-blowup")
        self.assertIsNone(i2_super["rank"])
        self.assertIsNone(i2_super["dl_total"])
        self.assertIsNone(i2_super["dl_delta_vs_lcdm"])
        self.assertIsNone(i2_super["dl_sum_residual"])

        # Direct _derive_high_z_regime coverage across all model families and parameter branches
        for spec_case, expected_regime in (
            (replace(lcdm, theta1=0.0), "constant-de-sitter"),
            (replace(lcdm, theta0=0.0), "matter-x^3"),
            (replace(i2, theta0=1.0), "constant-de-sitter"),
            (replace(i2, theta1=0.0), "constant-de-sitter"),
            (replace(i2, theta1=-0.5), "asymptotic-de-sitter"),
            (replace(i2, theta1=0.5), "stretched-exp-blowup"),
            (replace(i2, theta1=1.0), "exponential-blowup"),
            (replace(i2, theta1=1.5), "super-exponential-blowup"),
            (replace(i2, theta0=0.5, theta1=0.5), "stretched-exp-decay"),
            (replace(i2, theta0=0.5, theta1=1.0), "exponential-decay"),
            (replace(i2, theta0=0.5, theta1=1.5), "super-exponential-decay"),
            (replace(i3, theta1=1.0), "constant-de-sitter"),
            (replace(i3, theta1=0.5), "exponential-blowup"),
            (replace(i3, theta1=2.0), "exponential-decay"),
            (replace(i5, theta0=0.0), "unit-locked-x^3-deficit"),
            (replace(ii1, theta0=100.0), "super-exp-x^x-blowup"),
            (replace(ii5, theta1=0.0), "constant-de-sitter"),
            (replace(ii5, theta0=1.0), "constant-de-sitter"),
            (replace(ii5, theta1=1.0), "constant-de-sitter"),
            (replace(ii5, theta1=0.5), "asymptotic-de-sitter"),
            (replace(ii5, theta0=2.0, theta1=1.5), "double-exp-blowup"),
            (replace(ii5, theta0=0.5, theta1=1.5), "double-exp-decay"),
        ):
            self.assertEqual(_derive_high_z_regime(spec_case), expected_regime)
        self.assertRaises(ValueError, _derive_high_z_regime, replace(i5, model_key="unknown"))
        self.assertRaises(ValueError, _derive_high_z_regime, replace(i5, theta0=-1.0))


if __name__ == "__main__":
    unittest.main()
