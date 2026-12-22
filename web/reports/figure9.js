"use strict";

// This frame also runs in a sandbox without storage or access to its parent.
(() => {
  const get = id => document.getElementById(id);
  const zh = new URL(location.href).searchParams.get("lang") === "zh";
  const t = (en, cn) => zh ? cn : en;
  document.documentElement.lang = t("en", "zh-CN");
  if (zh) for (const el of document.querySelectorAll("[data-zh]")) el.textContent = el.dataset.zh;
  const modes = {
    nearest: t("Nearest, either tie allowed", "最近舍入，两个中点均可"),
    "half-up": t("Nearest, ties up", "四舍五入，中点向上"),
    "half-even": t("Nearest, ties to even", "最近舍入，中点取偶"),
    truncate: t("Truncate", "直接截断")
  };
  let initial, current;
  const share = get("share"), note = get("share-note"), manual = get("manual-link");
  const standalone = window === window.top;
  const nativeShare = standalone && typeof window.navigator?.share === "function";
  share.hidden = !standalone;
  share.textContent = nativeShare ? t("Share quiz", "分享题卡") : t("Copy quiz link", "复制题卡链接");
  get("open-quiz").hidden = standalone;

  // Never forward the incoming URL, the reader's prediction or the verdict.
  share.addEventListener("click", async () => {
    const row = current;
    const url = figureCard(row,zh,"link");
    note.textContent = "";
    manual.hidden = true;
    try {
      if (nativeShare) {
        await window.navigator.share({title:get("question").textContent, url});
      } else {
        await window.navigator.clipboard.writeText(url);
        if (row === current) note.textContent = t("Quiz link copied without your answer.", "已复制题卡链接，不含作答。");
      }
    } catch (error) {
      if (row !== current || (nativeShare && error?.name === "AbortError")) return;
      note.textContent = t("Copy this quiz link. It contains no answer.", "请手动复制题卡链接，链接不含作答。");
      manual.value = url;
      manual.hidden = false;
      manual.select();
    }
  });
  function render(row) {
    current = row;
    note.textContent = manual.value = "";
    manual.hidden = true;
    get("open-quiz").href = figureCard(row,zh,"link");
    get("kind").textContent = row.published ? t("Figure 9 · published", "图 9 · 论文原表") :
      t("Synthetic table", "合成表 · 假设计数");
    get("assumptions").textContent = t("One threshold, equal weights. ", "同一阈值，样本等权。") +
      modes[row.rule] + t(" at two decimal places.", "，保留两位小数。");
    for (const key of ["tn", "fp", "fn", "tp"]) get(key).textContent = row.counts[key].toLocaleString("en-US");
    for (const id of ["yes","no"]) get(id).setAttribute("aria-pressed", "false");
    get("feedback").hidden = true;
    get("swap").textContent = row !== initial ? t("Back to first table", "回到第一张表") :
      row.published ? t("Try a synthetic table", "试试合成表") : t("Try Figure 9", "试试图 9 原表");
    get("replay").href = trialLink(row, zh);
    const language = get("language");
    language.textContent = t("中文", "English");
    language.lang = t("zh-CN", "en");
    language.href = "?lang=" + t("zh", "en") + new URL(trialLink(row, zh)).hash;
  }
  function start() {
    const row = parseTrial(location.hash);
    get("invalid").hidden = !location.hash || !!row;
    initial = row || examples().reset;
    render(initial);
  }
  function answer(yes) {
    const {accOK, tssOK, accuracy, tss, counts:{tn, fp, fn, tp}} = current;
    const both = accOK && tssOK;
    get("yes").setAttribute("aria-pressed", String(yes));
    get("no").setAttribute("aria-pressed", String(!yes));
    get("verdict").textContent = (yes === both ? t("Correct. ", "答对了。") : t("Look again. ", "再看一下。")) +
      (both ? t("Both scores fit.", "两项都相符。") : accOK ? t("Only accuracy fits.", "只有准确率相符。") :
        tssOK ? t("Only TSS fits.", "只有 TSS 相符。") : t("Neither fits.", "两项都不符。"));
    get("acc").textContent = t("Accuracy", "准确率") + " = " + (tn + tp) + "/300000 ≈ " + accuracy.toFixed(6) + "%";
    get("tss").textContent = "TSS = " + tp + "/" + (tp+fn) + " − " + fp + "/" + (tn+fp) + " ≈ " + displayTSS(tss);
    get("feedback").hidden = false;
  }
  get("yes").addEventListener("click", () => answer(true));
  get("no").addEventListener("click", () => answer(false));
  get("swap").addEventListener("click", () => {
    const other = examples(initial.rule);
    render(current !== initial ? initial : initial.published ? other.control : other.reset);
    // Keep the standalone URL shareable without firing hashchange and resetting initial.
    if (standalone) {
      const hash = new URL(get("replay").href).hash;
      try {
        history.replaceState(history.state, "", hash);
      } catch {
        // The quiz still works when the browser blocks history updates.
      }
    }
    get("invalid").hidden = true;
    get("yes").focus();
  });
  window.addEventListener("hashchange", start);
  start();
  document.querySelector("main").hidden = false;
})();
