# Empirical Rattle/AnTT evaluation of `kernel-vacuity-attack`

**19 December 2026** · Prior static analysis in [`contributions/kernel-vacuity-attack/split-voltage-vacuity.json`](../../../contributions/kernel-vacuity-attack/split-voltage-vacuity.json) inferred without running Rattle that the DC circuit kernel's proof lemmas (`split_voltage` and `product_bound`) are too weak to pin `voltage i r = i * r`, and proposed three uniqueness lemmas. Here we test that claim directly on the clean-source-bootstrapped `anthropics/rattle@3237c1496bb7566637d2bacf51c67d8c984d4e56` compiler (`build/rattle` SHA-256 `f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0`, Bazel `9.3.1`, `--define=checked=off`, zero `--define=checked=take`) across 12 isolated temporary-package library builds (`rattle_library(name = "openscilang", proved = True)`), leaving the five pinned `kernel/` files completely untouched.

[Structured report](report.json) · [Strengthened uniqueness proof](B0_strengthened_true/proofs/Lib.antt) · [AnTT impossibility refutations](B6_antt_refutations/proofs/Lib.antt) · [Public checksums](SHA256SUMS)

## 12-case empirical compiler matrix

| Case | Specification / Implementation / Proof | Expected | Real Rattle Exit | Observed Compiler Behavior |
| --- | --- | ---: | ---: | --- |
| [`A0_baseline_true`](A0_baseline_true/build.public.txt) | Unchanged pinned `kernel/` (`voltage i r = i * r`) | 0 | **0** | Passes (`openscilang.typing`, 9 actions) |
| [`A1_ignore_i_unchanged_proof`](A1_ignore_i_unchanged_proof/build.public.txt) | `voltage i r = r`, `r as u32`, unchanged `mul-add` proof | 1 | **1** | 1 error (`proofs/Lib.antt:16:25`): expected `Path ℕ (r1 + r2) (r1 + r2)`, found `Path ℕ (i * (r1 + r2)) (i * r1 + i * r2)` (accidental proof-term mismatch) |
| [`A2_vacuous_ignore_i_refl`](A2_vacuous_ignore_i_refl/build.public.txt) | `voltage i r = r`, `r as u32`, `split_voltage = refl` (retaining unused `mul-add` import) | 0 | **0** | **Accepted** (`circuit(2, 12, 18) = 30 V ≠ 60 V` passes `RattleTheorem` + `RattleTyping`; unused import produces no error) |
| [`A3_vacuous_zero_refl`](A3_vacuous_zero_refl/build.public.txt) | `voltage i r = 0`, `0`, `split_voltage = refl` | 0 | **0** | **Accepted** (`circuit(2, 12, 18) = 0 V ≠ 60 V` passes full proved library build) |
| [`A4_vacuous_double_mul`](A4_vacuous_double_mul/build.public.txt) | `voltage i r = 2 * (i * r)`, `2 * ((i as u32) * (r as u32))`, `split_voltage` via `mul-add` + `ap` | 0 | **0** | **Accepted** (`circuit(2, 12, 18) = 120 V ≠ 60 V`; `default_tactic` closes `u32` overflow bound `33,422,850 < 2^32`) |
| [`B0_strengthened_true`](B0_strengthened_true/build.public.txt) | True `voltage i r = i * r` + 3 uniqueness laws + zero-axiom `bilinear_unique`, `voltage_is_mul`, `series_is_add`, `circuit_is_spec` | 0 | **0** | **Passes** with zero axioms (`openscilang.typing`, 9 actions) |
| [`B1_strengthened_reject_ignore_i`](B1_strengthened_reject_ignore_i/build.public.txt) | `voltage i r = r` (`voltage_unit` & `voltage_add_resistance` proved by `refl`) | 1 | **1** | Sole error (`proofs/Lib.antt:24:29`): `voltage_add_current` rejected by `omega` (witness `voltage (i + j) r = 1`) |
| [`B2_strengthened_reject_zero`](B2_strengthened_reject_zero/build.public.txt) | `voltage i r = 0` (`voltage_add_current` & `voltage_add_resistance` proved by `refl`) | 1 | **1** | Sole error (`proofs/Lib.antt:24:16`): `voltage_unit` rejected (`Path ℕ 0 1` expected vs `Path ℕ 0 0` found) |
| [`B3_strengthened_reject_double`](B3_strengthened_reject_double/build.public.txt) | `voltage i r = 2 * (i * r)` (`voltage_add_current` & `voltage_add_resistance` proved) | 1 | **1** | Sole error (`proofs/Lib.antt:24:16`): `voltage_unit` rejected (`Path ℕ 2 1` expected vs `Path ℕ 2 2` found) |
| [`B4_strengthened_reject_i_r2`](B4_strengthened_reject_i_r2/build.public.txt) | `voltage i r = i * (r * r)` (matching `u64` impl, `voltage_unit` & `voltage_add_current` proved) | 1 | **1** | Sole error (`proofs/Lib.antt:24:34`): `voltage_add_resistance` rejected by `omega` |
| [`B5_strengthened_reject_bad_series`](B5_strengthened_reject_bad_series/build.public.txt) | `series r1 r2 = r1 * r2` (matching `u16` impl, all 3 `voltage` laws proved) | 1 | **1** | Sole error (`proofs/Lib.antt:27:25`): `split_voltage` rejected by `omega` |
| [`B6_antt_refutations`](B6_antt_refutations/build.public.txt) | True baseline + 5 AnTT negation theorems (`refute_ignore_i`, `refute_zero`, `refute_double`, `refute_i_r2`, `refute_bad_series`) | 0 | **0** | **Passes**: mechanically proves inside AnTT that no proof term can rescue any of the 5 defective specs |

