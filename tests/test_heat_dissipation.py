"""Unit tests for tools/audit_heat_dissipation.py."""

from fractions import Fraction
import json
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from kernel.heat import negative_control_heat as heat_oracle
from tools import audit_heat_dissipation as audit


class HeatDissipationAuditTests(unittest.TestCase):
    def test_rejects_returning_center_instead_of_rounded_value(self):
        source = (ROOT / "kernel/heat/src/lib.rt").read_text(encoding="utf-8")
        returned = "Some(rounded as u16)"
        self.assertEqual(source.count(returned), 1)
        mutant = source.replace(returned, "Some(u_center)")
        with patch.object(Path, "read_text", return_value=mutant):
            with self.assertRaisesRegex(RuntimeError, "Missing expected"):
                audit.verify_kernel_stencil_source(ROOT)

    def test_kernel_stencil_source_and_oracle_consistency(self):
        self.assertTrue(audit.verify_kernel_stencil_source(ROOT))
        for state in ([0, 1, 0, 1, 0], [0, 0, 100, 0], [0, 100, 0, 0], [99, 1, 99]):
            expected = [
                heat_oracle.impl_step_dirichlet_node(
                    j in (0, len(state) - 1),
                    1,
                    1,
                    2,
                    0 if j == 0 else state[j - 1],
                    state[j],
                    0 if j == len(state) - 1 else state[j + 1],
                )
                for j in range(len(state))
            ]
            self.assertEqual(audit.step_dirichlet(state, 1, 1, 2, rule="ties-up"), expected)
        for bad_call in (
            lambda: audit.step_dirichlet([0, 1, 0], alpha=1, dt=1, dx=0),
            lambda: audit.step_dirichlet([0, 1, 0], alpha=3, dt=1, dx=2),
            lambda: audit.step_dirichlet([0, 65536, 0]),
            lambda: audit.step_dirichlet([0, True, 0]),
        ):
            with self.assertRaises(ValueError):
                bad_call()

    def test_spontaneous_growth_and_permanent_freeze(self):
        res = audit.check_spontaneous_growth()
        self.assertEqual(res["u0"], [0, 1, 0, 1, 0])
        self.assertEqual(res["u1"], [0, 1, 1, 1, 0])
        self.assertTrue(res["frozen"])
        self.assertEqual(res["max_u1"], 1)
        self.assertEqual(res["max_step_error"], "1/2")
        self.assertEqual((res["sum_before"], res["sum_after"]), (2, 3))
        self.assertEqual((res["l2_sq_before"], res["l2_sq_after"]), (2, 3))
        self.assertEqual((res["exact_sum_after"], res["exact_l2_sq_after"]), ("3/2", "3/4"))

    def test_parabolic_family_all_254_even_grids(self):
        res = audit.check_parabolic_family()
        self.assertEqual(res["even_grid_count"], 254)
        self.assertEqual((res["min_n"], res["max_n"]), (4, 510))
        self.assertEqual(res["max_u16_peak"], 65025)
        self.assertEqual((res["overflow_n"], res["overflow_peak"]), (512, 65536))

    def test_multistep_bound_exact_tightness(self):
        res = audit.check_multistep_bound_tightness()
        for n in (4, 8, 16, 32, 64):
            h = n // 2
            entry = res[str(n)]
            self.assertEqual(entry["exact_tight_steps"], h)
            self.assertEqual(Fraction(entry["peak_exact_ulp"]), Fraction(h, 2))
            self.assertEqual(
                Fraction(entry["post_arrival_ulp"]),
                Fraction(h + 1, 2) - Fraction(1, 4 ** h),
            )

    def test_quantization_rule_comparison(self):
        cmp = audit.compare_quantization_rules(parabolic_n=8)
        saw = cmp["sawtooth_5"]
        self.assertEqual(saw["ties-up"]["final_state"], [0, 1, 1, 1, 0])
        self.assertEqual(saw["floor"]["final_state"], [0, 0, 0, 0, 0])
        self.assertEqual(saw["half-to-even"]["final_state"], [0, 0, 0, 0, 0])

        par = cmp["parabolic_N8"]
        self.assertEqual((par["ties-up"]["freeze_step"], par["ties-up"]["final_sum"]), (0, 84))
        self.assertTrue(par["ties-up"]["within_half_ulp"])
        self.assertEqual(par["floor"]["final_sum"], 0)
        self.assertEqual(par["floor"]["max_step_error"], "3/4")
        self.assertFalse(par["floor"]["within_half_ulp"])
        self.assertEqual(sum(par["half-to-even"]["step1"]), 80)
        self.assertEqual(par["half-to-even"]["freeze_step"], 7)
        self.assertEqual(par["half-to-even"]["final_state"], [0, 6, 10, 12, 12, 12, 10, 6, 0])
        self.assertEqual(par["half-to-even"]["final_sum"], 68)
        self.assertTrue(par["half-to-even"]["within_half_ulp"])

    def test_half_even_keeps_odd_parabola_fixed(self):
        profile = [0, 4, 6, 6, 4, 0]
        self.assertEqual(audit.step_dirichlet(profile, rule="half-to-even"), profile)

    def test_cli_normal_and_optimized_modes(self):
        script = str(ROOT / "tools" / "audit_heat_dissipation.py")
        for flags in ([], ["-I", "-O"]):
            proc = subprocess.run(
                [sys.executable, *flags, script, "--json"],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, msg=proc.stderr)
            payload = json.loads(proc.stdout)
            self.assertEqual(payload["parabolic_family"]["even_grid_count"], 254)
            self.assertEqual(payload["spontaneous_growth"]["sum_after"], 3)


if __name__ == "__main__":
    unittest.main()
