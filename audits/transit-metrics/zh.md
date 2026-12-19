# 准确率 99.02% 和 TSS 0.97 能同时成立吗？

[English](README.md) · [动手复算](https://ephemeral6.github.io/OpenSciLang/zh/metrics.html) · [只给 Agent 原文](https://ephemeral6.github.io/OpenSciLang/zh/casebook.html#source=ref-c4f1b6670ac4)

**有些类别比例可以，论文图 9 的类别计数不行。** 前提是两项指标来自同一测试集、同一阈值下的无权重二分类计数，最后一步才按显示精度舍入。

**课堂使用** · [学生练习](https://ephemeral6.github.io/OpenSciLang/lesson/transit-zh.html) · [教师讲义](https://ephemeral6.github.io/OpenSciLang/lesson/guide-zh.html) · [打印版](../../lesson/#中文)

## 先核对原文

[这篇系外行星凌日探测论文](https://doi.org/10.3390/axioms12040348)发表于 *Axioms* 12 (2023)，文章号 348。按[出版社 v4 版第 10–12 页](https://mdpi-res.com/d_attachment/axioms/axioms-12-00348/article_deploy/axioms-12-00348-v4.pdf#page=11)的定义，有凌日为阳性。[图 9](https://mdpi-res.com/axioms/axioms-12-00348/article_deploy/html/images/axioms-12-00348-g009-550.jpg)的行为真实标签，列为预测标签。两次 AI 辅助独立读图得到以下计数。

| 模拟测试光变曲线 | 预测无凌日 | 预测有凌日 | 合计 |
| --- | ---: | ---: | ---: |
| 实际无凌日 | 149,310 | 463 | 149,773 |
| 实际有凌日 | 2,475 | 147,752 | 150,227 |

图下报告准确率 99.02%，式（12）后报告真技能统计量 TSS 为 0.97。按图中实际计数复算，无需假定两类样本恰好各半。

- 准确率为 100 × (149310 + 147752) / 300000 = 99.020666…%，与原文一致。
- 按式（12），TSS 为命中率减误报率，即 147752/150227 − 463/149773 = 2005427745/2045449861 ≈ 0.9804335874。四舍五入和直接截断到两位小数均为 0.98。同时互换真实标签和预测标签的正负定义，结果不变。

## 尝试推翻判断

如果图中漏报和误报分配有误呢？设 P、Q 分别为真实阳性、阴性数，m 为两者较小值，E 为错误总数。则

```text
TSS = 1 − FN/P − FP/Q ≥ 1 − E/m。
```

即使允许两个中点，准确率 99.02% 对应的范围也只有 [99.015%, 99.025%]，即 2,925 至 2,955 个错误。把 2,955 个错误全放在阴性类别中，TSS 最低为 1 − 2955/149773 ≈ 0.980270，仍高于 0.97 的最近舍入上界 0.975。若采用截断，则错误数为 2,911 至 2,940，TSS 最低约为 0.980370，高于截断上界 0.98。

**合成对照。** 保留 30 万条样本，将真实阳性数改为 98,000，其中漏报 2,940 条，无误报。两项指标就恰好等于 99.02% 和 0.97。上式也说明，若允许最近舍入的两个中点，较小类别最多容许 2955/0.025 = 118200 条，占比最多 39.4%。这个检验需要知道真实类别计数，单凭“约一半”还不能得到图 9 的精确下界。

本例只检验两个报告值的内部一致性。若涉及不同阈值、不同权重、跨轮平均或中途舍入，还需要其他证据。凭这张表无法断定差异的成因、还原整条 ROC 曲线下的面积或损失值，也无法判断模型在真实观测中的表现。公开示例不用于 L5 自动判分。

## 离线复算

在仓库根目录使用 Python 3.11 及以上版本。也可[下载离线工具](https://github.com/Ephemeral6/OpenSciLang/releases/latest/download/openscilang.pyz)，将 `python -m openscilang` 换成 `python openscilang.pyz`，并另存[对照数据](control.json)。

```sh
python -m openscilang audit --demo --lang zh
python -m openscilang audit --demo --round truncate --lang zh
python -m openscilang audit audits/transit-metrics/control.json --lang zh
```

## [阳性数只差 1，结论会变吗？](https://ephemeral6.github.io/OpenSciLang/zh/metrics.html#one-sample)

[@Monkeypox966 的独立复核](https://github.com/Ephemeral6/OpenSciLang/pull/246)给出了四种显示规则下，较小类最多能有多少样本。题中的合成对照各有 30 万条样本。

| 两项指标的规则 | 允许的错误总数 | TSS 区间 | 较小类的最大可行规模 |
| --- | ---: | --- | ---: |
| 最近舍入，两个中点均允许 | 2,925–2,955 | [0.965, 0.975] | [118,200](https://ephemeral6.github.io/OpenSciLang/zh/metrics.html#m1/nearest/2955/2955/118200) |
| 四舍五入 | 2,926–2,955 | [0.965, 0.975) | [118,199](https://ephemeral6.github.io/OpenSciLang/zh/metrics.html#m1/half-up/2955/2955/118199) |
| 中点取偶 | 2,925–2,955 | (0.965, 0.975) | [118,199](https://ephemeral6.github.io/OpenSciLang/zh/metrics.html#m1/half-even/2955/2955/118199) |
| 直接截断 | 2,911–2,940 | [0.97, 0.98) | [146,999](https://ephemeral6.github.io/OpenSciLang/zh/metrics.html#m1/truncate/2940/2940/146999) |

每行在最大值处将全部错误放入较小类，就能构造见证。增加一个阳性样本并相应减少一个阴性样本，前文的 TSS 下界就可排除所有错误分配。这里只证明最大值。截断时比较 144059/146999 与 [144060/147000](https://ephemeral6.github.io/OpenSciLang/zh/metrics.html#m1/truncate/2940/2940/147000)，最近舍入至六位都会显示成 0.980000。直接从分数截断到两位，才分别得到 0.97 和 0.98。

复算链接保留规则、总错误数、漏报数和实际阳性数。链接可编辑，收到后页面会重新计算，包括是否与论文图 9 相同。JSON 文件只含计数和目标字符串，请在命令行传入同一 `--round` 选项。

## 极值之间也可能无解

真实阳性 49 例、阴性 51 例，准确率为 99.00% 时，恰好只有一个错误。TSS 只能是 48/49 或 50/51。虽然 0.9800 在两者之间，两端都无法舍入成这个数。若只报告 0.98，则两者都符合。

记较大类别计数为 M，d = M − m，较小类别中有 x 个错误。把 TSS 的显示区间转换为 R 的整数区间 [L,U]，保留开闭端点约束。

```text
R = mM(1 − TSS) = mE + dx
max(0, E − M) ≤ x ≤ min(m, E)
max(mE, ME − dM) ≤ R ≤ min(ME, mE + dm)
```

先筛去最后一行与目标区间没有交集的 E。若 d 为零，E 唯一确定 R。否则合法的 R 构成步长 d 的等差数列，两个端点均可达。对于有交集的 E，只需判断 [L,U] 内是否存在与 mE 模 d 同余的整数。目标区间若跨过数列的任一端点，便已包含一个合法解。每个 E 对应的未限制 x 的同余解数量为

```text
floor((U − mE)/d) − floor((L − 1 − mE)/d)。
```

只需判断总数是否为正。通过欧几里得算法递推计算向下取整的和，再二分查找一个可行的 E，即可构造见证矩阵。工具给出的可行矩阵只是假设对照。

[图 9 数据](figure9.json) · [算法实现](../../openscilang/audit.py) · [独立穷举测试](../../tests/test_audit.py) · [输入格式与精度](../../skills/openscilang/references/audit.md)