## Key formal findings

1. **Vacuity confirmed on the real compiler (`A1`–`A4`)**: `A1` confirms that keeping the original `mul-add` proof term fails solely due to proof-script type mismatch (`Path ℕ (r1 + r2) (r1 + r2)` vs `Path ℕ (i * (r1 + r2)) (i * r1 + i * r2)`). Replacing `split_voltage`'s proof body with `refl` (`A2`, `A3`) or a scaled distributivity term (`A4`) lets three physically wrong specifications (`r`, `0`, `2 * i * r`) pass `RattleTheorem` and `RattleTyping` with exit 0. Moreover, `A2` empirically answers Limitation 1 of `split-voltage-vacuity.json`: retaining the unused `mul-add` import causes no compiler error, `refl` closes `split_voltage` through `abbrev` unfolding, and `default_tactic` closes all implementation obligations.
2. **Zero-axiom algebraic uniqueness theorem in AnTT (`B0`)**: [`B0_strengthened_true/proofs/Lib.antt`](B0_strengthened_true/proofs/Lib.antt) proves with zero axioms:
   - `additive_linear`: any `g : ℕ → ℕ` with `∀ a b, g (a + b) ≡ g a + g b` satisfies `g 0 ≡ 0` (from `g 0 ≡ g 0 + g 0` via `omega`) and `∀ n, g n ≡ n * g 1` by induction on `n`.
   - `bilinear_unique`: any `f : ℕ → ℕ → ℕ` satisfying `f 1 1 ≡ 1`, current-additivity, and resistance-additivity satisfies `∀ i r, f i r ≡ i * r`.
   - Instantiating `bilinear_unique` yields `voltage_is_mul : (i r : ℕ) → voltage i r ≡ i * r`. Combined with the existing `split_voltage`, it further proves `series_is_add : (r1 r2 : ℕ) → series r1 r2 ≡ r1 + r2` and `circuit_is_spec : (i r1 r2 : ℕ) → circuit i r1 r2 ≡ i * (r1 + r2)` — uniquely pinning **all three** kernel specifications across all of `ℕ`.
