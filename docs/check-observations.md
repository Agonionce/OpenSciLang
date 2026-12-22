# Check observations by label · 按标签核对观测值

## Two nodes, one heat flow · 两个节点共享一股热流

The [shared-edge example](../tools/heat_hopscotch.py) starts at 300 K and 340 K with heat capacities of 2 and 4 J/K. A conductance of 1 W/K gives an initial heat flow of 40 W. Applying this rate for 0.5 s transfers 20 J. The expected temperatures are 310 K and 335 K. Transferring 40 J by mistake gives 320 K and 330 K. **Both totals are 1960 J.**

[共享边算例](../tools/heat_hopscotch.py) 的节点初温为 300 K 和 340 K，热容分别为 2 和 4 J/K。热导为 1 W/K，按初始热流 40 W 计算 0.5 s 的交换量，得到 20 J，预期温度为 310 K 和 335 K。误传 40 J 会得到 320 K 和 330 K。**两组总能量都是 1960 J。**

Use Python 3.11+ and the standard library. Run these shell examples from the repository root with unused filenames.

只需 Python 3.11+ 和标准库。在仓库根目录用以下 shell 示例，先确认文件名未被占用。

```sh
printf 'node,temperature_K\nleft,310\nright,335\n' > ref.csv
printf 'node,temperature_K\nright,335\nleft,310\n' > actual.csv
printf 'node,temperature_K\nleft,320\nright,330\n' > wrong.csv

python tools/check_observations.py ref.csv actual.csv
python tools/check_observations.py ref.csv actual.csv --control wrong.csv --changed left --changed right
```

The actual values must all match. In the supplied negative control, exactly the keys named by `--changed` must exceed tolerance. Here the errors are 10 K and 5 K. Row order does not matter.

实得值必须全部符合参考值。负对照中，超出容差的键必须恰好是各个 `--changed` 指定的键。本例误差分别为 10 K 和 5 K。行序不限。

Alternatively, swap two actual values in memory. No third file is needed. Both keys must exceed tolerance after the swap.

也可在内存中交换两个实得值，无需第三个文件。交换后两个键都必须超出容差。

```sh
python tools/check_observations.py ref.csv actual.csv --swap left --swap right
```

## Time labels in Python · 用 Python 核对时间标签

In a synthetic example for the [GW170817 model](../web/experiments/gw170817-model.js), a 100 Hz sinusoid completes 25 cycles in each 0.25 s window. Its mean square is `A²/2`. Swapping the values at 4 s and 8 s preserves the maximum but assigns it to the wrong window.

[GW170817 模型](../web/experiments/gw170817-model.js) 的合成样例中，100 Hz 正弦波在每个 0.25 s 窗内恰好完成 25 个周期，均方值为 `A²/2`。交换第 4 秒和第 8 秒的结果，最大值不变，却落到了错误的时间窗。

```python
from math import fsum, pi, sin
from tools.check_observations import check

def power(amplitude):
    wave = (amplitude * sin(2 * pi * 100 * i / 4096) for i in range(1024))
    return fsum(x * x for x in wave) / 1024

a, b = ("H1", "4"), ("H1", "8")
reference = [(a, "2.45e-43"), (b, "1.8e-43")]
actual = [(a, power(7e-22)), (b, power(6e-22))]
print(check(reference, actual, swap=[a, b], rtol="1e-12"))  # 2
```

Each row is a `(key, value)` pair. Keys are tuples of text labels. For a supplied control use `control=wrong, changed=[a, b]` instead of `swap`. The equivalent CSV swap is `--swap H1 4 --swap H1 8`. Use Python for labels resembling command-line options.

每行是 `(键, 数值)`，键为文本标签组成的元组。自备负对照时用 `control=wrong, changed=[a, b]` 替换 `swap`。CSV 中对应的交换参数是 `--swap H1 4 --swap H1 8`。标签形似命令行选项时请用 Python 接口。

## Inputs and limits · 输入与适用范围

