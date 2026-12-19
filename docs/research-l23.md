# Levels 2 and 3 · Worked certificates / 第二、三级解答与证书

**Spoilers / 含完整答案** · [Try the questions first / 先做题](../research.html)

These are constructed mathematical experiments. The browser checks integer certificates for the stated models. A reviewer still needs to read the proof, check units and ask which assumptions each conclusion uses. Run the independent examples with `node --test tests/research-l23.test.js`.

四题都是人为设定的数学实验。浏览器只核验题设模型下的整数证书。人工评阅还须检查推导、单位和结论所依赖的前提。上述命令可从仓库根目录运行复核测试。

## L2 · pulse-lock · 双轴平台

### English

Let X and Y be the achieved displacements in nm. Inverting the two linear equations gives

    1826a = 31X + 29Y
    1826b = 17X − 43Y

The setting (218431,162431) gives loss 286. To find **every** setting at or below that loss, write X=14102889+dx and Y=−1321964+dy. The residuals must be integers with −143≤dx≤143 and −95≤dy≤95. No point outside the rectangle can improve the bound. Retain rows only if both numerators are divisible by 1826, both counts belong to the domain and a+2b has remainder 3 modulo 11. The table below is exhaustive. The test file checks all 287×191 residual pairs directly. The browser uses the inverse image of a larger feasible rectangle in motor coordinates.

Zero loss is impossible. Two settings attain 204. The first uses 380855 pulses in all, one fewer than the second. The remaining setting proves that 286 is the next attainable loss.

### 中文

将两个位移方程反解得到上面的两个等式。取脉冲对 (218431,162431) 可达损失 286。任何不超过它的设置都要满足整数残差 −143≤dx≤143、−95≤dy≤95。代入 X=14102889+dx、Y=−1321964+dy。两个分子必须均被 1826 整除，商须在脉冲范围内，且 a+2b 除以 11 余 3。测试逐一核对矩形中 287×191 个残差对。浏览器从两个不同损失的可行设置出发，将覆盖它们的残差矩形反推到电机坐标系，再检查所有可能的脉冲对。

下表列出损失不超过 286 的全部设置。无法精确对准。最小损失 204 有两组解，第一组共 380855 个脉冲，比第二组少一个。余下一组的 286 就是严格次小值。

| a | b | dx (nm) | dy (nm) | L |
|---:|---:|---:|---:|---:|
| 218428 | 162427 | −102 | 3 | 204 |
| 218430 | 162426 | −45 | 68 | 204 |
| 218431 | 162431 | 143 | −70 | 286 |

```json
{"drive":[218428,162427],"residual":[-102,3],"scores":[204,2,286],"runner":[218431,162431]}
```

## L2 · adc-window · 传感器外推

### English

The display 10 is even and admits both ties. The odd display 21 admits neither. The observations require

    9.5 ≤ 2g+b ≤ 10.5
    20.5 < 6g+b < 21.5

Since b≤4, y(30)=5(6g+b)−4b > 5·20.5−16 = 86.5. Fixing b=4 and taking 11/4<g≤57/20 respects both observations and sweeps the entire raw interval (86.5,89.5]. The upper bound also follows directly from the gain and offset caps. At the excluded lower endpoint the instrument would display 86. The included upper endpoint is the only way to display 90. Every intermediate code from 87 through 89 is realized by setting the raw response to that integer. The gains 83/30 and 57/20 give 87 and 89.5 raw counts respectively when b=4.

### 中文

显示 10 为偶数，两个半整数端点都可取。显示 21 为奇数，两端都不能取，所以有上面的两条不等式。因 b≤4，y(30)=5(6g+b)−4b 严格大于 86.5。固定 b=4，让 11/4<g≤57/20 即可同时满足两次观测，且恰好扫过 (86.5,89.5]。增益和偏置的上限也直接给出上界 89.5。

86.5 若能取到会舍入至 86，但此端点不可达。仅在可取的上端点 89.5 才能显示 90。区间内部的 87、88、89 可直接作为原始读数，无缺码。令 b=4，增益分别取 83/30 和 57/20，原始读数分别为 87 和 89.5。

```json
{"lower":[173,2,0],"upper":[179,2,1],"codes":[87,90],"first":[83,30,4,1],"last":[57,20,4,1]}
```

## L3 · mixed-samples · 混合抽样

### English

Use the unnormalized numerators P·x=7886 and Q·x=5620. Although both measured rates exceed 1/2, their mixtures differ from the equal-stratum target. Write S for the sum of the four counts.

    2P+3Q = (17,10,17,17)
    17S = 32632 + 7x₂

Integrality forces x₂ ≡ 6 modulo 17. Its allowed extremes are 6 and 992. Therefore 1922≤S≤2328. The first two arrays below attain the two bounds, so the equal-stratum rate can lie on either side of 1/2.

For schedule 2, U=(2,8,13,24), the vector identity −3P+Q+U=4(1,1,1,1) recovers S for every population. For schedule 1 the control populations give the same numerator 25348 and the same original observations, with S=1985 and S=2006. Their difference (78,51,−192,84) is independent of the difference (−348,986,0,−232) between the extremes, as the third coordinates show. The discrepancy persists even with exact rates. Sampling noise is unnecessary.

