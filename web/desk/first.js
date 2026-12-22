// Keep draft text in memory only. GitHub links never carry user input.
(function (root, build) {
  "use strict";
  const api = build();
  if (typeof module !== "undefined") {
    module.exports = api;
    return;
  }

  const {t, lang} = root.OSL;
  const $ = id => document.getElementById(id);
  const cards = Array.from(document.querySelectorAll(".choices article"));
  const form = $("draft");
  const drafts = new Map();
  let active, blobURL;
  const inputs = {finding:$("finding"), steps:$("steps"), evidence:$("evidence"),
    limits:$("limits"), stem:form.elements.stem};
  const values = () => Object.fromEntries(Object.entries(inputs).map(([key, input]) => [key, input.value]));

  const participant = document.createElement("select");
  function recap(includeDraft = true) {
    const {finding, steps, evidence, limits} = values();
    const url = active.querySelector("a.jump").href;
    return {
      target:{id:active.id, version:url}, title:$("selected").textContent, url,
      byline:t("Local draft · Issue #","本地草稿 · 任务 #") + active.dataset.issue,
      initial:includeDraft ? [{actor:participant.value,kind:"reading",finding,evidence:steps + "\n" + evidence,remaining:limits}] : []
    };
  }
  if (root.OSL.review) {
    const label = document.createElement("label");
    label.textContent = t("Credit in the local review · ","本地手记署名 · ");
    const labels = root.OSL.trail.labels(lang);
    for (const actor of root.OSL.trail.actors) participant.add(new Option(labels[actor],actor));
    label.append(participant);
    $("claim").parentNode.after(label);
    $("claim").parentNode.after(root.OSL.review.button(() => recap(false),
      t("Continue an earlier review","接着复核已有手记")));
    for (const id of ["copy-note","copy-record"]) {
      $(id).after(root.OSL.review.button(recap, t("Review my work →","复盘我的工作 →")));
    }
  }

  function invalidate() {
    $("error").textContent = "";
    $("note-preview").hidden = true;
    $("note").value = "";
    $("note-message").textContent = "";
    $("discussion").removeAttribute("href");
    $("message").textContent = "";
    $("preview").hidden = true;
    $("json").value = "";
    $("download").removeAttribute("href");
    if (blobURL) URL.revokeObjectURL(blobURL);
    blobURL = null;
  }

  function updateFormat() {
    const file = form.elements.format.value === "file";
    $("file-options").hidden = !file;
    inputs.stem.required = file;
    $("prepare").textContent = file ? t("Preview record →", "预览投稿文件 →") : t("Preview comment →", "预览讨论稿 →");
  }

  function choose(card) {
    if (active === card) return;
    if (active) drafts.set(active.id, values());
    active = card;
    const saved = drafts.get(card.id);
    for (const [key, input] of Object.entries(inputs)) input.value = saved?.[key] || "";
    inputs.stem.placeholder = active.dataset.example;
    for (const item of cards) {
      const trigger = item.querySelector(".choose");
      if (item === active) trigger.setAttribute("aria-current", "true");
      else trigger.removeAttribute("aria-current");
      item.classList.toggle("active", item === active);
    }
    $("selected").textContent = card.querySelector("h2").textContent;
    $("reminder").textContent = card.querySelector(".problem").textContent;
    const issue = card.querySelector(".links a");
    $("claim").textContent = t("Check claims in issue #", "在此核对认领状态 #") + card.dataset.issue + " ↗";
    $("claim").href = issue.href;
    $("language").hash = card.id;
    invalidate();
  }

  function fromLocation() {
    choose(cards.find(item => "#" + item.id === location.hash) || cards[0]);
  }
  for (const card of cards) {
    const start = document.createElement("button");
    start.className = "btn";
    start.type = "button";
    start.textContent = t("Write up this check →", "记录这道题的结果 →");
    start.onclick = () => {
      history.replaceState(null, "", "#" + card.id);
      choose(card);
      inputs.finding.focus({preventScroll:true});
      $("write").scrollIntoView();
    };
    card.append(start);
  }
  fromLocation();
  updateFormat();
  window.addEventListener("hashchange", fromLocation);
  form.addEventListener("input", event => {
    invalidate();
    if (event.target.name === "format") updateFormat();
  });
  form.addEventListener("submit", event => {
    event.preventDefault();
    invalidate();
    const {id:task, dataset:{source, issue}} = active;
    const file = form.elements.format.value === "file";
    const data = file ? api.prepare(task, source, values()) : api.comment(task, values(), lang);
    if (data.error) {
      const errors = {
        fields:t("Complete each field in your own words. Replace any demo text.", "请用自己的话填写所有字段，并删除演示内容。"),
        stem:t("Use 1–64 lowercase letters, digits or hyphens. Start with a letter or digit.", "文件名限 1–64 个小写英文字母、数字或连字符，且不能以连字符开头。"),
        size:t("Shorten your record to 128 KiB or less.", "请将投稿精简至 128 KiB 以内。"),
        long:t("Shorten the comment or use the JSON file option.", "请精简讨论稿，或选择 JSON 文件。")
      };
      $("error").textContent = errors[data.error];
      if (data.error === "stem") inputs.stem.focus();
      return;
    }
    if (!file) {
      $("note").value = data.markdown;
      $("discussion").href = $("claim").href;
      $("discussion").textContent = t("Read issue #", "查看讨论 #") + issue + " ↗";
      $("note-preview").hidden = false;
      $("note-heading").focus({preventScroll:true});
      $("note-preview").scrollIntoView({block:"start"});
      return;
    }
    $("filepath").textContent = "contributions/" + task + "/" + data.name;
    $("reference").textContent = "Refs #" + issue + " · " + task;
    $("json").value = data.json;
    blobURL = URL.createObjectURL(new Blob([data.json], {type:"application/json;charset=utf-8"}));
    $("download").href = blobURL;
    $("download").download = data.name;
    $("preview").hidden = false;
    $("review").focus({preventScroll:true});
    $("preview").scrollIntoView({block:"start"});
  });

  async function copy(node, value, status = $("message")) {
    try {
      await navigator.clipboard.writeText(value);
      status.textContent = t("Copied.", "已复制。");
    } catch {
      if (node.select) node.select();
      else window.getSelection().selectAllChildren(node);
      status.textContent = t("Text selected. Use your device’s Copy command.", "已选中文本，请手动复制。");
    }
  }
  $("copy-note").onclick = () => copy($("note"), $("note").value, $("note-message"));
  $("copy-record").onclick = () => copy($("json"), $("json").value);
  $("copy-path").onclick = () => copy($("filepath"), $("filepath").textContent);
  $("write").hidden = false;
})(globalThis, function () {
  "use strict";
  function complete({finding, steps, evidence, limits}) {
    return [finding, steps, evidence, limits].every(value => typeof value === "string" && value.trim()) &&
      !finding.trim().startsWith("[DEMO");
  }
  function comment(task, fields, lang) {
    if (!complete(fields)) return {error:"fields"};
    const zh = lang === "zh";
    const labels = zh ? ["结论", "计算与对照", "原文依据与复现方法", "局限与辅助工具"] :
      ["Finding", "Calculation and comparison", "Source and reproduction", "Limits and assistance"];
    const parts = ["**" + (zh ? "复核讨论" : "Review note") + "** · `" + task + "`"];
    // Keep mentions, links and Markdown from the draft literal in GitHub's preview.
    for (const [i, key] of ["finding", "steps", "evidence", "limits"].entries()) {
      const value = fields[key].trim();
      const width = (value.match(/~+/g) || []).reduce((n, run) => Math.max(n, run.length + 1), 3);
      const fence = "~".repeat(width);
      parts.push("**" + labels[i] + "**", [fence + "text", value, fence].join("\n"));
    }
    const markdown = parts.join("\n\n");
    return markdown.length > 65536 ? {error:"long"} : {markdown};
  }
  function prepare(task, source, fields) {
    const {finding, steps, evidence, limits, stem} = fields;
    if (!complete(fields)) return {error:"fields"};
    if (typeof stem !== "string" || !/^[a-z0-9][a-z0-9-]{0,63}$/.test(stem)) return {error:"stem"};
    const draft = {summary:finding.trim(), artifact:steps.trim(),
      evidence:[evidence.trim()], limitations:[limits.trim()]};
    const json = JSON.stringify({task, source, kind:"replication", draft}, null, 2) + "\n";
    if (new TextEncoder().encode(json).length > 131072) return {error:"size"};
    return {name:stem + ".json", json};
  }
  return {prepare, comment};
});
