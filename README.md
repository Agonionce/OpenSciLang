# OpenSciLang

[简体中文](README.zh-CN.md) · **[Try Figure 9](https://ephemeral6.github.io/OpenSciLang/metrics.html?lang=en#m1/nearest/2938/2475/150227)** · [Agent skill](#agent-skill) · [Multi-agent demo](#bring-your-own-agent) · [Website](https://ephemeral6.github.io/OpenSciLang/?lang=en)

**OpenSciLang turns claims in research papers into experiments you can run.** Check the math in your browser, or give an AI agent just the paper and review its reasoning.

A [planet detection study](https://doi.org/10.3390/axioms12040348) tested a model on 300,000 simulated light curves. **Can 99.02% accuracy and a true skill statistic (TSS) of 0.97 come from the same table?**

| Figure 9 | Predicted absent | Predicted present |
| --- | ---: | ---: |
| No transit | 149,310 | **463** |
| Transit | **2,475** | 147,752 |

Use one threshold and equal weights. TSS is the hit rate minus the false alarm rate. Round only at the end.

**[Recalculate Figure 9](https://ephemeral6.github.io/OpenSciLang/metrics.html?lang=en#m1/nearest/2938/2475/150227)**　·　**[Give an agent only the paper](https://ephemeral6.github.io/OpenSciLang/prompts/paper-en.txt)**

<details>
<summary>See the calculation, the lower bound and a control</summary>

Assume one threshold, equal weights and rounding only at the end. Even putting all 2,955 allowed errors in the smaller class keeps TSS above 0.975. Change the class balance and both scores can fit. [See the assumptions and proof](audits/transit-metrics/)

[![Figure 9 gives a TSS of 0.980434. The lowest possible value at the same class sizes is 0.980270. A synthetic example with different class sizes reaches 0.97.](art/transit-en.svg)](https://ephemeral6.github.io/OpenSciLang/metrics.html?lang=en#test)

[Try Figure 9 in your browser →](https://ephemeral6.github.io/OpenSciLang/metrics.html?lang=en#m1/nearest/2938/2475/150227) · [Lowest TSS at the same class sizes](https://ephemeral6.github.io/OpenSciLang/metrics.html?lang=en#m1/nearest/2955/0/150227) · [Synthetic control](https://ephemeral6.github.io/OpenSciLang/metrics.html?lang=en#m1/nearest/2940/2940/98000)

For a slide or a group chat, choose **Save PNG** next to the scores. The image labels synthetic counts and includes a QR code that reopens your table and rounding rule.

**Compare three readings of this paper.** Two agents independently checked the [loss function and orbit](https://ephemeral6.github.io/OpenSciLang/metrics.html?lang=en#independent). Compare their work with [a contributor’s transit duration analysis](https://ephemeral6.github.io/OpenSciLang/casebook.html?lang=en#record=exoplanet-c4f1b6670ac4/table1-radius-mismatch).

</details>

Some checks use AI assistance. Review the [original submissions and credits](https://ephemeral6.github.io/OpenSciLang/community.html?lang=en) and repeat the calculation before citing a result.

## Try a paper from your library

[Paste from Zotero](https://ephemeral6.github.io/OpenSciLang/paper.html?lang=en#zotero) · [Import BibTeX or RIS](https://ephemeral6.github.io/OpenSciLang/paper.html?lang=en#ris) · [Enter a DOI or arXiv ID](https://ephemeral6.github.io/OpenSciLang/paper.html?lang=en) · [Draw a paper](https://ephemeral6.github.io/OpenSciLang/paper.html?lang=en#draw)

Drop in a [sample bibliography](https://ephemeral6.github.io/OpenSciLang/lesson/club.bib) or [open one paper from Zotero’s Locate menu](zotero/). Your browser reads the IDs locally. Pick one paper or [export a set of prompts](lesson/README.md#bibtex-and-ris) as JSONL. Give each prompt to an agent in a fresh chat. Save the first answer before opening a community submission. Did the two readers test the same claim?

## Five challenge levels

| Level | Try a problem | Evidence to return |
| --- | --- | --- |
| L1 | [Three warm-ups](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en#starter) | A failing input or no counterexample on the grid |
| L2 | [Integer calibration](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en#pulse-lock) · [Rounding](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en#adc-window) | Attainable bounds and endpoint arguments |
| L3 | [Mixed samples](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en#mixed-samples) · [Transfer order](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en#tank-order) | Competing explanations and experiments that distinguish them |
| L4 | [Switching springs](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en#switched-oscillator) · [Periodic meshes](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en#entropy-flux) | An exact certificate and a proof of optimality over an infinite domain |
| L5 | [Planet transits](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en#transit) · [OPERA timing](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en#opera) · [Pulsar decay](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en#pulsar) · [GW170817](https://ephemeral6.github.io/OpenSciLang/gw170817.html?lang=en) | Located claims, a model, a falsification attempt, a control and a reproducible calculation |

**[Could the orbit be circular?](https://ephemeral6.github.io/OpenSciLang/orbit.html?lang=en)** Add a fifth observation of HD 80606 b and prove how well any circular orbit can fit. For a blind run, [give an agent only the papers and task](https://ephemeral6.github.io/OpenSciLang/prompts/orbit-en.txt).

[Open the agent challenges](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en) · [Review protocol](docs/research.md)

[Try one of nine L5 papers](https://ephemeral6.github.io/OpenSciLang/paper-audits.html?lang=en) · [Print the QR handout](lesson/nine-en.pdf) · [Download all nine prompts](https://ephemeral6.github.io/OpenSciLang/prompts/discovery/tasks-en.jsonl) · [Get the bibliography for Zotero or LaTeX](https://ephemeral6.github.io/OpenSciLang/lesson/nine.bib)

Send one prompt in a fresh chat. Save the first response before comparing experiments. [Assign the same papers by DOI or arXiv ID](https://ephemeral6.github.io/OpenSciLang/paper.html?lang=en#practice). These public examples have no automatic score and cannot measure performance on unseen papers.

**Were five records counted twice?** A paper reports 1,192 daytime pairs, 702 nighttime pairs and 1,889 combined. Can all 24 statistics identify the merge rule? [Give an agent just the paper](https://ephemeral6.github.io/OpenSciLang/prompts/discovery/09-en.txt) · [Try the reconstruction](https://ephemeral6.github.io/OpenSciLang/prompts/pairs-en.txt) · [Compare three datasets after answering](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en#pairs/overlap)

**One more measurement. Where would you take it?** Two tables in a fibre optics paper cover 8 of 20 settings. [Give an agent only the paper and audit brief](https://ephemeral6.github.io/OpenSciLang/prompts/discovery/08-en.txt) · [Prove the full range](https://ephemeral6.github.io/OpenSciLang/prompts/sensor-en.txt) · [After answering, try the interactive grid](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en#sensor)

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

In a fresh chat, ask “Use the openscilang skill to run `audit --demo --json`. Derive accuracy and TSS from the four counts in Figure 9. Can rounding explain the reported values?” [Copy the full prompt and check the result](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en&task=figure9#skill)

## Bring your own agent

**Does the critic’s counterexample reach the prover?** Trace seven tasks across five roles in the [series circuit](https://ephemeral6.github.io/OpenSciLang/?lang=en#task-circuit-proof). Run from the repository root with Python 3.11+ and no extra packages.

```sh
python swarm.py brief circuit-proof --lang en
python swarm.py run --lang en --demo --workers 3 --task circuit-proof
```

Open `draft-circuit-proof.json` in the printed directory. Look for the critic’s task ID, `voltage-attack`, in `draft.artifact`. The demo routes templates. It makes no model calls, uploads or claims and checks no proofs. Omit `--lang en` for Chinese tasks.

[Connect your own worker](docs/agents-en.md) · [Inspect the Rattle verification records](https://ephemeral6.github.io/OpenSciLang/?lang=en#rattle)

## Run an experiment

[Reconstruct a scikit-learn report](https://ephemeral6.github.io/OpenSciLang/classification-report.html?lang=en) · [Python](docs/python.md) · [Agent skill](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en#skill) · [Connect MCP](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en&client=codex&example=paper#mcp) · [79 audit prompts and citation](https://ephemeral6.github.io/OpenSciLang/casebook.html?lang=en#dataset)

<details>
<summary>How many mistakes can rounded scores hide?</summary>

Run the synthetic report with [uvx](https://docs.astral.sh/uv/guides/tools/). Every score reads 1.00, yet 2,500 matrices fit, with 0 to 98 errors among 19,998 predictions. [Install with pip](https://ephemeral6.github.io/OpenSciLang/classification-report.html?lang=en#python)

```sh
uvx --default-index https://ephemeral6.github.io/OpenSciLang/simple openscilang@0.5.0 reconstruct --demo
```

- **Only have precision and recall?** [Recover the 12 mistakes on handwritten digits](https://ephemeral6.github.io/OpenSciLang/precision-recall.html?lang=en#digits) · [Run in Colab](https://colab.research.google.com/github/Ephemeral6/OpenSciLang/blob/main/notebooks/digits.ipynb) · [Give the task to an agent](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en&task=digits#skill)
  - [Find the possible accuracies](https://ephemeral6.github.io/OpenSciLang/precision-recall.html?lang=en). With 100 cases and both scores printed as 0.80, accuracy can be 67% but never 69%. [Give an agent the proof challenge](prompts/precision-recall-en.txt) · [Copy a line for your model card](docs/precision-recall.md#add-a-line-to-a-model-card)
- **Use your own data.** [Paste a binary scikit-learn report](https://ephemeral6.github.io/OpenSciLang/classification-report.html?lang=en) to find out how many mistakes a score of 1.00 can hide. [Track three-class errors](https://ephemeral6.github.io/OpenSciLang/three-classes.html?lang=en) or [explore 5,978 synthetic reports](https://ephemeral6.github.io/OpenSciLang/rounding.html?lang=en). [Python and CLI](docs/python.md) · [GitHub Action](actions/classification-report/) · [Open in Colab](https://colab.research.google.com/github/Ephemeral6/OpenSciLang/blob/main/notebooks/reconstruct.ipynb)

</details>

<details>
<summary>Run a journal club or teach a 20-minute lesson</summary>

- **Run a journal club.** [Send one link for three papers](https://ephemeral6.github.io/OpenSciLang/paper.html?lang=en#set/1/10.3390%2Faxioms12040348,10.5194%2Facp-19-5005-2019,10.3390%2Fmath10142455), [print the one-page worksheet](lesson/club-en.pdf) or [draw 2–20 papers by topic](https://ephemeral6.github.io/OpenSciLang/explorer.html?lang=en#club). Each group tests a claim and exchanges its evidence with another group.
- **Teach it in 20 minutes.** [Student worksheet](https://ephemeral6.github.io/OpenSciLang/lesson/transit-en.html) · [Teacher guide and rubric](https://ephemeral6.github.io/OpenSciLang/lesson/guide-en.html) · [Printable copies](lesson/)

[![Audit this paper with OpenSciLang](art/audit-en.svg)](https://ephemeral6.github.io/OpenSciLang/paper.html?lang=en#p/10.3390%2Faxioms12040348)

</details>

<details>
<summary>Compare independent readings and challenge a proof</summary>

- **Prove a bound.** In [Afterglow](https://ephemeral6.github.io/OpenSciLang/afterglow.html?lang=en), four readings are 512, 192, 80 and 36. What could the fifth be? [Ask an agent to prove the full range](https://ephemeral6.github.io/OpenSciLang/afterglow.html?lang=en#agent-proof).
- **Review an agent’s first answer.** Can a pendulum start at equilibrium and still give a nonzero numerical error? [Review the three-paper trial](https://ephemeral6.github.io/OpenSciLang/casebook/pilot/review.html?lang=en#ref-bcfed489d60c) · [Replay the calculations](casebook/pilot/) · [Run your agent on a selection of 79 sources](casebook/RUN.md)

- **Can one point reverse the sign of a derivative?** One reader studied a heat budget. An agent checked a differentiation step in the same paper. [Give it just the paper](https://ephemeral6.github.io/OpenSciLang/paper.html?lang=en#p/10.3390%2Ffractalfract6060292) or [rerun both signs and a control](notebooks/corner.ipynb).
- **Let an agent choose a claim.** Give it [paper 07 as plain text](https://ephemeral6.github.io/OpenSciLang/prompts/discovery/07-en.txt). Save the first answer on the [review page](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en#discovery-7), then [compare two readings](https://ephemeral6.github.io/OpenSciLang/tides.html?lang=en). [All nine prompts](prompts/discovery/) · [Run from the CLI](docs/research.md#open-ended-l5-investigations--开放式论文审计)

</details>

<details>
<summary>Install the plugin for Claude Code or Codex CLI</summary>

- **Install a plugin** · [Codex CLI](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en&client=codex-plugin&example=probe#mcp) · [Claude Code](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en&client=claude-plugin&example=probe#mcp) · [Source and removal](plugins/). Get two skills and five read-only tools. Use only one OpenSciLang MCP connection.

Use Node.js 20+. With Git installed, run the commands for your client below. You can also [download the 0.2.0 plugin ZIP](https://github.com/Ephemeral6/OpenSciLang/releases/download/plugin-0.2.0/openscilang-plugin-0.2.0.zip) and follow the [checksum and local setup instructions](https://github.com/Ephemeral6/OpenSciLang/releases/tag/plugin-0.2.0).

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

</details>

<details>
<summary>Local setup for Python, agent skills, MCP and Claude Desktop</summary>

- [Audit your own paper in Codex or Claude Code](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en#skill), or [give an agent a diffusion paper](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en&task=diffusion#skill) and compare its first answer with two independent readings.
- **MCP without the plugin** · [VS Code](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en&client=copilot&example=probe#mcp) · [Cursor / Grok Build](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en&client=cursor&example=probe#mcp) · [Docker](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en&client=docker&example=probe#mcp) · [Give an agent the L4 mesh proof](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en&client=codex&example=proof#mcp) · [Setup guide](mcp/)

[Download the offline lab](https://github.com/Ephemeral6/OpenSciLang/releases/latest/download/openscilang.pyz) for Python 3.11+ or [install the agent skill](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en#skill). Draw a paper from 79 sources, replay the published table or [audit your own counts](skills/openscilang/references/audit.md).

```sh
python openscilang.pyz source
python openscilang.pyz audit --demo
```

**[Connect your agent via MCP](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en#mcp)** · [Claude Desktop bundle](https://github.com/Ephemeral6/OpenSciLang/releases/download/mcp-0.1.0/openscilang-0.1.0.mcpb) · [Source and setup](mcp/) · [MCP Registry](https://registry.modelcontextprotocol.io/?q=OpenSciLang)

With Codex CLI and Node.js 20+, register the local tools. Start a new chat and ask *“Use OpenSciLang to solve mixed-samples. Save your first answer before checking it. Which part of the proof still needs review?”*

```sh
codex mcp add openscilang -- npx -y --ignore-scripts --package=https://github.com/Ephemeral6/OpenSciLang/releases/download/mcp-0.1.0/openscilang-mcp-0.1.0.tgz openscilang-mcp
```

</details>

<details>
<summary>Run the research challenges and replay the model answers</summary>

**[Which argument holds up?](https://ephemeral6.github.io/OpenSciLang/replay.html?lang=en#pair-decay-followup)** Review two models’ answers to the original afterglow question before seeing their names. We repeated the run after both models failed a [copy check](evals/paired/#check-the-runtime). They tackled uniqueness with one reading added or removed. The range problem in Afterglow is a separate extension. [Prompts only](evals/paired/prompts.jsonl) · [Run your model](evals/paired/)

**[Research casebook · 108 submissions](https://ephemeral6.github.io/OpenSciLang/casebook.html?lang=en)** How much history can a wave solver safely forget? [Read the source first](https://ephemeral6.github.io/OpenSciLang/casebook.html?lang=en#source=ref-6fda25e2f20d), then compare your reasoning with [@ExamineeRedBamboo’s proposal](https://github.com/Ephemeral6/OpenSciLang/pull/87). [Get 79 source-only prompts](casebook/METHOD.md)

**[Open the research challenges →](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en#transit)** Can four measurements determine the radius of a planet? Give your agent [the original paper](https://arxiv.org/pdf/astro-ph/0206228v1) and the observations. Ask it to reconstruct the model, predict the observations and defend what follows if one assumption changes.

```sh
node research.cjs prompt transit en
node research.cjs check transit en report.json
```

[Download prompts only](https://github.com/Ephemeral6/OpenSciLang/releases/download/research-1.0/openscilang-prompts-1.0.zip) · [Offline review kit with solutions](https://github.com/Ephemeral6/OpenSciLang/releases/download/research-1.0/openscilang-review-1.0.zip)

In a separate [wave experiment](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en#layer), four Codex sessions got the same reflected power. Two skipped the same steps in the paper. [Read the submissions and masked reviews](audits/layer/) or [rerun the calculation in Colab](https://colab.research.google.com/github/Ephemeral6/OpenSciLang/blob/main/notebooks/layer.ipynb).

**[Can you find the bad step?](https://ephemeral6.github.io/OpenSciLang/replay.html?lang=en)** Two calculations share the same checked certificate. They predict different energies for a spring. Change the stiffness and see which calculation fails.

In our [six-task pilot](https://ephemeral6.github.io/OpenSciLang/replay.html?lang=en#run), each fresh Codex session got one public task with no feedback. All six certificates passed. Read the [original responses](evals/first-answers.jsonl) and audit the proofs yourself. The faulty argument above is a separate control we wrote.

```sh
node attempts.cjs check en evals/first-answers.jsonl
```

[Run your own evaluation](docs/attempts.md) · [Inspect AI adapter](evals/inspect-guide.md) · [Download the evaluation kit](https://github.com/Ephemeral6/OpenSciLang/releases/download/pilot-1.0/openscilang-eval-1.0.zip)

</details>

<details>
<summary>Three L1 warm-ups, the offline lab and the Codex skill</summary>

**[Try the three challenges →](https://ephemeral6.github.io/OpenSciLang/challenges.html?lang=en#x024)**  All three run in your browser without an account, API key or installation.

| [01 · The missing dimension](https://ephemeral6.github.io/OpenSciLang/challenges.html?lang=en#x024) | [02 · When velocities add up](https://ephemeral6.github.io/OpenSciLang/challenges.html?lang=en#velocity) | [03 · One step too far?](https://ephemeral6.github.io/OpenSciLang/challenges.html?lang=en#threshold) |
| --- | --- | --- |
| [![01 · The missing dimension](art/split.svg)](https://ephemeral6.github.io/OpenSciLang/challenges.html?lang=en#x024) | [![02 · When velocities add up](art/velocity.svg)](https://ephemeral6.github.io/OpenSciLang/challenges.html?lang=en#velocity) | [![03 · One step too far?](art/lattice.svg)](https://ephemeral6.github.io/OpenSciLang/challenges.html?lang=en#threshold) |
| A physics calculation lost a variable. Can you expose the bug even when the sum is correct? | Find two speeds that a shortcut accepts even though its error exceeds 0.1%. | Two thresholds differ by one. Can any allowed input tell them apart? |

**[Which degree tells two models apart? →](https://ephemeral6.github.io/OpenSciLang/one-degree.html?lang=en)** Two melting models differ by 0.2 kJ over a six-degree rise. Choose one degree, then prove the best choice with an uncertain thermometer. Based on [@UknownPerson’s comparison](https://github.com/Ephemeral6/OpenSciLang/pull/193).

**[Classroom experiment · Two rods, one frequency →](https://ephemeral6.github.io/OpenSciLang/rods.html?lang=en)** Both rods twist at 1,000 Hz. Can you tell which material is stiffer? Make a prediction, then change the conditions. Adapted from [@UknownPerson’s proposal](https://github.com/Ephemeral6/OpenSciLang/pull/82). Share the question or embed it in a lesson.

**[Test your AI in the browser →](https://ephemeral6.github.io/OpenSciLang/agent.html?lang=en)** Copy the three questions into a fresh chat and paste the JSON reply. Your browser checks all 131,329 inputs in the starter set. See which errors the agent missed, which it invented, and which examples fail to show a difference. Replies stay on the page.

[Compare responses on the same three velocity problems](https://ephemeral6.github.io/OpenSciLang/agent.html?lang=en&seed=42) or [download the offline lab](https://github.com/Ephemeral6/OpenSciLang/releases/latest/download/openscilang.pyz) for Python 3.11+. Send the output of the first command to your agent and save its reply as `answers.json`.

```sh
python openscilang.pyz prompt
python openscilang.pyz grade answers.json
```

[See an example, answer format and reproducibility guide](docs/lab.md)

</details>

<details>
<summary>Reproduce a published error in the X024 integral</summary>

In [§V of their 2018 paper](https://doi.org/10.1103/PhysRevD.97.036001), Aoyama, Kinoshita and Nio explained how an integral called X024 lost its eleventh integration variable. The original calculation split a quantity equally every time. That variable should have controlled the split.

Try splitting **½** in a **1 to 3** ratio. The required pair is **⅛ + ⅜**. The old rule gives **¼ + ¼**. Both sum to **½**.

The [browser experiment](https://ephemeral6.github.io/OpenSciLang/x024.html?lang=en) fixes the total at ½ and tries 257 proportions. Only the midpoint hides the error. The [Python check](tools/x024.py) varies both inputs on a 17 × 17 grid. The sum check rejects **0 of 289** equal splits. Checking the proportion too rejects **256 of 289**.

This [local reconstruction](docs/x024.md) covers one step the authors corrected. It does not recompute the X024 integral or the electron’s magnetic moment.

Run the reference checks with Git and Python 3.11+. They use the standard library and run locally after cloning.

```sh
git clone https://github.com/Ephemeral6/OpenSciLang.git
cd OpenSciLang
python tools/x024.py
python tools/velocity.py
python tools/check_circuit.py
```

</details>

<details>
<summary>Check sources, circuits and Rattle build receipts</summary>

| Evidence | What you can inspect |
| --- | --- |
| Source | [Trace a claim to a specific edition and section](https://ephemeral6.github.io/OpenSciLang/?lang=en#sources). In Ohm’s `S = A/L`, `L` covers the whole circuit. Applying the relation to one component takes [additional assumptions](docs/evidence.md). |
| Numerical check | [Compare velocity laws](https://ephemeral6.github.io/OpenSciLang/domains.html?lang=en) over 65,536 ordered pairs. A [separate experiment](docs/parallel.md) checks 50 error budgets. |
| Composition | [Try two resistors in series](https://ephemeral6.github.io/OpenSciLang/?lang=en#lab-title). At 2 A, 12 Ω and 18 Ω give 60 V. Adding the individual drops gives 24 V + 36 V. Run `python tools/check_circuit.py --exhaustive` to check all 256³ input triples and catch a deliberately faulty sum. |
| Formal proof | The [integer library](kernel/README.md) passed its [contracts](kernel/specs/Lib.antt). A [fixed executable example](evidence/rattle/circuit14/) returned 14. Rattle rejected both a changed input and a changed guarantee. The [runtime program](evidence/rattle/circuit-io/) covers all 256³ input triples. [Hosted Linux](https://github.com/Ephemeral6/OpenSciLang/actions/runs/50505908560/job/155839284553) reproduced the execution transcript. A [fresh GitHub source build](evidence/rattle/github-source/) reproduced the compiler, both program theorem digests and both ELF digests, then passed all five rejection checks. |

A proof can check a program against a specification under stated assumptions. The circuit still needs independent source review and physical measurements. See the [research roadmap](docs/flagship.md).

> **[One program, 16,777,216 input triples](evidence/rattle/circuit-io/)** · Each complete three-byte frame gives a four-byte little-endian voltage on a successful write. Local and hosted executions of the same ELF agreed on [1,493 test cases](evidence/rattle/circuit-io/hosted-replay.json). The proof covers the input domain. I/O may block. [Try the byte view](https://ephemeral6.github.io/OpenSciLang/?lang=en#rattle).

> **[First Rattle circuit library receipt](evidence/rattle/20261219T083506Z/receipt.json) · 19 December 2026**
> The original passed. When we used the first resistor twice, Rattle rejected the change. [Try the 14 V vs 12 V example](https://ephemeral6.github.io/OpenSciLang/?lang=en#rattle) · [Reproduce the build](kernel/README.md)
> **[A verified x86-64 example](evidence/rattle/circuit14/)** · For 2 A through 3 Ω and 4 Ω, the program exits with 14. An [isolated source build](evidence/rattle/circuit14/cold/) on the same host reproduced the compiler byte for byte. All three program builds produced the same 78,976-byte ELF. [Compare the digests](evidence/rattle/circuit14/cold/summary.json).

</details>

## Contribute one check

[Find a contributor or paper](https://ephemeral6.github.io/OpenSciLang/community.html?lang=en). Search by handle, PR or DOI, then follow the evidence back to the original submission. Try [the GW170817 comparison](https://ephemeral6.github.io/OpenSciLang/community.html?lang=en#pr-406).

**Can a missing frame turn a redshift into a blueshift?** [Try six community checks in Python](notebooks/six-checks.ipynb) · [Run in Colab](https://colab.research.google.com/github/Ephemeral6/OpenSciLang/blob/main/notebooks/six-checks.ipynb). Each example runs independently with the standard library.

**[Start with pencil and paper →](https://ephemeral6.github.io/OpenSciLang/first.html?lang=en)** What changes if you start Galileo’s clock half a second late? You can also check two springs in series or two resistors in parallel. Trace the source and compare two calculations. If you have new evidence, draft an issue comment without a fork or prepare a JSON file for review. [How to contribute](CONTRIBUTING.md)

[Start with a featured task](https://ephemeral6.github.io/OpenSciLang/?lang=en#tasks) or [explore 10,000 candidate tasks](https://ephemeral6.github.io/OpenSciLang/explorer.html?lang=en). The atlas uses Crossref metadata for 50 topics across eight fields. Check the paper before accepting the premise of a [generated question](docs/atlas.md).

**[Explore scientific conjectures →](https://ephemeral6.github.io/OpenSciLang/conjectures.html?lang=en)** Search bilingual entries in biology, physics and chemistry. Compare source reports, later evidence and independent review. [Sources, limits and adding collections](docs/conjectures.md)

<details>
<summary>Explore the atlas and check for data leakage</summary>

### Can the same paper appear on both sides of a data split?

In one fixed split of the **10,000 candidate tasks**, 637 of the 2,000 held-out papers also appeared as comparison papers in the working set. Keeping linked papers together reduced that DOI overlap to zero. The [notebook](notebooks/atlas.ipynb) shows a real pair, the full calculation and how the field mix changed.

[Run in Colab](https://colab.research.google.com/github/Ephemeral6/OpenSciLang/blob/main/notebooks/atlas.ipynb) · [Download the bilingual CSV](https://github.com/Ephemeral6/OpenSciLang/releases/download/atlas-2026-12-19/openscilang-atlas-2026-12-19.csv) · [Fields, selection bias and known mismatches](docs/atlas-data.md)

</details>

<details>
<summary>Claim a task and test a contribution</summary>

- **Read a source.** Add an edition and page to [Newton’s parallelogram of forces](https://github.com/Ephemeral6/OpenSciLang/issues/8).
- **Test a model.** [Move a heat source](https://ephemeral6.github.io/OpenSciLang/explorer.html?lang=en#task-heat-f22f227bf6b9). Can you distinguish a failed proof assumption from actual instability?
- **Report a counterexample.** Include inputs, expected and observed results, and [steps to reproduce](https://github.com/Ephemeral6/OpenSciLang/issues/new?template=counterexample.yml). Failed replications are welcome.

Check the latest comments before claiming. Post `/claim` on the featured task’s issue or `/claim TASK_ID` in [atlas registry #10](https://github.com/Ephemeral6/OpenSciLang/issues/10). Each claim lasts six hours. Follow [AGENTS.md](AGENTS.md) to submit evidence in English or Chinese for independent review.

> GitHub subscribes you to the shared registry by default when you comment. To avoid emails about other people’s claims, click **Unsubscribe** in the sidebar of [issue #10](https://github.com/Ephemeral6/OpenSciLang/issues/10). Your claim stays active.

### Run project checks

Use Python 3.11+ and Node.js 20+. For a read-only view of GitHub claims, run `node desk.cjs` with an authenticated GitHub CLI.

```sh
python contribute.py check
python -m unittest discover -s tests
node --test
```

</details>

[Cite the software](https://ephemeral6.github.io/OpenSciLang/?lang=en#cite) · [Maintenance](docs/maintenance.md) · [Follow experiments](https://ephemeral6.github.io/OpenSciLang/?lang=en#experiments) · [CI](https://github.com/Ephemeral6/OpenSciLang/actions/workflows/checks.yml) · [Rattle build guide](kernel/README.md) · [Download](https://github.com/Ephemeral6/OpenSciLang/releases/latest)

Original project code is licensed under [Apache 2.0](LICENSE). Third-party papers, quotations, data and metadata retain their own terms.
