# When rounded heat stops diffusing · 热扩散何时停在非零平台

The [heat experiment](../heat-dissipation.html) and its [rounding analysis](https://github.com/Ephemeral6/OpenSciLang/pull/529) compare several update rules. This note accompanies GavinNull's [independent Python replay](../tools/audit_heat_dissipation.py) from [#476](https://github.com/Ephemeral6/OpenSciLang/pull/476). It compares exact rational updates with integer ones, including when an error bound is attained.

在零边界的一维杆上，取扩散数 1/4。每个节点都落在邻域极值之内，且舍入误差不超过半个刻度，总量和平方和仍可能同时增加。下面给出可直接复算的初态和首个受边界影响的时间步。[中文交互实验](../zh/heat-dissipation.html)可逐步比较舍入方式。

## Run from the repository root

~~~sh
python -I -O tools/audit_heat_dissipation.py
python -I -O tools/audit_heat_dissipation.py --json
python -m unittest discover -s tests -p test_heat_dissipation.py
python -O -m unittest discover -s tests -p test_heat_dissipation.py
~~~

The [tests](../tests/test_heat_dissipation.py) compare the integer update with the [existing Python oracle](../kernel/heat/negative_control_heat.py). The source check searches for specific snippets, including the rounded return. It cannot establish execution semantics. This replay neither builds Rattle nor executes a submitted binary.

## A local bound permits global growth

Let (N) count intervals and write all temperatures in integer ticks above the boundary temperature. For `alpha = dt = 1`, `dx = 2`, the exact interior update and its ties-up version are

~~~text
s = u[j−1] + 2 u[j] + u[j+1]
exact = s / 4
rounded = (s + 2) // 4
~~~

The [kernel source](../kernel/heat/src/lib.rt) and [pointwise specification](../kernel/heat/specs/Lib.antt) give the context. Both boundaries stay zero. The sums use interior nodes, with no mesh weighting.

| State | Profile | Sum | Sum of squares |
|---|---|---:|---:|
| Initial | 0, 1, 0, 1, 0 | 2 | 2 |
| Exact first step | 0, ½, ½, ½, 0 | 3/2 | 3/4 |
| Ties up | 0, 1, 1, 1, 0 | 3 | 3 |
| Floor or half to even | 0, 0, 0, 0, 0 | 0 | 0 |

The ties-up row is fixed. Each change from the exact first step is only half a tick and respects the local min/max rule, yet both sums grow by 50%. The exact row has maximum 1/2.

## A family of fixed profiles

Start with `u[j] = j(N−j)`. The second difference is −2, so the numerator above is `4 u[j] − 2` at every interior node. The exact update subtracts 1/2 and ties up returns the original value. For even N, the peak is N²/4. The script checks all 254 even grids from 4 through 510. The last peak is 65,025. At 512 it would be 65,536, outside the unsigned 16-bit domain. The count describes the even-grid sweep only.

## When the accumulated bound is tight

The [multistep bound](../kernel/heat/proofs/Lib.antt) gives an error of at most m/2 ticks after m steps given zero initial error and an increase of at most 1/2 per step. Write N = 2h. Away from the boundary, exact diffusion subtracts 1/2 per step while the integer profile stays fixed. The first correction to that linear drift starts at the two ends after step one and travels at most one grid edge per step.

- For steps k = 1 through h, the exact midpoint is h² − k/2. The error attains k/2.
- At k = h + 1 each end contributes (1/2) × (1/4)ʰ along its shortest path. The midpoint error becomes (h + 1)/2 − 4⁻ʰ.

The replay uses exact fractions for N = 4, 8, 16, 32 and 64. At N = 64 this gives 16 ticks at step 32. The formula extends to 127.5 ticks at step 255 for N = 510.

## A change of tie rule does not guarantee cooling

For N = 8 the initial sum is 84 and the peak is 16.

| Rule | First fixed step | Final sum | Maximum local error in ticks |
|---|---:|---:|---:|
| Ties up | 0 | 84 | 1/2 |
| Floor | 22 | 0 | 3/4 |
| Half to even | 7 | 68 | 1/2 |

Half to even first reduces the sum to 80. The fixed profile is `[0,6,10,12,12,12,10,6,0]`. At odd N every initial entry of this parabola is even, so half to even already leaves it fixed. For example, N = 5 gives `[0,4,6,6,4,0]`. Floor violates the half-tick bound on the N = 8 trajectory.

These are exact statements about the specified discrete update. They do not validate a physical diffusion model or contradict the kernel's pointwise contracts. See the [original interactive contribution](https://github.com/Ephemeral6/OpenSciLang/pull/521) and [integrated analysis](https://github.com/Ephemeral6/OpenSciLang/pull/529). The original work and this review used AI assistance. The examples were checked independently.
