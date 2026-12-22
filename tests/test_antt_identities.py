"""Synthetic report validation only. These tests neither run AnTT nor prove identities."""
import unittest

from audits.identities.check import validate


def report(negative=False):
    decls = [dict(name=name, status="admitted", kernel_checked=True, assumed=False)
             for name in ("refinement", "primitive", "on_line")]
    if negative:
        decls[0].update(status="rejected", kernel_checked=False,
                        errors=[dict(kind="TypeMismatch", message="SidesDiffer")])
        decls[2].update(status="skipped", kernel_checked=False,
                        depends_on_unadmitted=["refinement"])
    return dict(module="annular", elaborated_this_run=True, reused_declarations=0,
                verdict="rejected:user" if negative else "accepted", declarations=decls,
                trust=dict(assumed=[], on_trust=[], on_trust_elsewhere=0, native_extensions=["nat"]),
                holes=dict(goals=0, declarations=0), caught=[], stopped=None,
                modules=[dict(verdict="accepted", kernel_checked=True,
                              elaborated_this_run=True, reused_declarations=0)])


def check(data, negative):
    validate(data, int(negative), "annular", 3, "refinement", negative)


class IdentityReportTests(unittest.TestCase):
    def test_accepts_checked_original_and_targeted_control(self):
        check(report(), False)
        check(report(True), True)

    def test_wrong_target(self):
        data = report(True)
        target, other, dependent = data["declarations"]
        dependent.update(status="admitted", kernel_checked=True, depends_on_unadmitted=[])
        target["name"], other["name"] = other["name"], target["name"]
        with self.assertRaises(ValueError):
            check(data, True)

    def test_independent_skip(self):
        data = report(True)
        data["declarations"][1].update(status="skipped", kernel_checked=False,
                                       depends_on_unadmitted=[])
        with self.assertRaises(ValueError):
            check(data, True)

    def test_unrelated_skip_claiming_target(self):
        data = report(True)
        data["declarations"][1].update(status="skipped", kernel_checked=False,
                                       depends_on_unadmitted=["refinement"])
        with self.assertRaises(ValueError):
            check(data, True)

    def test_unrelated_type_mismatch(self):
        data = report(True)
        data["declarations"][0]["errors"][0]["message"] = "expected a function"
        with self.assertRaises(ValueError):
            check(data, True)

    def test_incomplete_or_untrusted_reports(self):
        for negative in (False, True):
            for section, key, value in (
                ("modules", "kernel_checked", False),
                ("modules", "elaborated_this_run", False),
                ("modules", "reused_declarations", 1),
                ("holes", "goals", 1),
                ("holes", "declarations", 1),
                ("trust", "assumed", ["axiom"]),
                ("trust", "on_trust", ["primitive"]),
                ("trust", "on_trust_elsewhere", 1),
                ("trust", "native_extensions", ["nat", "extra"]),
            ):
                with self.subTest(negative=negative, key=key):
                    data = report(negative)
                    entry = data["modules"][0] if section == "modules" else data[section]
                    entry[key] = value
                    with self.assertRaises(ValueError):
                        check(data, negative)
