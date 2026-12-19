# Fourteen Rattle targets checked together

On 20 December 2026 a local x86-64 WSL2 run used the existing compiler from [the pinned Rattle checkout](https://github.com/anthropics/rattle/tree/3237c1496bb7566637d2bacf51c67d8c984d4e56). The [comparison record](recheck.json) lists each contributor's receipt, the independently generated theorem digest and the failing controls. This check reused the compiler. The [GitHub rebuild from source](../github-source/) covers the original circuit only.

| Model | Library | Streaming program |
| --- | --- | --- |
| Velocity addition | [Relative error budget](../../../kernel/velocity/) | [Byte pairs](../../../kernel/velocity_io/) |
| Heat diffusion | [One finite-difference step](../../../kernel/heat/) | [Ten-byte frames](../../../kernel/heat_io/) |
| Refraction and networks | [Snell](../../../kernel/snell/), [parallel elements](../../../kernel/parallel/), [Kirchhoff](../../../kernel/kirchhoff/) | |
| Mechanics | [Galileo](../../../kernel/galileo/), [Newton](../../../kernel/newton/), [Kepler](../../../kernel/kepler/), [Hooke](../../../kernel/hooke/) | |
| Electrostatics and thermodynamics | [Coulomb](../../../kernel/coulomb/), [Boyle](../../../kernel/boyle/), [cooling](../../../kernel/cooling/) | |

## What was compared

We checked each published input digest, staged only the Rattle and AnTT sources and reviewed build rules in new Bazel packages, and adjusted the two application dependency paths to the staged libraries. All 14 targets compiled. The project theorem and verdict checks ran without cache hits. Unrelated dependencies can come from cache. Both new ELFs matched their verdicts and the submitted files byte for byte. Their program theorem digests matched the submitted receipts.

The 68 deliberately changed kernels all failed in RattleTheorem. In a separate [contract experiment](../kernel-vacuity/), six builds passed and six failed as predicted. Three of the passing cases deliberately paired a faulty implementation with a weak specification. A passing build can therefore leave important behavior unconstrained.

## Two execution checks

We ran only the two independently rebuilt ELFs, in isolated Linux namespaces. The request and reply digests cover one concatenated stream each. A separate test appended each possible nonempty incomplete frame of zero bytes, one length at a time. Each such run returned 1 and retained exactly the complete-frame output.

* **Velocity.** Enumerate all 65,536 unsigned byte pairs in lexicographic order. Compare classical addition to the exact rational relativistic result with a relative budget of 1/1000, accepting the zero pair. The executable accepted 795 pairs. The reply digest also matches the contributor's exhaustive replay.
* **Heat.** Check 67,072 frames against a separate rational reference, including invalid and boundary cases. In 26,431 frames the step was admissible. This is sample coverage of a ten-byte input space. The [offline test](../../../tests/test_kernel_review.py) specifies the exact corpus order, byte encoding and arithmetic.

For reproduction, follow each linked kernel's build instructions in an isolated environment with the same compiler. Use the original program drivers for the published examples and controls. The new heat corpus is separate. To recompute the two reference streams and check the saved records without executing any ELF, run the following from the repository root.

```sh
python -B -m unittest discover -s tests -p test_kernel_review.py
```

The comparison is an unsigned local record. It does not certify a scientific interpretation, the compiler, actual measurements or performance.

## 中文摘要

本机使用已构建的 Rattle 编译器重新检查了 12 个库和两个流式程序。68 项故意改坏的对照都在定理检查阶段被拒绝。另有 12 项契约实验，6 项通过、6 项被拒绝，说明过弱的规格可能放过错误实现。

两份本地重建的 ELF 都与提交的文件逐字节一致。速度合成穷举 65,536 对字节，热扩散抽查 67,072 帧，均逐帧对照独立有理数算法。GitHub 托管机的从零自举和跨主机证明复现单独记录，仅覆盖原电路。
