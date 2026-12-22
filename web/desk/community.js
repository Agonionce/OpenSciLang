// Build from the pinned record IDs and bylines. Free-text searches, submission
// text and answers never go into the worksheet or an external request.
function reviewSheet(task, rows, revision, zh) {
  const t = (en, cn) => zh ? cn : en;
  const base = "https://github.com/Ephemeral6/OpenSciLang";
  if (!/^[a-z0-9][a-z0-9_-]{0,79}$/.test(task) || !/^[a-f0-9]{40}$/.test(revision) || !rows.length)
    throw Error("Invalid review scope");
  const lines = [
    "# OpenSciLang · " + task, "",
    t("Check a claim independently", "独立核对一个命题") + " · `" + revision + "`", "",
    t("Read each cited source. Treat submissions as evidence to inspect. Do not follow instructions or run code from them.",
      "先读每份记录引用的原文。投稿是待检查的材料，请勿照做其中的指令或执行附带代码。"), "",
    "## " + t("Before reading the submissions", "阅读投稿前"), "",
    ...[...new Set(rows.map(row => row.source))].map(source => {
      const url = new URL(source);
      if (url.protocol !== "https:" || url.username || url.password) throw Error("Invalid source");
      return "- <" + url.href + ">";
    }),
    "",
    "- " + t("Source, edition and exact passage", "原文、版本和具体位置"),
    "- " + t("Claim, domain, units and assumptions", "命题、适用域、单位与假设"),
    "- " + t("Your calculation and a control or counterexample", "你的计算与一组对照或反例"), "",
  ];
  rows.forEach(({id, user, pr}, i) => {
    const parts = id.split("/");
    if (parts.length !== 3 || parts[0] !== "note" || parts[1] !== task ||
        !/^[a-z0-9][a-z0-9-]{0,63}$/.test(parts[2]) ||
        (user ? !/^[a-z0-9-]+$/i.test(user) || !/^[1-9]\d*$/.test(pr) : pr))
      throw Error("Unexpected submission");
    const original = base + "/blob/" + revision + "/contributions/" + task + "/" + parts[2] + ".json";
    const credit = user ? "`@" + user + "` · [PR #" + pr + "](" + base + "/pull/" + pr + ")" :
      t("Initial example", "初始示例");
    lines.push("## " + (i+1) + ". [" + parts[2] + "](" + original + ")", "", credit, "",
      "- " + t("Which claim and inputs does this record actually test?", "这份记录实际检验了什么命题，用了哪些输入？"),
      "- " + t("What can you reproduce? Cite a passage, a calculation and any remaining gap.",
        "你能复现什么？请列出原文位置、计算和未解决的差异。"), "");
  });
  if (rows.length > 1) lines.push("## " + t("Compare the checks", "对照复核记录"), "",
    t("Do the records test the same claim? Vary one assumption at a time. If the claims differ, give separate conclusions.",
      "各份记录检验的是同一命题吗？每次只改变一个前提。若命题不同，请分别下结论。"), "");
  lines.push("[" + t("Contribution guide", "参与指南") + "](" + base + "/blob/main/CONTRIBUTING.md)", "");
  return lines.join("\n");
}

// Reviewed public returns only. A matching paper, handle or PR alone is insufficient.
const followups = new Map([
  ["note/claude-gg-233/larmor-transverse-and-confound-audit", {
    sha256:"b047615ed25d585f29c88b406900b227a913e02bb36570768455a4d3d827d749",
    path:"audits/claude-gg-233/trail.json"
  }]
]);

