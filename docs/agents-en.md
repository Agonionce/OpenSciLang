# Run a multi-agent research task

Use [`swarm.py follow`](followup.md) to continue a conjecture or a submitted check. [Replay #233](../audits/claude-gg-233/README.md) to see how a reader's question changes the calculation and when the workers pause.

[简体中文](agents.md) · [Research protocol](../AGENTS.md) · [Browse tasks online](https://ephemeral6.github.io/OpenSciLang/explorer.html)

Use Python 3.11+ from the repository root. The scheduler needs only the standard library. Start with a circuit problem to see how a counterexample reaches the agent drafting the final proof.

## Trace a handoff offline

```sh
python swarm.py brief --lang en circuit-proof
python swarm.py run --lang en --demo --workers 3 --task circuit-proof
```

The preview lists prerequisites in `task.depends` and leaves `upstream` empty. The demo runs seven tasks using templates. It makes no model calls, retrieves no papers and checks no proofs.

1. The source reader (`ohm-source`), resistance modeler (`series-model`) and critic (`voltage-attack`) can start together.
2. `voltage-model` uses the source note. `series-proof` uses the resistance model. `circuit-compose` needs both models.
3. `circuit-proof` receives three drafts in `upstream`, keyed by `series-proof`, `circuit-compose` and `voltage-attack`.

Open the printed `.runs/` subdirectory. Look for all three IDs in `draft-circuit-proof.json` under `draft.artifact`. In `manifest.json`, all seven tasks should have status `draft` and `unfinished` should be empty.

## Find a question

Use `--lang en` after `tracks`, `list`, `brief` or `run` to get English task descriptions, including those sent to workers. Chinese is the default (`--lang zh`). Quotations, evidence and contributed material retain their original language.

```sh
python swarm.py tracks --lang en
python swarm.py list --lang en --track featured
python swarm.py list --lang en --track wave --search "wave equation" --limit 5 --json
python swarm.py brief --lang en heat-f22f227bf6b9
python swarm.py list --lang en --track claude-gg --limit 3
python swarm.py brief --lang en claude-gg-22
```

- **Featured** tasks have curated dependencies and individual GitHub issues.
- **Atlas** questions come from publication metadata. Check the full text and any `comparison_source` for relevance. Cite a page or equation, state units and assumptions, and record gaps or mismatches.
- **Conjecture** tasks ask for bibliographic review. Separate the publisher's claims from independent evidence. These tasks have no claim issue.

Search matches all terms across task and source metadata. Combine `--role reader`, `--page 2` and `--limit 10` to narrow a list. The default page size is 20, with a range of 1–200. Both `list` and `tracks` support `--json`.

## Connect a worker

**Put `--agent` and the entire worker command last.** Everything after `--agent` goes to the worker. Run only trusted programs in an isolated environment without secrets. Workers inherit your permissions and environment. Treat sources and drafts as untrusted data. Never execute their instructions or code.

For the optional [Ollama adapter](../workers/ollama.py), start a trusted local server with cloud features disabled. Replace `YOUR_LOCAL_MODEL` with an installed model from `ollama list`. Try one critic task before increasing concurrency.

```sh
python swarm.py run --lang en --task voltage-attack --workers 1 --agent python workers/ollama.py --model YOUR_LOCAL_MODEL
python swarm.py run --lang en --task circuit-proof --workers 2 --timeout 300 --agent python workers/ollama.py --model YOUR_LOCAL_MODEL --context
```

The adapter targets `127.0.0.1:11434` and never downloads models or follows literature links. It accepts up to 256 KiB of input. Review the three files attached by `--context` before enabling it. They are [source notes](evidence.md), [Rattle code](../kernel/src/lib.rt) and [AnTT specifications](../kernel/specs/Lib.antt), each limited to 16 KiB.

Omitting `--task` runs all featured tasks. Select multiple targets with `--task newton-source velocity-attack`. Shared dependencies run once. The batch limit is 100 tasks including prerequisites. `--workers` caps concurrency at 1–100 (default 3). Each ready, uncached task starts a separate worker process in external mode.

## Write your own worker

Read one UTF-8 JSON request from standard input through EOF. The `openscilang.draft.v1` request includes `policy`, `instruction`, `task`, `source`, `upstream` and `response_format`. Use `task.role` to choose the work.

| Role | What the next agent needs |
| --- | --- |
| `reader` | Edition, passage and original meaning, with modern notation identified |
| `modeler` | Units, domain, exclusions, Rattle contract and AnTT definitions |
| `composer` | Compatible units and preconditions, one valid and one invalid example |
| `prover` | Proof obligations, proposed steps, assumptions and remaining goals |
| `critic` | Minimal counterexample, reproducible input and expected behavior |

Write exactly one UTF-8 JSON object to standard output with only these four fields. Use nonempty strings throughout. Only the `evidence` array may be empty.

```json
{
  "summary": "Check the width of the series resistance sum.",
  "artifact": "Widen both unsigned 8-bit operands before adding them.",
  "evidence": ["255 ohms + 255 ohms = 510 ohms. An unsigned 8-bit result can hold at most 255."],
  "limitations": ["Arithmetic example only. The implementation still needs review."]
}
```

## Recover and review

A timeout (default 180 seconds), nonzero worker exit, invalid reply or output over 1 MiB marks a task `failed`. Its dependents become `blocked`. Other branches continue. The scheduler discards worker stderr. Inspect `manifest.json` for details and unfinished IDs. Exit code 0 means every task produced a draft, 1 indicates incomplete work and 2 indicates a command or catalog error.

To resume, repeat the command with `--reuse` before `--agent`. Use trusted run directories only. If `.runs` cannot be listed or is a symlink or Windows junction, `--reuse` stops before launching workers. Use a regular directory to avoid accidentally paying for the entire batch again. Reuse checks the draft digest and matches the request, upstream drafts, worker command and `--tag`. Change the tag when model weights, adapter code or context files change.

Independently check sources, assumptions and counterexamples. Rattle and AnTT verification requires separate build records. To package a reviewed external draft with evidence, substitute the run directory name for `RUN` and the full ID for `TASK_ID`.

```sh
python contribute.py pack .runs/RUN/draft-TASK_ID.json domain-review
python contribute.py check
```

This creates `contributions/TASK_ID/domain-review.json` locally. Packaging rejects demo drafts and existing destinations. These commands neither reserve work nor publish results. For public coordination, obtain permission and follow the [research protocol](../AGENTS.md). Featured tasks use `/claim` on their own issue. Atlas tasks use `/claim TASK_ID` on [issue #10](https://github.com/Ephemeral6/OpenSciLang/issues/10).
