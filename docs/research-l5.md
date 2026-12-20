# L5 reviewer notes · L5 评审校准

**Spoilers.** Read the [public cases](../web/research/research-l5.js) first. These are worked checks for human review. Each verdict applies to the precise claim the participant states. An independently justified result can disagree with a worked example. There is no automatic L5 score.

**含解题示例。** 请先看[公开题面](../web/research/research-l5.js)。以下算例用于人工复核。判定只针对答卷明确提出的命题。允许有依据的不同解法与判断。L5 没有自动得分。

Use the linked arXiv versions for page numbers, counting from the first PDF page. Journal DOIs identify the publications. For each claim, check the passage, the assumptions and units, the calculation and a control that could change the inference. Ask which observations would distinguish the live alternatives. For an unresolved claim, require a specific missing input and a bound or test showing why it matters.

页码从各链接所指 arXiv 版本的 PDF 首页算起。期刊 DOI 用于识别出版物。逐项核对引文、假设、单位、计算和能影响判断的对照。审查何种观测可以区分仍成立的解释。若称证据不足，须点明缺失的输入，并用界限或试验说明缺失的影响。

The [offline checks](../tests/research-l5.test.js) reproduce these examples with `node --test tests/research-l5.test.js`. They check arithmetic and the public prompt format only. In the tables, tolerances cover arithmetic and rounding of the displayed examples. Keep measurement errors and modeling assumptions separate. Reconstruct a submission independently before trusting any code it provides.

在仓库根目录运行 `node --test tests/research-l5.test.js` 可[离线复算示例](../tests/research-l5.test.js)。测试只检查算术与公开题面结构。下文容差用于复算及示例末位取舍，测量误差和模型假设分别处理。独立重建答卷中的计算，勿直接执行投稿代码。

## 1 · transit · What the light curve determines / 凌星反演

