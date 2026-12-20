(() => {
  "use strict";
  const {t, englishCount, lang, root, pageURL} = window.OSL;
  const $ = id => document.getElementById(id);
  const repo = "https://github.com/Ephemeral6/OpenSciLang";
  const revision = "4fa1d15483de1f87835064f65a3fb8f47d6ee095";
  const labels = new Map([
    ["counterexample",t("Counterexample","反例")], ["proposal",t("Proposal","提案")],
    ["replication",t("Replication","复现")], ["negative-result",t("Negative result","负结果")]
  ]);
  const reader = $("reader"), body = $("body");
  const records = new Map(), groups = new Map(), pageSize = 9;
  let page = 1, instructions, noticeTimer;
  const normalize = s => s.normalize("NFKC").toLowerCase();
  const sourceHash = r => "#source=" + r.source;
  const recordHash = r => "#record=" + r.record;
  const shareURL = hash => pageURL("casebook.html" + hash).href;
  const original = r => repo + "/blob/" + revision + "/contributions/" + r.record + ".json";
  const area = r => t(r.area, r.field);
  const credit = r => r.pr ? "@" + r.submitted_by + " · #" + r.pr : t("Initial example","初始示例");
  const cite = r => r.title + " (" + r.year + ")";

  function node(tag, value, cls) {
    const e = document.createElement(tag);
    if (cls) e.className = cls;
    if (value) e.textContent = value;
    return e;
  }
  function link(href, label, cls, external = false) {
    const a = node("a",label,cls);
    a.href = href;
    if (external) {
      a.target = "_blank";
      a.rel = "noopener noreferrer";
    }
    return a;
  }
  function button(label, fn, cls) {
    const b = node("button",label,cls);
    b.type = "button";
    b.addEventListener("click", fn);
    return b;
  }
  function notice(message) {
    clearTimeout(noticeTimer);
    const slot = $(reader.open ? "inside-status" : "outside-status");
    slot.textContent = message;
    slot.hidden = false;
    noticeTimer = setTimeout(() => { slot.hidden = true; }, 2800);
  }
  async function copy(text) {
    try {
      await navigator.clipboard.writeText(text);
      notice(t("Copied", "已复制"));
    } catch {
      $("selection").value = text;
      $("manual").showModal();
      $("selection").select();
    }
  }
  async function read(path) {
    const res = await fetch(new URL(path,root), {credentials:"omit",referrerPolicy:"no-referrer"});
    if (!res.ok) throw Error("File unavailable");
    return (await res.text()).replace(/\r\n?/g,"\n");
  }

  function card(r) {
    const article = node("article");
    const meta = node("div",null,"byline");
    meta.append(node("span",area(r)), node("span",String(r.year)));
    const heading = node("h2");
    heading.append(link(recordHash(r),r[lang]));
    const foot = node("div",null,"byline");
    foot.append(node("span",labels.get(r.kind),r.kind), node("span",credit(r)));
    article.append(meta, heading, link(r.url,r.title + " ↗","paper",true), foot);
    return article;
  }

  function render(resetPage = false) {
    const words = normalize($("terms").value).trim().split(/\s+/);
    const kind = $("kind").value, field = $("area").value;
    const matches = [...records.values()].filter(r => (!field || field === r.area) &&
      (!kind || kind === r.kind) && words.every(w => r.search.includes(w)));
    const pages = Math.ceil(matches.length/pageSize);
    $("all-notes").hidden = matches.length > 0;
    if (!matches.length) {
      const terms = $("terms").value.trim();
      const target = pageURL("community.html");
      if (terms) target.hash = new URLSearchParams({q:terms}).toString();
      $("all-notes").href = target;
    }
    page = resetPage ? 1 : Math.max(1,Math.min(page,pages));
    const entries = $("entries");
    entries.replaceChildren(...matches.slice((page-1)*pageSize,page*pageSize).map(card));
    const sources = new Set(matches.map(r => r.source)).size;
    $("total").textContent = matches.length ?
      t(englishCount(matches.length, "submission") + " · " + englishCount(sources, "source"),
        matches.length + " 份投稿 · " + sources + " 份来源") :
      t("No matches. Try a shorter query or reset the filters.","没有找到结果。请缩短关键词或清空筛选。");
    $("pager").hidden = pages < 2;
    $("prev").disabled = page === 1;
    $("next").disabled = page === pages;
    $("page").textContent = page + " / " + pages;
  }

  function filters() {
    const url = pageURL("casebook.html");
    for (const id of ["terms","kind","area"]) {
      if ($(id).value) url.searchParams.set(id,$(id).value);
    }
    if (page > 1) url.searchParams.set("page",page);
    return url;
  }
  function turn(delta) {
    page += delta;
    render();
    $("total").focus({preventScroll:true});
    $("query").scrollIntoView({block:"start"});
  }
  function draw() {
    const pool = [...groups.keys()].filter(id => location.hash !== "#source=" + id);
    location.hash = "source=" + pool[Math.floor(Math.random()*pool.length)];
  }
  function openReader(r, sourceOnly) {
    $("inside-status").hidden = true;
    $("label").textContent = sourceOnly ? t("Source only","独立审读") : area(r) + " · " + labels.get(r.kind);
    $("reader-title").textContent = sourceOnly ? cite(r) : r[lang];
    $("citation").replaceChildren(link(r.url, (sourceOnly ? r.url : cite(r)) + " ↗","",true));
    body.replaceChildren();
    if (!reader.open) reader.showModal();
    reader.scrollTop = 0;
    $("reader-title").focus({preventScroll:true});
  }
  function audit(r) {
    openReader(r,true);
    const text = cite(r) + "\n" + r.url + "\n\n" + instructions[lang];
    const actions = node("div",null,"tools");
    actions.append(button(t("Copy agent prompt","复制 Agent 题面"),()=>copy(text),"btn primary"),
      button(t("Share source only","只分享来源"),()=>copy(shareURL(sourceHash(r))),"btn"),
      button(t("Draw another","再抽一份"),draw,"subtle"));
    const reveal = button(t("Compare with submissions →","对照已有投稿 →"),() => {
      const list = node("div",null,"related");
      list.append(node("p",t("Compare assumptions and scope. The authors may have tested a different claim.",
        "请核对假设与范围，投稿人可能选择了不同命题。")));
      for (const item of groups.get(r.source)) list.append(link(recordHash(item),item[lang] + " →"));
      reveal.replaceWith(list);
      list.querySelector("a").focus();
    },"btn");
    body.append(actions, node("p",instructions[lang],"prompt"),reveal);
  }

  async function loadDraft(r, slot) {
    // A newer revision of the same filename must not silently replace this edition.
    try {
      const raw = await read("contributions/" + r.record + ".json");
      const digest = await crypto.subtle.digest("SHA-256",new TextEncoder().encode(raw));
      const hash = Array.from(new Uint8Array(digest),v=>v.toString(16).padStart(2,"0")).join("");
      if (hash !== r.sha256) throw Error("Changed since publication");
      const {draft} = JSON.parse(raw);
      slot.replaceChildren();
      const note = node("p",t("Chinese submission · The following text comes from the contributor.",
        "以下为投稿原文，结论仍需独立复核。"),"disclaimer");
      slot.append(note);
      for (const [key,title] of [
        ["summary",t("Summary","摘要")],["limitations",t("Limitations","局限")],
        ["evidence",t("Evidence","证据")],["artifact",t("Full derivation or proposal","完整推导或提案")]
      ]) {
        const section = node("details");
        section.open = key === "summary" || key === "limitations";
        section.append(node("summary",title));
        const values = Array.isArray(draft[key]) ? draft[key] : [draft[key]];
        for (const text of values) section.append(node("p",text));
        section.lang = "zh-CN";
        section.firstElementChild.lang = lang;
        slot.append(section);
      }
    } catch {
      slot.replaceChildren(link(original(r),t("Open the archived record on GitHub ↗","在 GitHub 打开此版本的投稿原文 ↗"),"",true));
    }
  }

  function report(r) {
    openReader(r,false);
    const refs = node("div", null,"links");
    if (r.pr) refs.append(link(repo + "/pull/" + r.pr,credit(r) + " ↗","",true));
    else refs.append(node("span",credit(r)));
    if (r.via) refs.append(link(repo + "/pull/" + r.via,t("Integrated via #","合入于 #")+r.via,"",true));
    refs.append(link(original(r),t("Archived JSON ↗","原始 JSON ↗"),"",true));
    const buttons = node("div",null,"tools");
    buttons.append(link(sourceHash(r),t("Audit from the source","从原文独立复核"),"btn primary"),
      button(t("Copy record link","复制投稿链接"),()=>copy(shareURL(recordHash(r))),"btn"));
    const slot = node("div", t("Loading the submission…","正在读取投稿…"),"draft");
    body.append(refs,buttons,slot);
    loadDraft(r,slot);
  }
  function route() {
    const key = location.hash.slice(1);
    if (key === "draw") {
      const ids = [...groups.keys()];
      const id = ids[Math.floor(Math.random()*ids.length)];
      history.replaceState(null,"","#source=" + id);
      return audit(groups.get(id)[0]);
    }
    const source = key.startsWith("source=") && groups.get(key.slice(7));
    const record = key.startsWith("record=") && records.get(key.slice(7));
    if (source) return audit(source[0]);
    if (record) return report(record);
    if (reader.open) reader.close();
    if (key === "dataset") {
      $("dataset").open = true;
      $("dataset").scrollIntoView({block:"start"});
      return;
    }
    if (key) notice(t("Source or record unavailable in this edition.","本辑中没有对应的来源或投稿。"));
  }
  function close() {
    const url = new URL(location.href);
    url.hash = "";
    history.replaceState(null,"",url);
    reader.close();
  }
  async function init() {
    const [data,task] = await Promise.all([read("casebook/records.jsonl"),read("casebook/instructions.json")]);
    instructions = JSON.parse(task);
    const fields = new Map();
    for (const line of data.trim().split("\n")) {
      const r = JSON.parse(line);
      if (!/^[a-z0-9][a-z0-9_-]{0,79}\/[a-z0-9][a-z0-9-]{0,63}$/.test(r.record) ||
          !/^[a-z0-9_-]+$/.test(r.source) || !labels.has(r.kind) ||
          new URL(r.url).protocol !== "https:" || records.has(r.record)) throw Error("Invalid index");
      r.search = normalize([r.en,r.zh,r.title,r.year,r.url,r.record,r.source,r.area,r.field,
        r.kind,labels.get(r.kind),credit(r),r.via ? "#"+r.via : ""].join(" "));
      records.set(r.record,r);
      if (!groups.has(r.source)) groups.set(r.source,[]);
      groups.get(r.source).push(r);
      fields.set(r.area,area(r));
    }
    for (const [id,values] of [["area",fields],["kind",labels]]) {
      for (const [value,label] of values) $(id).add(new Option(label,value));
    }
    const query = new URL(location.href).searchParams;
    for (const id of ["terms","area","kind"]) {
      if (query.has(id)) $(id).value = query.get(id).slice(0,160);
      if (id !== "terms" && $(id).selectedIndex === -1) $(id).value = "";
    }
    page = Number.parseInt(query.get("page"),10) || 1;
    $("query").addEventListener("input",()=>render(true));
    $("query").addEventListener("submit",event=>{event.preventDefault();render(true);});
    $("query").addEventListener("reset",()=>queueMicrotask(()=>render(true)));
    $("share").addEventListener("click",()=>copy(filters().href));
    $("prev").addEventListener("click",()=>turn(-1));
    $("next").addEventListener("click",()=>turn(1));
    $("draw").addEventListener("click",draw);
    $("close").addEventListener("click",close);
    reader.addEventListener("cancel",event=>{event.preventDefault();close();});
    window.addEventListener("hashchange",route);
    render();
    $("collection").hidden = $("draw").hidden = false;
    $("fallback").hidden = true;
    for (const a of document.querySelectorAll(".full-index a[data-record]")) {
      if (records.has(a.dataset.record)) a.href = recordHash(records.get(a.dataset.record));
    }
    route();
  }
  $("copy-python").onclick = () => copy($("prompt-example").textContent);
  $("copy-python").hidden = false;
  if (location.hash === "#dataset") $("dataset").open = true;
  init().catch(()=>{ $("fallback").hidden = false; });
})();