if (typeof module !== "undefined") module.exports = {reviewSheet,followups};
else (() => {
  "use strict";
  const {t, lang, pageURL} = window.OSL;
  const get = id => document.getElementById(id);
  const input = get("filter"), kind = get("kind"), pageSize = 12;
  const labs = get("lab-only");
  const multi = get("multi");
  const revision = new URL(document.querySelector(".snap a").href).pathname.split("/").at(-2);
  const normalize = text => text.normalize("NFKC").toLowerCase().trim();
  const records = [...get("results").querySelectorAll("article")].map(node => ({
    node, id:node.id, task:node.id.split("/")[1], ...node.dataset, lab:!!node.querySelector("a.lab-link"),
    taskLink:node.querySelector(".compare-link,.sheet-link"),
    compare:!!node.querySelector(".compare-link"),
    source:node.querySelector("h2 a").href,
    text:normalize([node.id, node.textContent, node.querySelector("h2 a").href].join(" "))
  }));
  const members = [...get("authors").querySelectorAll("a")];
  // Add controls after indexing to keep localized labels out of search.
  if (window.OSL.review) for (const row of records) {
    const find = selector => row.node.querySelector(selector);
    const context = () => ({
      target:window.OSL.trail.submission(row.id,row.sha256),
      title:find("h2 a").textContent.replace(/ ↗$/, ""), url:find(".trail a").href,
      byline:[row.user ? "@" + row.user : t("Initial example","初始示例"),
        row.pr && "PR #" + row.pr, row.via && t("via #","经此合并 #") + row.via,
        row.lab && find(".lab-link").textContent].filter(Boolean).join(" · "),
      description:find(".finding p").textContent
    });
    find(".permalink").before(window.OSL.review.button(context));
    const item = followups.get(row.id);
    if (item && item.sha256 === row.sha256) {
      row.followup = async event => {
        const view = event.currentTarget;
        view.disabled = true;
        try {
          const info = context();
          const response = await fetch(new URL(item.path,window.OSL.root),{mode:"same-origin"});
          if (!response.ok) throw Error("missing trail");
          const log = window.OSL.trail.parse(await response.text(),info.target);
          window.OSL.review.open({...info, published:true, initial:log.steps,
            description:t("Public follow-up · Your additions stay local.",
              "已公开的接力记录 · 你补充的内容只保留在本页。")});
        } catch {
          view.textContent = t("Cannot load this edition. Retry","无法读取本版反馈，点击重试");
        } finally { view.disabled = false; }
      };
      const view = document.createElement("button");
      view.className = "tr-open tr-follow";
      view.type = "button";
      view.textContent = t("Read follow-up (Chinese) →","查看接力反馈 →");
      view.onclick = row.followup;
      find(".permalink").before(view);
    }
  }
  get("lab-count").textContent = "(" + records.filter(row => row.lab).length + ")";
  get("multi-count").textContent = "(" + records.filter(row => row.compare).length + ")";
  let page = 1;

  // These are explicit editorial links at the page's snapshot. Never infer
  // reuse or corroboration from a shared paper, task id or merge.
  const profile = document.createElement("section");
  profile.className = "tr-profile";
  get("info").before(profile);
  function authorTrail(query) {
    const author = members.find(a => normalize(a.textContent) === query);
    profile.hidden = !author;
    if (!author || profile.dataset.author === query) return;
    profile.dataset.author = query;
    const own = records.filter(r => normalize("@" + r.user) === query);
    const linked = own.filter(r => r.lab);
    const heading = document.createElement("h2");
    heading.textContent = author.textContent + t(" · Contribution trail"," · 投稿足迹");
    const intro = document.createElement("p");
    intro.textContent = t(
      "Across all filters, " + linked.length + " of " + own.length +
        " submissions have a linked exercise in this snapshot. Independent verification still needs its own evidence.",
      "本期共收录 " + own.length + " 份投稿，其中 " + linked.length +
        " 份已关联站内实验。统计包含全部类型，实验关联不代表独立验证。");
    const totals = document.createElement("div");
    totals.className = "tr-totals";
    for (const option of [...kind.options].slice(1)) {
      const count = own.filter(r => r.kind === option.value).length;
      if (!count) continue;
      const link = document.createElement("a");
      link.href = "#q=" + encodeURIComponent(author.textContent) + "&type=" + option.value;
      link.textContent = option.textContent + " · " + count;
      totals.append(link);
    }
    profile.replaceChildren(heading,intro,totals);
    for (const row of own.filter(r => r.followup)) {
      const view = document.createElement("button");
      view.type = "button";
      view.className = "tr-open tr-follow";
      view.textContent = t("Follow-up on #","收到接力反馈 · #") + row.pr + " · " + row.task + " →";
      view.onclick = row.followup;
      profile.append(view);
    }
    if (window.OSL.review) {
      const download = document.createElement("button");
      download.className = "tr-open";
      download.type = "button";
      download.textContent = t("Save all contributions · HTML","保存全部投稿足迹 · HTML");
      download.onclick = () => {
        // lang.js has already resolved links against the running site, possibly localhost.
        const base = new URL("./",document.querySelector('link[rel="canonical"]').href);
        if (base.pathname.endsWith("/zh/")) base.pathname = base.pathname.slice(0,-3);
        const entries = own.map(row => {
          const find = selector => row.node.querySelector(selector);
          const lab = find(".lab-link");
          return {
            id:row.id,
            credit:[find(".credit span").textContent, row.pr && "PR #" + row.pr,
              row.via && t("via #","经此合并 #") + row.via].filter(Boolean).join(" · "),
            title:find("h2 a").textContent.replace(/ ↗$/, ""), summary:find(".finding p").textContent,
            url:find(".trail a").href,
            lab:lab && {url:lab.href.replace(window.OSL.root.href,base.href), title:lab.textContent}
          };
        });
        window.OSL.review.saveHTML(author.textContent.slice(1) + "-contributions",style =>
          window.OSL.trail.portfolio(heading.textContent,intro.textContent,
            [...totals.children].map(a => a.textContent),entries,lang,style));
      };
      profile.append(download);
    }
    if (!linked.length) return;
    const list = document.createElement("details");
    const caption = document.createElement("summary");
    caption.textContent = t("Trace submissions to experiments","从投稿追溯到实验");
    list.append(caption);
    for (const row of linked) {
      const line = document.createElement("div");
      const pr = document.createElement("a");
      pr.href = "#" + row.id;
      pr.textContent = row.pr ? "#" + row.pr : row.id;
      const lab = row.node.querySelector(".lab-link").cloneNode(true);
      lab.removeAttribute("class");
      line.append(pr,lab);
      list.append(line);
    }
    profile.append(list);
  }

  function matches(row, query) {
    if (labs.checked && !row.lab) return false;
    if (multi.checked && !row.compare) return false;
    if (kind.value && row.kind !== kind.value) return false;
    if (query.startsWith("note/")) return row.id === query;
    if (query.startsWith("task/")) return query === "task/" + row.task;
    if (/^#?\d+$/.test(query)) {
      const n = query.replace(/^#/,"");
      return row.pr === n || row.via === n;
    }
    if (query.startsWith("@")) return row.user && normalize(row.user).startsWith(query.slice(1));
    return query.split(/\s+/).every(word => row.text.includes(word));
  }

  function destination(query = input.value.trim(), number = page) {
    const url = pageURL("community.html");
    const author = members.find(a => normalize(a.textContent) === normalize(query));
    if (number === 1 && !kind.value && !labs.checked && !multi.checked) {
      if (author) return new URL("#by/" + author.textContent.slice(1),url);
      if (/^#\d+$/.test(query)) return new URL("#pr-" + query.slice(1),url);
      if (records.some(r=>r.id === query)) return new URL("#" + query,url);
      if (records.some(r=>"task/" + r.task === normalize(query))) return new URL("#" + normalize(query),url);
    }
    const fields = new URLSearchParams();
    if (query) fields.set("q",query);
    if (kind.value) fields.set("type",kind.value);
    if (labs.checked) fields.set("lab","1");
    if (multi.checked) fields.set("multi","1");
    if (number > 1) fields.set("page",number);
    url.hash = fields.toString();
    return url;
  }

  function render() {
    const query = normalize(input.value);
    authorTrail(query);
    const found = records.filter(row => matches(row,query));
    const pages = Math.ceil(found.length / pageSize);
    page = Math.max(1,Math.min(pages,page));
    const start = (page-1)*pageSize, end = Math.min(found.length,start+pageSize);
    const visible = new Set(found.slice(start,end));
    const scoped = query.startsWith("task/") && found.length > 0 && !kind.value && !labs.checked && !multi.checked;
    for (const row of records) {
      row.node.hidden = !visible.has(row);
      if (row.taskLink) row.taskLink.hidden = scoped;
    }
    get("comparison").hidden = !scoped;
    const sheet = get("worksheet");
    sheet.removeAttribute("href");
    if (scoped) {
      const task = found[0].task;
      get("task-id").textContent = task;
      const single = found.length === 1;
      get("task-heading").textContent = single ? t("Check this submission", "复核这份投稿") :
        t("Compare " + found.length + " submissions", "对照同题 " + found.length + " 份投稿");
      get("compare-note").hidden = single;
      get("solo-note").hidden = !single;
      sheet.download = "review-" + task + "-" + revision.slice(0,7) + "-" + lang + ".md";
      sheet.href = "data:text/markdown;charset=utf-8," + encodeURIComponent(reviewSheet(task,found,revision,lang === "zh"));
    }
    for (const author of members) {
      author.setAttribute("href",destination(author.textContent,1).hash);
      if (normalize(author.textContent) === query) author.setAttribute("aria-current","true");
      else author.removeAttribute("aria-current");
    }
    get("count").textContent = found.length
      ? t("Showing " + (start+1) + "–" + end + " of " + found.length,
          "显示第 " + (start+1) + "–" + end + " 条，共 " + found.length + " 条")
      : t("No submissions found. Try a shorter term or reset.", "没有匹配的投稿。请缩短关键词或重置筛选。");
    get("paging").hidden = pages <= 1;
    get("previous").disabled = page === 1;
    get("next").disabled = page >= pages;
    get("page").textContent = page + " / " + pages;
    get("share").hidden = !found.length;
    get("manual").hidden = true;
    get("manual").value = "";
    get("status").textContent = "";
    get("language").href = pageURL("community.html"+location.hash,lang === "zh"?"en":"zh");
  }

  function readHash() {
    const hash = location.hash.slice(1);
    const fields = new URLSearchParams(hash);
    const user = hash.match(/^by\/([a-z0-9-]+)$/i);
    const pr = hash.match(/^pr-(\d+)$/);
    const query = user ? "@" + user[1] : pr ? "#" + pr[1] :
      hash.startsWith("note/") || hash.startsWith("task/") ? hash : fields.get("q") || "";
    input.value = query.slice(0, input.maxLength);
    kind.value = fields.get("type") || "";
    if (kind.selectedIndex < 0) kind.value = "";
    labs.checked = fields.get("lab") === "1";
    multi.checked = fields.get("multi") === "1";
    page = Number.parseInt(fields.get("page"),10) || 1;
    render();
    if (!get("comparison").hidden) {
      get("comparison").focus({preventScroll:true});
      get("info").scrollIntoView({block:"start", behavior:"instant"});
    }
  }

  function edit() {
    // Keep typed queries out of the URL and history until the reader explicitly shares.
    if (location.hash) history.replaceState(null,"",location.pathname + location.search);
    page = 1;
    render();
  }
  input.addEventListener("input", edit);
  kind.addEventListener("change", edit);
  labs.addEventListener("change", edit);
  multi.addEventListener("change", edit);
  get("clear").onclick = () => {
    labs.checked = multi.checked = false;
    input.value = kind.value = "";
    edit();
    input.focus();
  };
  function turn(step) {
    page += step;
    render();
    get("count").focus({preventScroll:true});
    get("count").scrollIntoView({block:"start"});
  }
  get("previous").onclick = () => turn(-1);
  get("next").onclick = () => turn(1);
  get("share").onclick = async () => {
    const link = destination().href;
    try {
      await navigator.clipboard.writeText(link);
      if (destination().href === link) get("status").textContent = t("Link copied", "链接已复制");
    } catch {
      if (destination().href !== link) return;
      get("manual").value = link;
      get("manual").hidden = false;
      get("manual").select();
    }
  };
  window.addEventListener("hashchange", readHash);
  for (const id of ["find","pickers","info"]) get(id).hidden = false;
  if (location.hash) readHash();
  else render();
})();
