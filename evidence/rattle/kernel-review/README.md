# Fourteen Rattle targets checked together

## Cross-host source build · 2026-12-20

[GitHub Actions job 156061293183](https://github.com/Ephemeral6/OpenSciLang/actions/runs/50576926014/job/156061293183) rebuilt the pinned Rattle compiler on a fresh Ubuntu 24.04 x86-64 runner. The job checked [OpenSciLang b9e4906c26](https://github.com/Ephemeral6/OpenSciLang/tree/b9e4906c26591282876edae8a6ae7b3e76a6d0b5) in 4:50:13 (hours, minutes, seconds). The stage 4, stage 5 and installed compiler files matched one another and the local [compiler digest](source/compiler.json).

| Check | Observed result | Evidence |
| --- | --- | --- |
| Project inputs | 70 files in 12 libraries and 2 programs matched the reviewed input set | [Offline inventory](source/offline.json) |
| Main theorems | All 14 freshly generated theorem digests matched the [local comparison](recheck.json) | [Theorem actions](source/theorems.json) |
| Native programs | Both new executables matched their no-fallback verdicts and the pinned ELF digests | [Outputs and stream digests](source/theorems.json) |
| Negative controls | 59 library, 3 core and 6 application variants failed at the expected theorem step | [All 68 rejections](source/rejections.json) |

The fresh binaries ran the same streams and short suffixes listed below. The velocity check covers every pair of input bytes. The heat check samples a ten-byte input space. Each rejection identifies the failing build action. Its exit code alone cannot identify the cause. These checks leave the physical assumptions, the compiler and the hardware in the trust boundary.

[Source result](source/source.json) · [Job steps and timestamps](source/job.json) · [File checksums](source/SHA256SUMS) · [Workflow at the tested revision](https://github.com/Ephemeral6/OpenSciLang/blob/b9e4906c26591282876edae8a6ae7b3e76a6d0b5/.github/workflows/rattle-science.yml)

Run `python -m unittest discover -s tests -p test_hosted_science_source.py` at the repository root to compare the archived records with the inputs and reference digests. This offline check executes no Rattle programs. The records are unsigned. The job link provides the independent provenance check.

## 跨主机源码复现 · 2026-12-20

[GitHub 标准托管机](https://github.com/Ephemeral6/OpenSciLang/actions/runs/50576926014/job/156061293183)从源码构建了 Rattle，再从[本次受检提交](https://github.com/Ephemeral6/OpenSciLang/tree/b9e4906c26591282876edae8a6ae7b3e76a6d0b5)重建 12 个库和 2 个程序。14 项主定理摘要与本机一致。两份机器码与各自的无回退验证结果及基准文件一致。68 个错误变体均在预期的定理检查步骤被拒绝。退出码只能说明失败阶段。

速度合成穷举 65,536 对输入，热扩散抽查 67,072 帧。两份新程序的完整输出和末尾残帧行为都与参考一致。检查涵盖给定规格下的实现，物理假设仍需独立验证。上面的命令只核对存档数据，回执未签名。

## Earlier cross-host replay on GitHub

[Hosted run 50541551890](https://github.com/Ephemeral6/OpenSciLang/actions/runs/50541551890/job/155950328317) checked [commit 484caefec2](https://github.com/Ephemeral6/OpenSciLang/tree/484caefec2fa79e6e8751b94589355a9e641f479) on standard Ubuntu 24.04. The runner checked 70 inputs for all 14 targets and regenerated the 68 negative variants. The 335 files in the variants matched the reviewed digest. The runner then checked both ELF digests against fixed pins and ran private copies of those bytes with an empty environment.

| Pinned program | Complete frames | Accepted | Truncated suffix lengths tested |
| --- | ---: | ---: | --- |
| Velocity addition | 65,536 | 795 | 1 byte |
| Heat diffusion | 67,072 | 26,431 | 1 through 9 bytes |

The complete outputs matched an independent integer reference. The heat cases sample a ten-byte domain. Each short suffix was appended to the entire corresponding stream, retained its output and returned status 1. [Job metadata](hosted/job.json) and the [replay record](hosted/replay.json) come from the job API and the replay step's printed JSON. [Checksums](hosted/SHA256SUMS) detect byte changes. These records are unsigned.

The earlier job used the replay mode in the [manual workflow](../../../kernel/science/). The compiler bootstrap, 14 theorem builds, 2 fresh verdicts and 68 negative builds were skipped. The earlier circuit source rebuild is separate. No source result is inferred from a replay.

GitHub 标准托管机核对了全部 14 个目标的输入，重建了 68 组负对照的源码，并实际运行两份已锁定的程序。速度合成穷举了所有字节对，热扩散采用抽样。两份程序的完整输出和残帧行为均符合预期。这次没有重新生成编译器、检查定理或编译负对照。上方单独列出了后续源码构建的结果。

## Original local comparison

On 20 December 2026 a local x86-64 WSL2 run used the existing compiler from [the pinned Rattle checkout](https://github.com/anthropics/rattle/tree/3237c1496bb7566637d2bacf51c67d8c984d4e56). The [comparison record](recheck.json) lists each contributor's receipt, the independently generated theorem digest and the failing controls. This check reused the compiler. The [earlier circuit rebuild](../github-source/) has its own receipt.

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

两份本地重建的 ELF 都与提交的文件逐字节一致。速度合成穷举 65,536 对字节，热扩散抽查 67,072 帧，均逐帧对照独立有理数算法。[早期电路的独立源码重建](../github-source/)另有记录。
