# Two identities that summaries miss · 从汇总值看不出的两条恒等式

Run the same AnTT check on [annular interpolation](../annular/Lib.antt) and
[beam compliance](../beam/Lib.antt). Each has a paired error that leaves a
simple check intact. The controls change the statement, keeping its proof.

两个例子共用同一个检查入口。负对照只改命题，保留原证明。只看共线插点或零宽加载，错误版本仍可能通过。

## Reproduce · 独立复验

Use an isolated x86-64 Linux host. Review the [pinned build instructions](../../kernel/README.md#reproduce-on-linux)
and [checker](check.py) first. From the repository root, with the pinned
Rattle checkout at `../rattle` and a **new** output directory, run

```sh
python3 -IB audits/identities/check.py ../rattle ../identity-reports
```

The executable used here is `rattle/build/cargo/release/antt` inside the
Rattle checkout. The official bootstrap builds it in Stage 0. The script
never starts that build. It runs `antt report --no-cache src/Lib.antt` in
four temporary projects and saves the four JSON reports. Inspect the
compiler and UTF-8 source digests, declarations and `trust` fields.
Absolute paths in the raw reports may identify a local machine. Review
them before sharing.

在隔离的 Linux 环境中先审查上游构建步骤和本目录脚本。脚本只调用已构建的 AnTT。
四个临时项目使用同一版上游标准库、自然数扩展和求解器。输出目录必须是新目录。
程序拒绝未检查的依赖、缓存复用、证明空洞或意外公理。错误版本必须在指定声明处因
环多项式的正规形不同而被拒绝，语法错误和资源不足不算。原始报告含本地路径，公开前请审阅。

## Area mean · 截面均速

For the linear interpolant in [#556](https://github.com/Ephemeral6/OpenSciLang/pull/556),
let N be six times the radial integral of r u(r) on a segment. The scaling
comes from [Eq. (16)](https://www.mdpi.com/1996-1073/14/5/1410) and our
interpolation choice. Inserting (y,v) between (x,u) and (z,w) changes N by

```text
(x + y + z) × [(z − x)v − (z − y)u − (y − x)w].
```

Removing y from the first factor still gives zero on a straight line.
At (0,5), (1,−3), (4,0) the true change is −135 and the control gives −108.
AnTT rejects `refinement`. The two lemmas depending on it are skipped.
The positive proof of the converse takes cancellation by x+y+z explicitly.
For nonnegative, strictly increasing integer radii this factor is positive.

原函数一项核对清除插值分母后的多项式。上下界两项把差额分解为端点余量的加权和。
对有序实数，另用半径有序、端点权重非负及速度绝对值上界，才能推出不等式。
一般交换环上不能随意约去非零因子，故必要性命题显式要求消去条件。
这里没有机证连续积分、数组循环或机器字长安全。

## Beam loads · 微梁加载

For the geometry of [#168](https://github.com/Ephemeral6/OpenSciLang/pull/168)
and [Eqs. (3), (8)–(10)](https://doi.org/10.3390/ma17184636), the formulas
use 384 times the geometric coefficient in w = FC/(EI). The four-point
midspan and edge coefficients differ, after scaling, by 12p²(L−p), where
p is the centered contact width and L is the span. Replacing L−p by L
still agrees at p = 0. At L = 6 and p = 2 it gives 288 instead of 192.
AnTT rejects `four_edge_gap`.

四点加载的跨中与加载点处读数对应不同系数。证明包含三种加载下的归一化、系数差、
两种接触宽度的交叉乘积和共同尺度消去。由差的符号推断排序还须限定 0 < p < L。
交叉相乘的等式只有在分母非零时才能解释成比值。原始读数和真实接触条件仍需实验核实。

## Scope of the local check · 本次核验范围

The pinned revision was `3237c1496bb7566637d2bacf51c67d8c984d4e56`.
The local AnTT SHA-256 was
`1750755b9261fc9973e26235d9d8fd9698297931956fc7dfdb14bc0e5daa8f72`.
The checker prints hashes for comparison. It does not authenticate an executable.

| Module | Original declarations checked | Rejected control | Original SHA-256 (LF) |
| --- | ---: | --- | --- |
| annular | 9 | refinement | `08d48b883e28f5681b068cc1a9a03b07ddefcefbc4c1c90c97e1197b22988626` |
| beam | 14 | four_edge_gap | `5dbf66e4c3dca79b1ab5540a16fedef71cc154ee58b2c215fc4a24616d393b08` |

Counts include definitions. Both reports used the trusted `nat` extension,
with no additional axioms, holes or reused declarations. These are algebraic
checks in a commutative ring. They do not validate a Python or Rattle
implementation or certify either physical model.

统计包括辅助定义。两份原始报告均依赖原生自然数运算，未额外引入公理。
此处只核验交换环恒等式，不改变已有科学内核的审核状态。
