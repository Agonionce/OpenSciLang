"""Reconcile two reported metrics with an unweighted binary confusion matrix."""
from decimal import Decimal, localcontext
from fractions import Fraction
from math import ceil, floor
import re


DEMO = {"tn": 149310, "fp": 463, "fn": 2475, "tp": 147752,
        "accuracy_pct": "99.02", "tss": "0.97"}
PAPER = "https://doi.org/10.3390/axioms12040348"
RULES = ("nearest", "half-even", "half-up", "truncate")


def display_range(text, percent, scale, rule):
    """Integer numerators that print as text when divided by scale."""
    if not isinstance(text, str) or not re.fullmatch(r"-?(?:0|[1-9][0-9]{0,2})(?:\.[0-9]{1,18})?", text):
        raise ValueError("Use quoted decimal strings with up to 18 places / 指标须为带引号的小数字符串")
    unit = Fraction(1, 10 ** len(text.partition(".")[2]) * (100 if percent else 1))
    value = Fraction(text) / (100 if percent else 1)
    low = 0 if percent else -1
    if not low <= value <= 1:
        raise ValueError("Expected accuracy_pct in [0,100], tss in [-1,1]")
    if rule == "truncate":  # toward zero, including both sides of displayed zero
        left = value - unit if value <= 0 else value
        right = value + unit if value >= 0 else value
        include_left, include_right = value > 0, value < 0
    else:
        left, right = value - unit / 2, value + unit / 2
        if rule == "half-even":
            include_left = include_right = (value / unit) % 2 == 0
        elif rule == "half-up":  # decimal ROUND_HALF_UP, ties away from zero
            include_left, include_right = value > 0, value < 0
        elif rule == "nearest":  # conservative envelope, either tie at each endpoint
            include_left = include_right = True
        else:
            raise ValueError("Unknown rounding rule")
    a = ceil(left * scale) if include_left else floor(left * scale) + 1
    b = floor(right * scale) if include_right else ceil(right * scale) - 1
    return max(low * scale, a), min(scale, b)


def floor_sum(n, d, u, v):
    """Sum floor((u*i + v)/d) for 0 <= i < n by Euclidean reduction."""
    total = 0
    while True:
        q, u = divmod(u, d)
        total += q * n * (n - 1) // 2
        q, v = divmod(v, d)
        total += q * n
        n, v = divmod(u * n + v, d)
        if n == 0:
            return total
        u, d = d, u


