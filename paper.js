(() => {
  "use strict";
  const {lang, t, pageURL} = window.OSL;
  const P = window.PaperSource;
  const get = id => document.getElementById(id);
  const template = get("paper-" + lang).textContent;
  const input = get("identifier"), answer = get("response");
  const neutral = get("input-note").textContent;
  const drafts = new Map();
  const comparisons = new Map([
    [P.example, "metrics.html#independent"],
    ["10.5194/acp-19-5005-2019","research.html#discovery-5"],
    ["10.3390/math10142455","research.html#discovery-6"],
    ["astro-ph/0206228v1","research.html#transit"]
  ]);
  let current, prompt, noticeTimer, group;
  if (location.hash && P.fromHash(location.hash)) document.body.classList.add("shared");

  function feedback(message = "") {
    clearTimeout(noticeTimer);
    get("notice").textContent = message;
    if (message) noticeTimer = setTimeout(() => { get("notice").textContent = ""; }, 2800);
    get("manual").hidden = true;
    get("manual").value = "";
  }

  function show(item) {
    if (current) drafts.set(current.url, answer.value);
    current = item;
    feedback();
    get("preview").open = get("compare").open = false;
    get("ready").hidden = get("record").hidden = !item;
    get("no-task").hidden = !!item;
    answer.value = item ? drafts.get(item.url) || "" : "";
    get("task").textContent = prompt = item ? P.task(item, template) : "";
    if (!item) {
      for (const button of document.querySelectorAll("[data-id]")) button.setAttribute("aria-pressed","false");
      get("source").removeAttribute("href");
      get("source").textContent = "";
      return;
    }
    get("source").href = item.url;
    get("source").textContent = item.label + " ↗";
    get("edition").textContent = item.kind === "arxiv" && !/v\d+$/.test(item.id)
      ? t("This points to the latest version. Add a version such as v1 to fix the edition.",
          "链接指向最新版本。可添加 v1 等版本号来固定版本。")
      : item.id === P.example ? template.split("\n")[0] : "";
    get("compare").hidden = !comparisons.has(item.id);
    if (comparisons.has(item.id)) get("reference").href = pageURL(comparisons.get(item.id));
    else get("reference").removeAttribute("href");
    for (const button of document.querySelectorAll("[data-id]")) {
      button.setAttribute("aria-pressed", String(button.dataset.id === item.id));
    }
  }

  function invalid() {
    input.setAttribute("aria-invalid", "true");
    get("input-note").textContent = t("Enter a common DOI or an arXiv ID, or use a doi.org or arxiv.org link. Other formats are unsupported.",
      "请输入常见格式的 DOI、arXiv 编号，或 doi.org、arxiv.org 链接。暂不支持其他格式。");
    show(null);
  }

  function load() {
    const editing = location.hash === "#organize";
    group = P.readList(location.hash);
    get("reading").hidden = !group;
    get("pick").replaceChildren();
    if (group) {
      get("organize").open = false;
      const {items, number} = group;
      get("pick").replaceChildren(...items.map((item, index) =>
        new Option((index + 1) + " / " + items.length + " · " + item.label, String(index + 1))));
      get("pick").value = String(number);
      get("list-input").value = items.map(item => item.id).join("\n");
      get("list-error").textContent = "";
    }
    if (editing) {
      get("organize").open = true;
      get("organize").scrollIntoView({block:"center",behavior:"instant"});
    }
    const item = editing ? P.source(P.example) : P.fromHash(location.hash);
    if (!item) {
      input.value = "";
      invalid();
      return;
    }
    input.removeAttribute("aria-invalid");
    input.value = item.id;
    get("input-note").textContent = neutral;
    show(item);
  }

  function choose(text) {
    const item = P.source(text);
    if (!item) {
      invalid();
      input.focus();
      return;
    }
    const next = new URL(location.href);
    next.hash = new URL(P.link(item, lang)).hash;
    if (next.href !== location.href) history.pushState(null, "", next);
    load();
    feedback(t("Task ready. Verify the source above.", "题面已生成，请核对上方原文链接。"));
    get("copy").focus({preventScroll:true});
    const box = get("copy").getBoundingClientRect();
    if (box.bottom > innerHeight || box.top < 0) get("task-heading").scrollIntoView();
  }

  function openList(url) {
    const next = new URL(location.href);
    next.hash = new URL(url).hash;
    if (next.href !== location.href) history.pushState(null, "", next);
    load();
  }

  get("organize").hidden = false;
  get("list-form").onsubmit = event => {
    event.preventDefault();
    const ids = get("list-input").value.split(/\r?\n/).map(x => x.trim()).filter(Boolean);
    const items = P.listOf(ids);
    const url = items && P.listLink(items,lang);
    if (!url) {
      get("list-error").textContent = items ?
        t("The link is too long. Try fewer papers.", "链接过长，请减少篇数。") :
        t("Use 2–20 different supported identifiers, one per line.", "请分行输入 2 到 20 个格式受支持且不重复的编号。");
      return;
    }
    openList(url);
    get("organize").open = false;
    get("pick").focus({preventScroll:true});
    get("reading").scrollIntoView({block:"start"});
  };
  get("pick").onchange = () => openList(P.listLink(group.items,lang,Number(get("pick").value)));
  get("copy-list").onclick = () => copy(P.listLink(group.items,lang),
    t("Reading list copied. Everyone starts at paper 1.", "已复制整组链接。打开时默认显示第 1 篇。"));
  get("save-list").onclick = () => save("journal-club-" + lang + ".md", P.readingSheet(group.items,lang), "text/markdown");

  get("choose").hidden = false;
  input.addEventListener("focus", () => input.select());
  input.addEventListener("input", () => {
    input.removeAttribute("aria-invalid");
    get("input-note").textContent = neutral;
    if (current) show(null);
    get("reading").hidden = true;
  });
  get("choose").onsubmit = e => { e.preventDefault(); choose(input.value); };
  for (const button of document.querySelectorAll("[data-id]")) button.onclick = () => choose(button.dataset.id);
  window.addEventListener("hashchange", load);

  async function copy(text, message) {
    const source = current;
    try {
      await navigator.clipboard.writeText(text);
      if (source === current) feedback(message);
    } catch {
      if (source !== current) return;
      feedback(t("Copy the selected text below.", "请手动复制下方选中的内容。"));
      const field = get("manual");
      field.value = text;
      field.hidden = false;
      field.focus();
      field.select();
    }
  }

  function save(name, text, type) {
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([text], {type: type + ";charset=utf-8"}));
    a.download = "openscilang-" + name;
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 30000);
  }
  get("copy").onclick = () => copy(prompt, t("Task copied. Paste it into a fresh chat.", "题面已复制。请粘贴到新对话中。"));
  get("download").onclick = () => save("paper-" + lang + (group ? "-" + group.number : "") + ".txt", prompt + "\n", "text/plain");
  get("share").onclick = () => copy(P.link(current,lang), t("Challenge link copied.", "已复制挑战链接。"));
  get("badge").onclick = () => copy(P.badge(current,lang), t("Badge copied. Paste the Markdown into your README.", "已复制徽章。把 Markdown 粘贴进你的 README。"));
  get("save").onclick = () => save("review-" + lang + (group ? "-" + group.number : "") + ".md", P.review(current,lang,prompt,answer.value), "text/markdown");
  load();
})();
