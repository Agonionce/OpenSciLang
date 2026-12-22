"use strict";

(() => {
  const {t, englishCount, zh} = window.OSL;
  const {parse, solve, decode, encode, normalized} = ReportAudit;
  const $ = id => document.getElementById(id);
  const input = $("report");
  const sample = input.defaultValue;
  const one = `              precision  recall  f1-score  support

           A       0.86    0.90      0.88       20
           B       0.89    0.85      0.87       20

    accuracy                         0.88       40
   macro avg       0.88    0.88      0.87       40
weighted avg       0.88    0.88      0.87       40`;
  const fmt = n => n.toLocaleString("en-US");
  const errors = tab => tab[0][1] + tab[1][0];
  const errorCount = n => t(englishCount(n, "error"), fmt(n) + " 个错误");
  const base = "https://ephemeral6.github.io/OpenSciLang/" +
    (zh ? "zh/classification-report.html" : "classification-report.html?lang=en");
  let current;
  let source;
  let issue;
  const messages = {
    binary: t("Include two distinct class rows followed only by optional accuracy, macro avg and weighted avg rows.",
              "请提供两行不同类别的数据，后面只可附加 accuracy、macro avg 和 weighted avg 各一行。"),
    support: t("Each class needs a positive integer support up to one billion. Paste plain text without thousands separators.",
               "每类样本数须为不超过十亿的正整数。请粘贴不含千分位分隔符的纯文本。"),
    score: t("Use decimal scores from 0 to 1 with at most nine decimal places. Keep trailing zeros.",
             "分数须在 0 到 1 之间，最多九位小数。请保留末尾的零。"),
    total: t("Each summary support must equal the sum of the two class sizes.",
             "汇总行的样本数必须等于两类样本数之和。"),
    budget: t("The recall intervals leave too many possibilities for this browser check. Export the original report at higher precision.",
              "召回率区间留下的可能性太多，已超出浏览器计算上限。请从原始数据导出更多小数位。"),
    link: t("This replay link is incomplete or invalid. Paste a report to start a new check.",
            "复算链接不完整或无效。请粘贴报告重新计算。"),
    format: t("Paste a plain-text classification report of at most 16,384 characters.",
              "请粘贴不超过 16,384 个字符的纯文本分类报告。")
  };

  function cell(tag, value) {
    const el = document.createElement(tag);
    el.textContent = value;
    return el;
  }
  function draw(tab, label) {
    const table = document.createElement("table");
    table.append(cell("caption", label));
    const row = table.createTHead().insertRow();
    row.append(cell("td", ""));
    for (const label of ["A", "B"]) {
      const th = cell("th", label);
      th.scope = "col";
      row.append(th);
    }
    const body = table.createTBody();
    tab.forEach((values, i) => {
      const tr = body.insertRow();
      const th = cell("th", i ? "B" : "A");
      th.scope = "row";
      tr.append(th);
      values.forEach((value,j) => {
        const td = cell("td", fmt(value));
        if (i !== j) td.className = "off";
        tr.append(td);
      });
    });
    $("tables").append(table);
  }

  function why(result) {
    const {reason, bands} = result;
    if (reason === "recallA" || reason === "recallB") {
      const label = reason.slice(-1);
      return t("Class " + label + " has no integer number of correct predictions at the reported recall and support.",
               "按 " + label + " 类的样本数，没有整数个正确预测能得到报告的召回率。");
    }
    const range = ([a,b]) => a === b ? fmt(a) : fmt(a) + "–" + fmt(b);
    const spans = "A " + range(bands[0]) + " · B " + range(bands[1]) + ". ";
    const intro = t("Errors allowed by recall alone — ", "只看召回率，允许的错误数为 ") + spans;
    if (!reason) return intro + t("Each table shown is a possible reconstruction.", "上表为可行的重建示例。");
    if (reason === "joint") return intro + t("No pair of integer counts meets every score at once.",
                                             "没有一对整数计数能同时满足全部分数。");
    let name = t("accuracy", "准确率");
    if (reason !== "accuracy") {
      const section = {a:"A", b:"B", macro:t("macro", "宏平均"), weighted:t("weighted", "加权平均")};
      name = section[reason.slice(0, -1)] + " " + [t("precision","精确率"), t("recall","召回率"), "F1"][reason.slice(-1)];
    }
    return intro + t("These ranges rule out the reported " + name + ".", "在这些范围内无法得到报告的" + name + "。");
  }

  const policy = $("ci-policy");
  const observed = $("ci-observed");
  const counts = $("ci-matrix");
  const fixtures = ReportCI.examples.map((hash, i) => {
    const text = decode(hash) + "\n";
    const titles = [t("2 decimals", "两位小数"), t("4 decimals", "四位小数"), t("9 errors", "错 9 个")];
    const link = cell("a", titles[i]);
    link.href = "data:text/plain;charset=utf-8," + encodeURIComponent(text);
    link.download = "report.txt";
    const row = $("ci-examples").insertRow();
    const th = cell("th", "");
    th.scope = "row";
    th.append(link);
    row.append(th);
    const z = solve(parse(text));
    return {z, text, count:row.insertCell(), range:row.insertCell(), status:row.insertCell()};
  });

  function differences(target, conflicts) {
    target.replaceChildren();
    if (!conflicts.length) return;
    const table = document.createElement("table");
    table.className = "conflicts";
    const heading = table.createTHead().insertRow();
    for (const name of [t("Conflict","冲突项"),t("Report","报告"),t("Matrix","矩阵算得")]) {
      const th = cell("th", name);
      th.scope = "col";
      heading.append(th);
    }
    const body = table.createTBody();
    const sections = {a:"A", b:"B", macro:t("Macro","宏平均"), weighted:t("Weighted","加权平均")};
    const fields = {precision:t("precision","精确率"), recall:t("recall","召回率"), f1:"F1", support:t("support","样本数")};
    for (const {field,expected,num,den} of conflicts) {
      const [key,score] = field.split(".");
      const th = cell("th", score ? sections[key] + " " + fields[score] : t("Accuracy","准确率"));
      th.scope = "row";
      const row = body.insertRow();
      row.append(th, cell("td",expected), cell("td",den === 1n ? String(num) : num + "/" + den));
    }
    target.append(table);
  }

  const split = $("split");
  const reference = parse(fixtures[2].text);
  function redistribute() {
    const x = Number(split.value), y = 9 - x;
    const matrix = [[reference.a.n-x, x],[y, reference.b.n-y]];
    const json = JSON.stringify(matrix);
    const conflicts = ReportAudit.compareMatrix(reference, json);
    ["aa","ab","ba","bb"].forEach((id,i) => $(id).textContent = matrix[i >> 1][i % 2]);
    $("split-a").textContent = "A · " + errorCount(x);
    $("split-b").textContent = "B · " + errorCount(y);
    const title = $("split-verdict");
    title.dataset.state = conflicts.length ? "failed" : "passed";
    title.textContent = conflicts.length ?
      t((13-conflicts.length) + " of 13 scores match", "13 项中有 " + (13-conflicts.length) + " 项相符") :
      t("All 13 scores match", "13 项分数全部相符");
    differences($("split-diff"), conflicts);
    if (!conflicts.length) $("split-diff").append(cell("p",
      t("Can you find a second split that fits the same report?", "还能找到另一种同样相符的分配吗？")));
    $("split-json").href = "data:application/json;charset=utf-8," + encodeURIComponent(json + "\n");
  }
  $("split-report").href = $("ci-examples").rows[2].querySelector("a").href;
  $("split-panel").hidden = $("split-report").hidden = $("split-json").hidden = false;
  split.oninput = redistribute;
  redistribute();

  function updateMatrix(message) {
    $("ci-diff").replaceChildren();
    if (!observed.checked || (!current && issue !== "budget")) return;
    const original = message.dataset.state;
    const note = (state, text) => {
      if (state === "pending" && original !== "passed") state = original;
      const label = {passed:t("Pass", "通过"), pending:t("Pending", "待核对")};
      message.dataset.state = state;
      message.textContent = (label[state] || t("Fail","失败")) + " · " + text + " · " + message.textContent;
    };
    if (!counts.value.trim()) {
      note("pending",t("Paste matrix.json to check both files.", "请粘贴 matrix.json 以核对两个文件。"));
      return;
    }
    try {
      const conflicts = ReportAudit.compareMatrix(current?.r || parse(input.value), counts.value);
      if (conflicts.length) {
        note("failed", t("Matrix mismatch", "矩阵不符"));
        differences($("ci-diff"), conflicts);
      } else note(message.dataset.state,t("Matrix matches","矩阵相符"));
    } catch (e) {
      if (!(e instanceof RangeError)) throw e;
      note("invalid", t("Invalid matrix. Check the 2×2 integer array.", "矩阵格式错误，请核对 2×2 整数数组。"));
    }
  }

  function updatePolicy() {
    const policyName = policy.value;
    const span = p => p.low === p.high ? fmt(p.low) : fmt(p.low) + "–" + fmt(p.high);
    const badge = p => p.status === "passed" ? t("Pass", "通过") : t("Fail", "失败");
    for (const row of fixtures) {
      const p = ReportCI.preview(policyName, row.z, row.text);
      row.count.textContent = fmt(p.count);
      row.range.textContent = span(p);
      row.status.textContent = badge(p);
      row.status.dataset.state = p.status;
    }
    const p = ReportCI.preview(policyName, current?.z, input.value, issue);
    const notes = {
      pending:t("Reconstruct the report above to preview the check.", "请先复算上方报告，再查看检查结果。"),
      oversize:t("Fail · This text exceeds the Action’s 16 KiB file limit.", "失败 · 文本超过工作流的 16 KiB 文件上限。"),
      unresolved:t("Fail · Search limit reached. Compatibility is unknown.", "失败 · 超出求解预算，相容性未知。"),
      invalid:t("Fail · Check the report format.", "失败 · 请核对报告格式。"),
      incompatible:t("Fail · No integer matrix fits all the scores.", "失败 · 没有整数矩阵能同时满足所有分数。")
    };
    const message = $("ci-current");
    message.dataset.state = p.status;
    const title = observed.checked ?
      (p.status === "passed" ? t("Report meets precision rule", "报告符合精度要求") :
        t("Report fails precision rule","报告未达到精度要求")) :
      badge(p) + " · " + t("Report above", "上方报告");
    message.textContent = notes[p.status] || title + " · " +
      t(englishCount(p.count, "matrix", "matrices"), fmt(p.count) + " 张矩阵") +
      " · " + (p.low === p.high ? errorCount(p.low) : span(p) + t(" errors", " 个错误"));
    updateMatrix(message);
  }

  function configure() {
    const yaml = ReportCI.workflow(policy.value, observed.checked);
    $("ci-pair").hidden = $("ci-path").hidden = !observed.checked;
    $("ci-markdown").textContent = ReportCI.markdown(policy.value, observed.checked, window.OSL.lang);
    $("rule-note").textContent = "";
    $("ci-yaml").textContent = yaml;
    $("ci-save").href = "data:text/yaml;charset=utf-8," + encodeURIComponent(yaml);
    $("ci-note").textContent = "";
    updatePolicy();
  }
  policy.onchange = observed.onchange = () => {
    const url = new URL(location.href);
    if (url.searchParams.has("check")) {
      url.searchParams.delete("check");
      history.replaceState(null,"",url);
    }
    configure();
  };
  counts.oninput = updatePolicy;
  $("split-try").onclick = () => {
    observed.checked = true;
    observed.onchange();
  };
  $("ci-copy-rule").onclick = async () => {
    const code = $("ci-markdown"), text = code.textContent;
    try {
      await navigator.clipboard.writeText(text);
      if (text === code.textContent) $("rule-note").textContent = t("Markdown copied.", "已复制 Markdown。");
    } catch {
      if (text !== code.textContent) return;
      window.getSelection()?.selectAllChildren(code);
      $("rule-note").textContent = t("Copy the selected Markdown.", "请手动复制选中的 Markdown。");
    }
  };
  $("ci-copy").onclick = async () => {
    const code = $("ci-yaml"), yaml = code.textContent;
    try {
      await navigator.clipboard.writeText(yaml);
      if (yaml === code.textContent) $("ci-note").textContent = t("Workflow copied.", "已复制工作流。");
    } catch {
      if (yaml !== code.textContent) return;
      $("ci-details").open = true;
      window.getSelection()?.selectAllChildren(code);
      $("ci-note").textContent = t("Copy the selected YAML above.", "请手动复制上方选中的 YAML。");
    }
  };

  function reset() {
    current = null;
    issue = "edited";
    $("copy-card").disabled = $("copy-card").hidden = true;
    $("exports").hidden = true;
    $("fallback").hidden = true;
    $("fallback").value = "";
    $("copy-note").textContent = "";
    $("tables").replaceChildren();
    $("axis").hidden = true;
    for (const id of ["n", "summary", "explain"]) $(id).textContent = "";
  }
  function invalid(code) {
    reset();
    issue = code;
    updatePolicy();
    $("result-tag").textContent = t("CHECK PAUSED", "复核暂停");
    $("verdict").textContent = code === "budget" ? t("Unresolved", "暂未判定") : t("Check the input", "请检查输入");
    $("summary").textContent = messages[code] || messages.format;
  }
  function run() {
    reset();
    try {
      const r = parse(input.value), z = solve(r);
      current = {r, z};
      issue = null;
      updatePolicy();
      $("result-tag").textContent = source;
      $("n").textContent = "n = " + fmt(r.a.n+r.b.n);
      $("exports").hidden = false;
      $("explain").textContent = why(z);
      if (z.count === 0n) {
        $("verdict").textContent = t("No matching table", "没有相容矩阵");
        $("summary").textContent = t("Check the rounding, weights and test set before drawing conclusions.",
                                     "请先核对舍入方式、权重和测试集，再判断原因。");
        return;
      }
      const low = errors(z.best), high = errors(z.worst);
      $("copy-card").disabled = $("copy-card").hidden = false;
      $("verdict").textContent = low === high ? errorCount(low) :
        fmt(low) + t(" to "," 至 ") + fmt(high) + t(" errors", " 个错误");
      $("summary").textContent = z.count === 1n ? t("Exactly one integer matrix fits every displayed score.", "只有一张整数矩阵符合全部显示值。") :
        fmt(z.count) + t(" integer matrices fit all displayed scores.", " 张整数矩阵符合全部显示值。");
      $("axis").hidden = false;
      $("tables").classList.toggle("wide", Math.max(r.a.n,r.b.n) >= 100000);
      if (z.count === 1n) draw(z.best, t("Unique matrix", "唯一矩阵"));
      else {
        draw(z.best, low === high ? t("Example 1","示例一") : t("Fewest errors", "错误最少"));
        draw(z.worst, low === high ? t("Example 2","示例二") : t("Most errors","错误最多"));
      }
    } catch (error) {
      if (!(error instanceof RangeError)) throw error;
      invalid(error.message);
    }
  }

  const demo = t("SYNTHETIC EXAMPLE", "合成示例");
  const personal = t("YOUR REPORT", "你的报告");
  function fill(text, origin) {
    input.value = text;
    source = origin;
    run();
  }
  function discardReplay() {
    if (location.hash.startsWith("#r1/")) history.replaceState(null, "", location.pathname + location.search);
  }
  function example(text) {
    discardReplay();
    fill(text, demo);
  }
  $("perfect").onclick = () => example(sample);
  $("unique").onclick = () => example(one);
  $("conflict").onclick = () => example(one.replace("accuracy                         0.88", "accuracy                         0.99"));
  $("run").onclick = () => {
    run();
    if (window.matchMedia("(max-width: 980px)").matches) $("result").focus();
  };
  function edit() {
    discardReplay();
    reset();
    updatePolicy();
    source = personal;
    $("result-tag").textContent = source;
    $("verdict").textContent = t("Ready to check", "等待复算");
    $("summary").textContent = t("Select Reconstruct after pasting a report.", "粘贴报告后点击「反推矩阵」。");
  }
  input.oninput = edit;
  input.onkeydown = event => {
    if ((event.ctrlKey || event.metaKey) && event.key === "Enter") $("run").click();
  };
  $("clear").onclick = () => {
    input.value = "";
    edit();
    input.focus();
  };

  function content(kind) {
    const {r, z} = current;
    const url = base + encode(r);
    if (kind === "link") return url;
    if (kind === "card") return ModelCard.binary(z, url, window.OSL.lang);
    const rules = t("One unweighted binary test. Use both class rows and every supplied summary. Undefined precision is zero. Include both nearest rounding ties independently at each printed decimal precision.",
      "同一次无权重二分类测试。核验两类和所有给出的汇总行。无预测时该类精确率为零。按各分数的显示小数位取最近舍入，允许每项独立包含两个中点。");
    const table = "\n\n```text\n" + normalized(r) + "\n```\n\n";
    if (kind === "task") return t("How many nonnegative integer confusion matrices are compatible? Prove completeness. If feasible, bound total errors sharply and exhibit both extremes. Otherwise show the conflict. Rows are actual, columns predicted.",
      "有多少张相容的非负整数混淆矩阵？证明没有遗漏。若有解，求错误总数的精确上下界并构造达到两端的矩阵。若无解，证明冲突。行为真实类别，列为预测类别。") + table + rules;
    const lines = [t("### Binary report reconstruction","### 二分类报告复核"), rules, table.trim(),
      "**" + $("verdict").textContent + "** · " + $("summary").textContent, why(z)];
    if (z.count) {
      lines.push(t("Actual rows, predicted columns, both in A/B order.", "行是真实类别，列是预测类别，均按 A、B 排列。"));
      for (const tab of z.count === 1n ? [z.best] : [z.best, z.worst]) {
        lines.push("`" + JSON.stringify(tab) + "` · " + errorCount(errors(tab)));
      }
    }
    lines.push(t("Arithmetic compatibility cannot establish the original counts or identify a cause.", "算术相容性无法确认原始计数或差异成因。"),
               "[" + t("Reproduce with OpenSciLang","用 OpenSciLang 复算") + "](" + url + ")");
    return lines.join("\n\n");
  }
  for (const kind of ["link","proof","task","card"]) {
    $("copy-" + kind).onclick = async () => {
      if (!current) return;
      const state = current, text = content(kind);
      if (!text) return;
      $("fallback").hidden = true;
      try {
        await navigator.clipboard.writeText(text);
        if (current === state) $("copy-note").textContent = kind === "card" ?
          t("Model card line copied. Paste the Markdown into your README.", "已复制模型卡摘要。可将这行 Markdown 粘贴到 README。") :
          t("Copied.", "已复制。");
      } catch {
        if (current !== state) return;
        $("copy-note").textContent = t("Copy the selected text below.", "请手动复制下方已选中的文字。");
        $("fallback").hidden = false;
        $("fallback").value = text;
        $("fallback").select();
      }
    };
  }

  const copyPython = $("copy-python");
  copyPython.hidden = false;
  copyPython.onclick = async () => {
    const code = $("python-demo");
    try {
      await navigator.clipboard.writeText(code.textContent);
      $("python-note").textContent = t("Commands copied.", "已复制两条命令。");
    } catch {
      window.getSelection()?.selectAllChildren(code);
      $("python-note").textContent = t("Copy the selected commands.", "请手动复制选中的命令。");
    }
  };

  function replay() {
    if (!location.hash.startsWith("#r1/")) return false;
    source = t("SHARED NUMBERS","分享的数值");
    try {
      fill(decode(location.hash), source);
    } catch {
      input.value = "";
      invalid("link");
    }
    return true;
  }
  window.addEventListener("hashchange", replay);
  const shared = ReportCI.readRule(location.search);
  if (shared && location.hash === "#ci") {
    policy.value = shared.rule;
    observed.checked = shared.matrix;
    counts.value = shared.matrix ? "[[121,2],[7,121]]" : "";
    fill(fixtures[2].text,demo);
  } else if (!replay()) {
    source = input.value === sample ? demo : personal;
    run();
  }
  configure();
  $("ci-controls").hidden = $("ci-config").hidden = false;
})();
