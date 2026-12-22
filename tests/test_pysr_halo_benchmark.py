"""Unit tests for tools/pysr_halo_benchmark.py (all 4 arXiv:2611.35205v1 Table 2 DFs + Form 3)."""
from contextlib import redirect_stdout
import io
import json
import math
from pathlib import Path
import sys
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools import pysr_halo_benchmark as mod

# Independent high-precision references (composite midpoint quadrature & exact analytic formulas)
INDEP_CUTOFF_RHO_TILDE = (
    (0.0001, 9.1883292841e-145, 1e-6),  # tested binary64 weak-binding lower edge (lam = 290)
    (0.0003, 2.7318020434e-58, 1e-6),  # weak-binding regime (lam = 96.67)
    (0.0020, 2.2178900894e-18, 1e-6),  # weak-binding regime (lam = 14.50)
    (0.1400, 5.2015904192e-04, 1e-6),  # near-virial mid branch
    (0.5000, 1.8759644380e-01, 1e-6),  # mid branch
    (0.9960, 4.8663746490e+02, 1e-5),  # cusp branch (psi > 0.8)
)
INDEP_CUTOFF_H_ANTIDERIV = (
    (5.8e-5, 3.7114096011e-244, 1e-5),  # extreme weak-binding (lam = 500)
    (0.0003, 7.89289270635e-64, 1e-4),  # weak-binding (lam = 96.67)
    (0.0020, 2.09522329373e-22, 1e-4),  # weak-binding (lam = 14.50)
)
INDEP_DLNM_DT_END = {
    "pysr-power": 0.0,
    "pysr-fitted": 0.64488666,
    "pysr-ratio": 0.0,
    "pysr-cutoff": 0.97767993,
    "form3": 0.97777203,
}
INDEP_R_TRUNC_OVER_R200M = {
    "pysr-power": 0.12275187,
    "pysr-fitted": None,
    "pysr-ratio": 146.35228,
    "pysr-cutoff": None,
    "form3": None,
}
INDEP_PLUMMER_DLNM_DT = (
    (-2.0, 2.981795503440),
    (0.0, 2.250000000000),
    (1.0, 0.866296217317),
    (5.0, 0.000408543724),
)
INDEP_RHO_NORM_FACTOR = {
    "pysr-power": 38.2268899220287,
    "pysr-fitted": 15.8086989357120,
    "pysr-ratio": 0.187712605243722,
    "pysr-cutoff": 0.208634739369845,
    "form3": 0.216852670620475,
}
INDEP_SIGMA2_CENTER = {
    "pysr-power": 1.0 / (math.log(10.0) + 2.5),
    "pysr-fitted": 1.0 / (5.132 + 2.5),
    "pysr-ratio": 0.0,
    "pysr-cutoff": 0.0,
    "form3": 0.0,
}
INDEP_JEANS_BETA02 = {
    "pysr-power": -1.82,
    "pysr-fitted": -5.03,
    "pysr-ratio": -8.89,
    "pysr-cutoff": -8.76,
}
INDEP_JEANS_OM = {
    "pysr-power": -2.09,
    "pysr-fitted": -9.95,
    "pysr-ratio": -20.01,
    "pysr-cutoff": -19.54,
}
INDEP_PSI_VIR = {
    "pysr-power": None,
    "pysr-fitted": 0.15598720,
    "pysr-ratio": 0.14825461,
    "pysr-cutoff": 0.15275208,
    "form3": 0.15045921,
}
INDEP_MHAT_VIR = {
    "pysr-power": None,
    "pysr-fitted": 0.606914,
    "pysr-ratio": 1.888952,
    "pysr-cutoff": 1.811693,
}
INDEP_TIDAL_W014 = {
    "pysr-power": 1.0811529649e-2,
    "pysr-fitted": 4.1488628559e-5,
    "pysr-ratio": 1.5300655373e-2,
    "pysr-cutoff": 1.2437956498e-2,
}
INDEP_POHOZAEV_T8 = {
    # (exact t=8 P, exact t=8 x^3*H(p), lower bound nu+3/2+eps0/p, actual n_eff)
    "pysr-cutoff": (-9.58365219e-3, 3.94454105e-3, 7.16525, 7.90674),
    "form3": (-1.12886624e-2, 4.79127540e-3, 7.48236, 8.25937),
}


