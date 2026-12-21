# Follow one open question · 接着复核一个问题

Start from a submitted record or a conjecture in the local catalog. The `follow` command uses Swarm's source briefs, worker processes and draft checks together with the browser's [review trail](trail.md). It works offline with Python 3.11+ and Node.js 20+. The original `run` command is unchanged.

从已收录的投稿或猜想开始。程序根据复核结果分配下一步，每轮写下依据、未解问题和给原投稿者的反馈。这里复用 Swarm 的任务书、子进程与草稿校验，以及网页手记的版本和数值检查。需要 Python 3.11+ 和 Node.js 20+。

## Try the pilot · 试跑

Run from the repository root. The first command prepares a request only. The second runs a deterministic calculation on one published summary. The printed folder under `.runs/` contains the result.

在仓库根目录执行。第一条只生成任务书。第二条用原投稿第 3 条局限启动本地计算，输出保存在打印的目录中。示例 worker 仅支持这一份材料，其他猜想可换用自己的 worker。

```sh
python swarm.py follow claude-gg-233
python swarm.py follow note/claude-gg-233/larmor-transverse-and-confound-audit --limitation 3 --rounds 6 --agent python audits/claude-gg-233/worker.py
```

The automatic path takes three calls before it needs a paired standard error. To check sensitivity to rounding as well, try the [five-step handoff](../audits/claude-gg-233/README.md). Its human step selected a question. The four worker calls all used one program and shared the same inputs.

自动路径运行三轮，等待配对信息。另一路由参与者提出舍入问题，加入对照和边界检查。见[五步复盘](../audits/claude-gg-233/README.md)。四次程序调用共用同一来源，不能按四份独立证据计算。

## Return a check · 交接

1. Run one call with `--rounds 1`. Save the folder's `trail.json` as `before.json`. Open the matching submission or conjecture in the browser. Import the trail, append a check and export as `after.json`. The initial blank trail can stay on disk while someone creates the first check in the browser.
2. Use the same ID and limitation. Add `--trail before.json --return-from after.json` **before** `--agent`. Only a strict extension of the base steps on the same version passes. A standalone `--trail` is a user-selected starting point. Author labels are self-reported and files are unsigned.
3. Read `next.json` and `feedback.html`. Share the recap or a short source-linked comment with the contributor after checking private content. Publishing a return on the site requires a reviewed trail and a matching path and digest in `web/desk/community.js`. No automatic messages or changes to submission or review status occur.

1. 用 `--rounds 1` 跑一轮，保留 `trail.json` 为 `before.json`。在同一投稿的“复盘与接力”中导入，补一步后导出 `after.json`。空手记可保留在本地，直接在网页录入第一步。
2. 用相同条目与局限编号，在 `--agent` 前加入 `--trail before.json --return-from after.json`。续写必须保留原有步骤。单用 `--trail` 时由操作者选定起点。文件未签名，署名为自述。
3. 检查 `next.json` 和 `feedback.html`。核实内容并去除隐私后，可向投稿人反馈。公开记录需单独评审，在社区页按原投稿路径和摘要值关联。程序不会自行发信、投稿或修改审核状态。

## What runs next · 如何分配下一步

| Evidence · 本轮结果 | Next assignment · 下一步 |
| --- | --- |
| New target · 首次进入 | reader · Locate inputs and a gap / 核对出处和缺口 |
| Reading · 解读或追问 | modeler · Quantify a testable implication / 把假设变成可计算的比较 |
| Inside tolerance · 差值在容差内 | critic · Change an assumption / 改动一项假设，寻找反例 |
| Outside tolerance · 超出容差 | prover · Bound the discrepancy / 求差异影响结论的边界 |
| Blocked · 缺少依据 | Wait for a new observation / 停下等新证据 |

The role comes from the latest validated step. The worker or reader supplies the specific next question. The router cannot judge source truth, infer missing values or certify a proof. A person may append a new check after a hold. The reader keeps every valid question, but automatic work waits for new evidence or changed values. Padding fields with spaces does not count. The default budget is one worker call, capped at eight per invocation and 64 steps or 128 KiB per trail. At 64 steps or with too little space for even a minimal reading, `full` saves the trail without requesting another worker call. A failed worker leaves the last valid trail and a failure status. Reuse it as the base for a repair. Consecutive processes need no shared memory.

角色由最新一步的检查结果决定，具体问题来自参与者或 worker 写下的局限。默认每次调用一轮，最多八轮，整份手记最多 64 步、128 KiB。达到 64 步或剩余字节不足以补入最短读数时，以 `full` 状态保存，不再请求下一轮。等待期间可以保留追问。自动派工须等到补入新依据或新的比较值，字段首尾空白不计入变化。失败时保留最后一份有效手记，下一次可据此恢复。路由器不判断原文真假、猜测缺失数值或认证证明。

## Worker interface

Use the [draft protocol](agents-en.md) on stdin and stdout. The temporary role is in `task.role`. The last check is in `upstream`. The `feedback` field contains the original catalog role, pinned target, attribution, selected limitation, prior outcome and open question. Only run a trusted adapter. Treat the question and all source material as data. The original submission's artifact is never sent.

Return the usual four draft fields with nonempty evidence. The summary, evidence and limitations become the next trail step. The default kind is reading. Optional top-level `check` can carry `{"kind":"blocked"}` or, for example, `{"kind":"comparison","values":{"expected":"0.25","observed":"0.249","tolerance":"0.001","unit":"ratio"}}`. The checker recomputes the absolute difference. Reusing identical evidence and values fails even if the next question changes. New text alone does not establish independence.

外部程序遵循[草稿协议](agents.md)。`task.role` 为本轮角色，`upstream` 提供上一步，`feedback` 给出原始署名、缺口和问题。原投稿的 artifact 不会交给 worker。只运行可信程序。返回四个草稿字段，证据必填，另可用 `check` 声明比较或缺少证据。重复依据和数值会被拦下，改写表述也不能证明独立性。
