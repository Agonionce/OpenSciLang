(() => {
  "use strict";
  const {t, lang, pageURL} = window.OSL;
  const get = id => document.getElementById(id);
  const input = get("filter"), kind = get("kind"), pageSize = 12;
  const labs = get("lab-only");
  const normalize = text => text.normalize("NFKC").toLowerCase().trim();
  const records = [...get("results").querySelectorAll("article")].map(node => ({
    node, id:node.id, ...node.dataset, lab:!!node.querySelector("a.lab-link"),
    text:normalize([node.id, node.textContent, node.querySelector("h2 a").href].join(" "))
  }));
  const members = [...get("authors").querySelectorAll("a")];
  // Add controls after indexing to keep localized labels out of search.
  if (window.OSL.review) for (const row of records) {
    const find = selector => row.node.querySelector(selector);
    find(".permalink").before(window.OSL.review.button(() => ({
      target:{id:row.id,version:find(".trail a").href},
      title:find("h2 a").textContent.replace(/ ↗$/, ""), url:find(".trail a").href,
      byline:[row.user ? "@" + row.user : t("Initial example","初始示例"),
        row.pr && "PR #" + row.pr, row.via && t("via #","经此合并 #") + row.via,
        row.lab && find(".lab-link").textContent].filter(Boolean).join(" · "),
      description:find(".finding p").textContent
    })));
  }
  get("lab-count").textContent = "(" + records.filter(row => row.lab).length + ")";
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
    if (kind.value && row.kind !== kind.value) return false;
    if (query.startsWith("note/")) return row.id === query;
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
    if (number === 1 && !kind.value && !labs.checked) {
      if (author) return new URL("#by/" + author.textContent.slice(1),url);
      if (/^#\d+$/.test(query)) return new URL("#pr-" + query.slice(1),url);
      if (records.some(r=>r.id === query)) return new URL("#" + query,url);
    }
    const fields = new URLSearchParams();
    if (query) fields.set("q",query);
    if (kind.value) fields.set("type",kind.value);
    if (labs.checked) fields.set("lab","1");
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
    for (const row of records) row.node.hidden = !visible.has(row);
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
      hash.startsWith("note/") ? hash : fields.get("q") || "";
    input.value = query.slice(0, input.maxLength);
    kind.value = fields.get("type") || "";
    if (kind.selectedIndex < 0) kind.value = "";
    labs.checked = fields.get("lab") === "1";
    page = Number.parseInt(fields.get("page"),10) || 1;
    render();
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
  get("clear").onclick = () => {
    labs.checked = false;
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
  if (location.hash) readHash();
  else render();
  for (const id of ["find","pickers","info"]) get(id).hidden = false;
})();
