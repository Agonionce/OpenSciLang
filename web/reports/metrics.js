"use strict";

// The products used to compare the 300,000-example ratios are below 2^53.
// Compare integer ratios before formatting. Both figures in the one-sample
// puzzle round to 0.980000 at six places, but lie on different sides of a cut.
const displayRules = ["nearest", "half-up", "half-even", "truncate"];
function admits(numerator, denominator, target, scale, rule) {
  const delta = numerator * scale - target * denominator;
  if (rule === "truncate") return delta >= 0 && delta < denominator;
  if (rule === "half-up") return 2 * delta >= -denominator && 2 * delta < denominator;
  if (rule === "half-even" && target % 2 !== 0) return 2 * Math.abs(delta) < denominator;
  return 2 * Math.abs(delta) <= denominator;
}

function transitTable(errors, fn, positives, rule = "nearest") {
  if (!displayRules.includes(rule)) throw RangeError("Unknown rounding rule");
  if (![errors, fn, positives].every(Number.isSafeInteger) || errors < 2900 || errors > 2970 ||
      fn < 0 || fn > errors || positives < 80000 || positives > 220000) throw RangeError("Out of range");
  const n = 300000, negatives = n - positives;
  const fp = errors - fn, tp = positives - fn, tn = negatives - fp;
  const score = tp * negatives - fp * positives, denom = positives * negatives;
  return {
    counts: {tn, fp, fn, tp, accuracy_pct: "99.02", tss: "0.97"},
    accuracy: (tn + tp) * 100 / n, tss: score / denom,
    rule, accOK: admits(tn + tp, n, 9902, 10000, rule),
    tssOK: admits(score, denom, 97, 100, rule),
    published: errors === 2938 && fn === 2475 && positives === 150227
  };
}

// At the maximum, all E errors can be put in the smaller class.
// nearest allows TSS = .975, the other rules exclude their upper endpoint.
function boundary(rule) {
  if (!displayRules.includes(rule)) throw RangeError("Unknown rounding rule");
  const errors = rule === "truncate" ? 2940 : 2955;
  const cutoff = rule === "truncate" ? 50 : 40;
  return {errors, positives: errors * cutoff - (rule === "nearest" ? 0 : 1)};
}

// The README and the interactive presets use exactly the same three tables.
// At the published split the negatives are the smaller class, so each
// false positive reduces TSS more than a miss.
function examples(rule = "nearest") {
  return {
    reset: transitTable(2938, 2475, 150227, rule),
    minimum: transitTable(boundary(rule).errors, 0, 150227, rule),
    control: transitTable(2940, 2940, 98000, rule)
  };
}

function parseTrial(hash) {
  const match = /^#m1\/(nearest|half-up|half-even|truncate)\/([1-9]\d{3})\/(0|[1-9]\d{0,3})\/([1-9]\d{4,5})$/.exec(hash);
  if (!match || hash !== match[0]) return null;
  const [, rule, errors, fn, positives] = match;
  try {
    return transitTable(+errors, +fn, +positives, rule);
  } catch { return null; }
}

function trialLink(row, zh) {
  const path = zh ? "zh/metrics.html" : "metrics.html?lang=en";
  const {fp, fn, tp} = row.counts;
  return "https://ephemeral6.github.io/OpenSciLang/" + path +
    "#m1/" + [row.rule, fp+fn, fn, tp+fn].join("/");
}

function figureCard(input, zh, format) {
  // Rebuild the table before constructing HTML or executable notebook text.
  const {fp, fn, tp} = input.counts;
  const row = transitTable(fp + fn, fn, tp + fn, input.rule);
  const t = (en, cn) => zh ? cn : en;
  const link = new URL(trialLink(row, zh));
  const url = "https://ephemeral6.github.io/OpenSciLang/web/reports/figure9.html?lang=" +
    t("en", "zh") + link.hash;
  const label = row.published ? t("Figure 9", "图 9 原表") : t("Synthetic table", "合成表");
  const title = label + t(" · Can 99.02% accuracy and 0.97 TSS both fit?", " · 准确率 99.02% 和 TSS 0.97 能同时成立吗？");
  const frame = '<iframe title="' + title + '"\n  src="' + url +
    '"\n  width="100%" height="620" style="border:0" loading="lazy" referrerpolicy="no-referrer"' +
    '\n  sandbox="allow-scripts allow-popups allow-popups-to-escape-sandbox"></iframe>\n' +
    '<a href="' + url + '" target="_blank" rel="noopener noreferrer">' +
    t("Open the quiz separately", "单独打开题卡") + '</a>';
  switch (format) {
    case "link": return url;
    case "html": return frame;
    case "jupyter": return "from IPython.display import HTML, display\ndisplay(HTML('''" + frame + "'''))";
    case "markdown": return "[" + title + "](" + url + ") · [OpenSciLang](https://github.com/Ephemeral6/OpenSciLang)";
    default: throw RangeError("Unknown card format");
  }
}

