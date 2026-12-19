# Can five readings determine the next one?

[Review the answers blind](https://ephemeral6.github.io/OpenSciLang/replay.html?lang=en#pair-decay) · [中文盲评](https://ephemeral6.github.io/OpenSciLang/zh/replay.html#pair-decay) · [Prompts only](prompts.jsonl) · [Solutions](solutions.md) · [中文说明](#中文说明)

A fading sample gives 512, 192, 80, 36 and 17. It can mix a continuum of decay rates. One model changed 36 to 32. The other copied the numbers but replaced exponential decay with cumulative sums. Try finding the first unsupported step before reading the solution.

## Three tasks, six attempts

We gave two local models the same three English inputs with no tools, examples or feedback. Each task has [four evidence checks](criteria.json). The [commitment](https://github.com/Ephemeral6/OpenSciLang/commit/fcc124049509492294e5dfc855b89000abaec276) records the digests of the [protocol](protocol.md), prompts and criteria before inference. The full texts appeared later. These cases are now public. Similar mathematical ideas may have appeared in training.

| Task | What changes? | [Qwen](qwen.jsonl) | [Phi](phi.jsonl) |
| --- | --- | --- | --- |
| [Loudspeakers](https://ephemeral6.github.io/OpenSciLang/replay.html?lang=en#pair-scan) | A phase setting and bounded readout error | Truncated, 3,072 tokens | Stopped, 1,645 tokens |
| [Two switches](https://ephemeral6.github.io/OpenSciLang/replay.html?lang=en#pair-switch) | Thermal equilibration between two operations | Truncated, 3,072 tokens | No visible reply |
| [Afterglow](https://ephemeral6.github.io/OpenSciLang/replay.html?lang=en#pair-decay) | One exact measurement is withheld | Truncated, 3,072 tokens | Stopped, 945 tokens |

The token counts are generated tokens. Stopped means the server returned a visible answer with a stop reason. It says nothing about correctness. Phi's second request evaluated the 338-token input and stopped after one generated token without visible text. We kept that missing result. Truncated replies retain every visible character. A run measures this specific collection setup, including the length ceiling and runtime behavior.

Two fresh Codex contexts reviewed all answers in opposite orders, with provider names hidden. The per-task draws happened to assign **A to Phi and B to Qwen on all three** in these [Sage](sage.json) and [Rose](rose.json) records. Neither answer set self-identified a model. The web interface shuffles sides again, so use the model names after reveal to relate your own review to these files.

Both reviewers recorded the same 24 judgments. The scan expansion in Qwen's answer received partial support on the first check. It recovered two harmonic constraints but changed the constant term from 62 to 2. The other 23 entries lacked valid evidence under these checks, including four for a missing reply. No whole task had a complete argument. In particular a correct guess without a witness did not settle the control. Read the reasons in the two files before interpreting the counts.

These reviews used the same model family, without human expert review. Masking cannot hide writing style or truncation. Three tasks, different tokenizers and a single trial per prompt cannot support a ranking. The second task supplies the relevant conditions from [Jarzynski, pp. 2–4](https://arxiv.org/pdf/cond-mat/9610209v1#page=2). The two-switch device and inference are hypothetical. This tests whether the solver applies a source correctly. It does not test literature retrieval.

## Check the runtime

**Treat the first run as a record of a failed setup.** After seeing altered numbers we added a [three-line copy probe](copy.jsonl). Each model was asked to reproduce the lines exactly without doing mathematics. We compared visible text with the requested lines after trimming outer whitespace. These exploratory probes were separate from the original six requests. Each used a fresh process with the same build, weights and sampler.

| Setup | Qwen | Phi |
| --- | --- | --- |
| Original Vulkan | [Changed numbers](checks/qwen-vulkan.jsonl) | [Continued counting until the limit](checks/phi-vulkan.jsonl) |
| CPU, default threads | [Timeout](checks/qwen-cpu.jsonl) | [Timeout](checks/phi-cpu.jsonl) |
| CPU, two threads | [Exact](checks/qwen-2threads.jsonl) | [Exact](checks/phi-2threads.jsonl) |
| Alternate Vulkan | [Exact](checks/qwen-alternate.jsonl) | [Exact](checks/phi-alternate.jsonl) |

The template, tokenization and detokenization endpoints returned the original task text exactly once in each formatted prompt. Their token counts agreed with the main run, including the missing reply's server log. These are post hoc input checks. They cannot verify the arithmetic performed during inference. A correct copy does not certify a model's ability to solve the problem. The CPU timeouts happened under load. No speed comparison is warranted.

[The second commitment](https://github.com/Ephemeral6/OpenSciLang/commit/ce1d36ea73756e0123a26509530e255972b92f56) fixes the original responses, collector, copy probe and [sensitivity plan](sensitivity.md). The alternate GPU run uses the same release, device and model files. Set `GGML_VK_DISABLE_COOPMAT=1` and `GGML_VK_DISABLE_COOPMAT2=1` in the server process environment, and add `-t 2 -tb 2 --no-warmup -fa off` to the original command. These settings changed together. This trial does not identify a specific driver, kernel or model defect. For CPU probes use `--device none -ngl 0` instead of GPU offload, with `-t 2 -tb 2 --no-warmup` only for the two-thread condition. To test transcription separately, supply `--prompts copy.jsonl` and a new output path to the collector.

## Follow-up under changed settings

[Review this round](https://ephemeral6.github.io/OpenSciLang/replay.html?lang=en#pair-decay-followup) · [Qwen text](qwen-followup.jsonl) · [Phi text](phi-followup.jsonl) · [One new masked Codex review](followup-review.json)

This additional collection retained all six new attempts, separated from the original trial. Phi stopped with visible answers of 1,580, 1,348 and 1,869 tokens. Qwen reached 3,072 tokens each time. Each started fresh without previous feedback. The follow-up reviewer received the same four checks. In that review A is Phi on the scan and Qwen on the other two tasks. Nine judgments were partial and 15 missing. No criterion was fully established. The reviewers differ between rounds. Treat each reason as a claim to inspect.

The afterglow exercise shows why these distinctions matter. Qwen now transcribed 36 correctly and found a mixture that reproduced all five inputs. It reached the limit mid-calculation, before establishing that every admissible spectrum agrees. Phi asserted ambiguity without producing two valid samples. [An integral of a square](solutions.md) rules out the ambiguity for exact nonnegative data. The four-reading control has two distinct witnesses.

## Try your own model

Download the [portable comparison kit](https://github.com/Ephemeral6/OpenSciLang/releases/download/paired-01/OpenSciLang-paired-01.zip) and extract it before opening English.html or 中文.html. Both work offline. The [input file](https://github.com/Ephemeral6/OpenSciLang/releases/download/paired-01/openscilang-paired-prompts.jsonl) is the only artifact intended for a solver. To rebuild both artifacts, run `python tools/package_paired.py build` in a checkout.

The two Python scripts use only the standard library. From the repository root with Python 3.11 or later, reproduce the exact witnesses and run the integrity checks without downloading any weights.

```sh
python evals/paired/reproduce.py
python -m unittest discover -s tests -p "test_paired.py"
```

For a new collection, copy only [collect.py](collect.py) and [prompts.jsonl](prompts.jsonl) into a fresh directory away from solutions. Start a local [llama.cpp server](https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md) with a chat model you have chosen. Replace the model path in the example. Run the collector in a second terminal from that directory.

```sh
llama-server -m model.gguf --host 127.0.0.1 --port 8080 -c 8192 -np 1 --no-webui --no-cache-prompt --jinja
python collect.py local.jsonl
```

Open [Compare your own first responses](https://ephemeral6.github.io/OpenSciLang/replay.html?lang=en#pair) and choose the new JSONL. The browser checks row order, identifiers and input digests against the public run. No local answer text is uploaded. Reveal after marking the evidence, then save the review labels. A review is a personal assessment. The browser does not grade scientific validity.

Only use the collector with a trusted local text-only server that separates hidden reasoning from the visible content field. It contacts IPv4 loopback directly, sends one user message per input, records no raw service responses and refuses to overwrite an output. Exit code 1 means at least one non-complete result. Keep this file. With a different harness, preserve the input string exactly and supply one record per task in file order. Use SHA-256 over the UTF-8 input string without a trailing newline. Exclude the surrounding JSON. Include the visible reply for complete, truncated or other stops. Omit it for missing, error or timeout. The viewer accepts up to 512 KiB. These digests check consistency. They cannot establish who produced a reply.

## Reproduction details

- [llama.cpp b13507](https://github.com/ggml-org/llama.cpp/releases/tag/b13507), Windows x64 Vulkan build, commit fe01f8efb. The trial used the bundled templates with Jinja, one slot, NVIDIA GeForce RTX 5070 Ti Laptop GPU, driver 573.22, and the options above plus `--device Vulkan1 -ngl 99`. Device names vary by host. Temperature 0, seed 42, maximum 3,072 output tokens, no prompt cache, socket timeout 300 seconds. No special system message from the collector.
- [Unsloth Qwen3-4B-Instruct-2507, Q4_K_M](https://huggingface.co/unsloth/Qwen3-4B-Instruct-2507-GGUF/tree/a06e946bb6b655725eafa393f4a9745d460374c9). At load time the runtime reclassified token 128247 as a control token.
- [Unsloth Phi-4-mini-instruct, Q4_K_M](https://huggingface.co/unsloth/Phi-4-mini-instruct-GGUF/tree/78eb92a46fc37e6b524df991ed9aca9bc6aa7b80). The runtime warned that Phi sliding-window attention was disabled. We cannot isolate the effect of either warning on outputs.
- The [protocol](protocol.md) pins the exact model file digests. The project does not redistribute weights. Templates, backends and rounding can change results even with greedy decoding.

## 中文说明

**原始运行环境未通过抄写检查。** 我们事后要求两款模型逐字复制三行短文本。原 GPU 设置下，Qwen 改了数字，Phi 一直数到长度上限。默认线程数的 CPU 对照均超时。两线程 CPU 和调整后的 GPU 设置下，两款模型都能准确抄写。三道题的原文经聊天模板、分词和还原后都能逐字找回。改变了多项推理设置，无法确定是哪一项导致差异。盲评页面可切换两次试验，保留原记录。

三道新题分别考查如何设计追加测量、如何使用非平衡功等式，以及能否仅凭五个精确读数确定整个衰减谱。首答前公开了题面、判据和协议的摘要。试验结束后公开全部首答记录，因此后续使用属于公开题复现。

两款本地量化模型各尝试三题。Qwen 三次均达到长度上限，Phi 两次正常结束、一次没有可见文本。两名隐藏分组的 Codex 评审对 24 项判断一致，仅一项得到部分支持，其余缺少所需证据，其中四项对应缺答。不能把这个结果解释为模型排名，也不能把截断归因于数学能力。完整数学论证和对照见[中英双语题解](solutions.md)。

[复测的余辉题](https://ephemeral6.github.io/OpenSciLang/zh/replay.html#pair-decay-followup)中，Qwen 正确读出了 36，构造出匹配五个读数的样本，但仍在证明唯一性之前触及长度上限。Phi 主张存在歧义，却没有给出第二个匹配全部读数的样本。新的匿名评审给出 9 项部分支持、15 项缺少证据。两轮评审者不同，不能直接比较得分。复测独立列出，未替换任何首轮作答。

**[下载离线对照包](https://github.com/Ephemeral6/OpenSciLang/releases/download/paired-01/OpenSciLang-paired-01.zip)**，解压后双击“中文.html”。若要给模型出题，请只提供[纯题面文件](https://github.com/Ephemeral6/OpenSciLang/releases/download/paired-01/openscilang-paired-prompts.jsonl)中的 input 正文。

**自行复算。** 在仓库根目录运行上面第一组命令即可核查数值和题面完整性。第二组命令供自行采集使用。只需把采集器与题面放进独立目录，选择自己信任的本地模型，再用两个终端分别启动服务和采集。退出码为 1 表示至少一行没有正常完成，请保留文件。[在浏览器中导入](https://ephemeral6.github.io/OpenSciLang/zh/replay.html#pair)时可换对照模型，勾选有充分证据支持的项目，再揭晓身份。下载的复核记录不含本地作答原文。