class TestPysrHaloBenchmark(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.probe_nquads = set()
        cls.probe_dts = set()
        orig_solve = mod.solve_poisson

        def spy_solve(model, *args, **kwargs):
            if model.key == "probe":
                cls.probe_nquads.add(kwargs.get("n_quad", 32))
                cls.probe_dts.add(kwargs.get("dt", 2e-3))
            return orig_solve(model, *args, **kwargs)

        with mock.patch.object(mod, "solve_poisson", side_effect=spy_solve):
            cls.report = mod.benchmark_all()
        cls.by_key = {row["key"]: row for row in cls.report["models"]}
        cls.all_by_key = {**cls.by_key, "form3": cls.report["table4_form3"]}

    def test_density_when_continuation_terms_cancel(self):
        # For mu=2, F is E[(1-psi*T)^-2] with T ~ Beta(nu+1, 3/2).
        # References use high-precision integration of that beta density.
        for nu, psi, expected in ((25., .51, 3.7478167384887633),
                                  (50., .51, 3.933833766130597),
                                  (50., .80, 20.492643948043874)):
            model = mod.MODELS[2]._replace(nu=nu, mu=2.)
            actual = mod.density_factor(model, psi)
            self.assertLessEqual(actual, (1. - psi) ** -2)
            self.assertAlmostEqual(actual / expected, 1., places=11)
            delta = 1.e-5
            def log_rho(x):
                return math.log(mod.rho_tilde(model, x))
            numeric = (log_rho(psi + delta) - log_rho(psi - delta)) / (2 * delta)
            self.assertAlmostEqual(mod.dln_rho_dpsi(model, psi) / numeric, 1., places=8)

    def test_density_series_switch_and_derivative(self):
        model = mod.MODELS[2]._replace(nu=63., mu=2.)
        boundary = 63. / 64.
        for psi in (math.nextafter(boundary, 0.), boundary, math.nextafter(boundary, 1.)):
            self.assertAlmostEqual(mod.density_factor(model, psi), 1144.053330485, places=6)
            self.assertAlmostEqual(mod.dln_rho_dpsi(model, psi), 146.363988960, places=6)

    def test_manuscript_table_metadata_exact(self):
        self.assertEqual(mod.MSLE_CUTOFF, 0.170)
        self.assertEqual(self.report["msle_cutoff"], 0.170)
        self.assertEqual(
            mod.HALO02,
            {"r_s_kpc": 27.1, "r200m_kpc": 427.0, "q": 11.95, "eps_tidal_vir": 0.14},
        )
        self.assertEqual(self.report["halo02"], mod.HALO02)

        expected = (
            ("pysr-power", "e^(ln 10)", math.log(10.0), 0.0, 0.0, 0.391, 2, 0.029, 2.658, "excluded", False),
            ("pysr-fitted", "e^nu", 5.132, 0.0, 0.0, 0.391, 4, 0.849, 0.483, "excluded", False),
            ("pysr-ratio", "[e/(1-e)]^(ln 10)", math.log(10.0), math.log(10.0), 0.0, 1.920e-3, 9, 0.888, 0.0214, "retained", True),
            ("pysr-cutoff", "[e/(1-e)]^(ln 10)*exp(-e0/e)", math.log(10.0), math.log(10.0), 0.0290, 2.134e-3, 13, 0.219, 0.0170, "retained", True),
            ("form3", "[e/(1-e)]^nu*exp(-e0/e)", 2.276, 2.276, 0.0357, 2.193e-3, 15, None, 0.0168, "retained", True),
        )
        models_all = (*mod.MODELS, mod.TABLE4_FORM3)
        rows_all = (*self.report["models"], self.report["table4_form3"])
        self.assertEqual(len(models_all), len(expected))
        for mdl, row, exp in zip(models_all, rows_all, expected):
            key, formula, nu, mu, eps0, c_norm, comp, score, msle, status, norm_fit = exp
            self.assertEqual(mdl.key, key)
            self.assertEqual(mdl.formula, formula)
            self.assertAlmostEqual(mdl.nu, nu, places=15, msg=key)
            self.assertAlmostEqual(mdl.mu, mu, places=15, msg=key)
            self.assertEqual(mdl.eps0, eps0, msg=key)
            self.assertEqual(mdl.c_norm, c_norm, msg=key)
            self.assertEqual(mdl.complexity, comp, msg=key)
            self.assertEqual(mdl.score, score, msg=key)
            self.assertEqual(mdl.msle, msle, msg=key)
            self.assertEqual(mdl.paper_status, status, msg=key)
            self.assertEqual(mdl.norm_fitted, norm_fit, msg=key)
            self.assertEqual(
                (row["key"], row["formula"], row["complexity"], row["score"], row["msle"], row["paper_status"], row["norm_fitted"]),
                (key, formula, comp, score, msle, status, norm_fit),
                msg=key,
            )

    def test_positivity_monotonicity_and_extreme_eps_derivative(self):
        for model in (*mod.MODELS, mod.TABLE4_FORM3):
            for eps in (0.05, 0.14, 0.5, 0.9):
                h = 1e-6
                fd = (mod.log_df_shape(model, eps + h) - mod.log_df_shape(model, eps - h)) / (2.0 * h)
                self.assertAlmostEqual(mod.dln_df_deps(model, eps), fd, places=6)
            # Regression: eps=1e-200 underflows eps*eps to 0.0; must never raise ZeroDivisionError
            d_tiny = mod.dln_df_deps(model, 1e-200)
            self.assertGreater(d_tiny, 0.0, model.key)
            if model.eps0 == 0.0:
                self.assertTrue(math.isfinite(d_tiny), model.key)
                self.assertAlmostEqual(d_tiny / (model.nu / 1e-200), 1.0, places=12)
        for model in mod.MODELS:
            row = self.by_key[model.key]
            self.assertTrue(row["positive_on_open_01"], model.key)
            self.assertTrue(row["antonov_monotone"], model.key)

        # Direct weak-binding df_shape() numerical accuracy & IEEE-754 subnormal preservation
        cutoff = mod.MODELS[3]
        for eps_w, ref_w in (
            (0.01, 1.3977392228281534e-6),
            (0.001, 3.1528640614504197e-20),
            (0.0002, 3.238224487593516e-72),
        ):
            got_w = mod.df_shape(cutoff, eps_w)
            self.assertGreater(got_w, 0.0, f"cutoff eps={eps_w}")
            self.assertLess(abs(got_w - ref_w) / ref_w, 1e-8, f"cutoff eps={eps_w}")
        sub_val = mod.df_shape(cutoff, 4.018e-5)
        self.assertEqual(sub_val, math.exp(mod.log_df_shape(cutoff, 4.018e-5)))
        self.assertGreater(sub_val, 0.0)
        self.assertEqual(sub_val, 5e-324)
        # Analytic positivity on (0, 1) holds even where float64 df_shape() underflows to 0.0
        self.assertEqual(mod.df_shape(cutoff, 1e-6), 0.0)
        self.assertTrue(math.isfinite(mod.log_df_shape(cutoff, 1e-6)))
        self.assertTrue(self.by_key["pysr-cutoff"]["positive_on_open_01"])
        # Overflow guard returns +inf rather than raising OverflowError
        self.assertTrue(math.isinf(mod.df_shape(mod.MODELS[2]._replace(mu=500.0), 0.99)))

    def test_quadrature_branches_order_convergence_and_continuity(self):
        ratio, cutoff = mod.MODELS[2], mod.MODELS[3]
        for psi, ref_rho, rel_tol in INDEP_CUTOFF_RHO_TILDE:
            got32 = mod.rho_tilde(cutoff, psi, n_quad=32)
            got24 = mod.rho_tilde(cutoff, psi, n_quad=24)
            self.assertGreater(got32, 0.0, f"underflow at psi={psi}")
            self.assertLess(abs(got32 - ref_rho) / ref_rho, rel_tol, f"rho_tilde mismatch at psi={psi}")
            self.assertLess(abs(got24 - got32) / got32, 1e-5, f"n=24 vs n=32 mismatch at psi={psi}")

        for psi, ref_h, rel_tol in INDEP_CUTOFF_H_ANTIDERIV:
            got_h = mod.rho_antiderivative(cutoff, psi, n_quad=32)
            self.assertGreater(got_h, 0.0, f"H underflow at psi={psi}")
            self.assertLess(abs(got_h - ref_h) / ref_h, rel_tol, f"H mismatch at psi={psi}")

        # Branch-switch continuity across lam = 10 (psi = eps0/10) and psi = 0.8
        psi_lam = cutoff.eps0 / 10.0
        lo_l, hi_l = mod.rho_tilde(cutoff, psi_lam * (1.0 - 1e-7)), mod.rho_tilde(cutoff, psi_lam * (1.0 + 1e-7))
        self.assertLess(abs(hi_l - lo_l) / lo_l, 1e-5)
        lo_c, hi_c = mod.rho_tilde(cutoff, 0.8 - 1e-7), mod.rho_tilde(cutoff, 0.8 + 1e-7)
        self.assertLess(abs(hi_c - lo_c) / lo_c, 1e-5)

        # Analytical logarithmic derivative continuity across both switches (psi = 0.8, lam = 10)
        for mdl in (cutoff, mod.TABLE4_FORM3):
            p_lam = mdl.eps0 / 10.0
            for nq, rel_tol in ((16, 2e-6), (32, 5e-8), (96, 1e-11)):
                d_lo = mod.dln_rho_dpsi(mdl, 0.8, n_quad=nq)
                d_hi = mod.dln_rho_dpsi(mdl, math.nextafter(0.8, 1.0), n_quad=nq)
                self.assertLess(abs(d_hi - d_lo) / d_lo, rel_tol, f"{mdl.key} psi=0.8 nq={nq}")
                dl_lo = mod.dln_rho_dpsi(mdl, math.nextafter(p_lam, 0.0), n_quad=nq)
                dl_hi = mod.dln_rho_dpsi(mdl, math.nextafter(p_lam, 1.0), n_quad=nq)
                self.assertLess(abs(dl_hi - dl_lo) / dl_lo, rel_tol, f"{mdl.key} lam=10 nq={nq}")

        # Public solve_poisson() regression spanning the psi = 0.8 switch at 16, 32, and 96 nodes
        for mdl, cps_sw, ref_gammas in (
            (mod.TABLE4_FORM3, (-1.402553075, -1.402533075, -1.402513075), (1.67562429, 1.67563243, 1.67564056)),
            (cutoff, (-1.429221920, -1.429201920, -1.429181920), (1.67649785, 1.67650579, 1.67651374)),
        ):
            for nq, tol in ((16, 3e-6), (32, 5e-7), (96, 5e-7)):
                res_sw = mod.solve_poisson(mdl, dt=2e-3, t_max=1e-2, checkpoints=cps_sw, compute_jeans=False, n_quad=nq)
                pts = [res_sw["outer_diagnostics"][mod._checkpoint_key(tc)] for tc in cps_sw]
                self.assertGreater(pts[0]["psi"], 0.8, f"{mdl.key} nq={nq} must start above 0.8")
                self.assertLess(pts[2]["psi"], 0.8, f"{mdl.key} nq={nq} must cross below 0.8")
                gs = [pt["gamma"] for pt in pts]
                self.assertTrue(gs[0] < gs[1] < gs[2], f"{mdl.key} nq={nq} non-monotone gamma: {gs}")
                self.assertLess(abs(gs[1] - 0.5 * (gs[0] + gs[2])), 1e-6, f"{mdl.key} nq={nq} spike: {gs}")
                for g_got, g_ref, tc in zip(gs, ref_gammas, cps_sw):
                    self.assertAlmostEqual(g_got, g_ref, delta=tol, msg=f"{mdl.key} nq={nq} t={tc}")

        # Exact normalization factor mapping rho_tilde -> rho_hat = rho / rho_s
        norm_c = mod.rho_norm_factor(cutoff, q=11.95)
        self.assertAlmostEqual(norm_c, 0.208635, places=6)
        self.assertAlmostEqual(mod.rho_hat(cutoff, 0.5), norm_c * mod.rho_tilde(cutoff, 0.5), places=12)

        # Hypergeometric limit (eps0 -> 0+), regular continuation term above z = 0.999, and Laplace asymptotics
        tiny = mod.HaloModel("tiny", "", mod.LN10, mod.LN10, 1e-12, 1.92e-3, 9, None, 0.0, "test", True)
        for psi in (0.05, 0.5, 0.85, 0.99):
            exact = mod.density_factor(ratio, psi)
            self.assertLess(abs(mod.density_factor(tiny, psi) - exact) / exact, 1e-6)

        # Verify hyp2f1 regular continuation term above z = 0.999 against direct references and closed form
        for z_hi, ref_f in (
            (0.9995, 2889.642190433017),
            (0.9999, 10666.93087961486),
        ):
            got_f = mod.hyp2f1(mod.LN10 + 1.0, mod.LN10, mod.LN10 + 2.5, z_hi)
            self.assertLess(abs(got_f - ref_f) / ref_f, 1e-9, f"hyp2f1 mismatch at z={z_hi}")
            got_df = mod.density_factor(ratio, z_hi)
            self.assertLess(abs(got_df - ref_f) / ref_f, 1e-9, f"density_factor mismatch at z={z_hi}")
        for z_hi in (0.9995, 0.9999):
            closed_form = 2.0 * (1.0 - math.sqrt(1.0 - z_hi)) / z_hi
            self.assertAlmostEqual(mod.hyp2f1(1.0, 0.5, 2.0, z_hi), closed_form, places=12, msg=f"z={z_hi}")

        psi_s = 0.0005
        laplace = (math.sqrt(math.pi) / 2.0) * ((psi_s / cutoff.eps0) ** 1.5) * math.exp(-cutoff.eps0 / psi_s) / mod.beta_fn(cutoff.nu + 1.0, 1.5)
        ratio_lap = mod.density_factor(cutoff, psi_s) / laplace
        self.assertGreater(ratio_lap, 0.85)
        self.assertLess(ratio_lap, 1.0)

    def test_cusp_asymptotic_amplitude_and_ode_initialization(self):
        # Verify rho_tilde(1 - delta) ~ a_amp * delta^(3/2 - mu) with exp(-eps0) factor and matching ODE start
        nu = mu = mod.LN10
        for eps0 in (mod.MODELS[3].eps0, 1.0):
            mdl = mod.HaloModel(f"cusp-e{eps0:g}", "", nu, mu, eps0, 2.134e-3, 13, None, 0.0, "test", True)
            a_amp = (
                math.gamma(nu + 2.5)
                * math.gamma(mu - 1.5)
                / (math.gamma(nu + 1.0) * math.gamma(mu))
                * math.exp(-eps0)
            )
            delta = 1e-7
            rho_amp = mod.rho_tilde(mdl, 1.0 - delta, n_quad=48) * (delta ** (mu - 1.5))
            self.assertLess(abs(rho_amp - a_amp) / a_amp, 2e-4, f"eps0={eps0}")

            s = 2.0 / (mu - 0.5)
            c_coeff = (a_amp / (s * (s + 1.0))) ** (1.0 / (mu - 0.5))
            t_cp = -13.0
            x_cp = math.exp(t_cp)
            res = mod.solve_poisson(mdl, dt=1e-2, t_max=0.1, checkpoints=(t_cp,), compute_jeans=False)
            cp = res["outer_diagnostics"]["t-13"]
            one_m_psi_ref = c_coeff * (x_cp ** s)
            m_ref = c_coeff * s * (x_cp ** (s + 1.0))
            self.assertLess(abs((1.0 - cp["psi"]) - one_m_psi_ref) / one_m_psi_ref, 5e-4, f"psi init eps0={eps0}")
            self.assertLess(abs(cp["m"] - m_ref) / m_ref, 5e-4, f"m init eps0={eps0}")

        # R1 regression: endpoint-aware derivative increment near psi -> 1- gives accurate finite cusp slopes
        for mdl, t_chk, ref_g, ref_t13 in (
            (mod.MODELS[2], -12.8, 0.890610, 0.890585),
            (mod.MODELS[3], -12.8, 0.890612, 0.890593),
            (mod.TABLE4_FORM3, -12.6, 0.874042, 0.873993),
        ):
            r_cusp = mod.solve_poisson(mdl, dt=2e-3, t_max=0.1, checkpoints=(-13.0, t_chk), compute_jeans=False)
            g_chk = r_cusp["outer_diagnostics"][f"t{t_chk:g}"]["gamma"]
            g_13 = r_cusp["outer_diagnostics"]["t-13"]["gamma"]
            self.assertIsNotNone(g_chk, mdl.key)
            self.assertIsNotNone(g_13, mdl.key)
            self.assertTrue(math.isfinite(g_chk) and math.isfinite(g_13), mdl.key)
            self.assertAlmostEqual(g_chk, ref_g, delta=2e-5, msg=f"{mdl.key} t={t_chk}")
            self.assertAlmostEqual(g_13, ref_t13, delta=2e-5, msg=f"{mdl.key} t=-13")
            for tc_c in (-13.0, t_chk):
                cp_c = r_cusp["outer_diagnostics"][mod._checkpoint_key(tc_c)]
                id_c = (math.exp(tc_c) ** 3) * mod.rho_tilde(mdl, cp_c["psi"]) / cp_c["m"]
                self.assertLess(abs(cp_c["dlnm_dt"] - id_c), 1e-12 * max(1.0, abs(id_c)), f"{mdl.key} t={tc_c}")
        r_core_inner = mod.solve_poisson(mod.MODELS[0], dt=2e-3, t_max=0.1, checkpoints=(-9.0,), compute_jeans=False)
        cp_core = r_core_inner["outer_diagnostics"]["t-9"]
        g_core = cp_core["gamma"]
        self.assertIsNotNone(g_core)
        self.assertAlmostEqual(g_core, (mod.LN10 + 1.5) * math.exp(-18.0) / 3.0, delta=1e-9)
        id_core = (math.exp(-9.0) ** 3) * mod.rho_tilde(mod.MODELS[0], cp_core["psi"]) / cp_core["m"]
        self.assertLess(abs(cp_core["dlnm_dt"] - id_core), 1e-12 * max(1.0, abs(id_core)))

    def test_exact_central_dispersions_and_jeans_deficits(self):
        q = mod.HALO02["q"]
        models_by_key = {m.key: m for m in (*mod.MODELS, mod.TABLE4_FORM3)}
        for key, ref_norm in INDEP_RHO_NORM_FACTOR.items():
            row = self.all_by_key[key]
            mdl = models_by_key[key]
            indep_norm = (
                4.0
                * math.sqrt(2.0)
                * math.pi
                * mdl.c_norm
                * (q ** 1.5)
                * math.exp(math.lgamma(mdl.nu + 1.0) + math.lgamma(1.5) - math.lgamma(mdl.nu + 2.5))
            )
            self.assertLess(abs(row["rho_norm_factor"] - ref_norm) / ref_norm, 1e-12, msg=key)
            self.assertLess(abs(row["rho_norm_factor"] - indep_norm) / indep_norm, 1e-12, msg=key)
            self.assertLess(abs(mod.rho_norm_factor(mdl, q=q) - ref_norm) / ref_norm, 1e-12, msg=key)
            self.assertAlmostEqual(row["scale_k"], math.sqrt(4.0 * math.pi * ref_norm / q), places=12, msg=key)

        # Non-default q scaling regression: rho_norm_factor ~ q^(3/2), scale_k ~ q^(1/4), r_trunc ~ q^(-1/4)
        q_alt = 20.0
        q_ratio = q_alt / q
        for mdl in (mod.MODELS[0], mod.MODELS[3]):
            self.assertAlmostEqual(
                mod.rho_norm_factor(mdl, q=q_alt) / mod.rho_norm_factor(mdl, q=q),
                q_ratio ** 1.5,
                places=12,
                msg=mdl.key,
            )
            self.assertAlmostEqual(
                mod.rho_hat(mdl, 0.5, q=q_alt) / mod.rho_hat(mdl, 0.5, q=q),
                q_ratio ** 1.5,
                places=12,
                msg=mdl.key,
            )
        r_pow_q20 = mod.solve_poisson(mod.MODELS[0], q=q_alt, dt=2e-3, t_max=5.0, checkpoints=(), compute_jeans=False)
        r_pow_qdef = self.by_key["pysr-power"]
        self.assertAlmostEqual(r_pow_q20["rho_norm_factor"] / r_pow_qdef["rho_norm_factor"], q_ratio ** 1.5, places=12)
        self.assertAlmostEqual(r_pow_q20["scale_k"] / r_pow_qdef["scale_k"], q_ratio ** 0.25, places=12)
        self.assertAlmostEqual(r_pow_q20["r_trunc_kpc"] / r_pow_qdef["r_trunc_kpc"], q_ratio ** -0.25, places=10)
        self.assertAlmostEqual(r_pow_q20["t_trunc"], r_pow_qdef["t_trunc"], places=12)
        for key, ref_sig2 in INDEP_SIGMA2_CENTER.items():
            got_sig2 = self.all_by_key[key]["sigma2_center"]
            if ref_sig2 == 0.0:
                self.assertEqual(got_sig2, 0.0, msg=key)
            else:
                self.assertAlmostEqual(got_sig2, ref_sig2, places=12, msg=key)
        self.assertAlmostEqual(self.all_by_key["pysr-power"]["sigma2_center"], 0.208221, places=5)
        self.assertAlmostEqual(self.all_by_key["pysr-fitted"]["sigma2_center"], 0.131027, places=5)
        for key, ref_b02 in INDEP_JEANS_BETA02.items():
            self.assertAlmostEqual(self.by_key[key]["jeans_deficit_beta02_rs_pct"], ref_b02, delta=0.02, msg=key)
        for key, ref_om in INDEP_JEANS_OM.items():
            self.assertAlmostEqual(self.by_key[key]["jeans_deficit_om_rs_pct"], ref_om, delta=0.02, msg=key)

        # Direct outer-cutoff r_max_rs sensitivity on infinite-mass tail (pysr-fitted)
        fitted = mod.MODELS[1]
        r_40 = mod.solve_poisson(fitted, r_max_rs=40.0, t_max=10.0, checkpoints=())
        r_1280 = mod.solve_poisson(fitted, r_max_rs=1280.0, t_max=10.0, checkpoints=())
        self.assertAlmostEqual(r_40["jeans_deficit_om_rs_pct"], -9.39, delta=0.02)
        self.assertAlmostEqual(r_1280["jeans_deficit_om_rs_pct"], -11.18, delta=0.02)

        # Exact Jeans upper boundary sample matches jeans_r_max_rs_effective
        orig_jeans = mod._jeans_deficit_pct
        seen_bounds = []

        def spy_jeans(xs, rhos, ms, dt, target_x, i_fn, *, r_max_rs=80.0, truncated=False):
            seen_bounds.append((xs[-1] / target_x, rhos[-1], truncated))
            return orig_jeans(xs, rhos, ms, dt, target_x, i_fn, r_max_rs=r_max_rs, truncated=truncated)

        with mock.patch.object(mod, "_jeans_deficit_pct", side_effect=spy_jeans):
            for mdl in (mod.MODELS[0], mod.MODELS[1], mod.MODELS[2]):
                seen_bounds.clear()
                res = mod.solve_poisson(mdl, dt=2e-3, t_max=12.0, checkpoints=(), compute_jeans=True)
                self.assertEqual(len(seen_bounds), 2, mdl.key)
                for last_r_rs, last_rho, _ in seen_bounds:
                    self.assertAlmostEqual(last_r_rs, res["jeans_r_max_rs_effective"], delta=1e-12, msg=mdl.key)
                if mdl.key == "pysr-power":
                    self.assertEqual(seen_bounds[0][1], 0.0)
                    self.assertAlmostEqual(res["jeans_r_max_rs_effective"], res["r_trunc_kpc"] / mod.HALO02["r_s_kpc"], delta=1e-12)
                else:
                    self.assertEqual(res["jeans_r_max_rs_effective"], 80.0)

        # Direct _jeans_deficit_pct boundary interpolation when grid straddles target_x * r_max_rs
        xs_c = [0.5, 1.0, 2.0, 4.0, 8.0, 16.0]
        rhos_c = [1.0 / (x * x) for x in xs_c]
        ms_c = [x for x in xs_c]
        d_interp = mod._jeans_deficit_pct(xs_c, rhos_c, ms_c, math.log(2.0), 1.0, lambda x: x ** 0.4, r_max_rs=12.0)
        d_8 = mod._jeans_deficit_pct(xs_c, rhos_c, ms_c, math.log(2.0), 1.0, lambda x: x ** 0.4, r_max_rs=8.0)
        d_16 = mod._jeans_deficit_pct(xs_c, rhos_c, ms_c, math.log(2.0), 1.0, lambda x: x ** 0.4, r_max_rs=16.0)
        self.assertIsNotNone(d_interp)
        self.assertNotEqual(d_interp, d_8)
        self.assertGreater(abs(d_interp), abs(d_8))
        self.assertLess(abs(d_interp), abs(d_16))

        # R2 regression: exact r = r_s target sample for Jeans integration near outer zero-pressure boundary
        for mdl in (mod.MODELS[0], mod.MODELS[1], mod.MODELS[2]):
            r_tight = mod.solve_poisson(mdl, t_max=2.0, r_max_rs=1.001, dt=0.002, checkpoints=())
            self.assertIsNotNone(r_tight["jeans_deficit_om_rs_pct"], mdl.key)
            self.assertIsNotNone(r_tight["jeans_deficit_beta02_rs_pct"], mdl.key)
            self.assertAlmostEqual(r_tight["jeans_deficit_om_rs_pct"], -0.0100, delta=5e-4, msg=mdl.key)
            self.assertAlmostEqual(r_tight["jeans_deficit_beta02_rs_pct"], -0.0100, delta=5e-4, msg=mdl.key)
        r_ratio_exact_bound = mod.solve_poisson(mod.MODELS[2], t_max=2.0, r_max_rs=1.0, dt=0.002, checkpoints=())
        self.assertIsNone(r_ratio_exact_bound["jeans_deficit_om_rs_pct"])
        xs_tight = [0.5, 0.8, 0.999, 1.001]
        d_tight_direct = mod._jeans_deficit_pct(
            xs_tight,
            [1.0 / (x * x) for x in xs_tight],
            list(xs_tight),
            0.002,
            1.0,
            lambda x: 1.0 + (x / 2.0) ** 2,
            r_max_rs=1.001,
        )
        self.assertIsNotNone(d_tight_direct)
        self.assertAlmostEqual(d_tight_direct, -0.0100, delta=5e-4)

    def test_exact_virial_masses_and_tidal_jump_amplitudes(self):
        for key, ref_psi_vir in INDEP_PSI_VIR.items():
            got_psi_vir = self.all_by_key[key]["psi_vir"]
            if ref_psi_vir is None:
                self.assertIsNone(got_psi_vir, key)
            else:
                self.assertAlmostEqual(got_psi_vir, ref_psi_vir, delta=1e-5, msg=key)
        for key, ref_mv in INDEP_MHAT_VIR.items():
            got_mv = self.by_key[key]["mhat_vir"]
            if ref_mv is None:
                self.assertIsNone(got_mv, key)
            else:
                self.assertAlmostEqual(got_mv, ref_mv, delta=5e-4, msg=key)
        for key, ref_w in INDEP_TIDAL_W014.items():
            got_w = self.by_key[key]["tidal_jump_w_at_014"]
            self.assertLess(abs(got_w - ref_w) / ref_w, 1e-8, msg=key)
        f3 = self.report["table4_form3"]
        self.assertAlmostEqual(f3["mhat_vir"], 1.792847, delta=5e-4)
        self.assertLess(abs(f3["tidal_jump_w_at_014"] - 1.2442963904e-2) / 1.2442963904e-2, 1e-8)

    def test_four_model_regimes_outer_slopes_and_polytrope_boundary(self):
        p, f, r, c = (self.by_key[k] for k in ("pysr-power", "pysr-fitted", "pysr-ratio", "pysr-cutoff"))

        self.assertEqual((p["paper_status"], p["finite_mass"], p["mass_regime"], p["premature_truncation"], p["gamma_in"], p["gamma_vir"]),
                         ("excluded", True, "finite_truncation", True, 0.0, None))
        self.assertIsNone(p["psi_vir"])
        self.assertIsNone(p["gamma_end"])
        self.assertAlmostEqual(p["polytrope_index"], mod.LN10 + 1.5, places=12)
        self.assertAlmostEqual(p["r_trunc_kpc"], 52.415, delta=0.05)
        self.assertAlmostEqual(p["r_trunc_over_r200m"], INDEP_R_TRUNC_OVER_R200M["pysr-power"], delta=1e-4)
        self.assertAlmostEqual(p["mhat_tot"], 0.2887, delta=1e-3)
        self.assertAlmostEqual(p["mhat_tot"], p["m_dimless_end"] / p["scale_k"], places=12)
        self.assertAlmostEqual(-p["residual_D_end"], 0.1492454157, delta=1e-7)
        self.assertAlmostEqual(-p["residual_D_end"], p["mhat_tot"] / (p["r_trunc_kpc"] / mod.HALO02["r_s_kpc"]), places=12)

        self.assertEqual((f["paper_status"], f["finite_mass"], f["mass_regime"]),
                         ("excluded", False, "infinite_mass_tail"))
        self.assertAlmostEqual(f["polytrope_index"], 6.632, places=12)
        self.assertGreater(f["polytrope_index"], 5.0)
        self.assertAlmostEqual(f["psi_vir"], INDEP_PSI_VIR["pysr-fitted"], delta=1e-5)
        self.assertAlmostEqual(f["gamma_vir"], 1.638, delta=0.005)
        self.assertAlmostEqual(f["outer_diagnostics"]["t100"]["gamma"], 2.0 * 6.632 / 5.632, delta=1e-3)
        self.assertIsNotNone(f["gamma_end"])
        self.assertAlmostEqual(f["gamma_end"], f["outer_diagnostics"]["t100"]["gamma"], places=12)

        self.assertEqual((r["paper_status"], r["finite_mass"], r["mass_regime"], r["premature_truncation"]),
                         ("retained", True, "finite_truncation", False))
        self.assertIsNone(r["gamma_end"])
        self.assertEqual(r["score"], 0.888)
        self.assertEqual(r["msle"], 0.0214)
        self.assertAlmostEqual(r["gamma_in"], 0.8905, delta=1e-4)
        self.assertAlmostEqual(r["psi_vir"], INDEP_PSI_VIR["pysr-ratio"], delta=1e-5)
        self.assertAlmostEqual(r["gamma_vir"], 3.293, delta=0.005)
        self.assertAlmostEqual(r["r_trunc_kpc"], 62492.4, delta=10.0)
        r_half = mod.solve_poisson(mod.MODELS[2], dt=1e-3, checkpoints=(), compute_jeans=False)
        self.assertEqual((r_half["mass_regime"], r_half["finite_mass"]), ("finite_truncation", True))
        self.assertAlmostEqual(r["r_trunc_kpc"], r_half["r_trunc_kpc"], delta=1e-4)
        self.assertAlmostEqual(r["t_trunc"], r_half["t_trunc"], delta=1e-8)
        self.assertAlmostEqual(r["r_trunc_over_r200m"], INDEP_R_TRUNC_OVER_R200M["pysr-ratio"], delta=0.05)
        self.assertAlmostEqual(r["mhat_tot"], 2.938226, delta=5e-4)
        self.assertAlmostEqual(r["mhat_tot"], r["m_dimless_end"] / r["scale_k"], places=12)
        self.assertAlmostEqual(-r["residual_D_end"], 0.0012741693, delta=1e-7)
        self.assertAlmostEqual(-r["residual_D_end"], r["mhat_tot"] / (r["r_trunc_kpc"] / mod.HALO02["r_s_kpc"]), places=12)
        self.assertLess(abs(r["mhat_tot"] / r["mhat_vir"] - r["mhat_tot_over_vir"]), 1e-12)
        self.assertAlmostEqual(r["mhat_tot_over_vir"], 1.555, delta=0.005)
        self.assertEqual(r["jeans_r_max_rs_effective"], 80.0)
        self.assertAlmostEqual(p["jeans_r_max_rs_effective"], p["r_trunc_kpc"] / mod.HALO02["r_s_kpc"], delta=1e-4)

        self.assertEqual((c["paper_status"], c["finite_mass"], c["mass_regime"]),
                         ("retained", False, "infinite_mass_tail"))
        self.assertTrue(c["pohozaev_indicator"])
        self.assertNotIn("pohozaev_certified", c)
        self.assertLess(c["pohozaev_P_end"], 0.0)
        self.assertAlmostEqual(c["gamma_in"], 0.8905, delta=1e-4)
        self.assertAlmostEqual(c["psi_vir"], INDEP_PSI_VIR["pysr-cutoff"], delta=1e-5)
        self.assertAlmostEqual(c["gamma_vir"], 3.295, delta=0.005)
        self.assertGreater(c["residual_D_end"], 0.0)
        self.assertAlmostEqual(c["outer_diagnostics"]["t18"]["gamma"], 2.0316, delta=5e-4)
        self.assertAlmostEqual(c["outer_diagnostics"]["t30"]["gamma"], 2.0872, delta=5e-4)
        self.assertAlmostEqual(c["outer_diagnostics"]["t50"]["gamma"], 2.0476, delta=5e-4)
        self.assertAlmostEqual(c["outer_diagnostics"]["t100"]["gamma"], 2.0221, delta=5e-4)
        self.assertIsNotNone(c["gamma_end"])
        self.assertAlmostEqual(c["gamma_end"], c["outer_diagnostics"]["t100"]["gamma"], places=12)
        self.assertGreater(c["outer_diagnostics"]["t100"]["dlnm_dt"], 0.95)

        # Independent reference checks on polytrope_index, central_regime, D_over_psi, dlnm_dt_end, and r_trunc_over_r200m
        expected_central = {
            "pysr-power": "warm_core",
            "pysr-fitted": "warm_core",
            "pysr-ratio": "cold_cusp",
            "pysr-cutoff": "cold_cusp",
            "form3": "cold_cusp",
        }
        for key, ref_psi_vir in INDEP_PSI_VIR.items():
            got_psi_vir = self.all_by_key[key]["psi_vir"]
            if ref_psi_vir is None:
                self.assertIsNone(got_psi_vir, key)
            else:
                self.assertAlmostEqual(got_psi_vir, ref_psi_vir, delta=1e-5, msg=key)

        models_by_key = {m.key: m for m in (*mod.MODELS, mod.TABLE4_FORM3)}
        for key, ref_dlnm in INDEP_DLNM_DT_END.items():
            row = self.all_by_key[key]
            mdl = models_by_key[key]
            self.assertNotIn("pohozaev_certified", row, key)
            self.assertAlmostEqual(row["polytrope_index"], mdl.nu + 1.5, places=12, msg=key)
            self.assertEqual(row["central_regime"], expected_central[key], key)
            if ref_dlnm > 0.0:
                self.assertIn("t100", row["outer_diagnostics"], key)
            for cp_key, cp in row["outer_diagnostics"].items():
                self.assertIsNotNone(cp["D_over_psi"], f"{key}:{cp_key}")
                self.assertLess(abs(cp["D_over_psi"] - cp["residual_D"] / cp["psi"]), 1e-12, f"{key}:{cp_key}")
                xc = math.exp(cp["t"])
                id_dlnm = (xc ** 3) * mod.rho_tilde(mdl, cp["psi"]) / cp["m"]
                self.assertLess(
                    abs(cp["dlnm_dt"] - id_dlnm),
                    1e-12 * max(1.0, abs(id_dlnm)),
                    f"{key}:{cp_key} dlnm_dt identity mismatch",
                )
                if abs(cp["t"] - row["t_end"]) <= 1e-12:
                    self.assertAlmostEqual(
                        cp["dlnm_dt"],
                        row["dlnm_dt_end"],
                        places=12,
                        msg=f"{key}:{cp_key} endpoint dlnm_dt mismatch",
                    )
            if ref_dlnm == 0.0:
                self.assertEqual(row["dlnm_dt_end"], 0.0, key)
            else:
                self.assertAlmostEqual(row["dlnm_dt_end"], ref_dlnm, delta=5e-4, msg=key)
            ref_r_ratio = INDEP_R_TRUNC_OVER_R200M[key]
            if ref_r_ratio is None:
                self.assertIsNone(row["r_trunc_over_r200m"], key)
            else:
                self.assertAlmostEqual(row["r_trunc_over_r200m"], ref_r_ratio, delta=max(1e-4, 5e-4 * ref_r_ratio), msg=key)

        # Exact nu = 3.5 (n = 5) Plummer analytical solution and near-Plummer boundary controls
        plummer = mod.HaloModel("plummer-n5", "e^(7/2)", 3.5, 0.0, 0.0, 0.391, 1, None, 0.0, "control", False)
        for dt_p in (2e-3, 1e-2):
            rp = mod.solve_poisson(plummer, dt=dt_p, t_max=100.0, checkpoints=(-2.0, 0.0, 1.0, 5.0), compute_jeans=False)
            self.assertEqual(rp["analytic_regime"], "finite_mass_infinite_extent", f"dt={dt_p}")
            self.assertEqual(rp["mass_regime"], "finite_mass_infinite_extent", f"dt={dt_p}")
            self.assertEqual(rp["numerical_status"], "ok", f"dt={dt_p}")
            self.assertEqual(rp["numerical_t_end"], 100.0, f"dt={dt_p}")
            self.assertEqual(rp["t_end"], 100.0, f"dt={dt_p}")
            self.assertTrue(rp["finite_mass"], f"dt={dt_p}")
            self.assertFalse(rp["premature_truncation"], f"dt={dt_p}")
            self.assertIsNone(rp["r_trunc_kpc"], f"dt={dt_p}")
            self.assertIsNone(rp["t_trunc"], f"dt={dt_p}")
            self.assertIsNone(rp["r_trunc_over_r200m"], f"dt={dt_p}")
            self.assertAlmostEqual(rp["m_dimless_end"], math.sqrt(3.0), places=12, msg=f"dt={dt_p}")
            self.assertAlmostEqual(rp["mhat_tot"], math.sqrt(3.0) / rp["scale_k"], places=12, msg=f"dt={dt_p}")
            self.assertGreater(rp["residual_D_end"], 0.0, f"dt={dt_p}")
            self.assertEqual(rp["pohozaev_P_end"], 0.0, f"dt={dt_p}")
            self.assertFalse(rp["pohozaev_indicator"], f"dt={dt_p}")
            self.assertAlmostEqual(rp["gamma_end"], 5.0, places=12, msg=f"dt={dt_p}")
            # Independent exact Plummer identity: d(ln m)/dt == x^3 * rho_tilde(psi) / m == 9 / (3 + x^2)
            for tc, ref_dlnm in INDEP_PLUMMER_DLNM_DT:
                cp = rp["outer_diagnostics"][f"t{tc:g}"]
                xc = math.exp(tc)
                self.assertAlmostEqual(cp["psi"], (1.0 + (xc * xc) / 3.0) ** -0.5, places=12, msg=f"t={tc}")
                self.assertLess(abs(cp["D_over_psi"] - cp["residual_D"] / cp["psi"]), 1e-12, f"D_over_psi at t={tc}")
                id_dlnm = (xc ** 3) * mod.rho_tilde(plummer, cp["psi"]) / cp["m"]
                self.assertAlmostEqual(cp["dlnm_dt"], id_dlnm, places=12, msg=f"identity at t={tc}")
                self.assertAlmostEqual(cp["dlnm_dt"], ref_dlnm, places=6, msg=f"ref at t={tc}")
            rp5 = mod.solve_poisson(plummer, dt=dt_p, t_max=5.0, checkpoints=(5.0,), compute_jeans=False)
            self.assertAlmostEqual(rp5["dlnm_dt_end"], INDEP_PLUMMER_DLNM_DT[-1][1], places=9, msg=f"dt={dt_p}")
            self.assertAlmostEqual(rp5["gamma_end"], rp5["outer_diagnostics"]["t5"]["gamma"], places=12, msg=f"dt={dt_p}")

        # Direct nu == 3.5 boundary separation: nextafter(3.5, 0) < 3.5 < nextafter(3.5, 4) even though nu + 1.5 rounds to 5.0
        nu_below = math.nextafter(3.5, 0.0)
        nu_above = math.nextafter(3.5, 4.0)
        self.assertEqual(nu_below + 1.5, 5.0)
        self.assertEqual(nu_above + 1.5, 5.0)
        m_below = mod.HaloModel("nu-nextafter-lo", "e^nu", nu_below, 0.0, 0.0, 0.391, 1, None, 0.0, "control", False)
        m_above = mod.HaloModel("nu-nextafter-hi", "e^nu", nu_above, 0.0, 0.0, 0.391, 1, None, 0.0, "control", False)
        r_below = mod.solve_poisson(m_below, dt=5e-3, t_max=20.0, checkpoints=(), compute_jeans=False)
        r_above = mod.solve_poisson(m_above, dt=5e-3, t_max=20.0, checkpoints=(), compute_jeans=False)
        self.assertEqual(r_below["analytic_regime"], "finite_truncation")
        self.assertTrue(r_below["finite_mass"])
        self.assertEqual(r_below["mass_regime"], "unresolved_horizon")
        self.assertIsNone(r_below["r_trunc_kpc"])
        self.assertEqual(r_above["analytic_regime"], "infinite_mass_tail")
        self.assertEqual(r_above["mass_regime"], "infinite_mass_tail")
        self.assertFalse(r_above["finite_mass"])
        self.assertIn(r_above["numerical_status"], ("ok", "numerical_breakdown_contradicts_analytic"))

        # Near-Plummer finite polytropes must pass step-halving convergence before publishing r_trunc_kpc
        near_trunc = mod.HaloModel("nu-3p5-minus-1e9", "e^nu", 3.5 - 1e-9, 0.0, 0.0, 0.391, 1, None, 0.0, "control", False)
        r_near_coarse = mod.solve_poisson(near_trunc, dt=0.02, t_max=50.0, checkpoints=(), compute_jeans=False)
        self.assertEqual(r_near_coarse["analytic_regime"], "finite_truncation")
        self.assertEqual(r_near_coarse["mass_regime"], "unresolved_horizon")
        self.assertTrue(r_near_coarse["finite_mass"])
        self.assertIsNone(r_near_coarse["r_trunc_kpc"])
        self.assertIsNone(r_near_coarse["t_trunc"])
        self.assertIsNone(r_near_coarse["mhat_tot"])

        r_nextafter_long = mod.solve_poisson(m_below, dt=2e-3, t_max=50.0, checkpoints=(), compute_jeans=False)
        self.assertEqual(r_nextafter_long["analytic_regime"], "finite_truncation")
        self.assertEqual(r_nextafter_long["mass_regime"], "unresolved_horizon")
        self.assertTrue(r_nextafter_long["finite_mass"])
        self.assertIsNone(r_nextafter_long["r_trunc_kpc"])
        self.assertIsNone(r_nextafter_long["t_trunc"])
        self.assertIsNone(r_nextafter_long["mhat_tot"])

        # Converged nu = 3.5 - 1e-9 at dt = 0.002 confirms t_trunc ≈ 23.593 (<5% shift against dt = 0.001)
        r_near_trunc = mod.solve_poisson(near_trunc, dt=2e-3, t_max=50.0, checkpoints=(), compute_jeans=False)
        self.assertEqual(r_near_trunc["analytic_regime"], "finite_truncation")
        self.assertEqual(r_near_trunc["mass_regime"], "finite_truncation")
        self.assertTrue(r_near_trunc["finite_mass"])
        self.assertEqual(r_near_trunc["numerical_status"], "ok")
        self.assertIsNotNone(r_near_trunc["r_trunc_kpc"])
        self.assertTrue(math.isfinite(r_near_trunc["r_trunc_kpc"]))
        self.assertIsNotNone(r_near_trunc["t_trunc"])
        self.assertAlmostEqual(r_near_trunc["t_trunc"], 23.593, delta=0.05)
        self.assertEqual(r_near_trunc["t_trunc"], r_near_trunc["t_end"])
        self.assertAlmostEqual(
            r_near_trunc["r_trunc_kpc"],
            (math.exp(r_near_trunc["t_trunc"]) / r_near_trunc["scale_k"]) * mod.HALO02["r_s_kpc"],
            places=6,
        )
        self.assertFalse(r_near_trunc["premature_truncation"])

        # Near-Plummer nu = 3.5 - 1e-12 at dt=0.0012, t_max=40 hits a roundoff-contaminated
        # crossing (~15.2% below exact Pohozaev radius) despite <1% step-halving shift;
        # Pohozaev consistency check must reject it (never certifying finite_truncation / ok)
        near_poh_fail = mod.MODELS[0]._replace(key="nu-3p5-minus-1e12", nu=3.5 - 1e-12)
        r_poh_fail = mod.solve_poisson(near_poh_fail, dt=0.0012, t_max=40.0, checkpoints=(), compute_jeans=False)
        self.assertEqual(r_poh_fail["analytic_regime"], "finite_truncation")
        self.assertEqual(r_poh_fail["mass_regime"], "unresolved_horizon")
        self.assertEqual(r_poh_fail["numerical_status"], "roundoff_dominated_truncation")
        self.assertTrue(r_poh_fail["finite_mass"])
        self.assertIsNone(r_poh_fail["r_trunc_kpc"])
        self.assertIsNone(r_poh_fail["t_trunc"])
        self.assertIsNone(r_poh_fail["mhat_tot"])

        # Near-Plummer nu = 3.5 +/- 1e-11: analytic classification stays exact regardless of numerical breakdown
        near_hi = mod.HaloModel("n5-plus", "e^nu", 3.5 + 1e-11, 0.0, 0.0, 0.391, 1, None, 0.0, "control", False)
        near_lo = mod.HaloModel("n5-minus", "e^nu", 3.5 - 1e-11, 0.0, 0.0, 0.391, 1, None, 0.0, "control", False)
        r_hi = mod.solve_poisson(near_hi, dt=5e-3, t_max=100.0, checkpoints=(), compute_jeans=False)
        r_lo = mod.solve_poisson(near_lo, dt=5e-3, t_max=20.0, checkpoints=(), compute_jeans=False)
        self.assertEqual((r_hi["analytic_regime"], r_hi["mass_regime"], r_hi["finite_mass"]),
                         ("infinite_mass_tail", "infinite_mass_tail", False))
        self.assertIn(r_hi["numerical_status"], ("ok", "numerical_breakdown_contradicts_analytic"))
        self.assertEqual(r_hi["numerical_t_end"], r_hi["t_end"])
        if r_hi["numerical_status"] == "ok":
            self.assertEqual(r_hi["numerical_t_end"], 100.0)
        else:
            self.assertLess(r_hi["numerical_t_end"], 100.0)
        self.assertIsNone(r_hi["r_trunc_kpc"])
        self.assertIsNone(r_hi["t_trunc"])
        self.assertIsNone(r_hi["r_trunc_over_r200m"])
        self.assertIsNone(r_hi["mhat_tot"])
        self.assertFalse(r_hi["premature_truncation"])
        self.assertEqual((r_lo["analytic_regime"], r_lo["mass_regime"], r_lo["finite_mass"], r_lo["numerical_status"]),
                         ("finite_truncation", "unresolved_horizon", True, "ok"))
        self.assertIsNone(r_lo["r_trunc_kpc"])

    def test_pohozaev_certificate_and_short_horizon_unresolved(self):
        # Independent numerical Pohozaev P and H(p) > 0 verification at t = 8
        for mdl in (mod.MODELS[3], mod.TABLE4_FORM3):
            ref_p, ref_x3h, ref_nlb, ref_neff = INDEP_POHOZAEV_T8[mdl.key]
            r8 = mod.solve_poisson(mdl, dt=2e-3, t_max=8.0, checkpoints=(8.0,), compute_jeans=False)
            self.assertEqual((r8["mass_regime"], r8["finite_mass"]), ("infinite_mass_tail", False), mdl.key)
            self.assertTrue(r8["pohozaev_indicator"], mdl.key)
            self.assertAlmostEqual(r8["pohozaev_P_end"], ref_p, delta=5e-5, msg=mdl.key)

            cp = r8["outer_diagnostics"]["t8"]
            psi8, m8 = cp["psi"], cp["m"]
            id_dlnm8 = (math.exp(8.0) ** 3) * mod.rho_tilde(mdl, psi8) / m8
            self.assertLess(abs(cp["dlnm_dt"] - id_dlnm8), 1e-12 * max(1.0, abs(id_dlnm8)), mdl.key)
            self.assertAlmostEqual(cp["dlnm_dt"], r8["dlnm_dt_end"], places=12, msg=mdl.key)
            h8 = mod.rho_antiderivative(mdl, psi8)
            x3_h8 = math.exp(24.0) * h8
            x3_ke8 = 0.5 * m8 * m8 * math.exp(-8.0)
            p8, pos_scale8 = mod._pohozaev_terms(mdl, 8.0, psi8, m8)
            p8_without_h = -0.5 * m8 * (psi8 - m8 * math.exp(-8.0))
            self.assertGreater(h8, 0.0, mdl.key)
            self.assertAlmostEqual(x3_h8, ref_x3h, delta=1e-5, msg=mdl.key)
            self.assertAlmostEqual(p8, ref_p, delta=1e-5, msg=mdl.key)
            self.assertAlmostEqual(mod.pohozaev_functional(mdl, 8.0, psi8, m8), p8, places=15, msg=mdl.key)
            self.assertAlmostEqual(p8 - p8_without_h, x3_h8, places=12, msg=mdl.key)
            self.assertGreater(p8 - p8_without_h, 3.0e-3, mdl.key)
            # Positive kinetic+potential scale x^3 * (0.5*(p')^2 + H(p)) must use m^2/(2x), not m^2/(2x^2)
            self.assertAlmostEqual(pos_scale8, x3_ke8 + x3_h8, places=12, msg=mdl.key)
            self.assertAlmostEqual(pos_scale8 - x3_h8, x3_ke8, places=12, msg=mdl.key)
            self.assertGreater(x3_ke8, 2.0e-3, mdl.key)

            # Verify Pohozaev P and kinetic scaling at moderate radius t = 2 (x = e^2 ~= 7.389)
            r2 = mod.solve_poisson(mdl, dt=2e-3, t_max=2.0, checkpoints=(2.0,), compute_jeans=False)
            cp2 = r2["outer_diagnostics"]["t2"]
            psi2, m2 = cp2["psi"], cp2["m"]
            x3_h2 = math.exp(6.0) * mod.rho_antiderivative(mdl, psi2)
            x3_ke2 = 0.5 * m2 * m2 * math.exp(-2.0)
            p2, pos_scale2 = mod._pohozaev_terms(mdl, 2.0, psi2, m2)
            ref_p2, ref_pos2 = (-0.00734620, 0.05743569) if mdl.key == "pysr-cutoff" else (-0.00752284, 0.05736054)
            self.assertAlmostEqual(r2["pohozaev_P_end"], ref_p2, delta=1e-5, msg=f"{mdl.key} t=2 P_end")
            self.assertAlmostEqual(p2, ref_p2, delta=1e-5, msg=f"{mdl.key} t=2 P")
            self.assertAlmostEqual(pos_scale2, ref_pos2, delta=1e-5, msg=f"{mdl.key} t=2 pos_scale")
            self.assertAlmostEqual(pos_scale2, x3_ke2 + x3_h2, places=12, msg=f"{mdl.key} t=2 exact scale")

            # Verify lower bound nu + 3/2 + eps0/p is strictly below actual n_eff = d ln rho_tilde / d ln psi
            n_lb = mdl.nu + 1.5 + mdl.eps0 / psi8
            dp = 1e-6 * psi8
            n_eff = (math.log(mod.rho_tilde(mdl, psi8 + dp)) - math.log(mod.rho_tilde(mdl, psi8 - dp))) / (2.0 * dp) * psi8
            self.assertAlmostEqual(n_lb, ref_nlb, delta=1e-3, msg=mdl.key)
            self.assertAlmostEqual(n_eff, ref_neff, delta=1e-3, msg=mdl.key)
            self.assertGreater(n_eff, n_lb + 0.5, mdl.key)

        # Explicit high-mass state where kinetic term m^2/(2x) >> 1 dominates the positive scale
        p_hi_m, pos_hi_m = mod._pohozaev_terms(mod.MODELS[3], 2.0, 0.01, 100.0)
        exp_x3h_hi = math.exp(6.0) * mod.rho_antiderivative(mod.MODELS[3], 0.01)
        exp_ke_hi = 0.5 * (100.0 ** 2) * math.exp(-2.0)
        self.assertAlmostEqual(pos_hi_m, exp_ke_hi + exp_x3h_hi, places=10)
        self.assertAlmostEqual(p_hi_m, exp_x3h_hi - 0.5 * 100.0 * (0.01 - 100.0 * math.exp(-2.0)), places=10)
        self.assertGreater(pos_hi_m, 600.0)

        # Noise-guard regression: eps0 = 0.00305601125 at dt=0.002, t_max=30, n_quad=32 (P ≈ -8.25e-12)
        # must NEVER falsely classify infinite_mass_tail
        probe_noise = mod.HaloModel("noise", "", mod.LN10, mod.LN10, 0.00305601125, 2.134e-3, 13, None, 0.0, "test", True)
        r_noise = mod.solve_poisson(probe_noise, dt=2e-3, t_max=30.0, checkpoints=(), compute_jeans=False, n_quad=32)
        self.assertIn(r_noise["mass_regime"], ("unresolved_horizon", "finite_truncation"))
        self.assertNotEqual(r_noise["mass_regime"], "infinite_mass_tail")
        self.assertFalse(r_noise["pohozaev_indicator"])

        # Near-critical zero crossing within quadrature noise (-1e-9 < D_end < 0)
        # must return unresolved_horizon, never false finite_truncation
        probe_quad_noise = mod.HaloModel("quad-noise", "", mod.LN10, mod.LN10, 0.00305601131, 2.134e-3, 13, None, 0.0, "test", True)
        for nq in (40, 48):
            r_qn = mod.solve_poisson(probe_quad_noise, dt=2e-3, t_max=30.0, checkpoints=(), compute_jeans=False, n_quad=nq)
            self.assertEqual((r_qn["mass_regime"], r_qn["finite_mass"]), ("unresolved_horizon", None), f"nq={nq}")
            self.assertIsNone(r_qn["r_trunc_kpc"], f"nq={nq}")
            self.assertIsNone(r_qn["t_trunc"], f"nq={nq}")
            self.assertLess(r_qn["residual_D_end"], 0.0, f"nq={nq}")
            self.assertGreater(r_qn["residual_D_end"], -1e-9, f"nq={nq}")
            self.assertLess(r_qn["numerical_t_end"], 30.0, f"nq={nq}")

        # Direct relative Pohozaev margin checks
        probe_rel = mod.HaloModel("rel-margin", "", mod.LN10, mod.LN10, 0.0031, 2.134e-3, 13, None, 0.0, "test", True)
        r_rel = mod.solve_poisson(probe_rel, dt=2e-3, t_max=15.0, checkpoints=(), compute_jeans=False)
        self.assertLess(r_rel["pohozaev_P_end"], -1e-6)
        self.assertGreater(r_rel["pohozaev_P_end"], -1e-4)
        self.assertFalse(r_rel["pohozaev_indicator"])
        self.assertEqual((r_rel["mass_regime"], r_rel["finite_mass"]), ("unresolved_horizon", None))

        with mock.patch.object(mod, "_pohozaev_terms", return_value=(-0.5, 1.0e4)):
            r_scaled_reject = mod.solve_poisson(mod.MODELS[3], dt=2e-3, t_max=8.0, checkpoints=(), compute_jeans=False)
        self.assertFalse(r_scaled_reject["pohozaev_indicator"])
        self.assertEqual((r_scaled_reject["mass_regime"], r_scaled_reject["finite_mass"]), ("unresolved_horizon", None))
        with mock.patch.object(mod, "_pohozaev_terms", return_value=(-1.5, 1.0e4)):
            r_scaled_accept = mod.solve_poisson(mod.MODELS[3], dt=2e-3, t_max=8.0, checkpoints=(), compute_jeans=False)
        self.assertTrue(r_scaled_accept["pohozaev_indicator"])
        self.assertEqual((r_scaled_accept["mass_regime"], r_scaled_accept["finite_mass"]), ("infinite_mass_tail", False))

        # Pohozaev threshold regressions:
        # 1) t_max=3.0 has P ≈ -0.005967 < 0, n_lower ≈ 4.216 < 5 -> unresolved_horizon (catches 5.0 -> 4.0)
        # 2) t_max=3.75 has P ≈ -0.005850 < 0, 4.5 < n_lower ≈ 4.533 < 5.0, n_eff ≈ 4.901 < 5.0 -> unresolved_horizon
        #    (catches mutating the Pohozaev threshold from 5.0 to 4.5)
        # 3) t_max=4.5 (n_lower ≈ 5.008 > 5.0) and t_max=6.0 (n_lower ≈ 6.148 > 5.0) -> infinite_mass_tail
        r3_cut = mod.solve_poisson(mod.MODELS[3], dt=2e-3, t_max=3.0, checkpoints=(3.0,), compute_jeans=False)
        psi3_cut = r3_cut["outer_diagnostics"]["t3"]["psi"]
        n_lb3 = mod.MODELS[3].nu + 1.5 + mod.MODELS[3].eps0 / psi3_cut
        self.assertEqual((r3_cut["mass_regime"], r3_cut["finite_mass"]), ("unresolved_horizon", None))
        self.assertFalse(r3_cut["pohozaev_indicator"])
        self.assertAlmostEqual(r3_cut["pohozaev_P_end"], -0.005967, delta=1e-4)
        self.assertGreater(n_lb3, 4.0)
        self.assertLess(n_lb3, 5.0)

        r375_cut = mod.solve_poisson(mod.MODELS[3], dt=2e-3, t_max=3.75, checkpoints=(3.75,), compute_jeans=False)
        psi375 = r375_cut["outer_diagnostics"]["t3.75"]["psi"]
        n_lb375 = mod.MODELS[3].nu + 1.5 + mod.MODELS[3].eps0 / psi375
        n_eff375 = mod.dln_rho_dpsi(mod.MODELS[3], psi375) * psi375
        self.assertLess(r375_cut["pohozaev_P_end"], 0.0)
        self.assertAlmostEqual(r375_cut["pohozaev_P_end"], -0.005850, delta=1e-4)
        self.assertGreater(n_lb375, 4.5)
        self.assertLess(n_lb375, 5.0)
        self.assertLess(n_eff375, 5.0)
        self.assertNotEqual(r375_cut["mass_regime"], "infinite_mass_tail")
        self.assertEqual((r375_cut["mass_regime"], r375_cut["finite_mass"]), ("unresolved_horizon", None))
        self.assertFalse(r375_cut["pohozaev_indicator"])

        for tm_hi in (4.5, 6.0):
            r_hi_p = mod.solve_poisson(mod.MODELS[3], dt=2e-3, t_max=tm_hi, checkpoints=(tm_hi,), compute_jeans=False)
            psi_hi = r_hi_p["outer_diagnostics"][mod._checkpoint_key(tm_hi)]["psi"]
            n_lb_hi = mod.MODELS[3].nu + 1.5 + mod.MODELS[3].eps0 / psi_hi
            self.assertLess(r_hi_p["pohozaev_P_end"], 0.0, f"t_max={tm_hi}")
            self.assertGreater(n_lb_hi, 5.0, f"t_max={tm_hi}")
            self.assertEqual((r_hi_p["mass_regime"], r_hi_p["finite_mass"]), ("infinite_mass_tail", False), f"t_max={tm_hi}")
            self.assertTrue(r_hi_p["pohozaev_indicator"], f"t_max={tm_hi}")

        # Short-horizon general models must return unresolved_horizon, never false infinite_mass_tail
        r_ratio_short = mod.solve_poisson(mod.MODELS[2], dt=2e-3, t_max=1.0, checkpoints=(), compute_jeans=False)
        self.assertEqual((r_ratio_short["mass_regime"], r_ratio_short["finite_mass"]), ("unresolved_horizon", None))
        probe_c = mod.HaloModel("c-lo", "", mod.LN10, mod.LN10, 0.003056, 2.134e-3, 13, None, 0.0, "test", True)
        r_c_short = mod.solve_poisson(probe_c, dt=2e-3, t_max=1.0, checkpoints=(), compute_jeans=False)
        self.assertEqual((r_c_short["mass_regime"], r_c_short["finite_mass"]), ("unresolved_horizon", None))
        self.assertFalse(r_c_short["pohozaev_indicator"])
        r_c_mid = mod.solve_poisson(probe_c, dt=2e-3, t_max=12.0, checkpoints=(), compute_jeans=False)
        self.assertEqual((r_c_mid["mass_regime"], r_c_mid["finite_mass"]), ("unresolved_horizon", None))
        self.assertGreater(r_c_mid["pohozaev_P_end"], 0.0)

    def test_critical_cutoff_bracket_near_critical_and_form3(self):
        eps0_c = self.report["critical_cutoff_eps0"]
        bracket = self.report["critical_cutoff_bracket"]
        conv = self.report["critical_cutoff_convergence"]
        self.assertEqual(eps0_c, bracket["mid"])
        self.assertEqual(bracket["mid"], 0.5 * (bracket["lo"] + bracket["hi"]))
        self.assertEqual(bracket["width"], bracket["hi"] - bracket["lo"])
        self.assertLess(bracket["width"], 2.5e-11)
        self.assertEqual((bracket["dt"], bracket["t_max"], bracket["n_quad"]), (0.005, 11.0, 32))
        self.assertAlmostEqual(eps0_c, 0.0030560111627, delta=1e-10)

        # Verify each quadrature order's own bracket (lo, hi, mid, width) + exact midpoint & endpoint signs
        nq_brackets = conv["nquad_brackets"]
        self.assertEqual(set(nq_brackets.keys()), {"nquad_24", "nquad_32", "nquad_48"})
        expected_mids = {
            "nquad_24": (24, 0.0030560104093, 1e-10),
            "nquad_32": (32, 0.0030560111627, 1e-10),
            "nquad_48": (48, 0.0030560113248, 1e-10),
        }
        for key, (nq, ref_mid, tol) in expected_mids.items():
            b = nq_brackets[key]
            self.assertEqual((b["n_quad"], b["dt"], b["t_max"]), (nq, 0.005, 11.0), key)
            self.assertEqual(b["mid"], 0.5 * (b["lo"] + b["hi"]), key)
            self.assertEqual(b["width"], b["hi"] - b["lo"], key)
            self.assertLess(b["width"], 2.5e-11, key)
            self.assertAlmostEqual(b["mid"], ref_mid, delta=tol, msg=key)
            # Confirm D(lo) < 0 and D(hi) > 0 at this quadrature order
            p_lo = mod.HaloModel("lo", "", mod.LN10, mod.LN10, b["lo"], 2.134e-3, 13, None, 0.0, "test", True)
            p_hi = mod.HaloModel("hi", "", mod.LN10, mod.LN10, b["hi"], 2.134e-3, 13, None, 0.0, "test", True)
            r_lo_ep = mod.solve_poisson(p_lo, dt=b["dt"], t_max=b["t_max"], checkpoints=(), compute_jeans=False, n_quad=nq)
            r_hi_ep = mod.solve_poisson(p_hi, dt=b["dt"], t_max=b["t_max"], checkpoints=(), compute_jeans=False, n_quad=nq)
            self.assertLess(r_lo_ep["residual_D_end"], 0.0, f"{key} lo must have D < 0")
            self.assertGreater(r_hi_ep["residual_D_end"], 0.0, f"{key} hi must have D > 0")

        # Distinguish single-order bisection width from cross-resolution quadrature spread
        mids_nq = [nq_brackets[k]["mid"] for k in ("nquad_24", "nquad_32", "nquad_48")]
        self.assertEqual(conv["bisection_width_nquad_32"], bracket["width"])
        self.assertEqual(conv["cross_nquad_spread"], max(mids_nq) - min(mids_nq))
        self.assertEqual(conv["nquad_32_48_spread"], abs(nq_brackets["nquad_48"]["mid"] - nq_brackets["nquad_32"]["mid"]))
        self.assertGreater(conv["cross_nquad_spread"], 10.0 * conv["bisection_width_nquad_32"])
        self.assertAlmostEqual(conv["cross_nquad_spread"], 9.155e-10, delta=5e-11)
        self.assertAlmostEqual(conv["nquad_32_48_spread"], 1.621e-10, delta=3e-11)
        self.assertGreater(conv["cross_dt_spread"], 0.0)
        self.assertAlmostEqual(conv["cross_dt_spread"], 5.722e-11, delta=2e-11)
        self.assertLess(conv["cross_dt_spread"], 1e-10)
        for key, b in conv["dt_brackets"].items():
            self.assertEqual(b["mid"], 0.5 * (b["lo"] + b["hi"]), key)
            self.assertEqual(b["width"], b["hi"] - b["lo"], key)
            self.assertAlmostEqual(b["mid"], 0.00305601116, delta=1e-10, msg=key)
        env = conv["combined_nquad_envelope"]
        self.assertEqual(env["lo"], min(b["lo"] for b in nq_brackets.values()))
        self.assertEqual(env["hi"], max(b["hi"] for b in nq_brackets.values()))
        self.assertEqual(env["width"], env["hi"] - env["lo"])

        # Spy verification captured once in setUpClass: critical_cutoff_convergence passes n_quad=24,32,48 and dts
        self.assertEqual(self.probe_nquads, {24, 32, 48})
        self.assertEqual(self.probe_dts, {0.01, 0.005, 0.0025})
        self.assertLess(nq_brackets["nquad_24"]["mid"], nq_brackets["nquad_32"]["mid"])
        self.assertLess(nq_brackets["nquad_32"]["mid"], nq_brackets["nquad_48"]["mid"])

        # Round-trip-safe dt keys preserve closely spaced resolutions in critical_cutoff_convergence()
        conv_close = mod.critical_cutoff_convergence(dts=(0.01, 0.010000001), n_quads=(32,), dt_ref=0.01)
        self.assertEqual(set(conv_close["dt_brackets"].keys()), {"dt_0.01", "dt_0.010000001"})
        b_c1 = conv_close["dt_brackets"]["dt_0.01"]
        b_c2 = conv_close["dt_brackets"]["dt_0.010000001"]
        self.assertIsNot(b_c1, b_c2)
        self.assertEqual(b_c1["dt"], 0.01)
        self.assertEqual(b_c2["dt"], 0.010000001)
        for label, b_item in (("dt_0.01", b_c1), ("dt_0.010000001", b_c2)):
            self.assertTrue(all(math.isfinite(b_item[k]) for k in ("lo", "hi", "mid", "width")), label)
            self.assertLess(b_item["lo"], b_item["hi"], label)
            self.assertEqual(b_item["mid"], 0.5 * (b_item["lo"] + b_item["hi"]), label)
        self.assertEqual(conv_close["cross_dt_spread"], abs(b_c2["mid"] - b_c1["mid"]))
        self.assertTrue(math.isfinite(conv_close["cross_dt_spread"]))
        self.assertGreaterEqual(conv_close["cross_dt_spread"], 0.0)
        self.assertEqual(len(json.loads(json.dumps(conv_close, allow_nan=False))["dt_brackets"]), 2)

        # Direct (lo, hi, mid) tuple contract and invalid bisection bracket rejection
        lo, hi, mid = mod.find_critical_cutoff(lo=0.00305, hi=0.00306, iters=18, dt=5e-3, t_max=11.0)
        self.assertEqual(mid, 0.5 * (lo + hi))
        self.assertLess(hi - lo, 1e-9)
        self.assertAlmostEqual(mid, 0.0030560111627, delta=1e-9)
        for bad_lo, bad_hi in ((0.001, 0.002), (0.004, 0.005), (0.005, 0.001), (0.003, 0.003)):
            with self.assertRaises(ValueError):
                mod.find_critical_cutoff(lo=bad_lo, hi=bad_hi, iters=4, dt=1e-2, t_max=11.0)

        # All cutoff zero crossings require both finer dt and higher n_quad confirmation with <5% radius agreement
        probe_nq16 = mod.HaloModel("nq16-false-trunc", "", mod.LN10, mod.LN10, 0.0030560115, 2.134e-3, 13, None, 0.0, "test", True)
        r_nq16 = mod.solve_poisson(probe_nq16, dt=2e-3, t_max=22.0, checkpoints=(), compute_jeans=False, n_quad=16)
        self.assertEqual((r_nq16["mass_regime"], r_nq16["finite_mass"]), ("unresolved_horizon", None))
        self.assertIsNone(r_nq16["r_trunc_kpc"])
        self.assertIsNone(r_nq16["t_trunc"])
        self.assertLess(r_nq16["residual_D_end"], -1e-9)

        # Coarse dt=0.05 false truncation at eps0=0.00305602 rejected when refined dt=0.01 gives D > 0
        probe_dt05 = mod.HaloModel("dt05-false-trunc", "", mod.LN10, mod.LN10, 0.00305602, 2.134e-3, 13, None, 0.0, "test", True)
        r_dt05 = mod.solve_poisson(probe_dt05, dt=0.05, t_max=25.0, checkpoints=(), compute_jeans=False, n_quad=32)
        self.assertEqual((r_dt05["mass_regime"], r_dt05["finite_mass"]), ("unresolved_horizon", None))
        self.assertIsNone(r_dt05["r_trunc_kpc"])
        self.assertIsNone(r_dt05["t_trunc"])
        self.assertLess(r_dt05["residual_D_end"], -1e-9)

        # Radius disagreement (~29% at n_quad=16 vs refined run) at eps0=0.0030560 stays unresolved
        probe_disagree = mod.HaloModel("nq16-radius-disagree", "", mod.LN10, mod.LN10, 0.0030560, 2.134e-3, 13, None, 0.0, "test", True)
        r_disagree = mod.solve_poisson(probe_disagree, dt=2e-3, t_max=22.0, checkpoints=(), compute_jeans=False, n_quad=16)
        self.assertEqual((r_disagree["mass_regime"], r_disagree["finite_mass"]), ("unresolved_horizon", None))
        self.assertIsNone(r_disagree["r_trunc_kpc"])
        self.assertIsNone(r_disagree["t_trunc"])

        # Cutoff zero crossing with |D_end| >= 1e-4 still runs dual refinement confirmation
        probe_large_d = mod.HaloModel("cutoff-large-d", "", mod.LN10, mod.LN10, 0.001, 2.134e-3, 13, None, 0.0, "test", True)
        seen_verify_calls = []
        orig_solve = mod.solve_poisson

        def spy_verify(model, *args, **kwargs):
            seen_verify_calls.append((kwargs.get("dt"), kwargs.get("n_quad"), kwargs.get("_verify_truncation", True)))
            return orig_solve(model, *args, **kwargs)

        with mock.patch.object(mod, "solve_poisson", side_effect=spy_verify):
            r_large_d = mod.solve_poisson(probe_large_d, dt=2e-3, t_max=20.0, checkpoints=(), compute_jeans=False, n_quad=32)
        self.assertEqual(r_large_d["mass_regime"], "finite_truncation")
        self.assertLess(r_large_d["residual_D_end"], -1e-4)
        self.assertEqual(len(seen_verify_calls), 2)
        self.assertEqual(seen_verify_calls[1], (0.001, 48, False))

        # Near-critical horizon checks: 0.0030555 and 0.0030560 confirm truncation at n_quad=32 (<5% radius shift);
        # 0.0030570 stays unresolved under noise guard (P ≈ -2.60e-7), while 0.0035 triggers the Pohozaev indicator
        for eps_lo, ref_t in ((0.0030555, 15.67), (0.0030560, 19.486)):
            probe_lo = mod.HaloModel("lo", "", mod.LN10, mod.LN10, eps_lo, 2.134e-3, 13, None, 0.0, "test", True)
            res_lo = mod.solve_poisson(probe_lo, dt=2e-3, t_max=22.0, checkpoints=(), compute_jeans=False)
            self.assertEqual(res_lo["mass_regime"], "finite_truncation", f"eps0={eps_lo}")
            self.assertTrue(res_lo["finite_mass"])
            self.assertAlmostEqual(res_lo["t_end"], ref_t, delta=0.02, msg=f"eps0={eps_lo}")
            self.assertAlmostEqual(res_lo["t_trunc"], ref_t, delta=0.02, msg=f"eps0={eps_lo}")

        probe_tiny = mod.HaloModel("tiny-hi", "", mod.LN10, mod.LN10, 0.0030570, 2.134e-3, 13, None, 0.0, "test", True)
        res_tiny = mod.solve_poisson(probe_tiny, dt=2e-3, t_max=22.0, checkpoints=(), compute_jeans=False)
        self.assertEqual((res_tiny["mass_regime"], res_tiny["finite_mass"]), ("unresolved_horizon", None))
        self.assertFalse(res_tiny["pohozaev_indicator"])
        self.assertGreater(res_tiny["residual_D_end"], 0.0)

        probe_hi = mod.HaloModel("hi", "", mod.LN10, mod.LN10, 0.0035, 2.134e-3, 13, None, 0.0, "test", True)
        res_hi = mod.solve_poisson(probe_hi, dt=2e-3, t_max=22.0, checkpoints=(), compute_jeans=False)
        self.assertEqual((res_hi["mass_regime"], res_hi["finite_mass"]), ("infinite_mass_tail", False))
        self.assertTrue(res_hi["pohozaev_indicator"])
        self.assertLess(res_hi["pohozaev_P_end"], -0.5)
        self.assertGreater(res_hi["residual_D_end"], 0.0)

        # Form 3 (Table 3 parameters, score=None; Table 4 slopes) and outer-slope diagnostics
        f3 = self.report["table4_form3"]
        self.assertIsNone(mod.TABLE4_FORM3.score)
        self.assertIsNone(f3["score"])
        self.assertEqual((f3["mass_regime"], f3["finite_mass"]), ("infinite_mass_tail", False))
        self.assertTrue(f3["pohozaev_indicator"])
        self.assertAlmostEqual(f3["psi_vir"], INDEP_PSI_VIR["form3"], delta=1e-5)
        self.assertAlmostEqual(f3["gamma_in"], 0.8739, delta=1e-4)
        self.assertAlmostEqual(f3["gamma_vir"], 3.3372, delta=5e-4)
        self.assertAlmostEqual(f3["outer_diagnostics"]["t30"]["gamma"], 2.0860, delta=1e-3)
        self.assertAlmostEqual(f3["outer_diagnostics"]["t100"]["gamma"], 2.0220, delta=1e-3)
        self.assertIsNotNone(f3["gamma_end"])
        self.assertAlmostEqual(f3["gamma_end"], f3["outer_diagnostics"]["t100"]["gamma"], places=12)

    def test_scope_boundaries_and_validation(self):
        self.assertEqual((self.by_key["pysr-power"]["an_evans_beta0_max"], self.by_key["pysr-fitted"]["an_evans_beta0_max"]), (0.0, 0.0))
        self.assertAlmostEqual(self.by_key["pysr-ratio"]["an_evans_beta0_max"], 0.445241, places=6)
        self.assertAlmostEqual(self.by_key["pysr-cutoff"]["an_evans_beta0_max"], 0.445241, places=6)
        for key in ("pysr-ratio", "pysr-cutoff"):
            self.assertGreater(self.by_key[key]["tidal_jump_w_at_014"], 0.01)
        for bad in (0.0, -0.1, 1.0, 1.5, float("nan"), float("inf"), True):
            with self.assertRaises(ValueError):
                mod.df_shape(mod.MODELS[0], bad)
        with self.assertRaises(ValueError):
            mod.solve_poisson(mod.HaloModel("bad", "", 2.0, 1.0, 0.0, 1e-3, 1, None, 0.0, "test", True))

        # Strict t_max RK4 step cap, unresolved premature_truncation, and Jeans effective-boundary guard
        r_power_short = mod.solve_poisson(mod.MODELS[0], dt=2e-3, t_max=1.0, checkpoints=(), compute_jeans=False)
        self.assertEqual(r_power_short["analytic_regime"], "finite_truncation")
        self.assertEqual(r_power_short["mass_regime"], "unresolved_horizon")
        self.assertTrue(r_power_short["finite_mass"])
        self.assertIsNone(r_power_short["r_trunc_kpc"])
        self.assertIsNone(r_power_short["premature_truncation"])

        r_cap = mod.solve_poisson(mod.MODELS[0], dt=2e-3, t_max=2.5065, checkpoints=(), compute_jeans=True)
        self.assertLessEqual(r_cap["t_end"], 2.5065)
        self.assertEqual(r_cap["numerical_t_end"], 2.5065)
        self.assertEqual(r_cap["mass_regime"], "unresolved_horizon")
        self.assertIsNone(r_cap["premature_truncation"])
        self.assertIsNone(r_cap["t_trunc"])
        self.assertIsNone(r_cap["r_trunc_kpc"])
        self.assertIsNone(r_cap["jeans_deficit_beta02_rs_pct"])
        self.assertIsNone(r_cap["jeans_deficit_om_rs_pct"])
        self.assertAlmostEqual(r_cap["jeans_r_max_rs_effective"], math.exp(2.5065) / r_cap["scale_k"], delta=1e-6)

        r_short_jeans = mod.solve_poisson(mod.MODELS[2], t_max=1.0, checkpoints=())
        self.assertLessEqual(r_short_jeans["t_end"], 1.0)
        self.assertEqual(r_short_jeans["numerical_t_end"], 1.0)
        self.assertIsNone(r_short_jeans["premature_truncation"])
        self.assertIsNone(r_short_jeans["jeans_deficit_beta02_rs_pct"])
        self.assertIsNone(r_short_jeans["jeans_deficit_om_rs_pct"])
        self.assertAlmostEqual(r_short_jeans["jeans_r_max_rs_effective"], math.exp(1.0) / r_short_jeans["scale_k"], delta=1e-6)
        self.assertLess(r_short_jeans["jeans_r_max_rs_effective"], 80.0)

        # Unsupported central-limit and cusp ODE parameter combinations must raise ValueError
        with self.assertRaisesRegex(
            ValueError,
            r"central-limit formula restricted to pure polytropes \(mu=0, eps0=0\) or cusped models with 2\.0 <= mu <= 2\.45",
        ):
            mod.solve_poisson(mod.HaloModel("core-cutoff", "", mod.LN10, 0.0, 0.029, 1e-3, 1, None, 0.0, "test", True))
        for bad_mu in (1.0, 1.5, math.nextafter(1.5, 2.0), 1.501, 1.6, 1.999, 2.451, 2.49, math.nextafter(2.5, 2.0), 2.5, 3.0):
            with self.assertRaisesRegex(
                ValueError,
                r"cusped Poisson solver requires 2\.0 <= mu <= 2\.45",
                msg=f"mu={bad_mu!r}",
            ):
                mod.solve_poisson(mod.MODELS[2]._replace(key=f"mu-{bad_mu:g}", mu=bad_mu))

        # Near-psi=1 logarithmic density quadrature accuracy even at mu = 1.501 (psi = 1 - 1e-10)
        ratio = mod.MODELS[2]
        m_1501 = ratio._replace(key="mu-1.501", mu=1.501)
        rho_1501_ref = 158.07018171
        rho_1501_32 = mod.rho_tilde(m_1501, 1.0 - 1e-10, n_quad=32)
        rho_1501_48 = mod.rho_tilde(m_1501, 1.0 - 1e-10, n_quad=48)
        self.assertLess(abs(rho_1501_32 - rho_1501_ref) / rho_1501_ref, 1e-5)
        self.assertLess(abs(rho_1501_48 - rho_1501_ref) / rho_1501_ref, 1e-6)
        dln_1501_32 = mod.dln_rho_dpsi(m_1501, 1.0 - 1e-10, n_quad=32)
        dln_1501_96 = mod.dln_rho_dpsi(m_1501, 1.0 - 1e-10, n_quad=96)
        self.assertTrue(math.isfinite(dln_1501_32) and dln_1501_32 > 0.0)
        self.assertLess(abs(dln_1501_32 - dln_1501_96) / dln_1501_96, 1e-5)
        for label, mu_edge, ref_rho51, ref_dln51 in (
            ("mu-1.5+", math.nextafter(1.5, 2.0), 0.153803929, 9.28828165),
            ("mu-2.5-", math.nextafter(2.5, 2.0), 0.249617476, 10.65929321),
        ):
            m_edge = ratio._replace(key=label, mu=mu_edge)
            self.assertAlmostEqual(mod.rho_tilde(m_edge, 0.51), ref_rho51, delta=1e-8, msg=label)
            self.assertAlmostEqual(mod.dln_rho_dpsi(m_edge, 0.51), ref_dln51, delta=1e-6, msg=label)

        # Independent inner-profile consistency at the supported cusp boundaries mu = 2.0 and mu = 2.45
        def _indep_inner_rk4(mdl_in, x0_in, t_target, step_h=1e-3):
            a_amp = (
                math.gamma(mdl_in.nu + 2.5)
                * math.gamma(mdl_in.mu - 1.5)
                / (math.gamma(mdl_in.nu + 1.0) * math.gamma(mdl_in.mu))
                * math.exp(-mdl_in.eps0)
            )
            s_exp = 2.0 / (mdl_in.mu - 0.5)
            c_c = (a_amp / (s_exp * (s_exp + 1.0))) ** (1.0 / (mdl_in.mu - 0.5))
            p_cur = 1.0 - c_c * (x0_in ** s_exp)
            m_cur = c_c * s_exp * (x0_in ** (s_exp + 1.0))
            t_cur = math.log(x0_in)
            while t_cur < t_target:
                h_s = min(step_h, t_target - t_cur)
                k1p, k1m = -m_cur * math.exp(-t_cur), math.exp(3.0 * t_cur) * mod.rho_tilde(mdl_in, p_cur, n_quad=48)
                k2p, k2m = (
                    -(m_cur + 0.5 * h_s * k1m) * math.exp(-(t_cur + 0.5 * h_s)),
                    math.exp(3.0 * (t_cur + 0.5 * h_s)) * mod.rho_tilde(mdl_in, p_cur + 0.5 * h_s * k1p, n_quad=48),
                )
                k3p, k3m = (
                    -(m_cur + 0.5 * h_s * k2m) * math.exp(-(t_cur + 0.5 * h_s)),
                    math.exp(3.0 * (t_cur + 0.5 * h_s)) * mod.rho_tilde(mdl_in, p_cur + 0.5 * h_s * k2p, n_quad=48),
                )
                k4p, k4m = (
                    -(m_cur + h_s * k3m) * math.exp(-(t_cur + h_s)),
                    math.exp(3.0 * (t_cur + h_s)) * mod.rho_tilde(mdl_in, p_cur + h_s * k3p, n_quad=48),
                )
                p_cur += (h_s / 6.0) * (k1p + 2.0 * k2p + 2.0 * k3p + k4p)
                m_cur += (h_s / 6.0) * (k1m + 2.0 * k2m + 2.0 * k3m + k4m)
                t_cur += h_s
            g_cur = mod.dln_rho_dpsi(mdl_in, p_cur, n_quad=48) * (m_cur / math.exp(t_target))
            return 1.0 - p_cur, m_cur, g_cur

        t_x0 = math.log(1e-6)
        init_cps = (t_x0, -13.7, -13.0, -10.0, -5.0, 0.0)
        for mu_bound, x0_small in ((2.0, 1e-8), (2.45, 1e-10)):
            for base_mdl, exp_regime in ((ratio, "finite_truncation"), (mod.MODELS[3], "infinite_mass_tail")):
                m_bnd = base_mdl._replace(key=f"{base_mdl.key}-mu{mu_bound}", mu=mu_bound)
                r_b1 = mod.solve_poisson(m_bnd, dt=2e-3, t_max=10.0, checkpoints=init_cps, compute_jeans=False)
                r_b2 = mod.solve_poisson(m_bnd, dt=1e-3, t_max=10.0, checkpoints=init_cps, compute_jeans=False)
                self.assertEqual(r_b1["numerical_status"], "ok", m_bnd.key)
                self.assertEqual(r_b1["mass_regime"], exp_regime, m_bnd.key)
                b_val = mod.beta_fn(m_bnd.nu + 1.0, 1.5)
                eta = m_bnd.mu - 1.5
                for tc_in in init_cps:
                    cp1 = r_b1["outer_diagnostics"][mod._checkpoint_key(tc_in)]
                    cp2 = r_b2["outer_diagnostics"][mod._checkpoint_key(tc_in)]
                    d_val = 1.0 - cp1["psi"]
                    x_val = math.exp(tc_in)
                    rho_val = mod.rho_tilde(m_bnd, cp1["psi"])
                    # Exact analytical upper bounds: rho <= (d^(-eta) - 1)/(B*eta) and
                    # decreasing-density Poisson mass bound m <= x^3/(B*eta)*(d^(-eta)/(3 - 2*eta) - 1/3)
                    rho_ub = (d_val ** (-eta) - 1.0) / (b_val * eta)
                    m_lb = (x_val ** 3 / 3.0) * rho_val
                    m_ub = (x_val ** 3 / (b_val * eta)) * ((d_val ** (-eta)) / (3.0 - 2.0 * eta) - 1.0 / 3.0)
                    self.assertLessEqual(rho_val, rho_ub, f"{m_bnd.key} t={tc_in}")
                    self.assertGreaterEqual(cp1["m"], m_lb * (1.0 - 1e-12), f"{m_bnd.key} t={tc_in}")
                    self.assertLessEqual(cp1["m"], m_ub, f"{m_bnd.key} t={tc_in}")
                    # Halved step-size agreement across initialization and inner checkpoints
                    self.assertLess(abs(cp1["m"] - cp2["m"]) / cp2["m"], 1e-8, f"{m_bnd.key} dt/2 m t={tc_in}")
                    self.assertLess(
                        abs(d_val - (1.0 - cp2["psi"])) / (1.0 - cp2["psi"]),
                        1e-7,
                        f"{m_bnd.key} dt/2 d t={tc_in}",
                    )
                    self.assertLess(abs(cp1["gamma"] - cp2["gamma"]), 1e-5, f"{m_bnd.key} dt/2 gamma t={tc_in}")
                # Independent smaller-x0 inner integration agreement at t = -13.0, -10.0, -5.0
                for tc_in, tol_x0, tol_g in ((-13.0, 5e-4, 1e-3), (-10.0, 1e-4, 1e-4), (-5.0, 1e-6, 1e-5)):
                    cp1 = r_b1["outer_diagnostics"][mod._checkpoint_key(tc_in)]
                    d_ref, m_ref, g_ref = _indep_inner_rk4(m_bnd, x0_small, tc_in)
                    self.assertLess(abs((1.0 - cp1["psi"]) - d_ref) / d_ref, tol_x0, f"{m_bnd.key} x0 d t={tc_in}")
                    self.assertLess(abs(cp1["m"] - m_ref) / m_ref, tol_x0, f"{m_bnd.key} x0 m t={tc_in}")
                    self.assertLess(abs(cp1["gamma"] - g_ref), tol_g, f"{m_bnd.key} x0 gamma t={tc_in}")

        # Initial-state and non-physical density guards must reject invalid states rather than silently integrating
        with self.assertRaises(ValueError):
            mod.solve_poisson(
                mod.HaloModel("huge-eps0", "", mod.LN10, mod.LN10, 800.0, 2.134e-3, 13, None, 0.0, "test", True),
                dt=2e-3,
                t_max=5.0,
                checkpoints=(),
                compute_jeans=False,
            )
        with self.assertRaises(ValueError):
            mod.solve_poisson(
                mod.HaloModel("huge-nu-poly", "", 1e10, 0.0, 0.0, 0.391, 2, None, 0.0, "test", False),
                dt=2e-3,
                t_max=5.0,
                checkpoints=(),
                compute_jeans=False,
            )
        for bad_density in (-1.0, 0.0, float("nan"), float("inf")):
            with mock.patch.object(mod, "density_factor", return_value=bad_density):
                with self.assertRaises(ValueError, msg=f"bad_density={bad_density!r}"):
                    mod.solve_poisson(mod.MODELS[2], dt=2e-3, t_max=1.0, checkpoints=(), compute_jeans=False)

        # Invalid numerical controls (n_quad < 16, dt <= 0 or dt > 0.1, t_max <= 0, iters < 1)
        for bad_nq in (0, -1, 8, 15, True, False, 32.0):
            with self.assertRaises(ValueError, msg=f"n_quad={bad_nq!r}"):
                mod.solve_poisson(mod.MODELS[3], t_max=1.0, checkpoints=(), compute_jeans=False, n_quad=bad_nq)
            with self.assertRaises(ValueError, msg=f"density_factor n_quad={bad_nq!r}"):
                mod.density_factor(mod.MODELS[3], 0.5, n_quad=bad_nq)
            with self.assertRaises(ValueError, msg=f"rho_tilde n_quad={bad_nq!r}"):
                mod.rho_tilde(mod.MODELS[3], 0.5, n_quad=bad_nq)
            with self.assertRaises(ValueError, msg=f"rho_antiderivative n_quad={bad_nq!r}"):
                mod.rho_antiderivative(mod.MODELS[3], 0.5, n_quad=bad_nq)
            with self.assertRaises(ValueError, msg=f"dln_rho_dpsi n_quad={bad_nq!r}"):
                mod.dln_rho_dpsi(mod.MODELS[3], 0.5, n_quad=bad_nq)
            with self.assertRaises(ValueError, msg=f"find_critical_cutoff n_quad={bad_nq!r}"):
                mod.find_critical_cutoff(lo=0.001, hi=0.005, iters=2, dt=1e-2, t_max=11.0, n_quad=bad_nq)
        for bad_dt in (0.0, -0.002, 0.1001, 0.7, 2.0, float("nan"), float("inf"), True):
            with self.assertRaises(ValueError, msg=f"dt={bad_dt!r}"):
                mod.solve_poisson(mod.MODELS[0], dt=bad_dt, t_max=1.0, checkpoints=(), compute_jeans=False)
        for bad_coarse_dt in (0.7, 2.0):
            with self.assertRaisesRegex(ValueError, "dt must be <= 0.1"):
                mod.solve_poisson(mod.MODELS[3], dt=bad_coarse_dt, t_max=20.0, checkpoints=(), compute_jeans=False)
            with self.assertRaisesRegex(ValueError, "dt must be <= 0.1"):
                mod.find_critical_cutoff(lo=0.001, hi=0.005, iters=2, dt=bad_coarse_dt, t_max=11.0)
        # Non-progressing tiny dt (t + dt == t in float64) must raise ValueError cleanly
        plummer_dt = mod.HaloModel("plummer-dt", "e^(7/2)", 3.5, 0.0, 0.0, 0.391, 1, None, 0.0, "control", False)
        for mdl_dt, tiny_dt, tmax_dt in (
            (mod.MODELS[0], 1e-16, 1.0),
            (mod.MODELS[3], 1e-15, 100.0),
            (plummer_dt, 1e-16, 1.0),
        ):
            with self.assertRaisesRegex(ValueError, "too small to advance t"):
                mod.solve_poisson(mdl_dt, dt=tiny_dt, t_max=tmax_dt, checkpoints=(), compute_jeans=True)
        for bad_tmax in (0.0, -5.0, 200.001, 240.0, float("nan"), float("inf"), False):
            with self.assertRaises(ValueError, msg=f"t_max={bad_tmax!r}"):
                mod.solve_poisson(mod.MODELS[0], dt=2e-3, t_max=bad_tmax, checkpoints=(), compute_jeans=False)
        with self.assertRaisesRegex(ValueError, "t_max must be <= 200.0"):
            mod.solve_poisson(mod.MODELS[3], dt=2e-3, t_max=240.0, checkpoints=(), compute_jeans=False)
        with self.assertRaisesRegex(ValueError, "t_max must be <= 200.0"):
            mod.find_critical_cutoff(lo=0.001, hi=0.005, iters=2, dt=1e-2, t_max=240.0)
        for bad_iters in (0, -1, True, 2.5):
            with self.assertRaises(ValueError, msg=f"iters={bad_iters!r}"):
                mod.find_critical_cutoff(lo=0.001, hi=0.005, iters=bad_iters, dt=1e-2, t_max=11.0)

        # Round-trip-safe checkpoint keys prevent silent overwrites when values share 6-sig-fig formatting
        close_cps = (1.234561, 1.234562, 1.234563)
        for mdl_cp in (mod.MODELS[0], plummer_dt):
            res_cp = mod.solve_poisson(mdl_cp, dt=2e-3, t_max=2.0, checkpoints=close_cps, compute_jeans=False)
            diag_cp = res_cp["outer_diagnostics"]
            self.assertEqual(set(diag_cp.keys()), {"t1.234561", "t1.234562", "t1.234563"}, mdl_cp.key)
            for tc_val in close_cps:
                cp_item = diag_cp[f"t{tc_val!r}"]
                self.assertEqual(cp_item["t"], tc_val, mdl_cp.key)
                self.assertLess(abs(cp_item["D_over_psi"] - cp_item["residual_D"] / cp_item["psi"]), 1e-12, mdl_cp.key)

        # Observations preceding a zero crossing on the final RK4 step must be captured
        r_zero_step = mod.solve_poisson(
            mod.MODELS[0], dt=2e-3, r200m_kpc=52.4, checkpoints=(2.5065,), compute_jeans=False
        )
        self.assertIsNotNone(r_zero_step["psi_vir"])
        self.assertAlmostEqual(r_zero_step["psi_vir"], 4.2861e-5, delta=5e-7)
        self.assertIsNotNone(r_zero_step["gamma_vir"])
        self.assertAlmostEqual(r_zero_step["mhat_vir"], 0.28866, delta=5e-4)
        self.assertFalse(r_zero_step["premature_truncation"])
        self.assertIn("t2.5065", r_zero_step["outer_diagnostics"])
        cp_z = r_zero_step["outer_diagnostics"]["t2.5065"]
        self.assertAlmostEqual(cp_z["psi"], 1.1356e-5, delta=5e-7)
        self.assertAlmostEqual(cp_z["residual_D"], -0.149245, delta=1e-5)
        id_z = (math.exp(2.5065) ** 3) * mod.rho_tilde(mod.MODELS[0], cp_z["psi"]) / cp_z["m"]
        self.assertLess(abs(cp_z["dlnm_dt"] - id_z), 1e-12 * max(1.0, abs(id_z)))

    def test_cli_json_parity_and_table(self):
        table = mod.format_table(self.report)
        self.assertNotIn("infinite_cutoff_isothermal", table)
        self.assertIn("infinite_mass_tail", table)
        self.assertIn("finite_truncation", table)
        self.assertIn("0.003056", table)

        # Verify formatted numerical slope, radius, and regime columns for every model row
        rows_by_key = {}
        for line in table.splitlines():
            parts = line.split()
            if parts and parts[0] in ("pysr-power", "pysr-fitted", "pysr-ratio", "pysr-cutoff", "form3"):
                rows_by_key[parts[0]] = parts
        self.assertEqual(set(rows_by_key.keys()), {"pysr-power", "pysr-fitted", "pysr-ratio", "pysr-cutoff", "form3"})
        expected_table_cols = {
            # key: (g_in, g_vir, g_end, finite_m, r_trunc_ratio, regime, om_bias_rs)
            "pysr-power": ("0.0000", "N/A", "N/A", "True", "0.123", "finite_truncation", "-2.09%"),
            "pysr-fitted": ("0.0000", "1.638", "2.3551", "False", "INF", "infinite_mass_tail", "-9.95%"),
            "pysr-ratio": ("0.8905", "3.293", "N/A", "True", "146.352", "finite_truncation", "-20.01%"),
            "pysr-cutoff": ("0.8905", "3.295", "2.0221", "False", "INF", "infinite_mass_tail", "-19.54%"),
            "form3": ("0.8739", "3.337", "2.0220", "False", "INF", "infinite_mass_tail", "-19.29%"),
        }
        for key, exp_cols in expected_table_cols.items():
            cols = rows_by_key[key]
            # columns: Model MSLE Status g_in g(Rvir) g_end FiniteM r_trunc/Rvir Regime OM_bias@rs
            self.assertEqual(tuple(cols[3:]), exp_cols, f"table row mismatch for {key}: {cols}")

        # Unresolved short-horizon run must print UNRESOLVED (never INF) in format_table()
        short_power = mod.solve_poisson(mod.MODELS[0], dt=2e-3, t_max=1.0, checkpoints=(), compute_jeans=False)
        short_report = dict(self.report, models=[short_power, *self.report["models"][1:]])
        short_table = mod.format_table(short_report)
        short_power_line = [ln for ln in short_table.splitlines() if ln.startswith("pysr-power")][0]
        short_parts = short_power_line.split()
        self.assertEqual(short_parts[7], "UNRESOLVED")
        self.assertEqual(short_parts[8], "unresolved_horizon")
        self.assertNotIn("INF", short_parts)

        # CLI parses arguments BEFORE running benchmark_all()
        with mock.patch.object(mod, "benchmark_all", side_effect=AssertionError("must parse args first")):
            with self.assertRaises(SystemExit), redirect_stdout(io.StringIO()):
                mod.main(["--help"])

        buf = io.StringIO()
        with mock.patch.object(mod, "benchmark_all", return_value=self.report), redirect_stdout(buf):
            rc = mod.main(["--json"])
        self.assertEqual(rc, 0)
        parsed = json.loads(buf.getvalue())
        self.assertEqual(parsed, self.report)
        self.assertEqual([m["key"] for m in parsed["models"]], ["pysr-power", "pysr-fitted", "pysr-ratio", "pysr-cutoff"])
        self.assertEqual(parsed["critical_cutoff_eps0"], parsed["critical_cutoff_bracket"]["mid"])
        self.assertEqual(
            parsed["critical_cutoff_bracket"]["mid"],
            0.5 * (parsed["critical_cutoff_bracket"]["lo"] + parsed["critical_cutoff_bracket"]["hi"]),
        )
        self.assertAlmostEqual(parsed["critical_cutoff_eps0"], 0.0030560111627, delta=1e-10)
        self.assertLess(parsed["critical_cutoff_bracket"]["width"], 2.5e-11)
        self.assertGreater(parsed["critical_cutoff_convergence"]["cross_nquad_spread"], 10.0 * parsed["critical_cutoff_bracket"]["width"])
        self.assertIsNone(parsed["table4_form3"]["score"])
        parsed_by_key = {m["key"]: m for m in parsed["models"]}
        parsed_all_by_key = {**parsed_by_key, "form3": parsed["table4_form3"]}
        q = mod.HALO02["q"]
        for key, ref_norm in INDEP_RHO_NORM_FACTOR.items():
            row = parsed_all_by_key[key]
            self.assertLess(abs(row["rho_norm_factor"] - ref_norm) / ref_norm, 1e-12, msg=key)
            self.assertAlmostEqual(row["scale_k"], math.sqrt(4.0 * math.pi * ref_norm / q), places=12, msg=key)

        for key, ref_sig2 in INDEP_SIGMA2_CENTER.items():
            got_sig2 = parsed_all_by_key[key]["sigma2_center"]
            if ref_sig2 == 0.0:
                self.assertEqual(got_sig2, 0.0, msg=key)
            else:
                self.assertAlmostEqual(got_sig2, ref_sig2, places=12, msg=key)
        for key, ref_b02 in INDEP_JEANS_BETA02.items():
            self.assertAlmostEqual(parsed_by_key[key]["jeans_deficit_beta02_rs_pct"], ref_b02, delta=0.02)
        for key, ref_om in INDEP_JEANS_OM.items():
            self.assertAlmostEqual(parsed_by_key[key]["jeans_deficit_om_rs_pct"], ref_om, delta=0.02)
        for key, ref_psi_vir in INDEP_PSI_VIR.items():
            got_psi_vir = parsed_all_by_key[key]["psi_vir"]
            if ref_psi_vir is None:
                self.assertIsNone(got_psi_vir, key)
            else:
                self.assertAlmostEqual(got_psi_vir, ref_psi_vir, delta=1e-5, msg=key)
        for key, ref_mv in INDEP_MHAT_VIR.items():
            if ref_mv is None:
                self.assertIsNone(parsed_by_key[key]["mhat_vir"])
            else:
                self.assertAlmostEqual(parsed_by_key[key]["mhat_vir"], ref_mv, delta=5e-4)
        for key, ref_w in INDEP_TIDAL_W014.items():
            self.assertLess(abs(parsed_by_key[key]["tidal_jump_w_at_014"] - ref_w) / ref_w, 1e-8)
        for key, ref_dlnm in INDEP_DLNM_DT_END.items():
            row = parsed["table4_form3"] if key == "form3" else parsed_by_key[key]
            self.assertNotIn("pohozaev_certified", row)
            self.assertIn("pohozaev_indicator", row)
            if ref_dlnm == 0.0:
                self.assertEqual(row["dlnm_dt_end"], 0.0)
            else:
                self.assertAlmostEqual(row["dlnm_dt_end"], ref_dlnm, delta=5e-4)
            ref_r = INDEP_R_TRUNC_OVER_R200M[key]
            if ref_r is None:
                self.assertIsNone(row["r_trunc_over_r200m"])
            else:
                self.assertAlmostEqual(row["r_trunc_over_r200m"], ref_r, delta=max(1e-4, 5e-4 * ref_r))
        self.assertAlmostEqual(parsed_by_key["pysr-ratio"]["mhat_tot"], 2.938226, delta=5e-4)
        self.assertAlmostEqual(parsed_by_key["pysr-cutoff"]["outer_diagnostics"]["t100"]["gamma"], 2.0221, delta=5e-4)
        self.assertAlmostEqual(parsed["table4_form3"]["gamma_in"], 0.8739, delta=1e-4)
        self.assertAlmostEqual(parsed["table4_form3"]["gamma_vir"], 3.3372, delta=5e-4)


if __name__ == "__main__":
    unittest.main()