function editedTrialHash(hash, row) {
  if (hash !== "#test" && !hash.startsWith("#m1/")) return hash;
  return new URL(trialLink(row, false)).hash;
}

function auditCommand(row, zh) {
  // Only serialize the four validated counts, fixed report strings and a known rule.
  // Never interpolate the incoming link or a user-supplied JSON string into a command.
  const {fp, fn, tp} = row.counts;
  const {published, counts, rule} = transitTable(fp + fn, fn, tp + fn, row.rule);
  const pipe = published ? "" : "echo '" + JSON.stringify(counts) + "' | ";
  return pipe + "python -m openscilang audit " + (published ? "--demo" : "-") +
    (rule === "nearest" ? "" : " --round " + rule) + (zh ? " --lang zh" : "");
}

// The cuts for two-place rounding and truncation are multiples of 1/200.
// Distinct ratios here differ from a cut by at least 1/(200 * 150000²).
// Use extra digits only when nine places would hide which side we are on.
function displayTSS(value) {
  const nine = value.toFixed(9);
  const cut = Math.round(value * 200) / 200;
  return value !== cut && nine === cut.toFixed(9) ? value.toFixed(13) : nine;
}

function evidence(row, zh) {
  const t = (en, cn) => zh ? cn : en;
  const {tn, fp, fn, tp} = row.counts;
  const label = row.published ? t("Figure 9 counts", "图 9 原始计数") :
    t("Synthetic control · not the published counts", "合成对照 · 非论文原始计数");
  const verdict = ok => ok ? t("matches","相符") : t("misses target","不符");
  const rounding = {
    nearest: t("nearest, allowing either outcome at a tie", "取最近值，中点两侧均允许"),
    "half-up": t("nearest, rounding ties up", "取最近值，中点向上"),
    "half-even": t("nearest, rounding ties to even", "取最近值，中点取偶数"),
    truncate: t("truncate after two decimal places", "保留两位小数，直接截断"),
  }[row.rule];
  return [
    "## OpenSciLang · " + label,
    "",
    "[One-Dimensional Convolutional Neural Networks for Detecting Transiting Exoplanets](https://doi.org/10.3390/axioms12040348)",
    "",
    t("Source for the targets", "指标来源") + " · Iglesias Álvarez et al. (2023), pp. 11–12, Fig. 9 & Eq. (12)",
    "",
    t("One unweighted test set, one threshold. Display rule", "同一测试集、样本等权、同一阈值。显示规则") + " · " + row.rule + " (" + rounding + ")",
    "",
    "- TN = " + tn + ", FP = " + fp + ", FN = " + fn + ", TP = " + tp,
    "- " + t("Accuracy", "准确率") + " = 100 × (" + tn + " + " + tp + ") / 300000 ≈ " +
      row.accuracy.toFixed(9) + "% · 99.02% " + verdict(row.accOK),
    "- TSS = " + tp + "/" + (tp+fn) + " − " + fp + "/" + (tn+fp) + " ≈ " +
      displayTSS(row.tss) + " · 0.97 " + verdict(row.tssOK),
    "",
    t("Only this table is checked. The calculation cannot establish the cause or the training procedure.",
      "只核对这张表，不能据此确定差异成因或训练过程。"),
    "",
    t("Replay with OpenSciLang 0.5.0", "用 OpenSciLang 0.5.0 复算"),
    "",
    "```sh", auditCommand(row, zh), "```",
    "",
    "[" + t("Replay the counts and rule", "复算这组计数和规则") + "](" + trialLink(row, zh) + ") · " +
      "[OpenSciLang](https://github.com/Ephemeral6/OpenSciLang/tree/main/audits/transit-metrics)",
  ].join("\n");
}

function evidenceFile(row, zh) {
  const name = row.published ? "figure9" : "synthetic";
  const {fp, fn, tp} = row.counts;
  return {
    download: [name, row.rule, fp+fn, fn, tp+fn, zh ? "zh" : "en"].join("-") + ".md",
    href: "data:text/markdown;charset=utf-8," + encodeURIComponent(evidence(row, zh) + "\n"),
  };
}

