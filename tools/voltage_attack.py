import json
import math
from fractions import Fraction as F
from itertools import product

from tools.check_circuit import circuit, series, voltage


def swap_current_and_resistance():
    first = None
    count = 0
    for i, r1, r2 in product(range(256), repeat=3):
        if circuit(i, r1, r2) != circuit(r1, i, r2):
            count += 1
            if first is None:
                first = {"inputs": [i, r1, r2], "expected_V": circuit(i, r1, r2), "swapped_call_V": circuit(r1, i, r2)}
    return {"first": first, "differing_triples": count, "total_triples": 256 ** 3}


def floor_inverse():
    first = None
    count = 0
    for a, l in product(range(256), range(1, 256)):
        if (a // l) * l != a:
            count += 1
            if first is None:
                first = {"A_V": a, "L_ohm": l, "S_floor_A": a // l, "roundtrip_V": (a // l) * l, "exact_S_A": str(F(a, l))}
    try:
        zero = 1 // 0
    except ZeroDivisionError as error:
        zero = f"ZeroDivisionError: {error}"
    return {"first": first, "lossy_pairs": count, "total_pairs": 256 * 255, "A1_L0": zero}


def half_up(x):
    return math.floor(x + F(1, 2))


def rounding_order():
    i, r1, r2 = 1, F(1, 2), F(1, 2)
    exact = i * (r1 + r2)
    return {
        "inputs": {"i_A": i, "r1_ohm": "1/2", "r2_ohm": "1/2"},
        "exact_V": str(exact),
        "round_each_half_even_V": circuit(i, round(r1), round(r2)),
        "round_each_half_up_V": circuit(i, half_up(r1), half_up(r2)),
        "round_sum_then_voltage_V": voltage(i, round(r1 + r2)),
        "current_half": {"i_A": "1/2", "r1_ohm": 1, "r2_ohm": 1, "exact_V": str(F(1, 2) * 2), "round_i_half_even_V": circuit(round(F(1, 2)), 1, 1)},
    }


def constant_drop_element():
    drop = F(7, 10)
    calibrated = drop / 1
    rows = []
    for current in (1, 2, 3):
        rows.append({"i_A": current, "element_V": str(drop), "ohmic_prediction_V": str(current * calibrated)})
    return {"model": "forward-biased diode idealised as a fixed 0.7 V drop for i > 0", "calibrated_at_1A_ohm": str(calibrated), "rows": rows}


def spec_mutants():
    killed = {"series_plus_one": 0, "voltage_plus_one": 0, "circuit_plus_one": 0}
    for r1, r2 in product(range(256), repeat=2):
        killed["series_plus_one"] += series(r1, r2) + 1 != r1 + r2
    for i in range(256):
        for r in (0, 1, 255, 510, 65535):
            killed["voltage_plus_one"] += voltage(i, r) + 1 != i * r
    for i, r1, r2 in product(range(0, 256, 17), repeat=3):
        killed["circuit_plus_one"] += circuit(i, r1, r2) + 1 != i * (r1 + r2)
    return killed


def domain_rejections():
    out = {}
    for name, call in (("circuit(1,256,0)", lambda: circuit(1, 256, 0)), ("circuit(256,1,0)", lambda: circuit(256, 1, 0))):
        try:
            out[name] = call()
        except ValueError as error:
            out[name] = f"ValueError: {error}"
    out["voltage(1,256)"] = voltage(1, 256)
    return out


if __name__ == "__main__":
    print(json.dumps({
        "scope": "Python reference model only. No Rattle or AnTT execution.",
        "C1_swap_i_r1": swap_current_and_resistance(),
        "C2_floor_inverse_S_eq_A_over_L": floor_inverse(),
        "C3_rounding_before_integer_kernel": rounding_order(),
        "C4_nonohmic_constant_drop": constant_drop_element(),
        "C5_spec_mutants": spec_mutants(),
        "C6_domain": domain_rejections(),
    }, indent=2, ensure_ascii=False))