- **CSV.** Use UTF-8, one or more label columns and a final numeric column headed with quantity and unit. All files need identical, distinct, nonblank headings and the same nonempty set of unique keys. Labels match literally, so `04` differs from `4`.
- **CSV 格式。** 使用 UTF-8，前面为一列或多列标签，末列为数值，列名注明量和单位。各文件表头及顺序须一致，列名非空且互异。键集合须相同、非空且无重复。标签逐字匹配，`04` 与 `4` 不同。
- **Numbers · 数值。** Decimal, scientific and fraction (`1/3`) strings are compared as exact rationals. Use at most 4096 characters and four exponent digits. Python `float` retains its binary value. 有限小数、科学记数和分数按精确有理数比较。字符串最多 4096 个字符，指数最多四位数字。Python 浮点数保留其二进制实际值。
- **Tolerance · 容差。** `abs(actual - reference) <= max(atol, rtol * abs(reference))`. Both bounds are nonnegative and default to zero. The same rule applies to controls. `--atol` 与数值同单位，`--rtol` 为相对容差。两者非负，默认均为零，负对照沿用同一规则。参考值为零时仅绝对容差起作用。

| Exit · 退出码 | Python API | Meaning · 含义 |
| --- | --- | --- |
| `0` | observation count · 观测数 | All requested checks passed · 实得值及指定的对照检查均通过 |
| `1` | `Mismatch` | Unexpected difference or missed control difference · 出现意外偏差或未检出预期偏差 |
| `2` | `ValueError` for invalid data · 数据无效 | Invalid arguments, unreadable file or malformed input · 参数、文件读取或输入格式错误 |

**An input error never counts as detecting a negative control.** Derive the reference independently and align units before comparing. The tool performs no unit conversion and cannot establish physical validity.

**输入错误不能算作负对照命中。** 请独立推导参考值，比较前统一单位。工具不做单位换算，数值吻合也不能证明物理模型成立。

## When two sign errors cancel · 两个符号错误恰好抵消

Take variances (4, 1, 1) in m²/s² with horizontal covariance 1, both vertical cross terms zero and wind direction (4/5, 3/5). The along-wind variance is 4(4/5)² + 2(4/5)(3/5) + (3/5)².

设三个方向的方差为 (4, 1, 1) m²/s²，水平协方差为 1，两个竖直交叉项均为零。风向取 (4/5, 3/5)。同时翻转水平协方差与风向的第二个分量，交叉项的乘积不变。

For a synthetic example inspired by [the beam rotation in Eq. (6)](https://wes.copernicus.org/articles/11/825/2026/), set both zenith and yaw to 45° for exact arithmetic. The four beam variances in m²/s² are (5, 9, 5, 9)/4. Transpose the yaw rotation and they become (9, 5, 9, 5)/4. Both sums are 7. Reversing the lateral wind component as well restores the along-wind variance of 97/25. Pass all four beam IDs as `changed` to test the intermediate result. Opposite beams coincide here, so swapping only those cannot be detected.

按式 (6) 的旋转约定构造合成例。为便于精确复算，天顶角和偏航角均选 45°，没有采用现场仪器的天顶角。四束方差从 (5, 9, 5, 9)/4 变成 (9, 5, 9, 5)/4，总和仍为 7。再反转风向的横向分量，顺风方差也回到 97/25。用四个束号指定 `changed` 才能定位这些中间偏差。本例相对的两束数值相等，单独互换这两束无法检出。

[Regression tests](../tests/test_observation_examples.py) use the actual heat and wave models with synthetic inputs. Run `python -m unittest discover -s tests -p '*observation*.py'` with Node.js available. These checks do not replay the detector recordings or build a formal proof.

[回归测试](../tests/test_observation_examples.py) 把合成输入送入项目的热学和引力波模型。安装 Node.js 的环境可运行 `python -m unittest discover -s tests -p '*observation*.py'`。这些测试未回放探测器实测记录，也未构建形式化证明。
