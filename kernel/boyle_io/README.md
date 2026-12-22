# Stage 3E: Proof-Carrying Streaming Boyle (1662) Isothermal Ideal-Gas Law ELF (`kernel/boyle_io/`)

Self-contained whole-program Rattle/AnTT binary (`boyle_io`, `proved = True`, `fallback = False`, `#![never_panics]`, zero axioms) that compiles Robert Boyle's 1662 isothermal ideal-gas law (*A Defence of the Doctrine touching the Spring and Weight of the Air*, Part II, Chap. V, p. 60 Compression Table; Featured Task `#23`, `boyle-source`) into a statically linked x86-64 Linux ELF streaming stdin to stdout.

The five pinned DC-circuit files in `kernel/` (`python3 kernel/audit.py --inputs-only`) and all 14 existing `kernel/science/` targets (`python3 -IB kernel/science/audit.py`) are untouched.

## Streaming Binary Protocol

- **Input (`fd 0`, stdin)**: stream of 8-byte frames `[p1: u16 LE, v1: u16 LE, p2: u16 LE, v2: u16 LE]` read in 4,096-byte chunks (`512` frames) with `0..7` trailing bytes carried across short reads.
- **Output (`fd 1`, stdout)**: 8-byte response `[status: u8, comp: u8, num_b0..num_b3: u32 LE, den_lo..den_hi: u16 LE]` per complete frame:
  - `status = 1`: strictly positive states within exact `1/80` (`1.25%`) relative deviation of theoretical Column $E^* = (P_1 V_1)/V_2$ in `ℚ` (`|P2 - E*| <= E* / 80`);
  - `status = 2`: strictly positive states outside `1/80` relative deviation (e.g. gauge-only pressures omitting atmospheric $C = 29\frac{1}{8}\text{ in Hg}$, or non-isothermal/leakage violations);
  - `status = 0`: out of domain (`p1 == 0 || v1 == 0 || p2 == 0 || v2 == 0`), emitting 8 zero bytes;
  - `comp`: `1` iff $P_1 < E^*$ in `ℚ` (compression strictly raises predicted pressure) on valid frames, else `0`;
  - `(num: u32 LE, den: u16 LE)`: exact unreduced rational Column $E^* = (p_1 v_1, v_2)$ with zero division truncation on valid frames.
- **Exit codes**:
  - `0`: EOF reached with total stdin byte count a multiple of 8 (`rem_tail == []`) and all outputs flushed;
  - `1`: stdin read error or truncated partial frame (`1..7` dangling bytes at EOF; all complete prior frames are flushed first);
  - `2`: stdout write error (e.g. `/dev/full`).

## Anti-Cheating Proof Architecture (Zero Axioms)

- `core/specs/Lib.antt` and `app/specs/Lib.antt` state `BoyleWithinTolRat` / `within_tol_b` directly as `abs (nat p2 -ℚ boyle_predicted_p2 p1 v1 v2) ≤ℚ boyle_predicted_p2 p1 v1 v2 /ℚ nat 80` and `PredictedExceedsInitial` / `comp_raises_b` directly as `P1 < E*` in `native.Rat` (`ℚ`), without mentioning cleared-denominator constants `79`, `81`, `BoyleWithinTolNat`, or `v2 < v1` in `app/specs/Lib.antt`.
- `app/proofs/Guarantee.antt` independently verifies `claim = refl` against `main-guarantee` (`may_panic = false`, `AlwaysOfCalls Streaming`, `EndsOfCalls Streaming Exits`) plus `cannot_stop_on_empty_read`.

## Reproducing Locally

1. **Offline pin, anti-cheating, and exact `Fraction` corpus check (Windows/Linux, no Rattle)**:
   ```bash
   python3 -B -O -I kernel/boyle_io/verify_boyle_io.py --python-only
   python3 -B -m unittest tests/test_boyle_io.py -v
   ```
2. **Full Rattle build, verdict chain, replay, benchmark, and 5 negative controls (x86-64 Linux with AVX2)**:
   ```bash
   python3 -I kernel/boyle_io/verify_boyle_io.py /path/to/rattle --output /tmp/boyle-io-out --benchmark
   ```
3. **Standalone ELF replay on any x86-64 Linux host with AVX2** (the Rattle runtime executes AVX2 instructions such as `vpbroadcastq` in `rattle_fill`):
   ```bash
   OPENSCILANG_REPLAY_BOYLE_IO=1 python3 -B -m unittest tests/test_boyle_io.py -v
   ```

## Scope, Trust Model & AI-Assistance Disclosure

- Per upstream [`rattle/docs/THREAT_MODEL.md`](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL.md), the trusted computing base is wider than the AnTT kernel (compiler binary, AnTT elaborator/evaluator, MIR/logic/stdlib/syscall contracts, musl/kernel syscall boundary, Bazel rules/SHA-256), and physical applicability (constant temperature, fixed amount of gas, uniform tube bore, absolute pressure $D = B + C$, ideal-gas regime) remains a caller assumption; I/O can block, so `main` has `total = none`.
- Full verdict receipts, 5-action fresh chain, inert ELF fixture, dual-host replay/benchmark records, and 5 negative-control logs are published in [`evidence/rattle/boyle-io/README.md`](../../evidence/rattle/boyle-io/README.md).
- **AI-assistance disclosure**: This Stage 3E package (`kernel/boyle_io/`), its AnTT streaming proofs, replay/benchmark harness, and unit tests were drafted with AI assistance and verified with a clean-source-bootstrapped `anthropics/rattle@3237c1496bb7566637d2bacf51c67d8c984d4e56` compiler (`RattleVerdict --no-fallback`), exact-`Fraction` corpus/Boyle-1662/pipe replay across two distinct x86-64 Linux hosts with AVX2, and 5 `RattleTheorem` negative-control rejections. Independent human review and clean-host reproduction remain essential.
