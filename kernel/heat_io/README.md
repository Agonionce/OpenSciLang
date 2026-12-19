# Rattle Stage 3B · Verified x86-64 Streaming 1D Heat-Diffusion Executable (`heat_io`)

**Status: Verified x86-64 Linux ELF built, verdict-checked (`--define=checked=off`, `--no-fallback`, zero axioms), replayed across 33,038 CFL-grid/stress frames + 10,000 odd-chunk pipe frames + a 40-step 1D fundamental sine-mode PDE trajectory (+ Nyquist instability refusal) + 23 edge/truncation/`/dev/full` cases on two distinct x86-64 Linux hosts, benchmarked, and validated against 5 paired semantic negative controls in `RattleTheorem`.** Full receipts, 5-action fresh verdict chain, inert ELF fixture (`79,656 B`, SHA-256 `90499293...`), dual-host replay/benchmark records, and sanitized diagnostics are published in [`evidence/rattle/heat-io/`](../../evidence/rattle/heat-io/README.md).

This package advances [`docs/flagship.md`](../../docs/flagship.md) to **Stage 3B** (verified x86-64 ELF binary for 1D homogeneous rod explicit FTCS heat diffusion + empirical streaming throughput measurement) on a self-contained branch without altering any of the five pinned DC-circuit files in [`kernel/`](../).

## Binary protocol & anti-cheating specification

- **Input (`stdin`, fd 0)**: an arbitrary-length binary stream of 10-byte frames `[alpha: u8, dt: u8, dx: u8, is_boundary: u8, ul: u16 LE, uc: u16 LE, ur: u16 LE]`, encoding the exact rational mesh Fourier number $r = (\alpha\,\Delta t)/\Delta x^2 \in \mathbb{Q}$, Dirichlet boundary indicator (`is_boundary != 0`), and non-negative fixed-point nodal temperatures $(u_{i-1}, u_i, u_{i+1}) \in \{0, \dots, 65535\}^3$.
- **Output (`stdout`, fd 1)**: for each complete 10-byte input frame, three bytes `[status, u_next_lo, u_next_hi]`:
  - `[1, lo, hi]` if and only if $\Delta x > 0$ and $r = (\alpha\,\Delta t)/\Delta x^2 \le 1/2$ in $\mathbb{Q}$, where $u_{\text{next}} = 0$ when `is_boundary != 0`, and otherwise $u_{\text{next}}$ is the nearest-integer (ties up) FTCS update satisfying `HalfUlpClose` ($|r u_l + (1 - 2r) u_c + r u_r - u_{\text{next}}| \le 1/2$ in $\mathbb{Q}$) and the discrete min/max principle $\min(u_l, u_c, u_r) \le u_{\text{next}} \le \max(u_l, u_c, u_r)$;
  - `[0, 0, 0]` otherwise (unstable CFL $r > 1/2$ or degenerate $\Delta x = 0$, rejected globally even at boundary nodes).
- **Exit status**:
  - `0`: EOF reached with total stdin byte count a multiple of 10 and all output frames flushed (`IsDone`);
  - `1`: `read(0)` error (`ReadFailed`) or EOF with `1..9` trailing partial bytes after flushing all preceding complete frames (`Truncated`);
  - `2`: `write(1)` error (`WriteFailed`).