3. **Independence and impossibility (`B1`–`B6`)**: Cases `B1`–`B5` show that each defective specification triggers **exactly 1 error** on its predicted discriminating law while passing the remaining laws and implementation contracts. Case `B6` proves the formal AnTT negations (`¬ ...`) of all five violated laws, ruling out any alternative proof script that could bypass the strengthened obligations.

## Scope, trust base, and AI-assistance disclosure

- All 12 builds ran in isolated temporary Bazel packages on a single x86-64 AVX2 Linux host (WSL2 `6.18.58.1-microsoft-standard-WSL2`, Intel Core i9-14900K, Ubuntu 26.04.1 LTS, Bazel `9.3.1`, compiler `f33002fb...`). None of the five pinned `kernel/` files was modified; `B0` is a verified candidate proof module rather than an in-place edit to the pinned baseline.
- Per upstream [`rattle/docs/THREAT_MODEL.md`](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL.md), the trusted computing base non-exhaustively includes the AnTT kernel/elaborator/cache and native `nat` extension, the unverified Rattle front end (source-to-MIR lowering and contract parsing), MIR/logic/stdlib definitions, the compiler driver and statically linked AnTT/musl binary, Bazel build rules/caches, and the x86-64-v3 / Linux runtime model. These library builds make no standalone executable verdict or physical measurement claim.
- Public logs (`*/build.public.txt`) replace the local build root with `$BUILD_ROOT`; original pre-redaction log hashes are recorded in [`report.json`](report.json) and public file hashes in [`SHA256SUMS`](SHA256SUMS).
- **AI-assistance disclosure**: Experiment scripting, AnTT proof authoring, log sanitization, unit test writing, and documentation were assisted by AI agents (Gemini, with independent verification) under human supervision. All 12 Rattle/AnTT builds were genuinely executed on the real bootstrapped `rattle@3237c149` compiler; no compiler log or exit status was fabricated.

## 中文摘要

本证据包在真实源码自举的 `anthropics/rattle@3237c149` 编译器（`build/rattle` 摘要 `f33002fb...`，Bazel `9.3.1`，`--define=checked=off`）上，通过 12 组隔离临时包实测检验了 `contributions/kernel-vacuity-attack/split-voltage-vacuity.json` 中的空洞攻击与加强方案（不改 `kernel/` 下任何固定基线文件）：

- **空洞攻击实测证实（`A1`–`A4`）**：`A1` 确认仅改规格与实现、保留原 `mul-add` 证明项只在 `proofs/Lib.antt:16` 报类型失配；改用 `refl`（`A2`：`voltage i r = r`、`A3`：`voltage i r = 0`）或缩放分配律（`A4`：`voltage i r = 2 * (i * r)`）后，三种物理上错误的规格与实现全部在实机 Rattle 编译器中以退出码 0 通过 `RattleTheorem` 与 `RattleTyping`（且 `A2` 证实未使用的 `mul-add` 导入不会报错）。
- **零公理唯一性定理（`B0`）**：在 AnTT 中无公理证明 `additive_linear` 与 `bilinear_unique`，由 `voltage_unit`、`voltage_add_current`、`voltage_add_resistance` 唯一推出 `voltage i r ≡ i * r`，并结合既有 `split_voltage` 进一步推出 `series r1 r2 ≡ r1 + r2` 与 `circuit i r1 r2 ≡ i * (r1 + r2)`，将三项规格在全自然数域上全部钉死。
- **独立拦截与不可能证明（`B1`–`B6`）**：`B1`–`B5` 逐一证实五种错误规格（`r`、`0`、`2*i*r`、`i*r²` 及错误 `series = r1*r2`）均仅在对应判别引理上报 1 项错误；`B6` 则在 AnTT 中以退出码 0 形式化证明了这五条违反引理的否定命题，排除“仅因证明脚本写错才失败”的可能。

局限与披露：12 组构建在同一台 x86-64 Linux 主机上以隔离临时包执行，不含独立可执行程序 verdict 或物理电路实测，受信基受上游 `THREAT_MODEL.md` 约束；脚本、证明起草与日志脱敏借助 AI 辅助，全部编译与证明结果均为真实编译器实测产出。
