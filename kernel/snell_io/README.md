# Stage 3C: Proof-Carrying Streaming Snell-Descartes Refraction ELF (`kernel/snell_io/`)

Self-contained whole-program Rattle/AnTT binary (`snell_io`, `proved = True`, `fallback = False`, `#![never_panics]`, zero axioms) that compiles Descartes's 1637 half-chord refraction law (*La Dioptrique*, Discours second, pp. 23–28; Featured Task `#24`, `snell-model`) into a statically linked x86-64 Linux ELF streaming stdin to stdout.

The five pinned DC-circuit files in `kernel/` (`python3 kernel/audit.py --inputs-only`) and all 14 existing `kernel/science/` targets (`python3 -IB kernel/science/audit.py`) are untouched.

## Streaming Binary Protocol

- **Input (`fd 0`, stdin)**: stream of 4-byte frames `[n1: u8, n2: u8, h1: u8, radius: u8]` read in 4,096-byte chunks (`1,024` frames) with `0..3` trailing bytes carried across short reads.
- **Output (`fd 1`, stdout)**: 4-byte response `[status: u8, num_lo: u8, num_hi: u8, den: u8]` per complete frame:
  - `[1, num_lo, num_hi, n2]` iff `0 < n1`, `0 < n2`, `0 < radius`, `sin(theta1) = h1/radius <= 1`, and `sin(theta2) = (n1*(h1/radius))/n2 <= 1` in `ℚ`, where `num = num_lo + 256*num_hi = n1*h1` (`<= 65,025`) and `den = n2` give the exact unreduced rational refracted half-chord `h2 = num / den` with zero truncation;
  - `[2, 0, 0, 0]` iff the ray is valid (`0 < n1, 0 < n2, 0 < radius, h1 <= radius`) and undergoes total internal reflection (`sin(theta2) > 1` in `ℚ`);
  - `[0, 0, 0, 0]` iff the frame is out of domain (`n1 == 0`, `n2 == 0`, `radius == 0`, or `h1 > radius`).
- **Exit codes**:
  - `0`: EOF reached with total stdin byte count a multiple of 4 (`rem_tail == []`) and all outputs flushed;
  - `1`: stdin read error or truncated partial frame (`1..3` dangling bytes at EOF; all complete prior frames are flushed first);
  - `2`: stdout write error (e.g. `/dev/full`).

## Anti-Cheating Proof Architecture (Zero Axioms)

- `core/specs/Lib.antt` states `SnellExistsRat`, `SnellTransmitsRat`, `TotalInternalReflectionRat`, and `ExactRefractedPair` directly in `native.Rat` (`ℚ`).
- `app/specs/Lib.antt` states `valid_incident_b`, `transmits_b`, and `frame_status` directly via `native.Rat` (`rat_leb (sin_incident h1 r) 𝟙` and `rat_leb (sin_refracted n1 n2 h1 r) 𝟙`), without mentioning `SnellTransmitsNat` or `n1 * h1 <= n2 * radius`.
- `app/proofs/Guarantee.antt` independently verifies `claim = refl` against `main-guarantee` (`may_panic = false`, `AlwaysOfCalls Streaming`, `EndsOfCalls Streaming Exits`) plus `cannot_stop_on_empty_read`.

## Reproducing Locally

1. **Offline pin, anti-cheating, and exact `Fraction` corpus check (Windows/Linux, no Rattle)**:
   ```bash
   python3 -B -O -I kernel/snell_io/verify_snell_io.py --python-only
   python3 -B -m unittest tests/test_snell_io.py -v
   ```
2. **Full Rattle build, verdict chain, replay, benchmark, and 5 negative controls (x86-64 Linux with AVX2)**:
   ```bash
   python3 -I kernel/snell_io/verify_snell_io.py /path/to/rattle --output /tmp/snell-io-out --benchmark
   ```
3. **Standalone ELF replay on any x86-64 Linux host with AVX2** (the Rattle runtime executes AVX2 instructions such as `vpbroadcastq` in `rattle_fill`):
   ```bash
   OPENSCILANG_REPLAY_SNELL_IO=1 python3 -B -m unittest tests/test_snell_io.py -v
   ```

## Scope, Trust Model & AI-Assistance Disclosure

- Per upstream [`rattle/docs/THREAT_MODEL.md`](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL.md), the trusted computing base is wider than the AnTT kernel (compiler binary, AnTT elaborator/evaluator, MIR/logic/stdlib/syscall contracts, musl/kernel syscall boundary, Bazel rules/SHA-256), and physical assumptions (isotropic homogeneous transparent media, planar interface, scalar single-wavelength refractive index, geometric-optics limit without Fresnel reflectance) remain outside the theorem; I/O can block, so `main` has `total = none`.
- Full verdict receipts, 5-action fresh chain, inert ELF fixture (`79,664 B`, SHA-256 `88f1dd50...`), dual-host replay/benchmark records, and 5 negative-control logs are published in [`evidence/rattle/snell-io/README.md`](../../evidence/rattle/snell-io/README.md).
- **AI-assistance disclosure**: This Stage 3C package (`kernel/snell_io/`), its AnTT streaming proofs, replay/benchmark harness, and unit tests were drafted with AI assistance and verified with a clean-source-bootstrapped `anthropics/rattle@3237c1496bb7566637d2bacf51c67d8c984d4e56` compiler (`RattleVerdict --no-fallback`), exact-`Fraction` corpus/reversibility/pipe replay across two distinct x86-64 Linux hosts, and 5 `RattleTheorem` negative-control rejections. Independent human review and clean-host reproduction remain essential.
