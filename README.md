# OpenSciLang

[简体中文](README.zh-CN.md) · **[Try Figure 9](https://ephemeral6.github.io/OpenSciLang/metrics.html?lang=en#m1/nearest/2938/2475/150227)** · [Docs](docs/README.md) · [Agent skill](#agent-skill) · [Multi-agent demo](#bring-your-own-agent) · [Contribute](CONTRIBUTING.md)

**OpenSciLang turns claims in research papers into experiments you can run.** Check a calculation in your browser or give an agent the paper and review its reasoning.

[![Can one confusion matrix give 99.02% accuracy and a true skill statistic of 0.97? Try the Figure 9 quiz.](art/social/figure9-quiz.png)](https://ephemeral6.github.io/OpenSciLang/web/reports/figure9.html?lang=en#m1/nearest/2938/2475/150227)

## Recalculate a published result

A [planet detection study](https://doi.org/10.3390/axioms12040348) tested a model on 300,000 simulated light curves. Here are the counts behind the two reported scores.

| Figure 9 | Predicted absent | Predicted present |
| --- | ---: | ---: |
| No transit | 149,310 | **463** |
| Transit | **2,475** | 147,752 |

Use one threshold and equal weights. The true skill statistic (TSS) is the hit rate minus the false alarm rate. Round only at the end. **[Make a prediction →](https://ephemeral6.github.io/OpenSciLang/web/reports/figure9.html?lang=en#m1/nearest/2938/2475/150227)**

**[Recalculate Figure 9](https://ephemeral6.github.io/OpenSciLang/metrics.html?lang=en#m1/nearest/2938/2475/150227)**　·　**[Give an agent only the paper](https://ephemeral6.github.io/OpenSciLang/prompts/paper-en.txt)**

**Run the same check in Python.** In a Python 3.11+ virtual environment, install from [the project’s package index](https://ephemeral6.github.io/OpenSciLang/simple/openscilang/).

```sh
python -m pip install -i https://ephemeral6.github.io/OpenSciLang/simple openscilang==0.5.0
python -m openscilang audit --demo
```

The audit also checks whether *any* table with the same class sizes can match both scores. [Check your own table](docs/lab.md#paper)

<details>
<summary>See the calculation, the lower bound and a control</summary>

Assume one threshold, equal weights and rounding only at the end. Even putting all 2,955 allowed errors in the smaller class keeps TSS above 0.975. Change the class balance and both scores can fit. [See the assumptions and proof](audits/transit-metrics/)

[![Figure 9 gives a TSS of 0.980434. The lowest possible value at the same class sizes is 0.980270. A synthetic example with different class sizes reaches 0.97.](art/transit-en.svg)](https://ephemeral6.github.io/OpenSciLang/metrics.html?lang=en#test)

[Try Figure 9 in your browser →](https://ephemeral6.github.io/OpenSciLang/metrics.html?lang=en#m1/nearest/2938/2475/150227) · [Lowest TSS at the same class sizes](https://ephemeral6.github.io/OpenSciLang/metrics.html?lang=en#m1/nearest/2955/0/150227) · [Synthetic control](https://ephemeral6.github.io/OpenSciLang/metrics.html?lang=en#m1/nearest/2940/2940/98000)

[Embed the quiz](https://ephemeral6.github.io/OpenSciLang/metrics.html?lang=en#embed) in a lesson or [check the proof in Colab](https://colab.research.google.com/github/Ephemeral6/OpenSciLang/blob/main/notebooks/figure9.ipynb). For a slide, choose **Save PNG** next to the scores. The QR code reopens your table and rounding rule.

**Compare three readings of this paper.** Two agents independently checked the [loss function and orbit](https://ephemeral6.github.io/OpenSciLang/metrics.html?lang=en#independent). Compare their work with [a contributor’s transit duration analysis](https://ephemeral6.github.io/OpenSciLang/casebook.html?lang=en#record=exoplanet-c4f1b6670ac4/table1-radius-mismatch).

</details>

Some checks use AI assistance. Review the [original submissions and credits](https://ephemeral6.github.io/OpenSciLang/community.html?lang=en) and repeat the calculation before citing a result.

**[Two tracks agree on −360 pm. Did they follow the right valley?](https://ephemeral6.github.io/OpenSciLang/six-checks.html?lang=en#frames/900)** Try [@UknownPerson’s counterexample](https://github.com/Ephemeral6/OpenSciLang/pull/479) in a synthetic spectrum. Change the offset to 780 pm and skip one frame. [More community experiments](https://ephemeral6.github.io/OpenSciLang/community.html?lang=en#lab=1)

## Choose an experiment

**[Give two agents the same three arXiv papers](https://ephemeral6.github.io/OpenSciLang/paper.html?lang=en#daily)** · Pick three papers from Hugging Face Daily Papers or [replay a fixed set](https://ephemeral6.github.io/OpenSciLang/paper.html?lang=en#set/1/2612.23707v1,2612.22924v1,2612.27739v1). Each agent chooses what to test in v1. Select **Compare two agents** and paste both first replies per paper. Save all six in Markdown or [export two independent review sheets](casebook/RUN.md#review-two-agents).

After paper 3, [replay two agents’ calculations](https://ephemeral6.github.io/OpenSciLang/bsm.html?lang=en) and [check the counts in Python](casebook/bsm/).

| If you want to… | Start here |
| --- | --- |
| Check a paper | [DOI or arXiv](https://ephemeral6.github.io/OpenSciLang/paper.html?lang=en) · [BibTeX or RIS](https://ephemeral6.github.io/OpenSciLang/paper.html?lang=en#ris) · [Nine papers](https://ephemeral6.github.io/OpenSciLang/paper-audits.html?lang=en) |
| Teach a class | [Three-paper reading list](https://ephemeral6.github.io/OpenSciLang/paper.html?lang=en#set/1/10.3390%2Faxioms12040348,10.5194%2Facp-19-5005-2019,10.3390%2Fmath10142455) · [Worksheets](lesson/) · [Two rods](https://ephemeral6.github.io/OpenSciLang/rods.html?lang=en) |
| Find a counterexample | [Missing dimension](https://ephemeral6.github.io/OpenSciLang/challenges.html?lang=en#x024) · [Velocity](https://ephemeral6.github.io/OpenSciLang/challenges.html?lang=en#velocity) · [Threshold](https://ephemeral6.github.io/OpenSciLang/challenges.html?lang=en#threshold) |
| Inspect a report | [Binary](https://ephemeral6.github.io/OpenSciLang/classification-report.html?lang=en) · [Three classes](https://ephemeral6.github.io/OpenSciLang/three-classes.html?lang=en) · [Python API](docs/python.md) · [Same accuracy, different mistakes](https://ephemeral6.github.io/OpenSciLang/classification-report.html?lang=en#matrix) · [Try a PR check](https://ephemeral6.github.io/OpenSciLang/classification-report.html?lang=en#ci) |
| Review an agent | [Test your agent](https://ephemeral6.github.io/OpenSciLang/agent.html?lang=en) · [Compare solutions](https://ephemeral6.github.io/OpenSciLang/replay.html?lang=en) · [Afterglow proof](https://ephemeral6.github.io/OpenSciLang/afterglow.html?lang=en) |

**[All experiments and replication instructions](docs/guide.md)** · [Website](https://ephemeral6.github.io/OpenSciLang/?lang=en) · [Repository map](docs/README.md#repository-map)

<details>
<summary>Five challenge levels</summary>

| Level | Try a problem | Evidence to return |
| --- | --- | --- |
| L1 | [Three warm-ups](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en#starter) | A failing input or no counterexample on the grid |
| L2 | [Integer calibration](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en#pulse-lock) · [Rounding](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en#adc-window) | Attainable bounds and endpoint arguments |
| L3 | [Mixed samples](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en#mixed-samples) · [Transfer order](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en#tank-order) | Competing explanations and experiments that distinguish them |
| L4 | [Switching springs](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en#switched-oscillator) · [Periodic meshes](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en#entropy-flux) | An exact certificate and a proof of optimality over an infinite domain |
| L5 | [Planet transits](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en#transit) · [OPERA timing](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en#opera) · [Pulsar decay](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en#pulsar) · [GW170817](https://ephemeral6.github.io/OpenSciLang/gw170817.html?lang=en) · [Neutron star disk mass](https://ephemeral6.github.io/OpenSciLang/bns-disk.html?lang=en) | Located claims, a model, a falsification attempt, a control and a reproducible calculation |

[More L5 papers and review criteria](docs/guide.md#research-challenges)

</details>

<details>
<summary>Reconstruct a classification report locally with uvx</summary>

Run the synthetic report with [uvx](https://docs.astral.sh/uv/guides/tools/). Every score reads 1.00, yet 2,500 matrices fit, with 0 to 98 errors among 19,998 predictions. [Install with pip](https://ephemeral6.github.io/OpenSciLang/classification-report.html?lang=en#python)

```sh
uvx --default-index https://ephemeral6.github.io/OpenSciLang/simple openscilang@0.5.0 reconstruct --demo
```

</details>

**Try a blind paper review** · [Did the tide rise by 199 mm?](https://ephemeral6.github.io/OpenSciLang/dublin.html?lang=en) Give your agent [the task alone](https://ephemeral6.github.io/OpenSciLang/prompts/dublin-en.txt). Then move the gauge zero and prove exactly when a falling year and a rising fitted line can coexist.

## Agent skill

[Inspect the openscilang skill](skills/openscilang/), then run one command in your project. Installation uses Node.js. The offline checks use Python 3.11+. [Manual setup and removal](docs/lab.md#install) · [Plugin with MCP tools](plugins/)

For sensitive reports, [run the script locally](docs/lab.md#local-reports) outside a model session. The current standalone skill keeps scores out of URLs.

**Codex**

```sh
npx skills add https://ephemeral6.github.io/OpenSciLang --skill openscilang --agent codex
```

**Claude Code**

```sh
npx skills add https://ephemeral6.github.io/OpenSciLang --skill openscilang --agent claude-code
```

**More clients** · [GitHub Copilot](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en&task=figure9&agent=github-copilot#skill) · [Cursor](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en&task=figure9&agent=cursor#skill) · [Gemini CLI](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en&task=figure9&agent=gemini-cli#skill) · [OpenCode](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en&task=figure9&agent=opencode#skill)

For Gemini CLI with the skill and all six local MCP tools, use the [Gemini extension](plugins/#gemini-cli). Choose one installation method.

In a fresh chat, ask “Use the openscilang skill to run `audit --demo --json`. Derive accuracy and TSS from the four counts in Figure 9. Can rounding explain the reported values?” [Copy the full prompt and check the result](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en&task=figure9#skill)

<details>
<summary>Plugin and MCP setup</summary>

[Try MCP without an editor or model](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en&example=probe&check=local#mcp). Extract the test ZIP and run `node check.cjs` with Node.js 20+. The local server should list six tools, return both L3 challenge IDs and preserve an arXiv edition. Check the editor connection separately.

[Using MCP?](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en&example=reference#mcp) Ask your agent to call `audit_reference` with `{"reference":"1109.4897v2","lang":"en"}` and return only `input`. Substitute your own DOI or arXiv version. No catalog match is required.

- **Install a plugin** · [Codex CLI](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en&client=codex-plugin&example=probe#mcp) · [Claude Code](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en&client=claude-plugin&example=probe#mcp) · [Source and removal](plugins/). Get two skills and six read-only tools. Use only one OpenSciLang MCP connection.

Use Node.js 20+. With Git installed, run the commands for your client below. You can also [download the 0.3.0 plugin ZIP](https://github.com/Ephemeral6/OpenSciLang/releases/download/plugin-0.3.0/openscilang-plugin-0.3.0.zip) and follow the [checksum and local setup instructions](https://github.com/Ephemeral6/OpenSciLang/releases/tag/plugin-0.3.0).

**Claude Code**

```sh
claude plugin install openscilang --marketplace Ephemeral6/OpenSciLang
```

**Codex CLI**

```sh
codex plugin marketplace add Ephemeral6/OpenSciLang
codex plugin add openscilang@ephemeral6
```

Reopen the client and ask it to call `list_challenges` at L3. Look for `mixed-samples` and `tank-order`. [Verify or uninstall](plugins/)

**MCP without the plugin** · [VS Code](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en&client=copilot&example=probe#mcp) · [Cursor / Grok Build](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en&client=cursor&example=probe#mcp) · [Docker](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en&client=docker&example=probe#mcp) · [Give an agent the L4 mesh proof](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en&client=codex&example=proof#mcp) · [Setup guide](mcp/)

</details>

## Bring your own agent

**[Test an agent on your own papers](https://ephemeral6.github.io/OpenSciLang/paper.html?lang=en#ris).** Import a bibliography, print a QR card per paper or [collect first answers for two independent reviewers](casebook/RUN.md#bring-your-own-papers). Each reviewer checks the source, assumptions, rival explanations, controls and calculations.

**Does the critic’s counterexample reach the prover?** Trace seven tasks across five roles in the [series circuit](https://ephemeral6.github.io/OpenSciLang/?lang=en#task-circuit-proof). Run from the repository root with Python 3.11+ and no extra packages.

```sh
python swarm.py brief circuit-proof --lang en
python swarm.py run --lang en --demo --workers 3 --task circuit-proof
```

Open `draft-circuit-proof.json` in the printed directory. Look for the critic’s task ID, `voltage-attack`, in `draft.artifact`. The demo routes templates. It makes no model calls, uploads or claims and checks no proofs. Omit `--lang en` for Chinese tasks.

[Connect your own worker](docs/agents-en.md) · [Inspect the Rattle verification records](https://ephemeral6.github.io/OpenSciLang/?lang=en#rattle) · [Agent examples](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en#skill)

**[14 Rattle science targets rebuilt from source](evidence/rattle/kernel-review/)** · A [fresh GitHub runner](https://github.com/Ephemeral6/OpenSciLang/actions/runs/50576926014/job/156061293183) rebuilt the compiler, 12 libraries and 2 programs. All 14 main theorem digests and both executable digests matched the local records. All 68 negative controls failed at the expected theorem step. The checks cover stated contracts. The underlying physical models still need empirical tests.

## Contribute one check

Does Coulomb’s third reading pass a 5% tolerance? [Compare three submissions](https://ephemeral6.github.io/OpenSciLang/community.html?lang=en#task/coulomb-source) and check which angles enter the calculation. Download the review worksheet to keep the source links and exact revisions.

[Start with pencil and paper](https://ephemeral6.github.io/OpenSciLang/first.html?lang=en). Pick one claim, cite the exact passage and include inputs, a calculation and its limits. [Read the contribution guide](CONTRIBUTING.md) or [browse existing records](contributions/).

[Cite the software](https://ephemeral6.github.io/OpenSciLang/?lang=en#cite) · [Maintenance](docs/maintenance.md) · [Follow experiments](https://ephemeral6.github.io/OpenSciLang/?lang=en#experiments) · [CI](https://github.com/Ephemeral6/OpenSciLang/actions/workflows/checks.yml) · [Rattle build guide](kernel/README.md) · [Download](https://github.com/Ephemeral6/OpenSciLang/releases/latest)

Original project code is licensed under [Apache 2.0](LICENSE). Third-party papers, quotations, data and metadata retain their own terms.
