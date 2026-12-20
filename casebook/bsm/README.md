# BSM Atlas · Two first readings

[Run in the browser](https://ephemeral6.github.io/OpenSciLang/bsm.html?lang=en) · [Try just the paper](https://ephemeral6.github.io/OpenSciLang/paper.html?lang=en#p/2612.27739v1) · [中文](#中文)

How many independent real coefficients can you write with a given set of particle fields? Two fresh Codex sessions read [Costa, Evans & Tan, BSM Atlas, v1](https://arxiv.org/abs/2612.27739v1). Each picked a different field inventory. Both reproduced a published count. Each then tried an additional symmetry, changing the answer without contradicting the paper.

| Three generations | Scalar potential | Complex masses | Complex Yukawa | Gauge | Real total |
| --- | ---: | ---: | ---: | ---: | ---: |
| Standard Model (SM) | 2 | 0 | 27 | 5 | 61 |
| Two Higgs doublets | 14 | 0 | 54 | 5 | 127 |
| Same doublets, only H₂ odd under Z₂ | 8 | 0 | 27 | 5 | 67 |
| MSSM fields | 4,294 | 7 | 461 | 5 | 5,235 |
| Same MSSM fields, R-parity alone | 2,846 | 4 | 206 | 5 | 3,271 |

## Read the evidence

- [A · First answer](first-a.md) asks whether adding a second doublet more than doubles the count in [Table 2, p. 5](https://arxiv.org/pdf/2612.27739v1#page=5). In a fixed basis, require invariance when only H₂ changes sign. This forbids odd terms, including all H₂ Yukawa couplings. The result happens to match a different row of Table 2 with a real singlet. The field content differs.
- [B · First answer](first-b.md) checks the 5,235 count in [§3.1, p. 3](https://arxiv.org/pdf/2612.27739v1#page=3). The minimal supersymmetric Standard Model (MSSM) inventory includes squarks, sleptons, higgsinos and gauginos. They are R-odd. See [Martin v7, Tables 1.1–1.2, pp. 9–10](https://arxiv.org/pdf/hep-ph/9709356v7#page=9) and [Eq. (6.2.5)](https://arxiv.org/pdf/hep-ph/9709356v7#page=59). Adding only R-parity leaves out the usual supersymmetric coupling relations. The 3,271 count cannot be read as the physical parameter count of the conventional MSSM.
- Both use [§3.5, Eqs. (6)–(7)](https://arxiv.org/pdf/2612.27739v1#page=5). Count local renormalizable interactions in four dimensions with canonical matter kinetic terms, before field redefinitions. Exclude gravity, vacuum energy and Abelian theta terms. The paper already describes restrictions on the general couplings.

## Recalculate

Run [check.py](check.py) from this directory with Python 3.11 or newer. It uses only the standard library. The default run checks the two first answers, their additional restrictions and the control. Other generation counts are synthetic variations.

```sh
python check.py
python check.py --generations 4
```

The [browser model](../../web/experiments/bsm-model.js) expands the symmetric powers one basis state at a time. It evaluates the character with and without a sign on the odd fields. Half the sum of the two traces counts the even sector. Python applies the Newton recurrence to whole characters and tracks parity directly. Both use exact integer weights for the same representations and project onto gauge singlets. Keeping only zero weights would incorrectly count two states of the color octet as singlets.

In the JSON export, `all` and `even` have columns V₁ through V₄, M, Y and G. Sum the four scalar degrees, add twice each complex mass and Yukawa count, then add five real gauge coefficients. The two algorithms agree on all seven columns in [cross-checks](../../tests/test_bsm.py). They share field assignments and physics assumptions. Agreement cannot detect every common mistake.

## How this trial was collected

On 20 December 2026 UTC we tested **only item 3** from this [frozen Daily Papers list](https://ephemeral6.github.io/OpenSciLang/paper.html?lang=en#set/3/2612.23707v1,2612.22924v1,2612.27739v1). This was an illustrative choice after seeing the list. We selected arXiv v1 deliberately. We gave two separate sessions the same [English task](prompt-en.txt) plus instructions to work independently, use the web and arithmetic if needed, cite sources and save one answer. Neither session received a target claim or the other answer. The filenames differed. We kept the original texts, including code and limitations. Inspect any code before use.

The sessions used the same model family. Time and token budgets were not standardized. The tasks are now public. Prior exposure is possible. The browser and Python checks were developed with AI assistance after seeing the answers. No expert review or database-wide validation has taken place. This does not measure comparative model performance.

## 中文

[在浏览器复算](https://ephemeral6.github.io/OpenSciLang/zh/bsm.html) · [先试原题](https://ephemeral6.github.io/OpenSciLang/zh/paper.html#p/2612.27739v1)

我们只试了[固定清单的第 3 篇](https://ephemeral6.github.io/OpenSciLang/zh/paper.html#set/3/2612.23707v1,2612.22924v1,2612.27739v1)，由两个独立的 Codex 会话读同一版原文，自选主张。首答 A 检查第二个希格斯双重态，首答 B 检查最小超对称标准模型的组成场。两者都复现了原文计数。增加对称性后的结果反映新假设的影响。

在本目录运行 `python check.py`，需要 Python 3.11 或更高版本。只用标准库。三代对应原文，其他代数均为假想条件。复数质量和汤川耦合按两个实系数计，计数发生在场重定义之前。点击网页的“保存明细”即可取得所选模型的分项数据，`all` 对应原条件，`even` 对应额外对称性下的偶宇称部分。

两个会话属于同一模型系列，时间与令牌预算未统一。答卷公开后可能影响后续盲测。先有答卷，再用 AI 辅助开发复算程序。两种算法共用场表示与物理假设，未经过领域专家评审，也未验证论文数据库的其他条目。
