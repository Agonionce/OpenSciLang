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
  get("lab-count").textContent = "(" + records.filter(row => row.lab).length + ")";
  let page = 1;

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
