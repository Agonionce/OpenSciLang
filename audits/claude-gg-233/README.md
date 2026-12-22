# When does the paired contrast cross 0.05? · 配对比较在什么条件下翻转？

A follow-up for Monkeypox966's [#317](https://github.com/Ephemeral6/OpenSciLang/pull/317), limitation 3. The [published question](https://conjectures.claude.com/genome-gazing/233) reports a post hoc comparison in 15 sleepers under Supporting evidence, first Limitations paragraph. Codex transcribed the two estimates on 2026-12-20. The worker checks them against the pinned contribution. No participant records, clinical inference or claim about the cause of the MRI signal is involved.

这次只核对原投稿第 3 条局限中的数值。假设两组 ± 都是可配对估计量的标准误，且可以采用双侧 t₁₄ 参照。在这些假设下，原稿所说的非负相关时结论稳定，可以经受末位舍入。ρ 为零时 p 约为 0.032444251，建议把原稿的“≤ 0.0324”改成“约 0.0324”。实际配对信息仍然未知。

**Question for the original contributor** — Is there a public source for the unrounded contrast, its paired standard error, degrees of freedom and the meaning of ±? Without this information the result remains conditional. Aggregate values suffice.

**给原投稿者的追问**　有没有公开材料说明两窗口差值的未舍入估计、配对标准误、自由度和 ± 的含义？只需汇总结果。若缺少出处，请保留为条件分析。

## Calculation · 计算

Assume the marginal errors refer to comparable estimators with correlation ρ. The [paired test](https://www.itl.nist.gov/div898/handbook/prc/section3/prc311.htm) requires the uncertainty of the difference. With contrast d and marginal standard errors a and b, use

```text
d = 1.02 − 0.60 = 0.42
SE² = a² + b² − 2ρab = 0.0313 − 0.0312ρ
c = t(0.975, 14) ≈ 2.144786688
p < 0.05  iff  ρ > ρ* = (a² + b² − (d/c)²) / (2ab)
```

The worker integrates the [Student density](https://www.itl.nist.gov/div898/handbook/eda/section3/eda3664.htm) by polynomial substitution and finds c by bisection. The tests integrate the original density separately. The printed point values require paired SE below about 0.195824. The [NIST table](https://www.itl.nist.gov/div898/handbook/eda/section3/eda3672.htm) rounds c to 2.145.

| Inputs · 输入 | First · 第一项 | Second · 第二项 | ρ* | p at ρ = −0.2 |
| --- | ---: | ---: | ---: | ---: |
| Printed · 公布数字 | 1.02 ± 0.12 | 0.60 ± 0.13 | −0.2258625 | 0.047908 |
| Hypothetical · 假设反例 | 1.016 ± 0.124 | 0.604 ± 0.134 | −0.1073660 | 0.058434 |

The second row rounds to the first. The critic searches four shifts on a 0.001 grid and 19 correlations on a 0.1 grid. Its witness shows possibility. Neither row identifies the actual unrounded data. The numeric tolerance in the trail compares displayed values and has no bearing on the choice of 0.05.

四个原始数各允许 ±0.005，取闭区间作为保守包络。ρ* 随 d 递减，对 a 的偏导符号由 a² − b² + (d/c)² 决定，对 b 同理。代入区间最坏端点后两者仍为正。于是两端分别取 (d,a,b) = (0.43,0.115,0.125) 和 (0.41,0.125,0.135)，得到 **ρ* 约在 [−0.3945980, −0.0797809]**。在整个舍入范围内，ρ ≥ 0 时均有 p < 0.05。ρ = −0.2 时上表两行会跨越 0.05。这个区间描述印刷精度的影响，不能当作真实相关系数的置信区间。

Over the closed rounding box the threshold decreases in d and increases in each error. The worker checks both derivative signs before using the endpoint bounds. The threshold ranges from about −0.3945980 to −0.0797809. This preserves the conditional conclusion for nonnegative ρ. The actual correlation and appropriateness of the assumed reference distribution remain unresolved.

## Replay · 复盘

[Community record](https://ephemeral6.github.io/OpenSciLang/zh/community.html#pr-317) · [Five steps](trail.json) · [Worker](worker.py) · [Handoff protocol](../../docs/followup.md)

From the repository root, open the community record, import the first run's trail and add a reading asking about the critical condition and rounding. The second step in the published JSON records a participant's chosen question entered by Codex. For exact replay, extract that prefix from the public file. Replace FIRST with the folder printed by the first command.

在仓库根目录运行。第一轮后，可在原投稿的复盘窗口导入手记，补充追问。要原样回放参与者选择、Codex 代录的第二步，可从公开记录截取前两步。将 FIRST 换成首条命令打印的目录。

```sh
python swarm.py follow note/claude-gg-233/larmor-transverse-and-confound-audit --limitation 3 --agent python audits/claude-gg-233/worker.py
python -c "import json, pathlib; p=pathlib.Path('audits/claude-gg-233/trail.json'); d=json.loads(p.read_bytes()); d['steps']=d['steps'][:2]; print(json.dumps(d))" > .runs/returned.json
python swarm.py follow note/claude-gg-233/larmor-transverse-and-confound-audit --limitation 3 --trail FIRST/trail.json --return-from .runs/returned.json --rounds 6 --agent python audits/claude-gg-233/worker.py
python -m unittest discover -s tests -p test_followup.py
```

One deterministic adapter performs all four automated checks. Codex read the public source and prepared the adapter. No live LLM swarm, independent cohort, scientist review or Rattle build was used. The sensitivity question remains open.
