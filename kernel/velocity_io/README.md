# Rattle Stage 3 · Verified x86-64 Streaming Velocity-Addition Executable (`velocity_io`)

**Status: Verified x86-64 Linux ELF built, verdict-checked (`--define=checked=off`, `--no-fallback`, zero axioms), replayed exhaustively across all 65,536 `(p, q)` pairs on two distinct x86-64 Linux hosts (WSL2 Intel + bare-metal Linux AMD), benchmarked, and validated against 4 paired semantic negative controls in `RattleTheorem`.** Full receipts, 5-action fresh verdict chain, inert ELF fixture (`79,680 B`, SHA-256 `c87549c5...`), dual-host replay/benchmark records, and sanitized diagnostics are published in [`evidence/rattle/velocity-io/`](../../evidence/rattle/velocity-io/README.md).

This package advances [`docs/flagship.md`](../../docs/flagship.md) to **Stage 3** (verified x86-64 ELF binary + empirical throughput measurement) on a self-contained branch without altering any of the five pinned DC-circuit files in [`kernel/`](../).

## Binary protocol & anti-cheating specification

- **Input (`stdin`, fd 0)**: an arbitrary-length binary stream of unsigned byte pairs `(p, q)` ($p, q \in \{0, \dots, 255\}$), encoding collinear same-direction speeds $a = p/256$ and $b = q/256$ in units of $c$ per Einstein (1905 / 1920 §5).
- **Output (`stdout`, fd 1)**: for each input pair `(p, q)`, two bytes `[flag, sum]`:
  - `[1, p + q]` if and only if $|G(a, b) - E(a, b)| \le E(a, b) / 1000$ in $\mathbb{Q}$, where $G = a + b$ and $E = (a + b) / (1 + ab)$;
  - `[0, 0]` otherwise.
- **Exit status**:
  - `0`: EOF reached with an even total byte count and all output pairs flushed (`IsDone`);
  - `1`: `read(0)` error (`ReadFailed`) or EOF with a single trailing unpaired byte after flushing all preceding complete pairs (`Truncated`);
  - `2`: `write(1)` error (`WriteFailed`).
- **Anti-cheating invariant**: neither [`core/specs/Lib.antt`](core/specs/Lib.antt) nor [`app/specs/Lib.antt`](app/specs/Lib.antt) mentions the derived integer threshold `65` (or `66`). `app/specs/Lib.antt` defines `einstein_within_budget_b` directly using `native.Rat` (`rat_leb (rat_abs (g -ℚ e)) (e /ℚ nat BUDGET_DEN)`), `core/proofs/Lib.antt` derives `p * q <= 65` without axioms, `app/proofs/{Events,Invariants,Lib}.antt` proves streaming 4096-byte buffered I/O with 1-byte cross-read carry preservation, and [`app/proofs/Guarantee.antt`](app/proofs/Guarantee.antt) pins `main-guarantee` (`may_panic = false`, `AlwaysOfCalls Streaming`, `EndsOfCalls Streaming Exits`) via `claim = refl`.

## Package layout

- `core/` (`openscilang_velocity_core`, `proved = True`): self-contained Stage 1 Einstein §5 velocity library (`speed_product`, `classical_within_budget`, `classical_add_checked`).
- `app/` (`velocity_io`, `proved = True`, `fallback = False`): `#![never_panics]` streaming binary (`encode_chunk`, `write_all`, `stream_velocity`, `main`) plus independent `Guarantee.antt`.
- `verify_velocity_io.py`: isolated Bazel builder, 5-action `cacheHit = false` verdict-chain auditor, ELF header/entry checker, 4-control rejection verifier, and `--python-only` static/oracle auditor (`EX_USAGE = 64`, `-O`-safe).
- `replay_velocity_io.py`: exhaustive 65,536-pair exact-`Fraction` replay, 10,000-pair odd-chunk OS pipe carry test, flagship/truncated/`/dev/full` edge cases, and optional dual-reference throughput benchmark (`--benchmark`).

## Usage

Offline pin check, anti-cheating spec scan, and exact 65,536-pair `Fraction` oracle (works on any OS, active even under `python3 -O`):

```sh
python3 -O kernel/velocity_io/verify_velocity_io.py --python-only
```

Full Rattle verdict build, 5-action audit, 65,536-pair replay, 4 semantic controls, and throughput benchmark on a clean bootstrapped `anthropics/rattle@3237c1496bb7566637d2bacf51c67d8c984d4e56` checkout (x86-64 Linux with AVX2):

```sh
python3 -I kernel/velocity_io/verify_velocity_io.py ../rattle --output ../velocity-io-evidence --benchmark
```

## Trust base & AI-assistance disclosure

- Per upstream [`rattle/docs/THREAT_MODEL.md`](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL.md) and [`THREAT_MODEL_DETAILS.md`](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL_DETAILS.md), the trusted computing base is **not** limited to the AnTT kernel; it includes (non-exhaustively) AnTT's kernel/elaborator/cache and native `nat` evaluator, Rattle's unverified front end, MIR/logic/stdlib/system-call contracts (`//bazel:checked_logic`), the bootstrapped `rattle` executable and backend verdict checker, Bazel build rules/caches/SHA-256, and the x86-64 Linux kernel/CPU execution model. The main guarantee makes no termination claim because POSIX `read`/`write` can block. Physical applicability (collinear same-direction inertial frames, $1/1000$ error budget) is a caller assumption.
- **AI-assistance disclosure**: This Stage 3 package (`kernel/velocity_io/`), its AnTT streaming proofs, its replay/benchmark harness, and its unit tests were drafted with AI assistance (Gemini) and verified with a clean-source-bootstrapped `anthropics/rattle@3237c1496bb7566637d2bacf51c67d8c984d4e56` compiler (`RattleVerdict --no-fallback`), exhaustive 65,536-pair exact-`Fraction` replay across two distinct x86-64 Linux hosts, and 4 `RattleTheorem` negative-control rejections. Independent human review and clean-host reproduction remain essential.
