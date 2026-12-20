"use strict";
(() => {
  const {t, englishCount, zh} = window.OSL;
  const $ = id => document.getElementById(id);
  const fmt = n => n.toLocaleString("en-US");
  const letters = "ABC";
  const input = $("report");
  const sample = input.defaultValue;
  const giant = sample.replaceAll("0.9000","0.900000000").replace(/(100|300)$/gm,n => n + "0000000");
  const clash = "precision  recall  f1-score  support\n" +
    "A  0.25  0.25  0.25  4\nB  0.50  0.50  0.50  2\nC  0.50  0.50  0.50  2";
  const challenge = t(
    "Three classes A, B and C have 1,000,000,000 examples each. One unweighted single-label test. Every class precision, recall and F1, overall accuracy and each macro and weighted average prints as 0.900000000. Round each exact fraction to nearest, allowing either midpoint independently. Rows are actual and columns predicted. How many nonnegative integer confusion matrices fit? Prove tight bounds for A predicted as B, construct both endpoints and prove the count without enumerating matrices. If you drop the last decimal place everywhere, can a predicted class total change? Prove your answer.",
    "单标签、等权测试集只有 A、B、C 三类，每类十亿个样本。每类的精确率、召回率、F1、整体准确率、各项宏平均和加权平均都显示为 0.900000000。每个精确分数分别舍入到最近值，恰在中点可任选一侧。行是真实类别，列是预测类别。有多少张非负整数混淆矩阵满足条件？求 A 判成 B 的次数的精确上下界，构造两个端点并证明总数，不可逐张枚举。如果所有分数少显示一位小数，某类的预测总数能否改变？给出证明。"
  );
  function draw() {
    const x = Number($("split").value);
    $("amount").textContent = x + t(" of 10 errors"," / 10 次误判");
    $("split").style.setProperty("--position", 10*x + "%");
    for (const button of document.querySelectorAll("[data-x]"))
      button.setAttribute("aria-pressed", String(Number(button.dataset.x) === x));
    for (const group of document.querySelectorAll(".flows > g")) {
      const n = group.classList.contains("back") ? 10-x : x;
      group.classList.toggle("empty", !n);
      group.classList.toggle("active", !!n);
      group.querySelector("path").style.strokeWidth = n ? 2 + n * 0.75 : 1;
      group.querySelector("text").textContent = n;
    }
    $("cycle-title").textContent = t(
      "A to B, B to C and C to A each have " + englishCount(x, "error") + ". Each reverse direction has " + (10-x) + ".",
      "A 到 B、B 到 C、C 到 A 各错 " + x + " 次，三个反方向各错 " + (10-x) + " 次。");
  }
  $("card").href = new URL("art/social/three-classes-" + (zh ? "zh" : "en") + ".png", window.OSL.root);
  $("card").hidden = $("slider").hidden = $("challenge").hidden = false;
  $("split").addEventListener("input", draw);
  for (const button of document.querySelectorAll("[data-x]")) {
    button.onclick = () => { $("split").value = button.dataset.x; draw(); };
  }
  draw();
  const guidance = {
    classes:t("Enter three distinct classes followed by optional accuracy, macro avg and weighted avg rows.",
              "请输入三个不同的类别，可附 accuracy、macro avg 和 weighted avg 汇总行。"),
    total:t("Summary supports must equal the combined class sizes.", "汇总行样本数须等于三类样本数之和。"),
    support:t("Use integer supports from 1 to a billion per class, without commas.", "每类样本数须为 1 到十亿之间的整数，请勿加逗号。"),
    score:t("Use scores from 0 to 1 with at most nine decimal places.", "分数须在 0 到 1 之间，最多九位小数。"),
    link:t("This replay link is invalid. Paste a report to start over.", "复算链接无效，请重新粘贴报告。"),
    format:t("Use plain text up to 16,384 characters.", "请使用不超过 16,384 个字符的纯文本。")
  };
  const cellName = (i,j) => letters[i] + " → " + letters[j];
  const el = (tag,text) => {
    const node = document.createElement(tag);
    node.textContent = text;
    return node;
  };
  function tableHead(table, title) {
    table.createCaption().textContent = title;
    const head = table.createTHead().insertRow();
    head.insertCell();
    for (const letter of letters) {
      const th = el("th",letter);
      th.scope = "col";
      head.append(th);
    }
  }
  function row(body,i) {
    const tr = body.insertRow(), th = el("th",letters[i]);
    th.scope = "row";
    tr.append(th);
    return tr;
  }

  let current;
  function select(i,j) {
    const {result} = current;
    const lo = result.min[i][j], hi = result.max[i][j];
    current.i = i;
    current.j = j;
    $("share-note").replaceChildren();
    for (const button of $("grid").querySelectorAll("button"))
      button.setAttribute("aria-pressed", String(button.dataset.cell === cellName(i,j)));
    $("selected").textContent = cellName(i,j) + "  ·  " + (lo === hi ?
      t("Fixed at ","固定为 ") + fmt(lo) : t("Minimum ","最少 ") + fmt(lo) + t(", maximum ","，最多 ") + fmt(hi));
    $("tables").replaceChildren();
    for (const side of lo === hi ? ["min"] : ["min","max"]) {
      const a = result.witness(i,j,side);
      const table = document.createElement("table");
      tableHead(table, lo === hi ? t("One example","一张实例") :
        side === "min" ? t("At minimum","达到下界") : t("At maximum","达到上界"));
      const body = table.createTBody();
      if (Math.max(...a.flat()) > 99999) table.className = "wide";
      a.forEach((values,r) => {
        const tr = row(body,r);
        values.forEach((value,c) => {
          const td = tr.insertCell();
          td.textContent = value;
          if (r === i && c === j) td.dataset.cell = "selected";
        });
      });
      $("tables").append(table);
    }
  }
  function reset(title, summary) {
    current = null;
    $("copy-card").disabled = true;
    $("ranges").hidden = $("share").hidden = true;
    for (const id of ["grid","tables","selected","share-note"]) $(id).replaceChildren();
    $("verdict").textContent = title;
    $("summary").textContent = summary;
  }
  function run(pair = "AB") {
    let report;
    try { report = ThreeAudit.parse(input.value); }
    catch (e) {
      reset(t("Check the input","请检查输入"),guidance[e.message] || guidance.format);
      return;
    }
    const result = ThreeAudit.solve(report);
    if (result.status === "unresolved") {
      reset(t("Search limit reached","超出计算范围"),t(
        "The result is unresolved. If you have the predictions, print more digits. Adding zeros by hand would change the question.",
        "暂时无法确定。若有原始预测，请重新输出更多小数位。手动补零会改变问题。"));
      return;
    }
    if (!result.count) {
      reset(t("No matrix fits","没有相容矩阵"), input.value.trim() === clash ?
        t("A loses three examples. B and C can each accept only one false positive. The third error has nowhere to go.",
          "A 有三次误判，但 B 和 C 各只能收到一次误报，剩下一次没有去处。") :
        t("Check the reported digits, class weights and whether scores were averaged across runs.",
          "请检查分数精度、样本权重，以及分数是否来自多次测试的平均值。"));
      return;
    }
    reset(fmt(result.count) + t(result.count === 1n ? " possible matrix" : " possible matrices", " 张可行矩阵"),
      t("Each cell shows its minimum and maximum. A single number is fixed.", "每个格子显示最小值和最大值。只有一个数字的格子取值固定。"));
    current = {report,result};
    for (let i=0; i<3; i++) {
      const tr = row($("grid"),i);
      for (let j=0; j<3; j++) {
        const lo = result.min[i][j], hi = result.max[i][j];
        const label = lo === hi ? String(lo) : lo + "–" + hi;
        const b = el("button",label);
        b.dataset.cell = cellName(i,j);
        b.setAttribute("aria-label", cellName(i,j) + "  " + label);
        b.classList.toggle("hit", i === j);
        b.classList.toggle("long",label.length > 7);
        b.onclick = () => select(i,j);
        tr.insertCell().append(b);
      }
    }
    $("ranges").hidden = $("share").hidden = false;
    $("copy-card").disabled = false;
    select(letters.indexOf(pair[0]),letters.indexOf(pair[1]));
  }

  function replay() {
    const {i,j,report} = current;
    const url = new URL(zh ? "zh/three-classes.html" : "three-classes.html?lang=en",
      "https://ephemeral6.github.io/OpenSciLang/");
    url.searchParams.set("cell",letters[i]+letters[j]);
    url.hash = ThreeAudit.encode(report);
    return url.href;
  }
  function evidence() {
    const {report,result,i,j} = current;
    const out = [t("### Three-class report","### 三分类报告"),"", "~~~text",ThreeAudit.normalized(report),"~~~","",
      t("One unweighted single-label test. Round to nearest, allowing either midpoint. Undefined precision is zero.",
        "单次等权单标签测试，按最近值舍入，允许两个中点。未定义的精确率取零。"),
      t("Rows are actual classes, columns are predictions. Order A, B, C.",
        "行是真实类别，列是预测类别，按 A、B、C 排列。"),"",
      t("Compatible matrices · ","可行矩阵数 · ") + result.count,"",cellName(i,j)];
    for (const side of ["min","max"]) {
      out.push("",(side === "min" ? t("Minimum","最小值") : t("Maximum","最大值")) +
        " · " + result[side][i][j],"","~~~text",
        ...result.witness(i,j,side).map(r => r.join("  ")),"~~~");
    }
    return [...out,"","[" + t("Reproduce with OpenSciLang","用 OpenSciLang 复算") + "](" + replay() + ")"].join("\n");
  }
  async function copy(text,note,success = t("Copied.","已复制。")) {
    const anchor = el("span","");
    $(note).replaceChildren(anchor);
    try {
      await navigator.clipboard.writeText(text);
      anchor.textContent = success;
    } catch {
      if (!anchor.isConnected) return;
      const field = document.createElement("textarea");
      field.readOnly = true;
      field.value = text;
      field.rows = 4;
      field.className = "manual";
      field.setAttribute("aria-label",t("Copy manually","请手动复制"));
      anchor.textContent = t("Copy the selection below.","请手动复制下方内容。");
      anchor.after(field);
      field.select();
    }
  }
  $("challenge").onclick = () => copy(challenge,"puzzle-copy");
  $("link").onclick = () => copy(replay(),"share-note");
  $("evidence").onclick = () => copy(evidence(),"share-note");
  $("copy-card").onclick = () => {
    if (!current) return;
    const {result,i,j} = current;
    copy(ModelCard.three(result,i,j,replay(),window.OSL.lang), "share-note",
      t("Model card line copied. Paste the Markdown into your README.", "已复制模型卡摘要。可将这行 Markdown 粘贴到 README。"));
  };
  function detach() {
    if (location.hash.startsWith("#t1/")) {
      const url = new URL(location.href);
      url.searchParams.delete("cell");
      url.hash = "audit";
      history.replaceState(null,"",url);
    }
  }
  $("report").oninput = () => {
    detach();
    reset(t("Ready to check","等待复算"),t("Choose Reconstruct after editing.","编辑完毕后点击反推矩阵。"));
  };
  $("clear").onclick = () => {
    input.value = "";
    input.oninput();
    input.focus();
  };
  function showResult() {
    run();
    if (matchMedia("(max-width:920px)").matches) document.querySelector(".report-result").scrollIntoView();
  }
  $("solve").onclick = showResult;
  for (const [id,example] of Object.entries({sample,giant,clash})) {
    $(id).onclick = () => { detach(); input.value = example; showResult(); };
  }
  $("commands").hidden = document.querySelector(".presets").hidden = false;
  function loadReplay() {
    if (!location.hash.startsWith("#t1/")) return false;
    const pair = new URL(location.href).searchParams.get("cell") || "AB";
    try {
      if (!/^[ABC]{2}$/.test(pair)) throw RangeError("link");
      input.value = ThreeAudit.decode(location.hash);
    } catch {
      input.value = "";
      reset(t("Check the link","请检查链接"),guidance.link);
      $("audit").scrollIntoView();
      return true;
    }
    run(pair);
    $(matchMedia("(max-width:920px)").matches ? "verdict" : "audit").scrollIntoView();
    return true;
  }
  window.addEventListener("hashchange",loadReplay);
  if (!loadReplay()) run();
})();
