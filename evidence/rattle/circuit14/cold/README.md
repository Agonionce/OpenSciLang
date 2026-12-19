# Rebuilding the 14 V example from source

**19 December 2026** · A second bootstrap of Rattle on the same x86-64 Linux host produced a byte-for-byte match for the first compiler. All three builds of the [fixed program](../../../../kernel/machine/src/main.rt) produced the same 78,976-byte ELF. The program returned **14** through its exit status, with no output on either stream.

[Compare all three runs](summary.json) · [Program receipt](program/receipt.json) · [Library receipt](library/receipt.json) · [Public checksums](../SHA256SUMS)

| What changed | Result | Evidence |
| --- | --- | --- |
| Fresh Rattle build, original library and program | Stage 4, stage 5 and the installed compiler matched. The verified program ran successfully. | [Bootstrap log](bootstrap.public.txt) · [Stage hashes](stages.sha256) · [Program log](program/positive.txt) |
| Library counts the 3 Ω resistor twice | The return contract failed at line 25. The example would give 12 V. | [Passing baseline](library/positive.stderr.txt) · [Rejected change](library/negative.stderr.txt) · [Pair report](library/report.json) |
| Program passes 3 Ω in place of 4 Ω | The return goal failed at line 7 of the program. | [Rejected call](program/call.txt) |
| Independent AnTT guarantee specifies 15 | The equality check failed at line 22 of the guarantee. | [Rejected claim](program/claim.txt) |

Each rejection changes one thing. The raw library report retains `review_required` for human review. These are proof failures during builds. No faulty executable was run for these controls.

## Follow the bytes

1. Start with the [library build](library/verify.log.txt) and the [program receipt](program/receipt.json). The staged machine BUILD file refers to a fresh package name for each test.
2. In the [five selected Bazel actions](program/actions.selected.json), follow the library theorem through typing, and the program theorem through `RattleVerdict` with `--no-fallback`. Each selected action reports a cache miss and exit 0. The full program log reports 11 cache hits outside those five actions. The [pinned Bazel rule](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/bazel/checked.bzl) explains how `--define=checked=off` disables the import of precomputed checks.
3. Follow the verdict digest through `RattlePublish` to the ELF. The [driver](../../../../kernel/verify_machine.py) compared the actual verdict and published file byte for byte before running it. We also compared the ELF files across runs. Their SHA-256 is `66b3dba128e587279519d0b173aca4ba14071961f731ae22ba9e927d2f82c3f2`. The program theorem has SHA-256 `47ee1c9702ccd5cddac56f2d1e18964304049d3dd5d750b2089d378b85c20a08`.

## Environment and limits

The [first repeat](../replay/receipt.json) reused the first compiler. This run started without a Rattle compiler. It used a separate unprivileged account, filesystem root, build directory and proof cache on the same WSL2 host. It shared the kernel, CPU, network, read-only system tools, Rust nightly `d453bdd8f`, Bazel 9.3.1 and local source material. We preloaded 240 external archives after checking their [SHA-256 cache keys](dependency-keys.txt). The first attempt in this environment built AnTT and then failed because `awk` was missing. We restored the system link and continued with this environment’s own Cargo and AnTT outputs. The stage 1 log warns that 11 functions were not compiled and would overflow if called.

Rattle was pinned to [3237c14](https://github.com/anthropics/rattle/tree/3237c1496bb7566637d2bacf51c67d8c984d4e56). The library checkout used [4a5de78](https://github.com/Ephemeral6/OpenSciLang/tree/4a5de7821f07e80e93ef281d03ebe2722ab236f7/kernel) with the verification scripts and program supplied separately. We checked the recorded source and driver hashes against [8cc52c7](https://github.com/Ephemeral6/OpenSciLang/tree/8cc52c7d2d11ff80914279750ed4c103fdcb1cc2/kernel). To reproduce, use that kernel revision and follow the [bootstrap and program instructions](../../../../kernel/README.md#reproduce-on-linux) and [library control](../../../../docs/negative-control.md). Compare the four digests for the compiler, program theorem, verdict and ELF, then check the return status and rejection sites.

These unsigned records rely on the [upstream trust assumptions](../#scope-and-trust) and the local collection process. The bootstrap log states that no theorem covers the compiler itself. The compiler may fold this constant calculation. Arbitrary inputs, measurements, performance and replication on another host remain open. Public logs replace local home paths with `$BUILD_ROOT`. Receipt hashes refer to original logs. The public manifest covers the published copies. Full traces and binaries stay local.

## 中文摘要

同一台主机上的第二次源码自举重建了与首轮逐字节一致的 Rattle 编译器。三轮程序验证均生成相同的 x86-64 文件，运行返回 14。库内重复使用第一个电阻、调用时传错第二个电阻、把独立保证写成 15，分别在第 25、7、22 行被拒绝。

第三个环境使用独立账户、文件系统根目录与编译缓存，共用内核和系统工具，预载 240 份校验过的外部依赖。补齐缺失的 awk 后继续使用该环境自己编译的 AnTT。第一阶段仍有 11 个未编译函数的警告。自举日志明确说明编译器本身未获定理覆盖。结果仅覆盖固定输入，尚无跨主机复现、任意输入机器码证明或物理实测。
