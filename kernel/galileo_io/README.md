# Stage 3D: Proof-Carrying Streaming Galileo Odd-Number Law & Kinematics ELF (`kernel/galileo_io/`)

Self-contained whole-program Rattle/AnTT binary (`galileo_io`, `proved = True`, `fallback = False`, `#![never_panics]`, zero axioms) that compiles Galileo's 1638 odd-number law and uniform-acceleration kinematics (*Dialogues Concerning Two New Sciences*, Third Day, Theorem II, Corollary I; Featured Task `#22`, `galileo-attack`) into a statically linked x86-64 Linux ELF streaming stdin to stdout.

The five pinned DC-circuit files in `kernel/` (`python3 kernel/audit.py --inputs-only`) and all 14 existing `kernel/science/` targets (`python3 -IB kernel/science/audit.py`) are untouched.

## Streaming Binary Protocol

- **Input (`fd 0`, stdin)**: stream of 4-byte frames `[v0: u8, a: u8, dt: u8, k: u8]` read in 4,096-byte chunks (`1,024` frames) with `0..3` trailing bytes carried across short reads.
- **Output (`fd 1`, stdout)**: 6-byte response `[status: u8, b0, b1, b2, b3, b4]` per complete frame (6,144-byte output buffer), where `(b0..b4)` is the 5-byte little-endian unsigned integer encoding the exact doubled step displacement `2 * Δs_k = 2 * s((k + 1) * dt) - 2 * s(k * dt)` (max `8,473,212,675 < 2^40`, exceeding `u32::MAX = 4,294,967,295`):
  - `status = 1`: non-degenerate rest kinematics (`v0 == 0` and `step_disp_rat 0 a dt 0 > 0` in `ℚ`), where Galileo's odd-number law `Δs_k = (2*k + 1) * Δs_0` holds strictly; evaluated via `openscilang_galileo_core::odd_step_doubled(a, dt, k)`;
  - `status = 2`: non-zero initial velocity (`v0 > 0` and `step_disp_rat v0 a dt 0 > 0` in `ℚ`), where the rest premise fails (`Δs_k < (2*k + 1) * Δs_0` for all `k > 0`, exact deficit `2*k*v0*dt` in `ℚ`); evaluated via exact trapezoidal integration `openscilang_galileo_core::trapezoid_step_doubled(v0, a, dt, k)`;
  - `status = 0`: degenerate zero first-step displacement (`step_disp_rat v0 a dt 0 <= 0` in `ℚ`, i.e. `dt == 0` or `v0 == 0 && a == 0`), emitting `[0, 0, 0, 0, 0, 0]`.
- **Exit codes**:
  - `0`: EOF reached with total stdin byte count a multiple of 4 (`rem_tail == []`) and all outputs flushed;
  - `1`: stdin read error or truncated partial frame (`1..3` dangling bytes at EOF; all complete prior frames are flushed first);
  - `2`: stdout write error (e.g. `/dev/full`).

## Anti-Cheating Proof Architecture (Zero Axioms)

- `core/specs/Lib.antt` states `disp_rat v0 a t = v0 * t + (1/2) * a * t^2` and `step_disp_rat` / `step_doubled_disp` purely by taking differences `s((k+1)*dt) - s(k*dt)`; no odd-number factor `(2*k + 1)` appears in either `core/specs/Lib.antt` or `app/specs/Lib.antt`.
- `app/specs/Lib.antt` anchors `step0_pos_b` and `frame_status` directly in `native.Rat` (`rat_leb (step_disp_rat v0 a dt 0) (nat 0)`).
- `app/proofs/Guarantee.antt` independently verifies `claim = refl` against `main-guarantee` (`may_panic = false`, `AlwaysOfCalls Streaming`, `EndsOfCalls Streaming Exits`) plus `cannot_stop_on_empty_read`.

## Reproducing Locally

1. **Offline pin, anti-cheating, and exact `Fraction` corpus check (Windows/Linux, no Rattle)**:
   ```bash
   python3 -B -O -I kernel/galileo_io/verify_galileo_io.py --python-only
   python3 -B -m unittest tests/test_galileo_io.py -v
   ```
2. **Full Rattle build, verdict chain, replay, benchmark, and 5 negative controls (x86-64 Linux with AVX2)**:
   ```bash
   python3 -I kernel/galileo_io/verify_galileo_io.py /path/to/rattle --output /tmp/galileo-io-out --benchmark
   ```
3. **Standalone ELF replay on any x86-64 Linux host with AVX2** (the Rattle runtime executes AVX2 instructions such as `vpbroadcastq` in `rattle_fill`):
   ```bash
   OPENSCILANG_REPLAY_GALILEO_IO=1 python3 -B -m unittest tests/test_galileo_io.py -v
   ```

## Scope, Trust Model & AI-Assistance Disclosure

- Per upstream [`rattle/docs/THREAT_MODEL.md`](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL.md), the trusted computing base is wider than the AnTT kernel (compiler binary, AnTT elaborator/evaluator, MIR/logic/stdlib/syscall contracts, musl/kernel syscall boundary, Bazel rules/SHA-256), and physical applicability (discrete non-negative uniform-acceleration parameters without continuous aerodynamic drag ODEs) remains a caller assumption; I/O can block, so `main` has `total = none`.
- Full verdict receipts, 5-action fresh chain, inert ELF fixture, dual-host replay/benchmark records, and 5 negative-control logs are published in [`evidence/rattle/galileo-io/README.md`](../../evidence/rattle/galileo-io/README.md).
- **AI-assistance disclosure**: This Stage 3D package (`kernel/galileo_io/`), its AnTT streaming proofs, replay/benchmark harness, and unit tests were drafted with AI assistance and verified with a clean-source-bootstrapped `anthropics/rattle@3237c1496bb7566637d2bacf51c67d8c984d4e56` compiler (`RattleVerdict --no-fallback`), exact-`Fraction` corpus/kinematics/pipe replay across two distinct x86-64 Linux hosts, and 5 `RattleTheorem` negative-control rejections. Independent human review and clean-host reproduction remain essential.
