# Check table arithmetic under display rounding · 按印数舍入范围核对表格算术

Run [table_arithmetic.py](../tools/table_arithmetic.py) from the repository root with Python 3.11+ (standard library only). Like [common_scale.py](common-scale.md), each decimal string keeps its printed precision (including trailing zeros) and varies independently by half a unit in its last printed place, endpoints included. These bounds check arithmetic compatibility only; they are not confidence intervals and do not determine why a table disagrees.

在仓库根目录用 Python 3.11+ 运行（仅标准库）。与[共同基准工具](common-scale.md)一致，每个十进制字符串保留原表末尾的零，在末位半格内独立取值（含两端）。本工具只检验显示精度下的算术相容性，不代表置信区间，也不推断差异成因。

## 1. Row or column summary (`summary`) · 核对行/列总和与均值

Tests whether printed entries can produce a printed `sum`, `mean`, or `weighted_mean` (with positive integer or `Fraction` weights) within half-ULP display bounds, returning an explicit witnessing assignment when compatible or the exact `Fraction` gap when incompatible.

Example from Robson et al. (*The Cryosphere* 16, 2022, Table 4, p. 655): weighting the five consecutive sub-periods (`22, 22, 12, 3, 5` yr) over `1956–2020`:

```sh
# Mean surface change (m a^-1): incompatible with printed -0.08
python -m tools.table_arithmetic summary --mode weighted_mean \
  --reported -0.08 --values -0.05 -0.05 -0.21 -0.64 -0.38 --weights 22 22 12 3 5

# Geodetic mass balance (m w.e. a^-1): compatible with printed -0.11
python -m tools.table_arithmetic summary --mode weighted_mean \
  --reported -0.11 --values -0.04 -0.03 -0.17 -0.54 -0.32 --weights 22 22 12 3 5 --json
```

## 2. Constant additive offset (`offset`) · 检验常偏移派生行

Additive counterpart to [common_scale.py](common-scale.md): intersects `[candidate_lo - reference_hi, candidate_hi - reference_lo]` across all `(label, reference, candidate)` rows to test whether one row is compatible with a single constant shift of another. Pass `--largest` to list all largest compatible subsets.

```sh
python -m tools.table_arithmetic offset \
  --row b1 80.0 81.2 --row b2 75.4 76.6 --row b3 91.25 92.44 --largest
```

## 3. Baseline comparison & rank-flip check (`baseline`) · 核对基线转录差异与排名反转

Compares each published baseline cell against a reproduced value under exact half-ULP bounds so benign precision differences (such as `84.2` vs. `84.23`) are not flagged. Supply `--ranked-row LABEL PUBLISHED REPRODUCED PROPOSED` (add `--lower-is-better` for error/loss metrics) to flag cells where a genuine discrepancy flips whether the baseline beats the proposed method.

```sh
python -m tools.table_arithmetic baseline \
  --ranked-row task1 84.2 84.23 85.0 \
  --ranked-row task2 88.4 86.1 87.2 --json
```

## Exact checks · 精确判据

- `tools.table_arithmetic.check_summary(values, reported, *, mode="mean", weights=None)`
- `tools.table_arithmetic.check_constant_offset(rows)` and `largest_constant_offsets(rows)`
- `tools.table_arithmetic.compare_baseline_rows(rows, *, higher_is_better=True)`

All outputs use exact `Fraction` arithmetic, run deterministically under `python -B -I` and `python -B -I -O`, reject non-printable/duplicate labels and non-decimal numbers with `ValueError` (CLI exit code `2`), and exit `0` on either verdict. See [tests/test_table_arithmetic.py](../tests/test_table_arithmetic.py).
