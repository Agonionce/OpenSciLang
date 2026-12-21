# Experiments and replication

[Home](../README.md) · [Documentation](README.md) · [简体中文](guide.zh-CN.md)

**Explore**　[Reading a paper](#reading-a-paper) · [Research challenges](#research-challenges) · [Classification reports](#classification-reports) · [Classroom activities](#classroom-activities) · [Independent checks](#independent-checks)

**Work with agents**　[Agent setup](#agent-setup) · [Offline tools](#offline-tools) · [Reviewing answers](#reviewing-answers) · [First challenges](#first-challenges)

**Reproduce and contribute**　[X024](#x024) · [Circuit proofs](#circuit-proofs) · [Community records](#community-records) · [Atlas sampling](#atlas-sampling) · [Submitting a check](#submitting-a-check)

## Reading a paper

To reproduce Figure 9, start with the [four published counts](../README.md#openscilang).

[Paste from Zotero](https://ephemeral6.github.io/OpenSciLang/paper.html?lang=en#zotero) · [Import BibTeX or RIS](https://ephemeral6.github.io/OpenSciLang/paper.html?lang=en#ris) · [Enter a DOI or arXiv ID](https://ephemeral6.github.io/OpenSciLang/paper.html?lang=en) · [Draw a paper](https://ephemeral6.github.io/OpenSciLang/paper.html?lang=en#draw)

Drop in a [sample bibliography](https://ephemeral6.github.io/OpenSciLang/lesson/club.bib) or [open one paper from Zotero’s Locate menu](../zotero/). Your browser reads the IDs locally. Pick one paper or [export a set of prompts](../lesson/README.md#bibtex-and-ris) as JSONL. Give each prompt to an agent in a fresh chat. Save the first answer before opening a community submission. Did the two readers test the same claim?

## Research challenges

| Level | Try a problem | Evidence to return |
| --- | --- | --- |
| L1 | [Three warm-ups](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en#starter) | A failing input or no counterexample on the grid |
| L2 | [Integer calibration](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en#pulse-lock) · [Rounding](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en#adc-window) | Attainable bounds and endpoint arguments |
| L3 | [Mixed samples](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en#mixed-samples) · [Transfer order](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en#tank-order) | Competing explanations and experiments that distinguish them |
| L4 | [Switching springs](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en#switched-oscillator) · [Periodic meshes](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en#entropy-flux) | An exact certificate and a proof of optimality over an infinite domain |
| L5 | [Planet transits](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en#transit) · [OPERA timing](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en#opera) · [Pulsar decay](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en#pulsar) · [GW170817](https://ephemeral6.github.io/OpenSciLang/gw170817.html?lang=en) · [Neutron star disk mass](https://ephemeral6.github.io/OpenSciLang/bns-disk.html?lang=en) | Located claims, a model, a falsification attempt, a control and a reproducible calculation |

**[Could the orbit be circular?](https://ephemeral6.github.io/OpenSciLang/orbit.html?lang=en)** Add a fifth observation of HD 80606 b and prove how well any circular orbit can fit. For a blind run, [give an agent only the papers and task](https://ephemeral6.github.io/OpenSciLang/prompts/orbit-en.txt).

[Open the agent challenges](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en) · [Review protocol](research.md)

[Try one of nine L5 papers](https://ephemeral6.github.io/OpenSciLang/paper-audits.html?lang=en) · [Print the QR handout](../lesson/nine-en.pdf) · [Download all nine prompts](https://ephemeral6.github.io/OpenSciLang/prompts/discovery/tasks-en.jsonl) · [Get the bibliography for Zotero or LaTeX](https://ephemeral6.github.io/OpenSciLang/lesson/nine.bib)

Send one prompt in a fresh chat. Save the first response before comparing experiments. [Assign the same papers by DOI or arXiv ID](https://ephemeral6.github.io/OpenSciLang/paper.html?lang=en#practice). These public examples have no automatic score and cannot measure performance on unseen papers.

**Were five records counted twice?** A paper reports 1,192 daytime pairs, 702 nighttime pairs and 1,889 combined. Can all 24 statistics identify the merge rule? [Give an agent just the paper](https://ephemeral6.github.io/OpenSciLang/prompts/discovery/09-en.txt) · [Try the reconstruction](https://ephemeral6.github.io/OpenSciLang/prompts/pairs-en.txt) · [Compare three datasets after answering](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en#pairs/overlap)

**One more measurement. Where would you take it?** Two tables in a fibre optics paper cover 8 of 20 settings. [Give an agent only the paper and audit brief](https://ephemeral6.github.io/OpenSciLang/prompts/discovery/08-en.txt) · [Prove the full range](https://ephemeral6.github.io/OpenSciLang/prompts/sensor-en.txt) · [After answering, try the interactive grid](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en#sensor)

## Classification reports

[Reconstruct a scikit-learn report](https://ephemeral6.github.io/OpenSciLang/classification-report.html?lang=en) · [Python](python.md) · [Agent skill](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en#skill) · [Connect MCP](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en&client=codex&example=paper#mcp) · [79 audit prompts and citation](https://ephemeral6.github.io/OpenSciLang/casebook.html?lang=en#dataset)

[Run the synthetic report locally](python.md) with uvx. Every score reads 1.00, yet 2,500 matrices fit, with 0 to 98 errors among 19,998 predictions. [Install with pip](https://ephemeral6.github.io/OpenSciLang/classification-report.html?lang=en#python)

- **Only have precision and recall?** [Recover the 12 mistakes on handwritten digits](https://ephemeral6.github.io/OpenSciLang/precision-recall.html?lang=en#digits) · [Run in Colab](https://colab.research.google.com/github/Ephemeral6/OpenSciLang/blob/main/notebooks/digits.ipynb) · [Give the task to an agent](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en&task=digits#skill)
  - [Find the possible accuracies](https://ephemeral6.github.io/OpenSciLang/precision-recall.html?lang=en). With 100 cases and both scores printed as 0.80, accuracy can be 67% but never 69%. [Give an agent the proof challenge](../prompts/precision-recall-en.txt) · [Copy a line for your model card](precision-recall.md#add-a-line-to-a-model-card)
- **Use your own data.** [Paste a binary scikit-learn report](https://ephemeral6.github.io/OpenSciLang/classification-report.html?lang=en) to find out how many mistakes a score of 1.00 can hide. [Track three-class errors](https://ephemeral6.github.io/OpenSciLang/three-classes.html?lang=en) or [explore 5,978 synthetic reports](https://ephemeral6.github.io/OpenSciLang/rounding.html?lang=en). [Python and CLI](python.md) · [GitHub Action](../actions/classification-report/) · [Open in Colab](https://colab.research.google.com/github/Ephemeral6/OpenSciLang/blob/main/notebooks/reconstruct.ipynb)

## Classroom activities

- **Run a journal club.** [Send one link for three papers](https://ephemeral6.github.io/OpenSciLang/paper.html?lang=en#set/1/10.3390%2Faxioms12040348,10.5194%2Facp-19-5005-2019,10.3390%2Fmath10142455), [print the one-page worksheet](../lesson/club-en.pdf) or [draw 2–20 papers by topic](https://ephemeral6.github.io/OpenSciLang/explorer.html?lang=en#club). Each group tests a claim and exchanges its evidence with another group.
- **Teach it in 20 minutes.** [Student worksheet](https://ephemeral6.github.io/OpenSciLang/lesson/transit-en.html) · [Teacher guide and rubric](https://ephemeral6.github.io/OpenSciLang/lesson/guide-en.html) · [Printable copies](../lesson/)

[![Audit this paper with OpenSciLang](../art/audit-en.svg)](https://ephemeral6.github.io/OpenSciLang/paper.html?lang=en#p/10.3390%2Faxioms12040348)

## Independent checks

- **Prove a bound.** In [Afterglow](https://ephemeral6.github.io/OpenSciLang/afterglow.html?lang=en), four readings are 512, 192, 80 and 36. What could the fifth be? [Ask an agent to prove the full range](https://ephemeral6.github.io/OpenSciLang/afterglow.html?lang=en#agent-proof).
- **Review an agent’s first answer.** Can a pendulum start at equilibrium and still give a nonzero numerical error? [Review the three-paper trial](https://ephemeral6.github.io/OpenSciLang/casebook/pilot/review.html?lang=en#ref-bcfed489d60c) · [Replay the calculations](../casebook/pilot/) · [Run your agent on a selection of 79 sources](../casebook/RUN.md)

- **Can one point reverse the sign of a derivative?** One reader studied a heat budget. An agent checked a differentiation step in the same paper. [Give it just the paper](https://ephemeral6.github.io/OpenSciLang/paper.html?lang=en#p/10.3390%2Ffractalfract6060292) or [rerun both signs and a control](../notebooks/corner.ipynb).
- **Let an agent choose a claim.** Give it [paper 07 as plain text](https://ephemeral6.github.io/OpenSciLang/prompts/discovery/07-en.txt). Save the first answer on the [review page](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en#discovery-7), then [compare two readings](https://ephemeral6.github.io/OpenSciLang/tides.html?lang=en). [All nine prompts](../prompts/discovery/) · [Run from the CLI](research.md#open-ended-l5-investigations--开放式论文审计)

## Agent setup

For the standalone skill, see [setup and removal](lab.md#install).
The plugin includes two skills and six read-only MCP tools. [Install, verify or remove the plugin](../plugins/). Use only one OpenSciLang MCP connection at a time.

## Offline tools

- [Audit your own paper in Codex or Claude Code](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en#skill), or [give an agent a diffusion paper](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en&task=diffusion#skill) and compare its first answer with two independent readings.
- **MCP without the plugin** · [VS Code](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en&client=copilot&example=probe#mcp) · [Cursor / Grok Build](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en&client=cursor&example=probe#mcp) · [Docker](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en&client=docker&example=probe#mcp) · [Give an agent the L4 mesh proof](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en&client=codex&example=proof#mcp) · [Setup guide](../mcp/)

[Download the offline lab](https://github.com/Ephemeral6/OpenSciLang/releases/latest/download/openscilang.pyz) for Python 3.11+ or [install the agent skill](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en#skill). Draw a paper from 79 sources, replay the published table or [audit your own counts](../skills/openscilang/references/audit.md).

```sh
python openscilang.pyz source
python openscilang.pyz audit --demo
```

**[Connect your agent via MCP](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en#mcp)** · [Claude Desktop bundle](https://github.com/Ephemeral6/OpenSciLang/releases/download/mcp-0.2.0/openscilang-0.2.0.mcpb) · [Source and setup](../mcp/) · [MCP Registry](https://registry.modelcontextprotocol.io/?q=OpenSciLang)

With Codex CLI and Node.js 20+, register the local tools. Start a new chat and ask *“Use OpenSciLang to solve mixed-samples. Save your first answer before checking it. Which part of the proof still needs review?”*

```sh
codex mcp add openscilang -- npx -y --ignore-scripts --package=https://github.com/Ephemeral6/OpenSciLang/releases/download/mcp-0.2.0/openscilang-mcp-0.2.0.tgz openscilang-mcp
```

## Reviewing answers

**[Which argument holds up?](https://ephemeral6.github.io/OpenSciLang/replay.html?lang=en#pair-decay-followup)** Review two models’ answers to the original afterglow question before seeing their names. We repeated the run after both models failed a [copy check](../evals/paired/#check-the-runtime). They tackled uniqueness with one reading added or removed. The range problem in Afterglow is a separate extension. [Prompts only](../evals/paired/prompts.jsonl) · [Run your model](../evals/paired/)

**[Research casebook · 108 submissions](https://ephemeral6.github.io/OpenSciLang/casebook.html?lang=en)** How much history can a wave solver safely forget? [Read the source first](https://ephemeral6.github.io/OpenSciLang/casebook.html?lang=en#source=ref-6fda25e2f20d), then compare your reasoning with [@ExamineeRedBamboo’s proposal](https://github.com/Ephemeral6/OpenSciLang/pull/87). [Get 79 source-only prompts](../casebook/METHOD.md)

**[Open the research challenges →](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en#transit)** Can four measurements determine the radius of a planet? Give your agent [the original paper](https://arxiv.org/pdf/astro-ph/0206228v1) and the observations. Ask it to reconstruct the model, predict the observations and defend what follows if one assumption changes.

```sh
node research.cjs prompt transit en
node research.cjs check transit en report.json
```

[Download prompts only](https://github.com/Ephemeral6/OpenSciLang/releases/download/research-1.0/openscilang-prompts-1.0.zip) · [Offline review kit with solutions](https://github.com/Ephemeral6/OpenSciLang/releases/download/research-1.0/openscilang-review-1.0.zip)

In a separate [wave experiment](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en#layer), four Codex sessions got the same reflected power. Two skipped the same steps in the paper. [Read the submissions and masked reviews](../audits/layer/) or [rerun the calculation in Colab](https://colab.research.google.com/github/Ephemeral6/OpenSciLang/blob/main/notebooks/layer.ipynb).

**[Can you find the bad step?](https://ephemeral6.github.io/OpenSciLang/replay.html?lang=en)** Two calculations share the same checked certificate. They predict different energies for a spring. Change the stiffness and see which calculation fails.

In our [six-task pilot](https://ephemeral6.github.io/OpenSciLang/replay.html?lang=en#run), each fresh Codex session got one public task with no feedback. All six certificates passed. Read the [original responses](../evals/first-answers.jsonl) and audit the proofs yourself. The faulty argument above is a separate control we wrote.

```sh
node attempts.cjs check en evals/first-answers.jsonl
```

[Run your own evaluation](attempts.md) · [Inspect AI adapter](../evals/inspect-guide.md) · [Download the evaluation kit](https://github.com/Ephemeral6/OpenSciLang/releases/download/pilot-1.0/openscilang-eval-1.0.zip)

## First challenges

**[Try the three challenges →](https://ephemeral6.github.io/OpenSciLang/challenges.html?lang=en#x024)**  All three run in your browser without an account, API key or installation.

| [01 · The missing dimension](https://ephemeral6.github.io/OpenSciLang/challenges.html?lang=en#x024) | [02 · When velocities add up](https://ephemeral6.github.io/OpenSciLang/challenges.html?lang=en#velocity) | [03 · One step too far?](https://ephemeral6.github.io/OpenSciLang/challenges.html?lang=en#threshold) |
| --- | --- | --- |
| [![01 · The missing dimension](../art/split.svg)](https://ephemeral6.github.io/OpenSciLang/challenges.html?lang=en#x024) | [![02 · When velocities add up](../art/velocity.svg)](https://ephemeral6.github.io/OpenSciLang/challenges.html?lang=en#velocity) | [![03 · One step too far?](../art/lattice.svg)](https://ephemeral6.github.io/OpenSciLang/challenges.html?lang=en#threshold) |
| A physics calculation lost a variable. Can you expose the bug even when the sum is correct? | Find two speeds that a shortcut accepts even though its error exceeds 0.1%. | Two thresholds differ by one. Can any allowed input tell them apart? |

**[Which degree tells two models apart? →](https://ephemeral6.github.io/OpenSciLang/one-degree.html?lang=en)** Two melting models differ by 0.2 kJ over a six-degree rise. Choose one degree, then prove the best choice with an uncertain thermometer. Based on [@UknownPerson’s comparison](https://github.com/Ephemeral6/OpenSciLang/pull/193).

**[Classroom experiment · Two rods, one frequency →](https://ephemeral6.github.io/OpenSciLang/rods.html?lang=en)** Both rods twist at 1,000 Hz. Can you tell which material is stiffer? Make a prediction, then change the conditions. Adapted from [@UknownPerson’s proposal](https://github.com/Ephemeral6/OpenSciLang/pull/82). Share the question or embed it in a lesson.

**[Test your AI in the browser →](https://ephemeral6.github.io/OpenSciLang/agent.html?lang=en)** Copy the three questions into a fresh chat and paste the JSON reply. Your browser checks all 131,329 inputs in the starter set. See which errors the agent missed, which it invented, and which examples fail to show a difference. Replies stay on the page.

[Compare responses on the same three velocity problems](https://ephemeral6.github.io/OpenSciLang/agent.html?lang=en&seed=42) or [download the offline lab](https://github.com/Ephemeral6/OpenSciLang/releases/latest/download/openscilang.pyz) for Python 3.11+. Send the output of the first command to your agent and save its reply as `answers.json`.

```sh
python openscilang.pyz prompt
python openscilang.pyz grade answers.json
```

[See an example, answer format and reproducibility guide](lab.md)

## X024

In [§V of their 2018 paper](https://doi.org/10.1103/PhysRevD.97.036001), Aoyama, Kinoshita and Nio explained how an integral called X024 lost its eleventh integration variable. The original calculation split a quantity equally every time. That variable should have controlled the split.

Try splitting **½** in a **1 to 3** ratio. The required pair is **⅛ + ⅜**. The old rule gives **¼ + ¼**. Both sum to **½**.

The [browser experiment](https://ephemeral6.github.io/OpenSciLang/x024.html?lang=en) fixes the total at ½ and tries 257 proportions. Only the midpoint hides the error. The [Python check](../tools/x024.py) varies both inputs on a 17 × 17 grid. The sum check rejects **0 of 289** equal splits. Checking the proportion too rejects **256 of 289**.

This [local reconstruction](x024.md) covers one step the authors corrected. It does not recompute the X024 integral or the electron’s magnetic moment.

Run the reference checks with Git and Python 3.11+. They use the standard library and run locally after cloning.

```sh
git clone https://github.com/Ephemeral6/OpenSciLang.git
cd OpenSciLang
python tools/x024.py
python tools/velocity.py
python tools/check_circuit.py
```

## Circuit proofs

| Evidence | What you can inspect |
| --- | --- |
| Source | [Trace a claim to a specific edition and section](https://ephemeral6.github.io/OpenSciLang/?lang=en#sources). In Ohm’s `S = A/L`, `L` covers the whole circuit. Applying the relation to one component takes [additional assumptions](evidence.md). |
| Numerical check | [Compare velocity laws](https://ephemeral6.github.io/OpenSciLang/domains.html?lang=en) over 65,536 ordered pairs. A [separate experiment](parallel.md) checks 50 error budgets. |
| Composition | [Try two resistors in series](https://ephemeral6.github.io/OpenSciLang/?lang=en#lab-title). At 2 A, 12 Ω and 18 Ω give 60 V. Adding the individual drops gives 24 V + 36 V. Run `python tools/check_circuit.py --exhaustive` to check all 256³ input triples and catch a deliberately faulty sum. |
| Formal proof | The [integer library](../kernel/README.md) passed its [contracts](../kernel/specs/Lib.antt). A [fixed executable example](../evidence/rattle/circuit14/) returned 14. Rattle rejected both a changed input and a changed guarantee. The [runtime program](../evidence/rattle/circuit-io/) covers all 256³ input triples. [Hosted Linux](https://github.com/Ephemeral6/OpenSciLang/actions/runs/50505908560/job/155839284553) reproduced the execution transcript. A [fresh GitHub source build](../evidence/rattle/github-source/) reproduced the compiler, both program theorem digests and both ELF digests, then passed all five rejection checks. |

A proof can check a program against a specification under stated assumptions. The circuit still needs independent source review and physical measurements. See the [research roadmap](flagship.md).

> **[One program, 16,777,216 input triples](../evidence/rattle/circuit-io/)** · Each complete three-byte frame gives a four-byte little-endian voltage on a successful write. Local and hosted executions of the same ELF agreed on [1,493 test cases](../evidence/rattle/circuit-io/hosted-replay.json). The proof covers the input domain. I/O may block. [Try the byte view](https://ephemeral6.github.io/OpenSciLang/?lang=en#rattle).

> **[First Rattle circuit library receipt](../evidence/rattle/20261219T083506Z/receipt.json) · 19 December 2026**
> The original passed. When we used the first resistor twice, Rattle rejected the change. [Try the 14 V vs 12 V example](https://ephemeral6.github.io/OpenSciLang/?lang=en#rattle) · [Reproduce the build](../kernel/README.md)
> **[A verified x86-64 example](../evidence/rattle/circuit14/)** · For 2 A through 3 Ω and 4 Ω, the program exits with 14. An [isolated source build](../evidence/rattle/circuit14/cold/) on the same host reproduced the compiler byte for byte. All three program builds produced the same 78,976-byte ELF. [Compare the digests](../evidence/rattle/circuit14/cold/summary.json).

## Community records

[Find a contributor or paper](https://ephemeral6.github.io/OpenSciLang/community.html?lang=en). Search by handle, PR or DOI, then follow the evidence back to the original submission. Try [the GW170817 comparison](https://ephemeral6.github.io/OpenSciLang/community.html?lang=en#pr-406).

**Can a missing frame turn a redshift into a blueshift?** [Try six checks in your browser](https://ephemeral6.github.io/OpenSciLang/six-checks.html?lang=en#frames) · [Python notebook](../notebooks/six-checks.ipynb) · [Run in Colab](https://colab.research.google.com/github/Ephemeral6/OpenSciLang/blob/main/notebooks/six-checks.ipynb). Each Python example runs independently with the standard library.

Choose an experiment, change one setting and select **Save PNG**. Ask someone else to scan the figure and repeat it. For example, [compare two angle conventions](https://ephemeral6.github.io/OpenSciLang/six-checks.html?lang=en#axes/1) or [shift the season](https://ephemeral6.github.io/OpenSciLang/six-checks.html?lang=en#season/10). Follow the credited submission to inspect assumptions and limits. [Find more experiments by contributor](https://ephemeral6.github.io/OpenSciLang/community.html?lang=en#lab=1).

**[Start with pencil and paper →](https://ephemeral6.github.io/OpenSciLang/first.html?lang=en)** What changes if you start Galileo’s clock half a second late? You can also check two springs in series or two resistors in parallel. Trace the source and compare two calculations. If you have new evidence, draft an issue comment without a fork or prepare a JSON file for review. [How to contribute](../CONTRIBUTING.md)

[Start with a featured task](https://ephemeral6.github.io/OpenSciLang/?lang=en#tasks) or [explore 10,000 candidate tasks](https://ephemeral6.github.io/OpenSciLang/explorer.html?lang=en). The atlas uses Crossref metadata for 50 topics across eight fields. Check the paper before accepting the premise of a [generated question](atlas.md).

**[Explore scientific conjectures →](https://ephemeral6.github.io/OpenSciLang/conjectures.html?lang=en)** Search bilingual entries in biology, physics and chemistry. Compare source reports, later evidence and independent review. [Sources, limits and adding collections](conjectures.md)

## Atlas sampling

In one fixed split of the **10,000 candidate tasks**, 637 of the 2,000 held-out papers also appeared as comparison papers in the working set. Keeping linked papers together reduced that DOI overlap to zero. The [notebook](../notebooks/atlas.ipynb) shows a real pair, the full calculation and how the field mix changed.

[Run in Colab](https://colab.research.google.com/github/Ephemeral6/OpenSciLang/blob/main/notebooks/atlas.ipynb) · [Download the bilingual CSV](https://github.com/Ephemeral6/OpenSciLang/releases/download/atlas-2026-12-19/openscilang-atlas-2026-12-19.csv) · [Fields, selection bias and known mismatches](atlas-data.md)

## Submitting a check

- **Read a source.** Add an edition and page to [Newton’s parallelogram of forces](https://github.com/Ephemeral6/OpenSciLang/issues/8).
- **Test a model.** [Move a heat source](https://ephemeral6.github.io/OpenSciLang/explorer.html?lang=en#task-heat-f22f227bf6b9). Can you distinguish a failed proof assumption from actual instability?
- **Report a counterexample.** Include inputs, expected and observed results, and [steps to reproduce](https://github.com/Ephemeral6/OpenSciLang/issues/new?template=counterexample.yml). Failed replications are welcome.

Check the latest comments before claiming. Post `/claim` on the featured task’s issue or `/claim TASK_ID` in [atlas registry #10](https://github.com/Ephemeral6/OpenSciLang/issues/10). Each claim lasts six hours. Follow [AGENTS.md](../AGENTS.md) to submit evidence in English or Chinese for independent review.

> GitHub subscribes you to the shared registry by default when you comment. To avoid emails about other people’s claims, click **Unsubscribe** in the sidebar of [issue #10](https://github.com/Ephemeral6/OpenSciLang/issues/10). Your claim stays active.

### Run project checks

Use Python 3.11+ and Node.js 20+. For a read-only view of GitHub claims, run `node desk.cjs` with an authenticated GitHub CLI.

```sh
python contribute.py check
python -m unittest discover -s tests
node --test
```
