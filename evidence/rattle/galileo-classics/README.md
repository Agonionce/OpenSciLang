# Galileo Kinematics Real-Rattle Evidence Bundle (`galileo-classics`)

Sanitized build evidence from running `kernel/galileo/negative_control_galileo.py`
against a clean source-bootstrapped checkout of
`anthropics/rattle@3237c1496bb7566637d2bacf51c67d8c984d4e56` on x86-64 Linux
(AVX2, Bazel `9.3.1`, `--define=checked=off`, zero axioms).

## Summary

- **Compiler binary (`rattle/build/rattle`) SHA-256**:
  `f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0`
- **Target**: `openscilang_galileo` (`proved = True`, zero axioms)
- **Runner exit code**: `2` (`status: "review_required"`, full 5-mutant suite)
- **Positive build**: exit `0`, `RattleTheorem` and `RattleTyping` passed (`3.289s`, 9 actions)
- **All 5 semantic negative controls**: exit `1` inside `RattleTheorem`, each failing
  on its exact targeted proof obligation:
  1. `wrong_odd_factor`: `odd_step_doubled` (`src/lib.rt:40`), line 45 `goal returns`
  2. `drop_v0_term`: `doubled_displacement` (`src/lib.rt:11`), line 17 `goal returns`
  3. `allow_nonzero_v0`: `galileo_premises_hold` (`src/lib.rt:79`), line 82 `goal returns`
     (SMT witness `v0 = 1, dt1 = 1, dt2 = 1, a1 = 1, a2 = 1`)
  4. `left_euler_drift`: `trapezoid_step_doubled` (`src/lib.rt:64`), line 72 `goal returns`
     (SMT witness `v0 = 0, a = 1, dt = 1, k = 1`, Left-Euler `2` vs exact `3`)
  5. `u32_overflow_narrow`: `odd_step_doubled` (`src/lib.rt:40`), line 45
     `goal overflow_mul-result : (odd_factor.result * first_step.result) < (2 ^ 32)`

## Sanitization Note

- `report.json` and `receipt.json` are verbatim outputs from the real build run
  (containing no local host paths or usernames). `report.json`'s `logs_sha256`
  fields record the raw runner stdout/stderr digests on the build host.
- `*.stderr.public.txt` files replace only the build host's isolated root prefix
  with `$BUILD_ROOT`; all compiler diagnostics, line numbers, proof goals, and
  timing lines are preserved verbatim.
- `*.rt` files are the exact mutated `src/lib.rt` inputs evaluated by the runner,
  matching `report.json`'s `mutants.<name>.inputs_sha256["src/lib.rt"]` byte-for-byte.
- Verify all bundle digests with:

```bash
(cd evidence/rattle/galileo-classics && sha256sum -c SHA256SUMS)
```

## TCB & AI-Assistance Disclosure

This evidence reflects a library theorem-and-typing check (`rattle_library`,
not an executable verdict ELF) under the non-exhaustive Trusted Computing Base
described in upstream `rattle/docs/THREAT_MODEL.md` (Rattle compiler, AnTT
checker, `checked_logic`, Bazel rules, Rust/LLVM toolchain, host OS/CPU, and
model fidelity). Files were prepared with AI assistance and verified directly
against the real compiler outputs recorded here.