- **Anti-cheating invariant**: [`core/specs/Lib.antt`](core/specs/Lib.antt) defines `CflStableRat`, `ftcs_step_rat`, `HalfUlpClose`, and `mode_amp_rat` directly in `native.Rat` ($\mathbb{Q}$); [`app/specs/Lib.antt`](app/specs/Lib.antt) defines `cfl_stable_b` directly using `native.Rat` (`rat_leb (fourier_rat alpha dt dx) (1 // 2)`) without mentioning `CflStableNat`. [`core/proofs/Lib.antt`](core/proofs/Lib.antt) derives the cleared-denominator equivalence, discrete min/max principle, `HalfUlpClose`, von Neumann mode stability $|1 - 4rs| \le 1$, Nyquist blow-up for $r > 1/2$, and `u32` non-overflow bound (`4,261,445,887 < 2^32`) without axioms; `app/proofs/{Events,Invariants,Lib}.antt` proves streaming 4,090-byte buffered I/O (`409` frames) with `0..9`-byte cross-read carry preservation; and [`app/proofs/Guarantee.antt`](app/proofs/Guarantee.antt) pins `main-guarantee` (`may_panic = false`, `AlwaysOfCalls Streaming`, `EndsOfCalls Streaming Exits`) via `claim = refl`.

## Package layout

- `core/` (`openscilang_heat_core`, `proved = True`): self-contained Stage 2 1D FTCS heat-diffusion library (`cfl_stable`, `ftcs_interior_step`, `step_dirichlet_node`).
- `app/` (`heat_io`, `proved = True`, `fallback = False`): `#![never_panics]` streaming binary (`encode_chunk`, `shift_tail`, `write_all`, `stream_heat`, `main`) plus independent `Guarantee.antt`.
- `verify_heat_io.py`: isolated Bazel builder, 5-action `cacheHit = false` verdict-chain auditor, ELF header/entry checker, 5-control rejection verifier, and `--python-only` static/oracle auditor (`EX_USAGE = 64`, `-O`-safe).
- `replay_heat_io.py`: 33,038-frame exhaustive CFL-grid + stress exact-`Fraction` replay, 10,000-frame odd-chunk OS pipe carry test, 40-step 1D sine-mode PDE & Nyquist refusal test, all 9 truncation lengths + `/dev/full` write-error test, and optional dual-reference throughput benchmark (`--benchmark`).

## Usage

Offline pin check, anti-cheating spec scan, and exact 33,038-frame `Fraction` oracle (works on any OS, active even under `python3 -O`):

```sh
python3 -O kernel/heat_io/verify_heat_io.py --python-only
```

Full Rattle verdict build, 5-action audit, corpus/PDE/pipe replay, 5 semantic controls, and throughput benchmark on a clean bootstrapped `anthropics/rattle@3237c1496bb7566637d2bacf51c67d8c984d4e56` checkout (x86-64 Linux with AVX2):

```sh
python3 -I kernel/heat_io/verify_heat_io.py ../rattle --output ../heat-io-evidence --benchmark
```

## Trust base & AI-assistance disclosure

- Per upstream [`rattle/docs/THREAT_MODEL.md`](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL.md) and [`THREAT_MODEL_DETAILS.md`](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL_DETAILS.md), the trusted computing base is **not** limited to the AnTT kernel; it includes (non-exhaustively) AnTT's kernel/elaborator/cache and native `nat` evaluator, Rattle's unverified front end, MIR/logic/stdlib/system-call contracts (`//bazel:checked_logic`), the bootstrapped `rattle` executable and backend verdict checker, Bazel build rules/caches/SHA-256, and the x86-64 Linux kernel/CPU execution model. The main guarantee makes no termination claim because POSIX `read`/`write` can block. Physical applicability (1D homogeneous rod, strictly positive constant diffusivity and time step, homogeneous Dirichlet boundaries, continuum limit) is a caller assumption.
- **AI-assistance disclosure**: This Stage 3B package (`kernel/heat_io/`), its AnTT streaming proofs, its replay/benchmark harness, and its unit tests were drafted with AI assistance and verified with a clean-source-bootstrapped `anthropics/rattle@3237c1496bb7566637d2bacf51c67d8c984d4e56` compiler (`RattleVerdict --no-fallback`), exact-`Fraction` corpus/PDE/pipe replay across two distinct x86-64 Linux hosts, and 5 `RattleTheorem` negative-control rejections. Independent human review and clean-host reproduction remain essential.
