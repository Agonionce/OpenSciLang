"""Conditional paired-contrast audit of the published summary numbers in #317.

A deterministic Swarm worker. No network, raw records, model calls or contributor
code. See README.md for the source locations and assumptions of the calculation.
"""
from fractions import Fraction as F
import json
import math
import re
import sys

SOURCE = "https://conjectures.claude.com/genome-gazing/233"
RECORD = "b047615ed25d585f29c88b406900b227a913e02bb36570768455a4d3d827d749"
# Transcribed by Codex from supporting evidence, first Limitations paragraph, 2026-12-20.
PRINTED = ("1.02", "0.12", "0.60", "0.13")
STEP = F("0.005")


def tail(t):
    # For df=14, u=x/sqrt(14+x²) transforms the density to C(1-u²)^6.
    def integral(y):
        return math.fsum((-1)**j * math.comb(6, j) * y**(2*j+1) / (2*j+1) for j in range(7))
    return 1 - integral(abs(t) / math.sqrt(14 + t*t)) / integral(1.0)


def critical():
    lo, hi = 0.0, 4.0
    for _ in range(55):
        mid = (lo + hi) / 2
        if tail(mid) > .05:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def probability(d, a, b, rho):
    return tail(float(d) / math.sqrt(a*a + b*b - 2*rho*a*b))


def boundary(d, a, b):
    return (a*a + b*b - (float(d) / critical())**2) / (2*a*b)


def envelope(d, a, b):
    # rho* decreases with d. Its a derivative has the sign of a²-b²+(d/t*)²,
    # likewise for b. Check both signs over the entire closed rounding box.
    low, high = d - 2*STEP, d + 2*STEP
    if min(low, a-STEP, b-STEP) <= 0:
        raise ValueError("positive contrast and standard errors required")
    for x, y in [(a, b), (b, a)]:
        if (x-STEP)**2 - (y+STEP)**2 + (float(low)/critical())**2 <= 0:
            raise ValueError("endpoint argument does not apply")
    return boundary(high, a-STEP, b-STEP), boundary(low, a+STEP, b+STEP)


def compare(expected, observed, tolerance, unit):
    return {"kind": "comparison", "values": dict(expected=expected, observed=observed,
                                                  tolerance=tolerance, unit=unit)}


def witness(d, a, b):
    """Search the interior of the box, preferring a clear separation at a simple rho."""
    candidates = []
    for k in range(1, 5):
        shift = F(k, 1000)
        alternative = d - 2*shift, a + shift, b + shift
        for i in range(-9, 10):
            rho = F(i, 10)
            first = probability(d, a, b, rho)
            second = probability(*alternative, rho)
            if first < .05 < second:
                candidates.append((second-first, shift, rho, first, second, alternative))
    if not candidates:
        raise ValueError("no witness on this grid")
    return max(candidates)[1:]


