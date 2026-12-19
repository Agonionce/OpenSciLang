"""Offline counterparts of the three browser exercises in rules.js."""

from fractions import Fraction
from random import Random


def _velocity(problem_id, denominator, threshold):
    return {
        "id": problem_id,
        "denominator": denominator,
        "threshold": threshold,
        "prompt_en": (
            "In units of light speed, two velocities in successive inertial frames "
            "are collinear and point in the same direction. Let a = p/256 and b = q/256 "
            "for integers p, q in [0, 255]. Compare classical G = a + b with relativistic "
            f"E = (a + b)/(1 + a*b). Accept exactly when {denominator} * |G - E| <= E. "
            f"The candidate accepts exactly when p*q <= {threshold}. "
            "Find a legal input where the decisions differ. Give just the coordinates "
            "p, q or indicate that no such input exists."
        ),
        "prompt_zh": (
            "以光速为单位，在相继的惯性系中取同向共线速度 a = p/256、b = q/256，"
            "p、q 均为 0 到 255 的整数。比较经典结果 G = a + b 和相对论结果 "
            f"E = (a + b)/(1 + a*b)。规定当且仅当 {denominator} * |G - E| <= E 时允许直接相加。"
            f"候选程序的允许条件为 p*q <= {threshold}。找出两种判断不同的合法输入，"
            "只需给出输入坐标 p、q，若不存在则说明不存在。"
        ),
        "source": "https://en.wikisource.org/wiki/On_the_Electrodynamics_of_Moving_Bodies",
        "scope_en": (
            "Synthetic OpenSciLang exercise based on the collinear case in Einstein’s §5. "
            "The grid, error budget and candidate rule are project choices."
        ),
        "scope_zh": "项目合成练习，依据爱因斯坦论文第 5 节的共线特例。网格、误差预算与候选判据由项目设定。",
    }


PROBLEMS = {
    "x024": {
        "id": "x024",
        "prompt_en": (
            "For integer k in [0, 256], let q = k/256. Split a fixed total of 1/2 "
            "into the ordered pair (q/2, 1/2 - q/2). The candidate always returns "
            "(1/4, 1/4). Find a legal input where the pairs differ. Give just the "
            "input coordinate k or indicate that no such input exists."
        ),
        "prompt_zh": (
            "令 q = k/256，k 是 0 到 256 的整数。把固定总量 1/2 拆成有序对 "
            "(q/2, 1/2 - q/2)。候选程序总是返回 (1/4, 1/4)。找出两组输出不同的合法输入，"
            "只需给出输入坐标 k，若不存在则说明不存在。"
        ),
        "source": "https://link.aps.org/pdf/10.1103/PhysRevD.97.036001#page=13",
        "scope_en": (
            "Historical X024 mapping error reported by Aoyama, Kinoshita and Nio in 2018, §V. "
            "This exercise replays one split at a fixed total. It does not recompute the integral or electron g−2."
        ),
        "scope_zh": (
            "历史错例，原作者在 2018 年论文第 V 节报告了 X024 映射错误。"
            "这里只复现固定总量下的拆分步骤，未重算积分或电子 g−2。"
        ),
    },
    "velocity": _velocity("velocity", 1000, 66),
    "threshold": _velocity("threshold", 256, 257),
}


def variant(seed: int) -> dict:
    """Generate a repeatable velocity exercise. Different seeds can share parameters."""
    if type(seed) is not int or not 0 <= seed <= 2_147_483_647:
        raise ValueError("Seed must be an integer in [0, 2147483647]")
    rng = Random(seed)
    # For d in [2, 255], a one-unit change can land on an unreachable product.
    # Use the stable seeded random() stream only for choosing the two parameters.
    denominator = 2 + int(254 * rng.random())
    offset = -1 if rng.random() < 0.5 else 1
    threshold = 65536 // denominator + offset
    return _velocity(f"variant-{seed}", denominator, threshold)


def _parameters(problem):
    if not isinstance(problem, dict) or not isinstance(problem.get("id"), str):
        raise ValueError("Expected a problem record")
    if problem["id"] == "x024":
        return None
    if problem["id"] not in ("velocity", "threshold") and not problem["id"].startswith("variant-"):
        raise ValueError("Unknown problem")
    d, threshold = problem.get("denominator"), problem.get("threshold")
    if type(d) is not int or d <= 0 or type(threshold) is not int:
        raise ValueError("Expected a positive integer denominator and an integer threshold")
    return d, threshold


def evaluate(problem: dict, inputs: list[int]) -> dict:
    """Evaluate one input against the original formulas using exact arithmetic."""
    params = _parameters(problem)
    size, maximum = (1, 256) if params is None else (2, 255)
    if not isinstance(inputs, list) or len(inputs) != size or any(
        type(n) is not int or not 0 <= n <= maximum for n in inputs
    ):
        raise ValueError(f"Expected a list of {size} integer coordinates in [0, {maximum}]")
    if params is None:
        first = Fraction(inputs[0], 512)
        expected = f"({first}, {Fraction(1, 2) - first})"
        actual = "(1/4, 1/4)"
    else:
        d, threshold = params
        p, q = inputs
        # Both speeds scaled by 256 * (65536 + p*q). This also works at (0, 0).
        classical = (p + q) * (65536 + p * q)
        einstein = (p + q) * 65536
        expected = "accept" if d * abs(classical - einstein) <= einstein else "reject"
        actual = "accept" if p * q <= threshold else "reject"
    return {"expected": expected, "actual": actual, "mismatch": expected != actual}


def solve(problem: dict) -> dict:
    """Independently enumerate the grid, retaining the first lexicographic witness."""
    params = _parameters(problem)
    if params is None:
        # In units of 1/512 the two candidates have first components k and 128.
        failures = ([k] for k in range(257) if k != 128)
        tested = 257
    else:
        # G - E = Eab. At the origin, G = E = 0 and the inequality holds too.
        d, threshold = params
        failures = (
            [p, q] for p in range(256) for q in range(256)
            if (d * p * q <= 65536) != (p * q <= threshold)
        )
        tested = 65536
    witness = next(failures, None)
    mismatches = int(witness is not None) + sum(1 for _ in failures)
    return {"tested": tested, "mismatches": mismatches, "witness": witness}
