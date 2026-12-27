# Bound effect sizes, total sums of squares, and discrete rating grids · 按印数舍入范围核对效应量、总平方和与离散评分网格

Run [effect_size_bounds.py](../tools/effect_size_bounds.py) from the repository root with Python 3.11+ (standard library only). Like [common_scale.py](common-scale.md) and [table_arithmetic.py](table-arithmetic.md), each decimal string (up to `200` digits) retains its printed precision (including trailing zeros) and varies independently over its closed half-ULP interval `[center - half_ulp, center + half_ulp]` (intersected with `[0, +inf)` for standard deviations, and clamped to `0` for realized single-observation groups `n = 1`). These checks test arithmetic and integer-lattice compatibility only; they are not statistical confidence intervals and do not determine why a printed table disagrees.

在仓库根目录用 Python 3.11+ 运行（仅标准库）。与[共同基准工具](common-scale.md)及[表格算术复核工具](table-arithmetic.md)一致，每个十进制字符串（上限 `200` 位数字）保留原表末尾的零，在末位半格闭区间内独立取值（标准差与非负域 `[0, +inf)` 取交；单观测组 `n = 1` 的组内总体标准差恒为 `0`，其印刷标准差区间须包含 `0` 并固定取 `0`）。本工具仅检验显示舍入与离散整数网格下的代数相容性，不代表统计置信区间，也不推断差异成因。

## 1. Two-group standardized mean difference (`d`) · 核对两组标准化均值差