def allocation(m, big, a, b, lower, upper):
    """Return (total errors, errors in smaller class), or None.

    For e errors, x of them in the smaller class, the integer loss numerator
    R = m*big*(1-TSS) = m*e + (big-m)*x. See audits/transit-metrics/.
    """
    if lower > upper or a > b:
        return None
    d = big - m
    # Restrict e to those whose feasible R span intersects [lower, upper].
    a = max(a, -(-lower // big), -((d * m - lower) // m))
    b = min(b, upper // m, (upper + d * big) // big)
    if a > b:
        return None
    if not d:
        return a, max(0, a - big)

    def intersects(end):
        # For each e, count unrestricted x in the target band. After clipping
        # e above, a positive count guarantees a legal x too. Reverse e order
        # so the floor sums have positive slope. Only use this as a predicate.
        return (floor_sum(end - a + 1, d, m, upper - m * end) >
                floor_sum(end - a + 1, d, m, lower - 1 - m * end))

    if upper - lower < d - 1:
        if not intersects(b):
            return None
        lo = a
        while lo < b:
            mid = (lo + b) // 2
            if intersects(mid):
                b = mid
            else:
                lo = mid + 1
        a = lo
    return a, max(0, a - big, -((m * a - lower) // d))


def ratio(value):
    with localcontext() as context:
        context.prec = 24
        return {"exact": str(value), "approx": str(Decimal(value.numerator) / value.denominator)}


def audit(row, rule="nearest"):
    if not isinstance(row, dict) or row.keys() != DEMO.keys():
        raise ValueError("Expected exactly / 需要这些键: " + ", ".join(DEMO))
    tn, fp, fn, tp = (row[key] for key in ("tn", "fp", "fn", "tp"))
    if any(type(v) is not int or not 0 <= v < 10**30 for v in (tn, fp, fn, tp)):
        raise ValueError("Counts must be nonnegative integers of at most 30 digits / 计数须为不超过 30 位的非负整数")
    p, q = tp + fn, tn + fp
    if not p or not q:
        raise ValueError("TSS needs both actual classes / 两个实际类别都必须有样本")
    n, prod = p + q, p * q
    m, big = sorted((p, q))
    ka, kb = display_range(row["accuracy_pct"], True, n, rule)
    ta, tb = display_range(row["tss"], False, prod, rule)
    correct, score = tp + tn, tp * q - fp * p
    a, b = n - kb, n - ka
    out = {
        "rounding": rule, "input": row, "positives": p, "negatives": q,
        "accuracy_pct": {**ratio(Fraction(100 * correct, n)), "matches": ka <= correct <= kb},
        "tss": {**ratio(Fraction(score, prod)), "matches": ta <= score <= tb},
        "error_range": None, "tss_bounds": None, "compatible_matrix": None,
    }
    if a > b:
        return out
    out["error_range"] = [a, b]
    out["tss_bounds"] = [
        ratio(1 - Fraction(min(m, b), m) - Fraction(max(0, b - m), big)),
        ratio(1 - Fraction(min(big, a), big) - Fraction(max(0, a - big), m)),
    ]
    answer = allocation(m, big, a, b, prod - tb, prod - ta)
    if answer is not None:
        e, x = answer
        fn, fp = (x, e - x) if p <= q else (e - x, x)
        out["compatible_matrix"] = {"tn": q - fp, "fp": fp, "fn": fn, "tp": p - fn}
    return out


def render_audit(data, lang):
    zh = lang == "zh"
    def number(item, key="tss"):
        places = len(data["input"][key].partition(".")[2])
        return format(Decimal(item["approx"]), f".{max(10, places+3)}f")

    lines = []
    if "source" in data:
        lines.append(data["source"] + " · Fig. 9 · Eq. (12)")
    lines.append(("单一无权重矩阵，固定真实类别计数" if zh else "One unweighted table, fixed actual class counts")
                 + f'   P={data["positives"]}   N={data["negatives"]}   {data["rounding"]}')
    if data["rounding"] == "nearest":
        lines.append("最近舍入允许两个中点，每项指标可独立选择。" if zh else
                     "Nearest envelope allows either tie independently for each metric.")
    for key, label, suffix in (("accuracy_pct", "准确率" if zh else "Accuracy", "%"), ("tss", "TSS", "")):
        r = data[key]
        verdict = ("相符" if zh else "matches") if r["matches"] else ("不符" if zh else "mismatch")
        reported = "报告值" if zh else "reported"
        computed = "重算值" if zh else "computed"
        lines.append(f'{label}   {reported} {data["input"][key]}{suffix}   '
                     f'{computed} ≈ {number(r, key)}{suffix}   {verdict}')
    if data["error_range"] is None:
        lines.append("该准确率没有对应的整数计数。" if zh else "No integer count fits the accuracy.")
    else:
        lines.append(("准确率允许的错误总数 " if zh else "Errors allowed by accuracy ")
                     + " … ".join(map(str, data["error_range"])))
        lines.append(("TSS 极值 " if zh else "TSS extrema ") + " … ".join(number(r) for r in data["tss_bounds"]))
        if data["error_range"] == [1, 1]:
            lines.append("只有一个错误，TSS 只能取上述两个端点。" if zh else
                         "With one error only the two endpoints are attainable.")
        elif data["compatible_matrix"] is None and (
                Fraction(data["tss_bounds"][0]["exact"]) <= Fraction(data["input"]["tss"]) <=
                Fraction(data["tss_bounds"][1]["exact"])):
            lines.append("极值之间可能存在整数计数无法实现的空档。" if zh else
                         "Integer counts can leave gaps between the extrema.")
    if data["compatible_matrix"] is None:
        lines.append("保持两类样本数时，无整数矩阵可同时满足两项报告值。" if zh else
                     "No integer table with these supports fits both reports.")
    else:
        lines.append(("满足两项报告值的假设矩阵 " if zh else "Hypothetical table fitting both reports ")
                     + str(data["compatible_matrix"]))
    lines.append("只检验数值一致性，无法据此判定原因。" if zh else "Arithmetic consistency only. The cause is undetermined.")
    return "\n".join(lines)
