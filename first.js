// Keep draft text in memory only. GitHub links never carry user input.
(function (root, build) {
  "use strict";
  const api = build();
  if (typeof module !== "undefined") {
    module.exports = api;
    return;
  }

  const {t} = root.OSL;
  const $ = id => document.getElementById(id);
  const cards = Array.from(document.querySelectorAll(".choices article"));
  const form = $("draft");
  const drafts = new Map();
  let active, blobURL;
  const inputs = {finding:$("finding"), steps:$("steps"), evidence:$("evidence"),
    limits:$("limits"), stem:form.elements.stem};
  const values = () => Object.fromEntries(Object.entries(inputs).map(([key, input]) => [key, input.value]));

  function invalidate() {
    $("error").textContent = "";
    $("message").textContent = "";
    $("preview").hidden = true;
    $("json").value = "";
    $("download").removeAttribute("href");
    if (blobURL) URL.revokeObjectURL(blobURL);
    blobURL = null;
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
  window.addEventListener("hashchange", fromLocation);
  form.addEventListener("input", invalidate);
  form.addEventListener("submit", event => {
    event.preventDefault();
    invalidate();
    const {id:task, dataset:{source, issue}} = active;
    const data = api.prepare(task, source, values());
    if (data.error) {
      const errors = {
        fields:t("Complete each field in your own words. Replace any demo text.", "请用自己的话填写所有字段，并删除演示内容。"),
        stem:t("Use 1–64 lowercase letters, digits or hyphens. Start with a letter or digit.", "文件名限 1–64 个小写英文字母、数字或连字符，且不能以连字符开头。"),
        size:t("Shorten your record to 128 KiB or less.", "请将投稿精简至 128 KiB 以内。")
      };
      $("error").textContent = errors[data.error];
      if (data.error === "stem") inputs.stem.focus();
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

  async function copy(node, value) {
    try {
      await navigator.clipboard.writeText(value);
      $("message").textContent = t("Copied.", "已复制。");
    } catch {
      if (node.select) node.select();
      else window.getSelection().selectAllChildren(node);
      $("message").textContent = t("Text selected. Use your device’s Copy command.", "已选中文本，请手动复制。");
    }
  }
  $("copy-record").onclick = () => copy($("json"), $("json").value);
  $("copy-path").onclick = () => copy($("filepath"), $("filepath").textContent);
  $("write").hidden = false;
})(globalThis, function () {
  "use strict";
  function prepare(task, source, fields) {
    const {finding, steps, evidence, limits, stem} = fields;
    if (![finding, steps, evidence, limits].every(value => typeof value === "string" && value.trim()) ||
        finding.trim().startsWith("[DEMO")) return {error:"fields"};
    if (typeof stem !== "string" || !/^[a-z0-9][a-z0-9-]{0,63}$/.test(stem)) return {error:"stem"};
    const draft = {summary:finding.trim(), artifact:steps.trim(),
      evidence:[evidence.trim()], limitations:[limits.trim()]};
    const json = JSON.stringify({task, source, kind:"replication", draft}, null, 2) + "\n";
    if (new TextEncoder().encode(json).length > 131072) return {error:"size"};
    return {name:stem + ".json", json};
  }
  return {prepare};
});