Evaluates exact rounding envelopes for `pooled_d` (`sqrt(((n1 - 1) s1^2 + (n2 - 1) s2^2)/(n1 + n2 - 2))`), `rms_d` (`sqrt((s1^2 + s2^2)/2)`), `population_d` (`sqrt((n1 s1^2 + n2 s2^2)/(n1 + n2))`), and exact Gamma `hedges_g` (`J(df) * pooled_d`, enclosed via Wallis binomials + Machin rational `pi` bounds for `df <= 256` and Stieltjes' continued fraction — Nanjundiah 1971, p. 746, Eq. I — for all `df > 256`). Compatibility with `--reported` is decided without floating-point error via `g(x) = x * |x|`, returning an explicit rational witness `(mean1, sd1, mean2, sd2)` when compatible.

计算四种标准化均值差的精确舍入包络：`pooled_d`（`ddof=1` 合并标准差）、`rms_d`（`sqrt((s1^2 + s2^2)/2)`）、`population_d`（`sqrt((n1 s1^2 + n2 s2^2)/(n1 + n2))`）以及精确 Gamma 修正 `hedges_g`（`df <= 256` 采用 Wallis 二项式与 Machin 有理 `pi` 上下界，`df > 256` 采用无自由度上限的 Stieltjes 连分数包络，见 Nanjundiah 1971 第 746 页式 I）。通过严格单调映射 `g(x) = x * |x|` 在有理数域内无浮点误差地判定与 `--reported` 的相容性，并在相容时给出显式有理见证 `(mean1, sd1, mean2, sd2)`。

Examples from Peivaste et al. (ChemNavigator, `arXiv:2601.17084v1`, Table 3, p. 6, `N = 148`) · ChemNavigator 表 3 实例：

```sh
# halogen HOMO: incompatible with pooled_d, population_d, hedges_g, but compatible with rms_d
python -m tools.effect_size_bounds d \
  --group1 31 -5.89 0.39 --group2 117 -5.46 0.47 --reported -0.99 --formula all

# ether HOMO and carbonyl gap: incompatible with all four standardizations
python -m tools.effect_size_bounds d \
  --group1 46 -5.15 0.46 --group2 102 -5.73 0.48 --reported 1.42 --json
python -m tools.effect_size_bounds d \
  --group1 60 2.54 0.56 --group2 88 3.23 0.71 --reported -1.13 --json
```

## 2. Cross-partition total sum of squares (`sstot`) · 核对跨分组总平方和相容性

When multiple grouping rows partition the same `N`-observation quantitative variable, every partition must share one underlying real `SS_tot = SS_within + SS_between`. `sstot` computes each partition's exact closed `Fraction` interval `[SS_tot_lower, SS_tot_upper]` (`O(K^2)` 1D convex breakpoint sweep across `<= 2K - 1` elementary intervals for `min SS_between`; integer-scaled `2^K` vertex enumeration for `max SS_between`, `2 <= K <= 12` default, `<= 20` max) and intersects them. The tool attempts to construct rational witnesses inside `[overlap_lower, overlap_upper]` for each partition: `shared_witness` is tri-state (`true` when a complete witness tuple achieves one equal rational `SS_tot`, `false` when a complete witness tuple has distinct `SS_tot` values inside the overlap, and `null` when incompatible or when a single-point overlap lacks a complete set of witnesses). At a single-point overlap, `witness_status == "no_rational_witness"` means that a rational solution was mathematically ruled out for at least one partition (e.g. `4 SS_tot = 15` on four singletons requiring irrational means such as `(0, 0, 0, sqrt(5))`), whereas `witness_status == "unconstructed"` means the bounded search did not produce a complete set of witnesses and a rational solution may still exist; available witnesses are retained in `partition_witnesses`. Note that `SS_tot` overlap is a **necessary (not sufficient)** condition for summary tables to come from one dataset: it does not verify grand-mean consistency, cross-tabulation counts, or joint observation realizations.

当同一 `N` 个定量观测按不同分组行汇总时，各分组必须共享同一个实数总平方和 `SS_tot = SS_within + SS_between`。`sstot` 为每个分组计算精确闭区间 `[SS_tot_lower, SS_tot_upper]`（下界对 `<= 2K - 1` 个断点子区间做 `O(K^2)` 一维凸分段二次扫描，上界对 `2^K` 个超矩形顶点做整数缩放枚举，默认 `2 <= K <= 12`，上限 `20`）并求交。区间相交时工具尝试为各分组构造落入交集的有理见证：`shared_witness` 为三态字段——所有分组均构造出有理见证且 `SS_tot` 严格相等时为 `true`，均构造出见证但不全等时为 `false`，不相容或单点交集未获得完整有理见证元组时 `witnesses` 与 `shared_witness` 均为 `null`。在单点交集处，`witness_status == "no_rational_witness"` 表示至少一个分组已被证明不存在有理解（例如四个单观测组 `4 SS_tot = 15` 仅能由 `(0, 0, 0, sqrt(5))` 等无理均值达到），而 `witness_status == "unconstructed"` 表示当前有限代数搜索未构造出完整见证（有理解仍可能存在）；已构造出的逐分组见证保留在 `partition_witnesses` 中。注意：`SS_tot` 区间相交只是多张汇总表源自同一批数据的**必要非充分条件**，并不保证总体均值一致、交叉分组频数可行或存在联合原始样本。

Example from ChemNavigator (`arXiv:2601.17084v1`, Table 3, p. 6) comparing two `N = 148` band-gap partitions (`carbonyl` vs. `conjugation`), disjoint under both `ddof=1` and `ddof=0` · ChemNavigator 能隙两组划分（`ddof=1` 与 `ddof=0` 下均不相交）：

```sh
python -m tools.effect_size_bounds sstot \
  --partition carbonyl 60 2.54 0.56 88 3.23 0.71 \
  --partition conjugation 34 2.50 0.55 114 3.08 0.71 --ddof 1 --json
```

## 3. Discrete integer / multi-rater score grid (`grid`) · 核对离散整数与多评委评分网格

Tests whether a printed `mean` (and optional `sd` under `ddof=0` or `ddof=1`) can arise from `n` items each averaging `raters` integer ratings in `[min_score, max_score]`. With `--sd`, `grid` combines closed-form `[Q_min(S), Q_max(S)]`, parity filtering, run-length greedy 1-unit transfers, and an exact bitset dynamic program (charging sum scans, greedy transfers, witness length, and `(Q_max // 64) + 1` 64-bit bitset words against `--max-grid-work`, default `2000000`) so sparse gaps near `Q_max` never produce false positives.

检验印刷 `mean`（及可选的 `ddof=0` 或 `ddof=1` 标准差 `sd`）能否由 `n` 个条目在 `[min_score, max_score]` 整数评分网格上（每条取 `raters` 名评委整数均分）实现。给定 `--sd` 时，依次结合闭式极值 `[Q_min(S), Q_max(S)]`、奇偶性过滤、游程编码贪心单位转移与精确位集动态规划（将候选和扫描、每次贪心转移、见证长度及 `(Q_max // 64) + 1` 个 64 位位集字长统一计入 `--max-grid-work` 预算，默认 `2000000`），消除 `Q_max` 附近稀疏边界间隙导致的假阳性。

Example from AstroAgents (`arXiv:2503.23170v1`, Table 1, p. 6), Claude Clarity (`n = 48`, `0..10`, `7.20 ± 2.30`): impossible at `raters=1` (gap `1/300` beyond `7.205` to `346/48`), feasible at `raters=2` (`S = 691`, `691/96 = 7.1979...`) · AstroAgents 表 1 实例（单评委不可达、双评委可达）：

```sh
python -m tools.effect_size_bounds grid --n 48 --min-score 0 --max-score 10 --mean 7.20 --raters 1
python -m tools.effect_size_bounds grid --n 48 --min-score 0 --max-score 10 --mean 7.20 --sd 2.30 --raters 2 --json
```

## Exact checks, limits & exit codes · 精确判据、支持范围与退出码

- `tools.effect_size_bounds.check_standardized_d(n1, mean1, sd1, n2, mean2, sd2, reported=None, *, formula="all")`
- `tools.effect_size_bounds.check_partition_sstot(partitions, *, ddof=1, max_groups=12)` and `partition_sstot_bounds(groups, *, label="partition", ddof=1, max_groups=12)`
- `tools.effect_size_bounds.check_discrete_grid(n, min_score, max_score, mean, sd=None, *, raters=1, ddof=0, max_grid_work=2_000_000)`

Inputs support up to `MAX_DECIMAL_DIGITS = 200` digits per decimal or integer token. CLI outputs are byte-identical under `python -B -I`, `python -B -I -O`, and `python -B -I -OO`. Exit code `0` indicates a completed verdict (`compatible`, `incompatible`, or `bounds`); exit code `2` indicates invalid CLI syntax, non-decimal format, or domain violation (`ValueError`); exit code `3` indicates an incomplete check where precision, `--max-grid-work`, or integer-string serialization limits were exceeded (`BudgetLimitError`). See [tests/test_effect_size_bounds.py](../tests/test_effect_size_bounds.py).

每个十进制或整数参数最多支持 `MAX_DECIMAL_DIGITS = 200` 位数字；CLI 在 `-I`、`-I -O` 与 `-I -OO` 下逐字节一致。退出码 `0` 表示完成判定（`compatible`、`incompatible` 或 `bounds`）；退出码 `2` 表示参数语法、非十进制格式或定义域错误（`ValueError`）；退出码 `3` 表示超出位数精度、`--max-grid-work` 搜索预算或整数转字符串输出规模上限（`BudgetLimitError`，属未完成检查而非判定不相容）。详见 [tests/test_effect_size_bounds.py](../tests/test_effect_size_bounds.py)。