def answer(req):
    info = req["feedback"]
    origin = info["origin"]
    if (req["source"]["url"] != SOURCE or origin.get("sha256") != RECORD or
            origin["number"] != 3):
        raise ValueError("this adapter only covers limitation 3 in the pinned #317")
    # Parse only numeric tokens from the selected limitation, never its artifact.
    text = origin["limitation"]
    pairs = re.findall(r"(\d+\.\d+)\s*±\s*(\d+\.\d+)", text)
    if tuple(v for pair in pairs for v in pair) != PRINTED:
        raise ValueError("printed inputs differ, inspect the edition")
    x, a, y, b = (F(v) for pair in pairs for v in pair)
    d = x - y
    role = req["task"]["role"]
    q = info["question"]
    draft = {}
    if role in ("critic", "prover"):
        previous = json.loads(req["upstream"][req["task"]["id"]]["artifact"])
        observed = float(previous["observed"])
    if role == "reader":
        finding = "原投稿第 3 条局限与原页的两组数字吻合。仍缺同一批人两项估计的配对信息。"
        evidence = (f"{SOURCE} · Supporting evidence 第一节 Limitations，15 人，事后比较。"
                    "近深呼吸窗口 1.02 ± 0.12，排除该窗口 0.60 ± 0.13。原页数字由 Codex 核读并录入，程序核对投稿中的两对数。")
        remaining = "假定两项 ± 为可配对的标准误，按印刷点值计算，结论翻转的临界条件在哪里？"
    elif role == "modeler" and "临界" in q:
        reported = re.search(r"p_t14\s*≤\s*(\d+\.\d+)", text).group(1)
        base = probability(d, a, b, 0)
        finding = (f"假定 ± 为同一批人的配对估计标准误，用双侧 t₁₄ 作敏感性分析。"
                   f"ρ = 0 时 p ≈ {base:.9f}，四位小数吻合，但原稿的 ≤ {reported} 应改为约 {reported}。")
        evidence = (f"差值 {float(d):.2f}，SE² = {float(a*a+b*b):.4f} − {float(2*a*b):.4f}ρ。"
                    f"由 t* = {critical():.7f} 解得 p < 0.05 当且仅当 ρ > {boundary(d,a,b):.7f}。"
                    "ρ 表示两估计量的相关系数，实际值未知。")
        remaining = ("把四个印刷数字各自扰动不到 0.005，能否找到同一 ρ 下判断翻转的例子？"
                     if "四舍五入" in q or "舍入" in q else "固定印刷点值，改变 ρ 能否改变判断？")
        draft["check"] = compare(reported, f"{base:.9f}", "0.00005", "p")
    elif role == "critic" and info["prior"]["outcome"] == "within" and previous["unit"] == "p":
        low, high = probability(d, a, b, 0), probability(d, a, b, F("-0.5"))
        if abs(low-observed) > 5e-10:
            raise ValueError("upstream p differs from the recalculation")
        if "固定印刷点值" in q:
            return dict(summary=f"固定四个印刷值，仅把 ρ 从 0 改成 −0.5，双侧 p 从 {low:.6f} 升到 {high:.6f}。",
                        artifact="worker.py · fixed values", evidence=["两个相关系数在数学上都允许，实际配对信息未知。"],
                        limitations=["能否提供配对差值的标准误、自由度以及两项 ± 的定义？"],
                        check={"kind":"blocked"})
        shift, rho, first, second, alternative = witness(d, a, b)
        nominal, changed = boundary(d, a, b), boundary(*alternative)
        finding = (f"找到舍入反例。固定 ρ = {float(rho):.1f}，两套输入印出来完全相同，"
                   f"双侧 p 却分别为 {first:.6f} 和 {second:.6f}。")
        evidence = (f"第二套是假设值 {float(x-shift):.3f} ± {float(a+shift):.3f} 和 "
                    f"{float(y+shift):.3f} ± {float(b+shift):.3f}，各项都严格落在舍入区间内。"
                    "比较的是两套输入的临界相关系数，容差取七位小数的半个末位。")
        remaining = "这只是一个反例。所有与印刷精度相容的输入，临界值最远能移到哪里？"
        draft["check"] = compare(f"{nominal:.7f}", f"{changed:.7f}", "0.00000005", "ρ*")
    elif role == "prover" and info["prior"]["outcome"] == "outside" and previous["unit"] == "ρ*":
        lo, hi = envelope(d, a, b)
        if not lo <= observed <= hi:
            raise ValueError("the proposed counterexample falls outside the envelope")
        finding = (f"临界 ρ* 的保守舍入范围约为 [{lo:.7f}, {hi:.7f}]。"
                   "即使考虑舍入，非负相关时判断保持。实际相关性仍未知。")
        evidence = (f"四个输入各取 ±0.005。临界值随差值递减、随两个标准误递增。"
                    f"两端分别取 (0.43, 0.115, 0.125) 和 (0.41, 0.125, 0.135)。"
                    f"按印刷点值，配对差标准误需小于 {float(d)/critical():.7f} 才有 p < 0.05。"
                    "结果只适用于假设的 t₁₄ 参照，不说明 MRI 信号来源。")
        remaining = ("给原投稿者：能否提供两窗口差值的未舍入估计、配对标准误和自由度的公开出处，"
                     "并说明 ± 的定义？若没有，请保留为条件分析。无需个人数据。")
        draft["check"] = {"kind":"blocked"}
    else:
        raise ValueError("new question outside the scope of this calculation")
    return dict(summary=finding, artifact="audits/claude-gg-233/worker.py · " + role,
                evidence=[evidence], limitations=[remaining], **draft)


if __name__ == "__main__":
    print(json.dumps(answer(json.load(sys.stdin.buffer))))
