import unittest

from tools.check_circuit import check, circuit, first_bad_sum, series, voltage


class CircuitReferenceTests(unittest.TestCase):
    def test_extrema_and_example(self):
        self.assertEqual(series(255, 255), 510)
        self.assertEqual(voltage(255, 65535), 16711425)
        self.assertEqual(circuit(255, 255, 255), 130050)
        self.assertEqual(circuit(0, 255, 255), 0)
        self.assertEqual(circuit(255, 0, 0), 0)
        self.assertEqual(circuit(2, 3, 4), 14)

    def test_input_widths(self):
        for invalid in (-1, 256, 0.5, True, "3"):
            for args in ((invalid, 0, 0), (0, invalid, 0), (0, 0, invalid)):
                with self.subTest(args=args), self.assertRaises(ValueError):
                    circuit(*args)
        self.assertEqual(voltage(1, 65535), 65535)
        with self.assertRaises(ValueError):
            voltage(0, 65536)

    def test_composition(self):
        sample = check()
        self.assertEqual(sample["circuit_triples"], 9 ** 3)
        self.assertEqual(sample["max_voltage_V"], 130050)

    def test_additivity_alone_cannot_determine_the_voltage_scale(self):
        # A model that ignores current is additive, but has the wrong 1-ohm response.
        def wrong(_i, r):
            return r

        self.assertEqual(wrong(2, 30), wrong(2, 12) + wrong(2, 18))
        self.assertNotEqual(wrong(2, 1), 2)
        for i in range(256):
            self.assertEqual(voltage(i, 1), i)

    def test_negative_control(self):
        self.assertEqual(first_bad_sum(), {
            "inputs": [1, 1, 255], "expected_V": 256, "mutant_V": 0,
        })


if __name__ == "__main__":
    unittest.main()
