# 从文献到电路 · Evidence notebook

这里的记录是可以反驳的起点。年份指链接版本，原作与译本分开。我们尚未逐页比对德文版和英译版，也没有复现历史实验。

## E1 · 欧姆的原式在说什么？

- **原著索引**　G. S. Ohm, [Die galvanische Kette, mathematisch bearbeitet](https://textgridrep.de/browse/4bpj1.0)，Berlin, 1827。§24，TextGrid 页标 177–179，可检索 ganze reduzirte Länge。[初步对照](../contributions/ohm-source/symbols.json)仍需独立核实德文公式图与印刷页码。
- **可定位的译文**　[Scientific Memoirs, II, 1841, p. 478](https://en.wikisource.org/wiki/Page:Scientific_Memoirs,_Vol._2_(1841).djvu/490)。这里的式子为 `S = A/L`。S 表示电流大小，A 表示回路的各项张力之和，L 表示整个回路的折合长度。原文的 A 是变量，与本项目使用的安培单位 A 要分开。
- **需要解释的跳跃**　当 L 非零时，代数重排给出 `A = S × L`。要把它用于单个电阻，还要指定测量端点、材料条件、单位约定和局部线性关系。不能只替换字母就声称原著证明了新的契约。零电阻的理想导线是我们在正向计算中单独引入的扩展。

## E2 · 两个可组合的模型

现代依据见 OpenStax, University Physics II, [§9.4](https://openstax.org/books/university-physics-volume-2/pages/9-4-ohms-law) 与 [§10.2](https://openstax.org/books/university-physics-volume-2/pages/10-2-resistors-in-series-and-parallel)。

| 步骤 | 前提 | 输入与输出 | 可反驳的断言 |
|---|---|---|---|
| series | 同一稳态支路，中间没有分流 | Ω × Ω → Ω | 等效电阻为两电阻之和 |
| voltage | 理想欧姆元件，沿电流方向取压降 | A × Ω → V | 压降为电流与电阻之积 |
| circuit | 同时满足上面两行 | A × Ω × Ω → V | 先合并电阻与先计算各压降再求和，结果相同 |

输入取非负整数。电流和两个电阻各限 0 到 255。可独立调用的 voltage 接受更宽的电阻输入，见 [内核契约](../kernel/src/lib.rt)。物理单位由调用者维护，整数类型本身无法阻止把安培误传为欧姆。

**工作样例**　电流为 2 A，两个电阻分别为 12 Ω 和 18 Ω。第一条路径得到 30 Ω 和 60 V。第二条路径得到 24 V 和 36 V，总和仍为 60 V。

**反例 A · 数据表示**　若先用八位无符号整数做回绕加法，再扩位，1 A、1 Ω、255 Ω 会错误得到 0 V，数学结果为 256 V。两个电阻之和小于 256 时不会触发这类回绕。这里反驳的是有意写错的算法，并没有观察到 Rattle 本身出错。

**反例 B · 前提失效**　把两个 2 Ω 电阻并联，给定总电流 1 A。等效电阻为 1 Ω，端电压为 1 V。若错用串联规则会得到 4 V。即使对串联公式的程序证明完全正确，也无法挽救错误的拓扑输入。

## E3 · 下一批原文

- [Newton, Principia, Motte 英译本（1729），推论一](https://en.wikisource.org/wiki/The_Mathematical_Principles_of_Natural_Philosophy_%281729%29/Axioms%2C_or_Laws_of_Motion) 给出同一时间内两个作用的几何合成。拟考察如何表示方向和不同物理量，避免将标量加法照搬到非共线情形。
- [Einstein, On the Electrodynamics of Moving Bodies，英译本（1920），§5](https://en.wikisource.org/wiki/On_the_Electrodynamics_of_Moving_Bodies) 为共线速度提供另一种合成规则。拟考察如何把参考系、单位与分母条件显式纳入接口。

以上两项尚未进入 Rattle 内核。正式收录必须同时保留支持性证据和适用范围之外的失败案例。
