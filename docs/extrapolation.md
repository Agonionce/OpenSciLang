# Can a perfect match inside a range settle what happens beyond it?

[Research task](https://ephemeral6.github.io/OpenSciLang/explorer.html?lang=en#task-elastic-2549eed17857) · [Original counterexample by UknownPerson](https://github.com/Ephemeral6/OpenSciLang/pull/85) · [中文](#中文)

Two curves can agree throughout the stated test interval, remain positive and strictly decreasing, and still differ by **5 GPa** at 20% pre-strain. That difference measures disagreement between predictions. The actual modulus at 20% is unknown here.

## Which interval?

[Naofal, Naeini and Mazdak (2019), §2](https://www.mdpi.com/2075-4701/9/9/1005) lists twelve nominal levels from 0.5% to 10%. [Figure 4](https://mdpi-res.com/metals/metals-09-01005/article_deploy/html/images/metals-09-01005-g004-550.jpg) also shows markers to the right of 0.10. Its grey curve appears to turn upward, whereas the exponential reconstructed from Eq. (1) and Table 1 decreases everywhere. The paper alone does not resolve how the plotted coordinates relate to the nominal levels. We would need the original fit inputs and plotting procedure to reconcile them.

## Try a stricter test

Let `x` denote pre-strain as a fraction. The reconstructed chord modulus in GPa is `E(x) = 149 + 53 exp(−68.39x)`. Keep it unchanged through a chosen boundary `b`. Beyond that, subtract a continuously differentiable correction using `s = max(0, (x − b)/(0.20 − b))`.

```text
E_alt(x) = E(x) − 10 s² / (1 + s²)
```

| Boundary b | Difference at 10% | At 11% | At 15% | At 20% |
| --- | ---: | ---: | ---: | ---: |
| 10%, the submitted construction | 0 | ≈ 0.099 GPa | 2 GPa | 5 GPa |
| 12.5%, the full horizontal axis of Fig. 4 | 0 | 0 | 1 GPa | 5 GPa |

The second row is a separate check. It guarantees agreement **between the two functions** throughout the plotted horizontal range, regardless of where the sample points lie. Both functions would therefore yield the same residuals against any observations in that range, even if neither function fit those observations well.

The correction and its first derivative vanish at the boundary. For positive `s` its derivative with respect to `s` is `20s/(1+s²)²`, so the corrected function remains strictly decreasing. The correction stays below 10 GPa, leaving the modulus above 139 GPa. The alternative lies outside the original fixed exponential family. These examples test uniqueness under the stated shape constraints. They supply no new measurements or springback predictions.

## 中文

[研究任务](https://ephemeral6.github.io/OpenSciLang/zh/explorer.html#task-elastic-2549eed17857) · [社区投稿 #85](../contributions/elastic-2549eed17857/roll-forming-fit-boundary.json)

[论文第 2 节](https://www.mdpi.com/2075-4701/9/9/1005)列出 12 级名义预应变，范围为 0.5% 至 10%。[图 4](https://mdpi-res.com/metals/metals-09-01005/article_deploy/html/images/metals-09-01005-g004-550.jpg) 在 10% 右侧仍有标记，灰色曲线末端还出现了回升。按式 (1) 和表 1 重建的弦模量却一直下降。仅凭图文无法确定原始拟合坐标和绘图方法。

投稿把分界点取为 10%。两条函数在此之前逐点相同，到了 11% 已相差约 0.099 GPa。为覆盖图 4 的整个横轴，这里另算了一组，把分界点移到 12.5%。按上式代入，15% 处的差变成 1 GPa，20% 处仍相差 5 GPa。

修正量及其一阶导数在分界点都为零。过了分界点，修正量递增且小于 10 GPa。两条函数均为正、严格递减且一阶连续可微。即使它们在图示范围内对同一批观测给出完全相同的残差，也不能靠这些约束唯一确定域外预测。这个结论允许改变函数形式，不涉及固定指数模型的求值、实际材料误差或回弹角。
