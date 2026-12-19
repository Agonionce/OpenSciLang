# Newton Parallelogram Real-Rattle Evidence Bundle (`newton-classics`)

Sanitized build evidence from running `kernel/newton/negative_control_newton.py`
against a clean source-bootstrapped checkout of
`anthropics/rattle@3237c1496bb7566637d2bacf51c67d8c984d4e56` on x86-64 Linux
(AVX2, Bazel `9.3.1`, `--define=checked=off`, zero axioms).

## Summary

- **Compiler binary (`rattle/build/rattle`) SHA-256**:
  `f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0`
- **Target**: `openscilang_newton` (`proved = True`, zero axioms)
- **Runner exit code**: `2` (`status: "review_required"`, full 5-mutant suite)
- **Positive build**: exit `0`, `RattleTheorem` and `RattleTyping` passed (`1.502s`, 9 actions)
- **All 5 semantic negative controls**: exit `1` inside `RattleTheorem`, each failing
  on a single exact targeted proof obligation:
  1. `drop_y_component`: `norm_sq` (`src/lib.rt:32`), line 37 `goal returns`
  2. `drop_cross_term`: `resultant_norm_sq` (`src/lib.rt:58`), line 61 `goal returns`
  3. `wrong_dot_sign`: `resultant_norm_sq` (`src/lib.rt:58`), line 61 `goal returns`
  4. `scalar_sum_conflation`: `resultant_norm_sq` (`src/lib.rt:58`), line 61 `goal returns`
  5. `i32_overflow_narrow`: `norm_sq` (`src/lib.rt:32`), line 37
     `goal overflow_add-result : InRange (int_sort i32) ((x32.result *ℤ x32.result) +ℤ (y32.result *ℤ y32.result))`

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
(cd evidence/rattle/newton-classics && sha256sum -c SHA256SUMS)
```

## TCB & AI-Assistance Disclosure

This evidence reflects a library theorem-and-typing check (`rattle_library`,
not an executable verdict ELF) under the non-exhaustive Trusted Computing Base
described in upstream `rattle/docs/THREAT_MODEL.md` (Rattle compiler, AnTT
checker, `checked_logic`, Bazel rules, Rust/LLVM toolchain, host OS/CPU, and
model fidelity). Files were prepared with AI assistance and verified directly
against the real compiler outputs recorded here.
