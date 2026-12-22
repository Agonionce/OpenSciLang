# Fourteen science targets

This verifier compares the twelve libraries and two programs in the [local review](../../evidence/rattle/kernel-review/). The [earlier hosted build](../../evidence/rattle/github-source/) covers the circuit. Each mode below has a separate evidence boundary.

[Cross-host source result](../../evidence/rattle/kernel-review/) · [Run 50576926014](https://github.com/Ephemeral6/OpenSciLang/actions/runs/50576926014/job/156061293183) · [Earlier replay](../../evidence/rattle/kernel-review/hosted/)

## Offline

From the project root, run `python -IB kernel/science/audit.py`. This checks 70 input files against the original receipts and fixed package digests. It constructs all 68 negative inputs and verifies their combined digest. It also regenerates expected requests and replies with integer arithmetic and checks the two ELF digests as data. It runs no compiler or ELF. Input mutations are pinned to the reviewed source bytes and line numbers. A new baseline requires a new review.

## Manual hosted runs

The [science workflow](../../.github/workflows/rattle-science.yml) accepts a manual dispatch on the public project's main branch. It uses a standard GitHub-hosted Ubuntu runner, no stored credentials, no uploaded artifacts, no schedule and no release jobs.

* `replay` is the default. Hash the two checked-in images against fixed pins before execution. Copy just those bytes into private temporary directories. Run with an empty environment, verify all complete frames, then append each possible nonempty short tail of zero bytes to the corresponding stream. Check the output bytes and exit status again. The 65,536 velocity inputs are exhaustive. The 67,072 heat inputs form a sample. This mode never installs Rattle.
* `source` requires a separate deliberate choice. A fresh runner must bootstrap the compiler. The previous runner retained no compiler artifact. Stage 4, stage 5 and the installed compiler must match each other and the pinned digest. Build only the 14 science targets and their controls under temporary Bazel package names. The only edit to the staged applications is the core dependency label. The compiler, dependencies and host remain trust assumptions. The upstream `checked=off` flag disables reuse of prechecked results. Fresh project theorem and verdict actions are required. A failed theorem action establishes the rejection stage only. Unexpected errors, missing targets, cached proofs and fallback verdicts fail the comparison.

Only a completed job with a matching commit and final `SCIENCE_RESULT` line counts. In source mode, also inspect all 14 `SCIENCE_THEOREM` and 68 `SCIENCE_REJECTION` lines. Check the mode before comparing outputs. A reference calculation, a replay and a source rebuild support different claims. No mode validates the underlying physics.

## 中文

[跨主机源码复现与独立回放记录](../../evidence/rattle/kernel-review/)

离线检查核对输入，重建 68 个错误变体并重算参考输出。默认托管模式还会运行两份固定摘要的程序，核对完整输入和残帧。只有单独选择源码模式并取得完整成功回执，才能说明在另一台主机上重新检查了 14 个目标的定理。编译器和物理前提仍在证明范围之外。
