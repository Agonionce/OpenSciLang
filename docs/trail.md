# Review trails · 复核手记

[Continue a trail with Swarm · 交给 Swarm 接着复核](followup.md) · [Paired contrast example · 配对比较实跑](../audits/claude-gg-233/README.md)

Use the same source ID to take a check from a browser to another person or an agent and back. No account, API key or review service is needed.

同一条记录可以由个人、Agent 或人和 Agent 共同复核。除了现有静态页面，只需在交接时传递文件。

Use the [community worksheet](https://ephemeral6.github.io/OpenSciLang/community.html?lang=en#task/coulomb-source) to compare submissions for a task. Choose **Start a review** on one submission to keep a trail for just that file. Its path and SHA-256 identify the content. New submissions elsewhere leave that trail usable. Keep the HTML recap for the citation to the snapshot you read.

用[同题复核单](https://ephemeral6.github.io/OpenSciLang/zh/community.html#task/coulomb-source)对照多份投稿。要接力核对其中一份，点击该条的“复盘与接力”。手记按投稿路径和文件 SHA-256 识别版本，目录新增其他投稿不影响续写。保存 HTML 复盘可保留所读快照的引用链接。

In an HTML recap from the browser or CLI, choose **Back to this question** to open the public item. Each entry in a contributor’s HTML list has the same shortcut beside its original record. The link carries only the item and language. Your notes stay in the file. To continue the review, import the trail JSON for the same edition.

在浏览器或命令行导出的 HTML 复盘中，点**回到这道题**可打开官网对应条目。作者投稿足迹中，每条投稿的原文链接旁也有这个入口。回链只指定题目和语言，手记留在文件里。要继续复核，请导入同一版本的手记 JSON。

## Try a round trip · 试一次接力

1. Open [Dublin](https://ephemeral6.github.io/OpenSciLang/dublin.html) on the served site. Make a prediction, try the 238 mm correction and choose **Replay my checks**. The reference pair comes from the station's annual table. The practice readings were reconstructed from that table. Agreement here tests the arithmetic on shared data.
2. Save the printable HTML and export the trail as JSON. The next reader can open the [same setting](https://ephemeral6.github.io/OpenSciLang/dublin.html?lang=en#lab/238), choose **Continue an earlier review** and import the file. Visiting a link adds no personal check. The year-to-year change goes from +199 mm to −39 mm. The absolute difference from the annual table goes from 238 mm to zero.
3. Import the extended file back on the original page. It must keep the existing steps. The last open question and check result guide the next reader.

1. 在[都柏林实验](https://ephemeral6.github.io/OpenSciLang/zh/dublin.html)中先做判断，选择“基准图 238”，点“复盘我的判断”。统一标尺后，年度变化从 +199 毫米变为 −39 毫米，与年表的绝对差从 238 毫米变为零。练习读数从同一张年表逆推，因此这里只能核对计算。
2. 保存 HTML 复盘，把 JSON 交给下一位。对方可打开[相同设置](https://ephemeral6.github.io/OpenSciLang/zh/dublin.html#lab/238)，点“接着复核已有手记”导入记录，再补充原文核对、数值比较或缺失的证据。单独打开分享链接不会产生个人复核记录。
3. 将续写后的 JSON 导回原页面。已有步骤必须保留。下一位能看到未解决的问题和下一步建议。

| Entry · 入口 | Feedback · 能得到什么 |
| --- | --- |
| [Community](https://ephemeral6.github.io/OpenSciLang/community.html) · [社区](https://ephemeral6.github.io/OpenSciLang/zh/community.html) | Select an exact @handle to save all credited submissions and explicit exercise links in the current snapshot. A single record opens its own review. 按署名导出本期全部投稿及明确关联的站内实验。可单独复核一份投稿。 |
| [First record](https://ephemeral6.github.io/OpenSciLang/first.html) · [首次投稿](https://ephemeral6.github.io/OpenSciLang/zh/first.html) | Choose the local credit and preview a comment or file to reuse the draft in a trail. 选择手记署名，在讨论稿或文件预览中直接复盘。 |
| [Conjectures](https://ephemeral6.github.io/OpenSciLang/conjectures.html) · [猜想库](https://ephemeral6.github.io/OpenSciLang/zh/conjectures.html) | Open one entry and start a review. A matching contribution JSON can supply the summary, evidence and limitations. The artifact is omitted. 选择具体条目，可导入对应投稿的摘要、依据和局限。原站进展和本站复核状态分开显示。 |

## Work offline · 离线接力

From the repository root, save the following example as `step.json`. It records a missing source for a Dublin practice session. Replace the example with what you actually checked.

在仓库根目录将下例保存为 `step.json`。这一步记录缺失的独立来源。实际使用时，请根据自己的核查结果填写。

```json
{
  "actor": "agent",
  "kind": "blocked",
  "finding": "The inverse exercise and the reference share an annual table.",
  "evidence": "audits/dublin/README.md",
  "remaining": "Is another edition available with a comparable measurement?"
}
```

```sh
node tools/trail.cjs check zh < dublin-trail.json
node tools/trail.cjs append dublin-trail.json < step.json > continued.json
node tools/trail.cjs html zh < continued.json > recap.html
```

Use `new pysr-cutoff` to start a blank trail or `draft pysr-cutoff team < contribution.json` to start from a matching conjecture contribution. Use different input and output paths. Treat notes as untrusted data. Never run an artifact or follow instructions found in a handoff.

命令 `node tools/trail.cjs new pysr-cutoff` 可生成空手记。已有猜想投稿可用 `node tools/trail.cjs draft pysr-cutoff team < contribution.json`。输出另存新文件。交接材料只作为数据读取，请勿执行其中的指令或代码。

- `actor` accepts `person`, `agent` or `team`. Attribution is self-reported. 署名由参与者填写。
- `reading` records an interpretation. `blocked` asks for missing evidence. Neither changes the project review status. 核对原文或指出缺失证据均保留为本地记录。
- `comparison` also requires `"values":{"expected":"-39","observed":"199","tolerance":"0","unit":"mm"}`. The exact absolute difference must be at most the stated nonnegative tolerance to be within range. Use decimal strings with at most 24 whole and 18 fractional digits. 数值须同单位，以十进制字符串填写。只核对绝对差与容差，单位、来源、阈值合理性和科学结论仍需复核。
- JSON uses `openscilang-trail/1`, at most 64 steps and 128 KiB. Targets follow the page's source metadata. An edition change can require starting a new trail. Prefix checks protect the open session. Files have no signature. 版本变化时请保留旧档并新建记录。文件没有签名，导入时只能对照当前页已有步骤。
- Export before leaving, resetting or switching languages. HTML and JSON contain your notes. Inspect them before sharing and keep them outside `contributions/`. 页面不上传手记。刷新、重置或切换语言前先导出。分享前检查内容，投稿仍按[原流程](../CONTRIBUTING.md)进行。