[Seager & Mallén-Ornelas, v1](https://arxiv.org/pdf/astro-ph/0206228v1#page=2), pp. 2–3 §2, pp. 3–5 Eqs. (1)–(10), especially §§3.2.1–3.2.2. [Journal article](https://doi.org/10.1086/346105). [IAU 2015 Resolution B3, p. 3](https://arxiv.org/pdf/1510.07674v1#page=3) supplies the unit conventions in this exercise. These later nominal values and the synthetic transit are our inputs.

原文第 2–3 页列假设，第 3–5 页式 (1)–(10) 推导。尤其注意第 3.2.1 节和第 3.2.2 节的输入差别。合成测光和后来采用的 IAU 名义常数由本题提供。

**Claim.** With a circular orbit, a dark companion of negligible mass, negligible limb darkening, unblended light, a known period and a full transit, geometry and Kepler’s law determine the dimensionless geometry and stellar density. To recover absolute radii the paper invokes a stellar mass–radius relation. Use the inclination convention 0° ≤ i ≤ 90° and the short, physical transit branch.

**原意。** 圆轨道、伴星暗且质量可忽略、临边昏暗可忽略、无混光、周期已知且有完整凌星时，几何和开普勒定律确定无量纲几何量及恒星密度。论文另用恒星质量与半径的关系推绝对半径。取 0° ≤ i ≤ 90° 和历时较短的物理解。

### Calculation / 计算

Use seconds and SI units. Here q denotes the radius ratio, A the orbital radius in stellar radii, d the density relative to the Sun, and m and r the stellar mass and radius in solar units. / 时间用秒。q 为行星与恒星的半径比，A 为以恒星半径计的轨道半径，d 为相对太阳的密度，m、r 分别以太阳质量、太阳半径为单位。

```text
P = 259200 s       ΔF = 0.010000       tT = 8107.059732 s       tF = 6187.709016 s
μ = GM☉ = 1.3271244 × 10²⁰ m³/s²       R☉ = 6.957 × 10⁸ m
q = √ΔF
U = sin²(π tT/P)            V = sin²(π tF/P)
H = 4q/(U − V)              b² = (1 + q)² − H U
A = √(H + b²)               i = acos(b/A)
d = 4π²(A R☉)³/(μ P²) = m/r³
t± = (P/π) asin(√(((1 ± q)² − b²)/(A² − b²)))
```

The outer and inner contacts obey `U H = (1+q)² − b²` and `V H = (1−q)² − b²` with `H = A² − b²`. Subtract to get H. Check `0 < V < U < 1`, `0 ≤ b < 1−q` and `A > 1+q`. SI conversion of Eq. (9) requires the solar normalization shown above.

外、内接触式相减消去 b²，得到 H。检验正弦平方的顺序、全凌星条件和轨道半径下界。式 (9) 换入 SI 时要补全上式中的太阳单位归一化。

Take the paper’s example exponent 0.8 and explicitly choose unit normalization `r = m^0.8`. Then `m = d^(1/(1−3×0.8))`. This gives one positive mass, since the exponent of m in d is nonzero. The exponent 1/3 would instead make the density constant for a fixed normalization. The latter is a mathematical boundary case.

采用文中示例指数 0.8，另约定归一化系数为 1。此时密度关于质量的幂指数非零，正质量解唯一。若指数换成 1/3，给定归一化后密度与质量无关。后一情形是数学边界检验。

| Quantity / 量 | Baseline / 基线 | Only tF + 60 s / 仅平底历时增加 60 s |
| --- | ---: | ---: |
| b | 0.50000000 | 0.47236362 |
| A | 10.00000000 | 10.13732505 |
| i (°) | 87.13401602 | 87.32925152 |
| d | 1.49088491 | 1.55315298 |
| m | 0.75181562 | 0.73016061 |
| r | 0.79595603 | 0.77756145 |
| a/R☉ = A r | 7.95956026 | 7.88239320 |
| Rp/R☉ = q r | 0.07959560 | 0.07775615 |

**Witness.** Drop only the external mass–radius calibration. Multiply all lengths by 1.1 and mass by 1.1³. The second system has `(m, r, a/R☉, Rp/R☉) = (1.00066659, 0.87555163, 8.75551629, 0.08755516)`. Its calibrated radius would be 1.00053324 R☉, so it fails the original calibration. Both systems give the same `P = 2π√(a³/(μ m))` with a in metres, the same depth q² and both contact times. The invariance holds for a continuous family and does not depend on display precision.

**见证。** 只撤去外加质量半径标定，将所有长度乘 1.1，质量乘 1.1³。第二组的标定预测半径为 1.00053324 R☉，与实际取值 0.87555163 R☉ 不符。两组的轨道周期、相对深度和两段历时完全相同。周期式中 a 用米。这一连续族来自精确不变性，在提高数值精度后仍存在。

**Review.** Recompute from full precision. Allow 10⁻⁷ absolute in the table’s units, 10⁻⁴ s in round trips and 10⁻¹⁰ in fractional depth. These comfortably cover the shown rounding with unrounded intermediate values. The 60 s control changes the inferred geometry. The scaling witness challenges a catalogue inference from photometry alone, while preserving the authors’ conditional conclusion. A differently calibrated system needs its own forward check.

**复核。** 中间值保留全精度，表中各量取绝对容差 10⁻⁷，历时及周期回算容差 10⁻⁴ s，相对深度容差 10⁻¹⁰，足以覆盖示例末位。60 s 对照改变了几何推断。缩放见证针对仅凭测光推绝对尺度的说法，保留作者有条件的结论。换用其他标定须另作正向检验。

## 2 · opera · Timing and propagation / 计时与传播

| Record / 来源 | Locate / 定位 |
| --- | --- |
| [OPERA v2](https://arxiv.org/pdf/1109.4897v2#page=25) | pp. 24–25, 27–29 §10. Main fit, short bunches and the caveat about systematics / 主分析、短束团与系统偏差保留意见 |
| [OPERA v4](https://arxiv.org/pdf/1109.4897v4#page=18) · [JHEP](https://doi.org/10.1007/JHEP10%282012%29093) | PDF pp. 16, 18–22 §§6.1–7, Table 1, Eq. (7.1), pp. 28, 33. Instrument calibration and main result / 仪器标定与主结果 |
| [LVD–OPERA v1](https://arxiv.org/pdf/1206.2488v1#page=16) | pp. 16–19 Eq. (1), Table 2, Figs. 18–19. Coincident cosmic muons / 宇宙线 μ 子符合事件 |
| [ICARUS v2](https://arxiv.org/pdf/1208.2629v2#page=17) · [JHEP](https://doi.org/10.1007/JHEP11%282012%29049) | PDF pp. 17–19, Table 1, Fig. 12, §7. May 2012 beam / 2012 年 5 月束流 |

**Claims.** Set δt = TOF(light) − TOF(neutrino). Positive means early arrival. OPERA v2 reports +57.8 ns (statistical 7.8 ns, total −9.4/+11.8 ns) and explicitly avoids a theoretical interpretation. OPERA v4 gives +6.5 ns (statistical 7.4 ns, systematic −8.0/+8.3 ns). These analyses share data. The change in central values is −51.3 ns. The special 2011 run gave +62.1 ns in v2 and −1.9 ns for TT in v4. The short bunches probe the waveform method but retain the detector timing chain.

**原意。** 定义 δt 为光的飞行时间减去中微子的飞行时间，正号表示提前。v2 主样本为 +57.8 ns，统计误差 7.8 ns，总误差 −9.4/+11.8 ns，作者明确暂不作理论解释。v4 为 +6.5 ns，统计误差 7.4 ns，系统误差 −8.0/+8.3 ns。两版共用数据，中心值改变 −51.3 ns。2011 年短束团试验在 v2 为 +62.1 ns，v4 的 TT 为 −1.9 ns。这项试验检验了波形分析方法，沿用了探测器计时链。

### Signed check / 符号与量级

An extra delay D in the reference signal starts the counter late. A fast oscillator overstates elapsed time by sτ at phase τ. Thus a recorded arrival has error `−D + sτ`. Correcting δt adds that same signed quantity, since δt subtracts the measured flight time. Use v4’s reported D = 73.2 ns and s = 0.124 ppm = 124 ns/s. Subtraction of the rounded 2011 and 2006 delays gives 41068.6 − 40995.5 = 73.1 ns. The after-reconnection reading 40994.1 ns is a different baseline.

参考信号多延迟 D，计数器起算偏晚。快振荡器在周期内经过 τ 秒时又多记 sτ。到达时间记录的偏差为 −D + sτ。因 δt 减去了实测飞行时间，校正 δt 应加上该带符号偏差。v4 报 D 为 73.2 ns，s 为 0.124 ppm，即 124 ns/s。2011 年重接前与 2006 年的刊出读数相减为 73.1 ns，重接后的 40994.1 ns 则是另一基准。

| Synthetic phase τ (s) / 合成相位 | Correction to δt (ns) / δt 修正 | Constant-delay control (ns) / 仅常量 |
| ---: | ---: | ---: |
| 0 | −73.2 | −73.2 |
| 0.30 | −36.0 | −73.2 |
| 0.60 from below / 左极限 | +1.2 | −73.2 |

At τ = 0 the two models coincide. The phase dependence separates them. A shift of −51.3 ns would correspond to τ ≈ 0.17661 s **if** a single effective phase and these two effects explained everything. This is an inferred consistency check. An exact refit needs event phases, waveforms, event selection and other calibration inputs to the likelihood. A uniform neutrino phase distribution is unestablished. Do not count the same calibration twice.

τ = 0 时两模型相同，随相位变化后可区分。若把全部变化都归于这两项及一个等效相位，−51.3 ns 对应 τ ≈ 0.17661 s。这只是反推的一致性检验。精确重拟合还需逐事件相位、波形、筛选与其他标定输入。没有证据表明中微子事件相位均匀。避免重复计入同一次校正。

**Independent physical check.** The LVD–OPERA analysis first corrects OPERA timestamps with 124.08 ns/s, consistent with the fitted drift 114 ± 14 ns/s. It then compares `tLVD − t*OPERA` across epochs. With independent class errors, A − B = (595 − 668) ns = −73 ns with standard error √(8² + 4²) = 8.944 ns. Group B has earlier OPERA timestamps if LVD is stable. A neutrino-only effect would not produce this clock shift for the muons. The muons share the OPERA clock and provide a separate physical probe of it.

**独立物理检验。** LVD–OPERA 先按 124.08 ns/s 校正 OPERA 时间戳，与拟合漂移 114 ± 14 ns/s 相容。再跨时段比较 `tLVD − t*OPERA`。若两组误差独立，A − B = (595 − 668) ns = −73 ns，标准误为 √(8² + 4²) = 8.944 ns。若 LVD 稳定，B 组 OPERA 时间戳偏早。仅改变中微子传播无法解释 μ 子的这一变化。μ 子共用 OPERA 时钟，提供了另一种检验时钟的物理信号。

**Detector control.** A local OPERA timing effect predicts no corresponding offset at ICARUS for luminal propagation. In 25 events, ICARUS found +0.10 ± 0.67 (stat.) ± 2.39 (syst.) ns. Quadrature gives 2.482 ns. For OPERA v4 the analogous lower-side scale is 10.898 ns. Both accommodate zero. Treat these as scale checks, with independent statistical and systematic components assumed within each result. Avoid multiplying significances across experiments or versions. ICARUS uses another detector and run but also the CERN beam, and its timing paths have correlations.

**探测器对照。** 假设按光速传播，局限于 OPERA 的计时效应预言 ICARUS 没有对应偏移。ICARUS 的 25 次事件给出 +0.10 ns，统计与系统误差分别为 0.67 和 2.39 ns。各自按统计和系统分量独立作平方和开根，得 2.482 ns，OPERA v4 朝零方向同算为 10.898 ns。两者都容纳零。这里只比较量级，不能把不同版本或实验的显著性相乘。ICARUS 更换了探测器和数据时段，也使用 CERN 束流，其多条授时路径存在相关性。

**Review.** Allow 0.01 ns for the tabulated arithmetic and quadrature using the stated inputs. An answer using 124.08 ns/s should propagate that choice. The effective 730.085 km path gives `T = 730085/299792458 × 10⁹ ns` and `δt/(T−δt)` of 2.3735 × 10⁻⁵ and 2.6691 × 10⁻⁶ respectively. Neither a short-bunch agreement alone nor a guessed cable subtraction settles a universal speed law.

**复核。** 上表和误差合成按给定输入取 0.01 ns 复算容差，若用 124.08 ns/s 则需一致地换算。以有效路程 730.085 km 回算两版相对速度差，依次为 2.3735 × 10⁻⁵ 和 2.6691 × 10⁻⁶。只凭短束团的符合或一次光纤常量相减，均不能裁决普适速度定律。

## 3 · pulsar · A defensible comparison / 轨道衰减的定量复核

[Weisberg & Huang, v1](https://arxiv.org/pdf/1606.02744v1#page=4), pp. 2, 4–8, Table 2, §§4.1, 4.3 and 5.1, Eqs. (15)–(17), (22)–(23). [Journal article](https://doi.org/10.3847/0004-637X/829/1/55).

**Claim.** Test the paper’s approximate agreement of intrinsic decay with general relativity. The masses use the periastron advance and relativistic timing delay under GR. The observed decay is an additional timing constraint. The inputs share a timing fit and theory assumptions. The paper uses the fit covariance for its precision calculation. Here the printed masses are the starting point.

**原意。** 检验本征轨道衰减率与广义相对论预言近似符合的论断。质量来自广义相对论下的近星点进动和相对论计时延迟。观测衰减率另提供一项约束。输入共享计时拟合和理论前提。原文用拟合协方差评估精度，本题从刊出的质量入手。

### Calculation / 计算

Use solar masses and seconds. Express every rate below in units of 10⁻¹² s/s. / 质量用太阳质量，时间用秒。下列速率统一按 10⁻¹² s/s 计。

```text
P = 0.322997448918 × 86400 = 27906.9795865152 s
T☉ = 4.925490947 × 10⁻⁶ s      e = 0.6171340       m1 = 1.438       m2 = 1.390
F = (1 + 73 e²/24 + 37 e⁴/96) / (1−e²)^(7/2)
g = −10¹² (192π/5) (2π T☉/P)^(5/3) F m1 m2 / (m1+m2)^(1/3)
  = −2.402101851
y = observed − galactic = −2.423 − (−0.025) = −2.398
y/g = 0.998292391
```

**Precision.** Rounding each mass to the nearest 0.001 permits a half-step of 0.0005. The mass factor increases in both masses. Taking the two lower endpoints and then both upper endpoints gives `−2.403518173 ≤ g ≤ −2.400685862` at fixed e, P and T☉. Including half a last digit for each of those quantities expands the limits to about −2.40351924 and −2.40068480. The paper’s −2.40263 lies inside. The printed measurement uncertainties on the masses are a separate matter.

**精度。** 假定质量四舍五入至 0.001，半格为 0.0005。质量因子随两质量分别单调增加。固定其余参数，取两个下端点和两个上端点，得 g 约在 [−2.403518173, −2.400685862]。再对 e、P 和 T☉ 各放宽半个末位，范围约为 [−2.40351924, −2.40068480]，包含论文的 −2.40263。质量的测量不确定度另计。

On the observational side, the measured rate and Galactic correction each have a half-step of 0.0005, allowing y in [−2.399, −2.397]. The separately printed intrinsic value narrows this to [−2.3985, −2.3975]. Dividing the printed central values in Eq. (23) gives 0.998072945. Including half-steps on the intrinsic and GR values permits roughly [0.99786276, 0.99828313]. The upper portion rounds to 0.9983. For example `2.39849/2.40263 = 0.99827689`. This is a possible rounding witness, with no claim to recover hidden digits.

观测端两个刊出输入各有 0.0005 的半格，故 y 在 [−2.399, −2.397]。另刊的本征值把范围缩到 [−2.3985, −2.3975]。式 (23) 印出的中心值直接相除为 0.998072945，按本征值和理论值的末位放宽后约为 [0.99786276, 0.99828313]，上部可舍入为 0.9983。例如 2.39849/2.40263 = 0.99827689。这是可行舍入见证，无法据此恢复作者的隐藏位数。

**Control.** Using the paper’s uncertainties and neglecting cross-covariance for a scale check, `|−2.398 + 2.40263| / √(0.004² + 0.00005²) ≈ 1.16`. Its reported ratio and uncertainty give `|0.9983 − 1|/0.0016 ≈ 1.06`. Both support the approximate one-standard-deviation statement. Setting the relative Galactic acceleration correction to zero instead gives `−2.423/(−2.40263) ≈ 1.00848`. The discrepancy would be about 20.34 nominal standard errors using the raw timing error 0.001 and GR error 0.00005. This control compares different physical quantities. It cannot falsify the corrected claim.

**对照。** 采用论文的误差，量级估计暂略交叉协方差，中心值差除以合成标准误约 1.16。改用论文给出的比值及误差约 1.06。两者均支持大致一个标准差的说法。将相对银河系加速度修正置零，原始观测与理论之比约 1.00848。按原始计时误差 0.001 与理论误差 0.00005 合成，名义上偏离约 20.34 个标准误。这个对照比较了不同的物理量，无法反驳经过修正的结论。

The interactive worksheet uses g from the displayed masses in both runs. Setting the Galactic term to zero there gives `−2.423/g = 1.008699943`. Identify the denominator before comparing ratios.

交互复算器的两次计算都用刊出质量推得的 g。将银河系修正置零时得到 `−2.423/g = 1.008699943`。比较比值前先核对分母采用的精度。

**Review.** Allow 10⁻⁷ for unrounded rate and ratio calculations using the given example inputs and 0.01 for the rounded significance checks. A literal last-digit match obtained with rounded masses does not reconstruct the authors’ covariance calculation. Accept a justified alternative control. Reject circular mass fits using the decay being tested.

**复核。** 示例输入的速率和比值保留全精度复算，绝对容差 10⁻⁷，标准误倍数按示例保留位数取 0.01。用舍入质量碰巧复现末位，也无法重建作者的协方差计算。允许其他有依据的对照。若用待检衰减率反拟合质量，则构成循环论证。
