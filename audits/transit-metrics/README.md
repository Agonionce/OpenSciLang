# Can 99.02% accuracy and 0.97 TSS both be right?

[中文](zh.md) · [Interactive experiment](https://ephemeral6.github.io/OpenSciLang/metrics.html?lang=en) · [Source-only challenge](https://ephemeral6.github.io/OpenSciLang/casebook.html?lang=en#source=ref-c4f1b6670ac4)

**Yes for some class sizes. No for the class sizes in Figure 9**, assuming the two metrics use a single unweighted binary table at the same operating point and the displayed precision applies to the final values.

**In class** · [Student worksheet](https://ephemeral6.github.io/OpenSciLang/lesson/transit-en.html) · [Teacher guide](https://ephemeral6.github.io/OpenSciLang/lesson/guide-en.html) · [PDFs](../../lesson/)

## What the paper reports

[One-Dimensional Convolutional Neural Networks for Detecting Transiting Exoplanets](https://doi.org/10.3390/axioms12040348), *Axioms* 12 (2023), 348. We used the [publisher's v4 PDF, pp. 10–12](https://mdpi-res.com/d_attachment/axioms/axioms-12-00348/article_deploy/axioms-12-00348-v4.pdf#page=11) ([university copy](https://digibuo.uniovi.es/dspace/bitstream/handle/10651/69430/axioms-12-00348-v4.pdf?isAllowed=y&sequence=1#page=11)). [Figure 9](https://mdpi-res.com/axioms/axioms-12-00348/article_deploy/html/images/axioms-12-00348-g009-550.jpg) has actual labels down the rows and predictions across the columns. A transit is positive. Two AI-assisted readings independently transcribed these counts.

| Simulated test curves | Predicted absent | Predicted present | Total |
| --- | ---: | ---: | ---: |
| Absent | 149,310 | 463 | 149,773 |
| Present | 2,475 | 147,752 | 150,227 |

The paragraph below Figure 9 gives 99.02% accuracy. The paragraph after Eq. (12) gives 0.97 for the true skill statistic. We use the actual row totals even though the paper describes the dataset as balanced.

## Recompute, then try to rescue the pair

- Correct classifications give 100 × (149310 + 147752) / 300000 = 99.020666… percent. This agrees.
- Equation (12) gives TSS = TP/P − FP/Q = 147752/150227 − 463/149773 = 2005427745/2045449861 ≈ 0.9804335874, where P and Q denote actual positives and negatives. This displays as 0.98 under both rounding and truncation. Simultaneously reversing both label orders leaves the statistic unchanged.

What if the errors were assigned to the wrong class? Write E = FN + FP and m = min(P,Q). Then

```text
TSS = 1 − FN/P − FP/Q ≥ 1 − E/m.
```

Even admitting **both** ties, 99.02% means accuracy in [99.015, 99.025] percent. This permits 2,925 through 2,955 errors. The smallest possible TSS is 1 − 2955/149773 ≈ 0.980270, attained by putting every error in the negative class. Even the most generous upper rounding endpoint for 0.97 is 0.975. Under truncation, 99.02% permits 2,911 through 2,940 errors. The lower bound rises to 0.980370…, still above the open upper endpoint of 0.98.

**Synthetic control.** Keep 300,000 curves but change the class balance. With 98,000 positive examples, 2,940 missed transits and no false positives, accuracy is exactly 99.02% and TSS exactly 0.97. For nearest rounding with either tie allowed, the inequality requires m ≤ 2955/0.025 = 118200, at most 39.4% of the sample. An unspecified "roughly half" alone would not justify using the exact Figure 9 bound.

This is a check of two displayed numbers. Different thresholds, weights, averaging across runs or intermediate rounding would require separate evidence. We cannot diagnose the cause, recover the ROC area or loss from a single table, or infer performance on real stars. This open worked example has no automatic L5 score.

## [One more positive. A different verdict?](https://ephemeral6.github.io/OpenSciLang/metrics.html?lang=en#one-sample)

An [independent replication by @Monkeypox966](https://github.com/Ephemeral6/OpenSciLang/pull/246) identified the sharp maximum size of the smaller class under each display rule. Try the synthetic challenge before reading on. Both samples have 300,000 examples.

| Rule for both scores | Allowed errors | TSS interval | Largest feasible smaller class |
| --- | ---: | --- | ---: |
| Nearest, either tie | 2,925–2,955 | [0.965, 0.975] | [118,200](https://ephemeral6.github.io/OpenSciLang/metrics.html?lang=en#m1/nearest/2955/2955/118200) |
| Half up | 2,926–2,955 | [0.965, 0.975) | [118,199](https://ephemeral6.github.io/OpenSciLang/metrics.html?lang=en#m1/half-up/2955/2955/118199) |
| Half even | 2,925–2,955 | (0.965, 0.975) | [118,199](https://ephemeral6.github.io/OpenSciLang/metrics.html?lang=en#m1/half-even/2955/2955/118199) |
| Truncate | 2,911–2,940 | [0.97, 0.98) | [146,999](https://ephemeral6.github.io/OpenSciLang/metrics.html?lang=en#m1/truncate/2940/2940/146999) |

At each linked maximum, placing every error in the smaller class attains the lower bound. Increase its size by one and the lower bound excludes **every** allocation. This proves the maximum only. Truncation gives an especially close pair. Compare 144059/146999 with [144060/147000](https://ephemeral6.github.io/OpenSciLang/metrics.html?lang=en#m1/truncate/2940/2940/147000). Both display 0.980000 at six decimal places. Truncate the exact fractions to get 0.97 and 0.98 respectively.

Replay links store the rule, error count, false negatives and number of positives. Each link is editable. The calculator recomputes everything, including whether the counts match Figure 9. The JSON download contains only the counts and target strings. Pass the same `--round` setting to reproduce a check.

## Replay without dependencies

From a checkout with Python 3.11+, or substitute `python openscilang.pyz` using the [standalone download](https://github.com/Ephemeral6/OpenSciLang/releases/latest/download/openscilang.pyz).

```sh
python -m openscilang audit --demo --json
python -m openscilang audit --demo --round truncate
python -m openscilang audit audits/transit-metrics/control.json
```

The [input contract](../../skills/openscilang/references/audit.md) explains precision and tie conventions. [Figure data](figure9.json) · [Independent small-table tests](../../tests/test_audit.py) · [Implementation](../../openscilang/audit.py)

## Why a continuous interval can lie

For 49 positives and 51 negatives, 99.00% accuracy forces one error. The two TSS values are 48/49 and 50/51. Although 0.9800 lies between them, neither rounds to it. A report with two places, 0.98, fits both.

The checker also handles large integer tables without enumerating counts. Let M be the larger class, d = M − m and x the number of errors in the smaller class. Scale the target TSS interval to an integer interval [L,U] for R, respecting open endpoints.

```text
R = mM(1 − TSS) = mE + dx
max(0, E − M) ≤ x ≤ min(m, E)
max(mE, ME − dM) ≤ R ≤ min(ME, mE + dm)
```

Intersect the accuracy-derived E interval with the conditions that the last interval overlaps [L,U]. When d = 0, R is fixed by E. Otherwise the legal R values at fixed E form a progression with step d. Its endpoints already lie on the progression. Given overlap, the target contains a legal value exactly when it contains a value congruent to mE modulo d. If the target overhangs either end, it already contains a legal endpoint.

For each E the count of unrestricted progression terms inside the target is

```text
floor((U − mE)/d) − floor((L − 1 − mE)/d).
```

Only positivity matters. A Euclidean floor sum evaluates each sum over a prefix of E in logarithmically many integer steps. Binary search finds a feasible E, then choose the first legal x satisfying the lower bound. Each returned table is a hypothetical witness. When no table exists, the result remains conditional on the stated assumptions.