if (typeof module !== "undefined") module.exports = Object.assign(transitTable, {boundary, examples, parseTrial, trialLink, editedTrialHash, evidence, evidenceFile, displayTSS, auditCommand, figureCard});
if (typeof window !== "undefined" && document.getElementById("trial-cases")) {
  const { t } = window.OSL;
  const get = id => document.getElementById(id);
  const total = get("total"), miss = get("miss"), positives = get("positives");
  const fmt = n => n.toLocaleString("en-US");
  function showMatch(id, value) {
    const node = get(id);
    node.textContent = value ? t("Matches", "相符") : t("Misses target", "不符");
    node.classList.toggle("miss", !value);
  }

  const rule = get("rule");
  const original = examples().reset.counts;
  let current;
  function updateCard() {
    const zh = window.OSL.zh;
    get("card-code").textContent = figureCard(current, zh, get("card-format").value);
    get("card-preview").href = figureCard(current, zh, "link");
    get("card-notice").textContent = "";
    get("card-fallback").hidden = true;
    get("card-fallback").value = "";
  }
  function refresh() {
    get("trial-notice").textContent = "";
    get("trial-fallback").hidden = true;
    const e = +total.value, p = +positives.value;
    miss.max = e;
    get("one-less").disabled = p <= +positives.min;
    get("one-more").disabled = p >= +positives.max;
    const row = current = transitTable(e, +miss.value, p, rule.value);
    const {tn, fp, fn, tp} = row.counts;
    get("kind").textContent = get("status").textContent = row.published ?
      t("FIG. 9 · PUBLISHED", "图 9 · 原始计数") : t("SYNTHETIC TABLE", "合成对照 · 假设计数");
    for (const [id, example] of Object.entries(examples(row.rule))) {
      const c = example.counts;
      get(id).setAttribute("aria-pressed", String(c.fn === fn && c.fp === fp && c.tp === tp));
    }
    for (const [id, value] of Object.entries({tn, fp, fn, tp, errors:e})) get(id).textContent = fmt(value);
    for (const id of ["tn", "fp", "fn", "tp"]) {
      get("now-" + id).textContent = fmt(row.counts[id]);
      get("now-" + id).classList.toggle("changed", row.counts[id] !== original[id]);
    }
    for (const el of [total, miss, positives]) get("num-" + el.id).textContent = fmt(+el.value);
    get("accuracy").textContent = row.accuracy.toFixed(6) + "%";
    get("score").textContent = displayTSS(row.tss);
    get("acc-eq").textContent = "100 × (" + tn + " + " + tp + ") / 300000";
    get("tss-eq").textContent = tp + " / " + p + " − " + fp + " / " + (300000 - p);
    showMatch("acc-check", row.accOK);
    showMatch("tss-check", row.tssOK);
    const max = boundary(rule.value).positives;
    const m = Math.min(p, 300000-p);
    const ceiling = t("Smaller class", "较小类") + " " + fmt(m) +
      t(" · maximum compatible size ", " · 最大可行规模 ") + fmt(max);
    get("bound").textContent = ceiling + (m > max ?
      t(". No split can meet both targets.", "。任意分配错误都无法同时命中。") :
      t(". This bound alone does not prove a match.", "。未超过上界不代表已经命中。"));
    const command = get("trial-command");
    if (command) command.textContent = "python openscilang.pyz audit counts.json --round " + rule.value +
      t("", " --lang zh");
    get("pip-replay").textContent = auditCommand(row, t(false, true));
    get("pip-notice").textContent = "";
    get("pip-fallback").hidden = true;
    get("pip-fallback").value = "";
    updateCard();
    const save = get("save");
    save.href = "data:application/json;charset=utf-8," + encodeURIComponent(JSON.stringify(row.counts, null, 2));
    save.hidden = false;
    Object.assign(get("save-evidence"), evidenceFile(row, window.OSL.zh), {hidden:false});
  }

  function load(e, fn, p, mode = "nearest") {
    total.value = miss.max = e;
    miss.value = fn;
    positives.value = p;
    rule.value = mode;
    refresh();
  }

  function route() {
    if (location.hash === "#embed") {
      get("embed").open = true;
      get("embed").scrollIntoView();
    }
    if (!location.hash.startsWith("#m1/")) return false;
    const row = parseTrial(location.hash);
    if (row) {
      const {fp, fn, tp} = row.counts;
      load(fp + fn, fn, tp + fn, row.rule);
    } else {
      load(2938, 2475, 150227);
      get("trial-notice").textContent = t("Invalid replay link. Showing the original Figure 9 counts.",
        "复算链接无效，已恢复图 9 原始计数。");
    }
    get("test").scrollIntoView();
    return true;
  }

  function syncLink() {
    const hash = editedTrialHash(location.hash, current);
    if (hash !== location.hash) history.replaceState(null, "", hash);
  }

  function preset(id) {
    const {fp, fn, tp} = examples(rule.value)[id].counts;
    load(fp + fn, fn, tp + fn, rule.value);
    syncLink();
  }

  async function copy(text, status, area, source) {
    const fallback = get(area), note = get(status);
    fallback.hidden = true;
    try {
      await navigator.clipboard.writeText(text);
      if (source && source.textContent !== text) return;
      note.textContent = t("Copied.", "已复制。");
    } catch {
      if (source && source.textContent !== text) return;
      note.textContent = t("Copy the selected text below.", "请手动复制下方选中的文字。");
      fallback.hidden = false;
      fallback.value = text;
      fallback.focus();
      fallback.select();
    }
  }
  function share(id, makeText) {
    const btn = get(id);
    btn.hidden = false;
    btn.addEventListener("click", () =>
      copy(makeText(current, t(false, true)), "trial-notice", "trial-fallback"));
  }
  // Update the scores continuously, but write history only when a drag ends.
  for (const el of [total, miss, positives, rule]) {
    el.addEventListener("input", refresh);
    el.addEventListener("change", syncLink);
  }
  for (const [id, step] of [["one-less",-1], ["one-more",1]]) {
    get(id).hidden = false;
    get(id).addEventListener("click", () => {
      positives.value = +positives.value + step;
      refresh();
      syncLink();
    });
  }
  for (const id of Object.keys(examples())) {
    get(id).addEventListener("click", () => preset(id));
  }
  for (const id of ["rule-wrap", "trial-cases", "bound", "copy-question", "sample-vote"]) get(id).hidden = false;
  share("share-trial", trialLink);
  share("trial-evidence", evidence);
  for (const button of get("trial-python").querySelectorAll("button[data-copy]")) {
    const source = get(button.dataset.copy);
    button.addEventListener("click", () => copy(source.textContent, "pip-notice", "pip-fallback", source));
  }
  get("trial-python").hidden = false;
  get("embed").hidden = false;
  get("card-format").addEventListener("change", updateCard);
  const code = get("card-code");
  get("copy-card").addEventListener("click", () =>
    copy(code.textContent, "card-notice", "card-fallback", code));
  if (window.TransitImage) {
    const button = get("trial-png");
    button.hidden = false;
    button.addEventListener("click", async () => {
      const row = current;
      button.disabled = true;
      get("trial-notice").textContent = t("Preparing image…", "正在生成图片…");
      get("trial-fallback").hidden = true;
      try {
        await window.TransitImage.download(row, window.OSL.zh, trialLink(row, window.OSL.zh), displayTSS(row.tss));
        if (row === current) get("trial-notice").textContent = t("PNG ready. Scan the code to replay.", "已生成 PNG，扫码即可复算。");
      } catch {
        if (row === current) get("trial-notice").textContent = t("Image unavailable. Copy the evidence or replay link instead.",
          "图片生成失败，可复制证据或复算链接。");
      } finally {
        button.disabled = false;
      }
    });
  }
  if (window.OSL.root) {
    get("challenge-image").href = new URL("art/one-sample-" + window.OSL.lang + ".png", window.OSL.root);
  }
  get("copy-question").addEventListener("click", () => {
    const parts = document.querySelectorAll(".sample-intro > p:not([class]):not([role])");
    const text = Array.from(parts, p => p.textContent).join("\n\n");
    copy(text + "\n\n" + t(
      "Assume a single unweighted binary test at one threshold. TSS = TP/P − FP/Q. P and Q count actual positives and negatives. Prove the largest feasible smaller class size for each rule: truncation, nearest allowing either tie, half up and half even.",
      "每组为单一阈值下的等权二分类测试。TSS = TP/P − FP/Q，P、Q 为实际阳性数和阴性数。再分别证明直接截断、两个中点均可、四舍五入、中点取偶时，较小类规模的最大可行值。"
    ), "puzzle-note", "puzzle-text");
  });
  const buttons = get("sample-vote").querySelectorAll("button");
  for (const button of buttons) button.addEventListener("click", () => {
    for (const other of buttons) other.setAttribute("aria-pressed", String(button === other));
    get("sample-response").textContent = button.value === "a" ?
      t("Correct. A can fit. See why every split fails for B.", "答对了。A 可行，下面排除 B 的所有错误分配。") :
      t("Only A fits. Check the exact fractions before truncating.", "只有 A 可行。截断前，先看下方的精确分数。");
    get("sample-proof").open = true;
  });
  // An edit can already have put the replay fragment in the address bar.
  // Selecting that same link again does not fire hashchange.
  for (const link of document.querySelectorAll('a[href^="#m1/"]')) {
    link.addEventListener("click", event => {
      if (event.defaultPrevented || event.button !== 0 || event.ctrlKey || event.metaKey ||
          event.shiftKey || event.altKey || link.hash !== location.hash) return;
      event.preventDefault();
      route();
    });
  }
  window.addEventListener("hashchange", route);
  if (!route()) refresh();
}