### 中文

将两次观测还原为分子 P·x=7886、Q·x=5620。两次混合检出率都高于 1/2，但权重与目标总体不同。由上面的向量等式可知 17S=32632+7x₂。因 S 是整数，x₂ 除以 17 余 6，允许的最小值为 6，最大值为 992。于是 1922≤S≤2328。下方前两组数据都符合观测并达到两端，等权检出率可以在 1/2 任一侧。

方案 2 的 U=(2,8,13,24) 满足 −3P+Q+U=4(1,1,1,1)，故对任何总体都能还原 S。若改用方案 1，两组对照会给出相同的分子 25348，且符合原先两次测量，但 S 分别为 1985 和 2006。对照差向量 (78,51,−192,84) 与极值差向量 (−348,986,0,−232) 的第三坐标一非零一为零，二者线性无关。在没有抽样噪声的条件下也会出现这种不可辨识性。

```json
{"low":[423,6,1000,493],"high":[75,992,1000,261],"totals":[1922,2328],"below":[542,159,654,630],"above":[620,210,462,714],"identity":[2,-3,1,1,4]}
```

## L3 · tank-order · 三容器转移

### English

Write u=(3a−2b)/10 and v=(5b−3c)/16 for the two amounts evaluated on the initial state. Every transfer subtracts and adds the same amount, preserving N. A unit moved by L adds 2 to the signal, and R adds 1. Starting from H₀=a+3b+4c, the stale protocol gives H(S)=H₀+2u+v. Fresh R after L moves v+5u/16. Fresh L after R moves u+v/5. Thus

    H(F)−H(S) = 5u/16, H(T)−H(S) = 2v/5
    u=16r,             v=5s
    a=(3N+40u+16v)/15, b=(3N−10u+16v)/10, c=(3N−10u−16v)/6

All four transfer amounts are integers, so r,s are nonnegative integers. The formula for b forces 10 to divide N. The formula for a then requires s≡r modulo 3.

1. F=T requires 5r=2s, hence (r,s)=(2j,5j). A gap of at least 18 forces j≥2. Positivity of c gives N>240j≥480. At N=490 only j=2 works.
2. F=S requires r=0. At N=490 the gap requirement and c>0 restrict s to 9,12,15,18. The corresponding gaps are 18,24,30,36.
3. S=T requires s=0. The remaining choices for r are 6 and 9, giving gaps 30 and 45.

Taking all individual maxima would place all three points on c=5 in the same mass plane. The least possible sacrifice is 6 in the second row. The preparations below realize gaps 20,30,45 at N=490 and have c=5,45,5 with distinct first and third rows. All transitions are feasible as shown in the table. Thus the sharp objective is (490,95). A single signal can identify a pair of plausible protocols without distinguishing them. The other controls discriminate that pair, even though every protocol passes conservation.

### 中文

在初始状态上计算 u=(3a−2b)/10、v=(5b−3c)/16。每次转移一减一加，总量 N 守恒。L 每转移一个单位使信号增加 2，R 则增加 1。设 H₀=a+3b+4c，过期读数方案给出 H(S)=H₀+2u+v。先 L 再用新值做 R，后者实际转移 v+5u/16。先 R 再用新值做 L，后者转移 u+v/5。因此有上述信号差与反解配料公式。

四个转移量都要为整数，所以 u=16r、v=5s，r,s 是非负整数。由 b 的公式知 N 必须是 10 的倍数，再由 a 的公式得 s≡r (mod 3)。

1. F=T 要求 5r=2s，设 (r,s)=(2j,5j)。间隔至少 18 要求 j≥2。由 c>0 得 N>240j≥480，故 N 至少为 490，且在 490 时只能取 j=2。
2. F=S 要求 r=0。N=490 时结合间隔下限和 c>0，s 只可能取 9、12、15、18，间隔依次为 18、24、30、36。
3. S=T 要求 s=0，r 只可能取 6 或 9，对应间隔 30 或 45。

三行各自取最大间隔时，三个配料点都落在固定总量平面内的直线 c=5 上。为了不共线，最小代价是第二行间隔减少 6。下表取 c=5、45、5，第一和第三行不同，三点不共线。所有转移都可实施，间隔依次为 20、30、45，所以两级最优值为 (490,95)。仅凭某次读数吻合无法区分产生该信号的两个方案。其余对照能区分它们，尽管三种方案都满足守恒。

| (a,b,c) | u | v | R after L / 先 L 后 R 的 R | L after R / 先 R 后 L 的 L | F | S | T |
|---|---:|---:|---:|---:|---:|---:|---:|
| (322,163,5) | 64 | 50 | 70 | 74 | 1029 | 1009 | 1029 |
| (178,267,45) | 0 | 75 | 75 | 15 | 1234 | 1234 | 1264 |
| (482,3,5) | 144 | 0 | 45 | 144 | 844 | 799 | 799 |

```json
{"loads":[322,163,5,178,267,45,482,3,5],"readings":[1029,1009,1029,1234,1234,1264,844,799,799],"gaps":[20,30,45],"objective":[490,95]}
```
