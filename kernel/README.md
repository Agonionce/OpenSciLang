# Rattle kernel · 直流串联电路

**Local library checks passed on 19 December 2026. Independent reproduction is open.** The [first receipt](../evidence/rattle/20261219T083506Z/receipt.json) covers [baseline 4a5de78](https://github.com/Ephemeral6/OpenSciLang/tree/4a5de7821f07e80e93ef281d03ebe2722ab236f7/kernel). We repeated it on the same host. Substituting the first resistance for the second then failed the return obligation for `circuit`. See the [logs and trust boundaries](../evidence/rattle/20261219T083506Z/). This result covers the integer library contracts. A standalone executable and a physical experiment would each need separate evidence.

## Scope

The [paired negative control](../docs/negative-control.md) changes one argument in an isolated copy. It requires a passing baseline, then human review of the exact proof obligation that failed.

Take two ideal ohmic elements in series under steady direct current, with the voltage drop measured along the current. Use whole amperes, ohms and volts. Zero resistance models an ideal wire. Units, wiring and physical applicability are caller assumptions. The kernel has no signed current, fractions, temperature effects, power ratings or measurement errors.

The equations follow the modern treatment of [Ohm’s law](https://openstax.org/books/university-physics-volume-2/pages/9-4-ohms-law) and [resistors in series](https://openstax.org/books/university-physics-volume-2/pages/10-2-resistors-in-series-and-parallel). The integer domain is our modeling choice.

| Function | Input domain | Mathematical result | Maximum |
| --- | --- | --- | --- |
| `series(r1, r2)` | Each resistance 0–255 Ω | r₁ + r₂ | 510 Ω |
| `voltage(i, r)` | 0–255 A and 0–65,535 Ω | i × r | 16,711,425 V |
| `circuit(i, r1, r2)` | 0–255 A and each resistance 0–255 Ω | i × (r₁ + r₂) | 130,050 V |

For example, 2 A through 3 Ω and 4 Ω gives 14 V. Equivalently, the two drops of 6 V and 8 V add to 14 V. If the caller connects the same resistors in parallel the series assumption fails, even if every arithmetic check passes.

## Review the claim

1. [Specifications](specs/Lib.antt) define three functions on natural numbers.
2. [Rattle code](src/lib.rt) widens the inputs before arithmetic. Each function declares a totality obligation and a postcondition. The third calls the first two.
3. [AnTT proofs](proofs/Lib.antt) use monotonicity to bound the product and distributivity to relate the composed drop to the individual drops. The default tactic must discharge the compiler-generated obligations. Any unresolved goal blocks acceptance.
4. [Bazel target](BUILD.bazel) requests ordinary proof checking of the library. This target makes no standalone executable claim.

## Reproduce on Linux

Use a disposable, isolated x86-64 Linux environment with AVX2, Python 3.11+, Git, GCC, Bash, rustup and Bazelisk installed as `bazel`. Review all inputs first. Upstream estimates about 4–6 hours on 12 cores with 32 GiB RAM for a fresh bootstrap. Network access is needed for dependencies. See the [pinned build guide](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/README.md#building-from-source).

From an OpenSciLang checkout, with a free sibling directory named `rattle`, run the following in Bash.

```bash
git clone https://github.com/anthropics/rattle.git ../rattle
git -C ../rattle checkout --detach 3237c1496bb7566637d2bacf51c67d8c984d4e56
(cd ../rattle/antt && rustup target add x86_64-unknown-linux-musl)
(cd ../rattle/rattle && ./bootstrap.sh)
python3 kernel/verify.py ../rattle
```

For an existing bootstrap, use only the last command with the path to the **repository root**. The [runner](verify.py) checks the upstream commit and tracked edits, stages the four files in a temporary package inside upstream's Bazel workspace, and requests a full library build. It uses upstream's own toolchain registration. On success it prints a local JSON receipt with file digests, compiler digest and Bazel version. On failure it returns nonzero. It never publishes results.

For review, include the OpenSciLang commit, the complete build log with warnings and the receipt if available. An independent reviewer should rerun the same revision in a clean environment. Reviewers must inspect the model assumptions, contracts and build rules separately. A successful build alone cannot show that the chosen model describes a particular physical circuit.

## Audit an existing run

Run the first command on a trusted checkout to compare the four library inputs and verifier to the pinned review baseline. For the second command, supply the local JSON produced by the verifier and the exact compiler used for that run. The audit reads the binary as data.

```sh
python3 kernel/audit.py --inputs-only
python3 kernel/audit.py --receipt receipt.json --compiler ../rattle/rattle/build/rattle
```

The plain receipt checks the input hashes, the upstream pin, Bazel version and compiler digest. For an extended full bootstrap record named `RUN-receipt.json`, keep the four adjacent files sharing the same prefix: `environment.txt`, `bootstrap.log`, `bootstrap.sha256` and `verify.log`. The checker also accepts the unprefixed files in a folder named after the run. It rejects incomplete bundles, altered files and mismatched stage 4, stage 5 or installed compiler hashes. The current baseline is [4a5de78](https://github.com/Ephemeral6/OpenSciLang/tree/4a5de7821f07e80e93ef281d03ebe2722ab236f7/kernel).

The public log copies marked `*.public.txt` replace local paths. Check the [public manifest](../evidence/rattle/20261219T083506Z/SHA256SUMS) for those files. The full audit command above needs original logs and the matching compiler.

Matching hashes establish internal consistency only. They cannot authenticate the person who ran a build or establish the meaning of a proof. Inspect warnings and axioms, repeat the build independently, and review the [negative control](../docs/negative-control.md). Never trust a checker supplied within an unreviewed submission.

Rattle is a research preview with [known limitations](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL.md). Never run unreviewed submissions on a privileged runner or share caches, credentials or write tokens with untrusted builds.
