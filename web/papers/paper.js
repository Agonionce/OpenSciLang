(() => {
  "use strict";
  const {lang, t, pageURL} = window.OSL;
  const P = window.PaperSource;
  const get = id => document.getElementById(id);
  const template = get("paper-" + lang).textContent;
  get("locate-link").href = new URL("zotero/locate.html?lang=" + lang,window.OSL.root);
  const input = get("identifier"), answer = get("response");
  const second = get("response-b"), paired = get("paired");
  const [kindA, kindB] = document.querySelectorAll("#record [data-outcome]");
  const placeholders = [answer.placeholder,second.placeholder];
  const neutral = get("input-note").textContent;
  const drafts = new Map();
  const pool = JSON.parse(get("paper-pool").textContent);
  const identifiers = new Map(Object.keys(pool.titles).map(doi => [doi.toLowerCase(), doi]));
  const doiFor = item => item?.kind === "doi" && identifiers.get(item.id.toLowerCase());
  let current, prompt, noticeTimer, group;
  if (location.hash && P.fromHash(location.hash)) document.body.classList.add("shared");

  // Request a single snapshot for every DOI, only on explicit reveal. No
  // user-supplied identifier or response goes into the request.
  let snapshot;
  const kinds = new Map([
    ["proposal",t("Proposal","提案")], ["counterexample",t("Counterexample","反例")],
    ["negative-result",t("Negative result","负结果")], ["replication",t("Replication","复现")]
  ]);
  async function readings() {
    const url = new URL("paper-readings.json",window.OSL.root);
    url.searchParams.set("v",pool.revision);
    url.searchParams.set("edition","bilingual");
    const response = await fetch(url,{credentials:"omit",referrerPolicy:"no-referrer"});
    if (!response.ok) throw Error("Unavailable");
    const data = await response.json();
    if (!/^[a-f0-9]{40}$/.test(data.revision) || data.revision !== pool.revision) throw Error("Stale");
    return data.papers;
  }
  function card(row, index) {
    const {path,kind,summary} = row;
    if (!/^contributions\/[a-z0-9_-]+\/[a-z0-9-]+\.json$/.test(path) ||
        !kinds.has(kind) || typeof summary !== "string") throw Error("Invalid record");
    const article = document.createElement("article");
    const title = document.createElement("h3");
    title.textContent = (index + 1) + " · " + kinds.get(kind);
    const text = document.createElement("p");
    text.textContent = summary;
    text.lang = /[\u4e00-\u9fff]/.test(summary) ? "zh-CN" : "en";
    text.tabIndex = 0;
    const link = document.createElement("a");
    link.className = "jump";
    link.rel = "noopener noreferrer";
    link.target = "_blank";
    link.href = "https://github.com/Ephemeral6/OpenSciLang/blob/" + pool.revision + "/" + path;
    link.textContent = t("Evidence and limits","证据与局限") + " · " + pool.revision.slice(0,7) + " ↗";
    article.append(title);
    const guide = row.guide;
    if (guide && typeof guide[lang] === "string" && guide[lang].trim()) {
      const note = document.createElement("p");
      note.textContent = guide[lang];
      const credit = document.createElement("a");
      credit.className = "jump";
      credit.href = pageURL("community.html#note/" + path.slice("contributions/".length,-5));
      credit.target = "_blank";
      credit.rel = "noopener noreferrer";
      credit.textContent = guide.pr ? "@" + guide.submitted_by + " · #" + guide.pr + " ↗"
        : t("Initial example ↗","初始示例 ↗");
      const original = document.createElement("details");
      const label = document.createElement("summary");
      label.textContent = t("Contributor’s original summary", "投稿原摘要");
      original.append(label,text);
      article.append(note,original,link,credit);
    } else {
      article.append(text,link);
    }
    return article;
  }
  get("notes").ontoggle = async () => {
    const item = current, doi = doiFor(item), list = get("notes-list");
    if (!get("notes").open || !doi) return;
    list.textContent = t("Loading submissions…","正在读取投稿…");
    try {
      const all = await (snapshot ||= readings().catch(error => { snapshot = null; throw error; }));
      if (current !== item || !get("notes").open) return;
      if (!all[doi]?.length) throw Error("Missing");
      list.replaceChildren(...all[doi].map(card));
    } catch {
      if (current === item) list.textContent = t("Could not load this edition. Close and reopen to retry.",
        "无法读取此版投稿，请收起后重试。");
    }
  };

  function feedback(message = "") {
    clearTimeout(noticeTimer);
    get("notice").textContent = message;
    if (message) noticeTimer = setTimeout(() => { get("notice").textContent = ""; }, 2800);
    get("manual").hidden = true;
    get("manual").value = "";
  }

  function remember() {
    if (current) drafts.set(current.url, [
      {kind:kindA.value, text:answer.value}, {kind:kindB.value, text:second.value}
    ]);
    get("pair-message").textContent = "";
  }

  function progress() {
    if (!current || !paired.checked) return;
    const {filled,total,next} = P.pairProgress(group?.items || [current],drafts,group?.number || 1);
    const message = t("Records · ", "已填记录 ") + filled + "/" + total;
    if (get("pair-count").textContent !== message) get("pair-count").textContent = message;
    get("pair-next").hidden = !next;
  }

  function mode() {
    const on = paired.checked;
    get("daily-paired").checked = on;
    for (const id of ["pair-help","pair-second","pair-status","save-pair","offline-pair"]) get(id).hidden = !on;
    get("save").hidden = on;
    // A previously recorded failure must remain labelled when returning to solo mode.
    kindA.hidden = get("pair-label").hidden = !on && kindA.value === "reply";
    get("solo-label").hidden = !kindA.hidden;
    [kindA,kindB].forEach((field,i) => {
      const box = i ? second : answer;
      box.placeholder = field.value === "reply" ? placeholders[i] :
        t("Describe the failure without sensitive information.", "简要记录失败原因，去除敏感信息。");
    });
    get("save-pair").textContent = group ? t("All pairs · Markdown ↓","整组对照 · Markdown ↓") :
      t("Both records · Markdown ↓","本篇对照 · Markdown ↓");
    progress();
  }

  paired.onchange = mode;
  get("daily-paired").onchange = event => {
    paired.checked = event.target.checked;
    mode();
  };
  get("jump-response").onclick = () => {
    (paired.checked ? answer : paired).focus({preventScroll:true});
    get("record-source").scrollIntoView({block:"start"});
  };
  answer.oninput = second.oninput = () => { remember(); progress(); };
  kindA.onchange = kindB.onchange = () => { remember(); mode(); };
  get("pair-next").onclick = () => {
    const {next} = P.pairProgress(group.items,drafts,group.number);
    if (next) {
      openList(P.listLink(group.items,lang,next));
      get("copy").focus({preventScroll:true});
      get("task-heading").scrollIntoView({block:"center"});
    }
  };

  function show(item) {
    remember();
    current = item;
    feedback();
    get("preview").open = get("compare").open = get("notes").open = false;
    const figure = item?.kind === "doi" && item.id.toLowerCase() === P.example;
    get("figure-comparison").hidden = !figure;
    get("reference").textContent = figure ? t("Compare the loss and orbit checks ↗", "对照损失函数与轨道复算 ↗")
      : t("View comparison ↗", "查看对照实验 ↗");
    get("notes").hidden = !doiFor(item);
    get("notes-list").replaceChildren();
    get("ready").hidden = get("record").hidden = !item;
    get("no-task").hidden = !!item;
    const replies = item && drafts.get(item.url);
    answer.value = replies?.[0]?.text || "";
    second.value = replies?.[1]?.text || "";
    kindA.value = replies?.[0]?.kind || "reply";
    kindB.value = replies?.[1]?.kind || "reply";
    mode();
    get("task").textContent = prompt = item ? P.task(item, template) : "";
    if (!item) {
      for (const button of document.querySelectorAll("[data-id]")) button.setAttribute("aria-pressed","false");
      get("source").removeAttribute("href");
      get("source").textContent = "";
      return;
    }
    get("source").href = item.url;
    get("source").textContent = item.label + " ↗";
    get("record-source").textContent = (group ? group.number + "/" + group.items.length + " · " : "") + item.label;
    get("edition").textContent = P.needsEdition(item)
      ? t("This may open the latest version. Enter the arXiv ID with a version such as v1 to fix the edition.",
          "这可能指向最新版。要固定版本，请直接输入带 v1 等后缀的 arXiv 编号。")
      : item.id === P.example ? template.split("\n")[0] : pool.titles[doiFor(item)] || "";
    const target = P.comparison(item);
    get("compare").hidden = !target;
    if (target) get("reference").href = target.startsWith("https:") ? target : pageURL(target);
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

  let pending, receipt;
  const dailyButton = get("daily-load"), dailyStatus = get("daily-status");
  function stopDaily() {
    pending?.abort();
    pending = null;
    dailyButton.disabled = false;
    dailyStatus.textContent = "";
  }
  dailyButton.onclick = async () => {
    if (pending || location.hash !== "#daily") return;
    const call = pending = new AbortController();
    const timer = setTimeout(() => call.abort(), 15000);
    dailyButton.disabled = true;
    dailyStatus.textContent = t("Reading Daily Papers…","正在读取 Daily Papers…");
    try {
      const feed = window.DailyPapers;
      const ids = await feed.load(call.signal);
      if (pending !== call || location.hash !== "#daily") return;
      if (call.signal.aborted) throw Error("Timed out");
      const record = feed.selection(ids);
      if (!record) {
        dailyStatus.textContent = t("Fewer than three usable IDs. Try the fixed example or your own list.",
          "可用编号不足三个。请打开固定示例或使用自己的清单。");
        return;
      }
      const items = P.listOf(record.selected);
      const url = items && P.listLink(items,lang);
      if (!url) throw Error("Invalid paper selection");
      receipt = {...record, link:url};
      startClub(url);
    } catch {
      if (pending === call && location.hash === "#daily") {
        dailyStatus.textContent = t("Daily Papers is unavailable. Retry or open the fixed example.",
          "暂时无法读取 Daily Papers。请重试或打开固定示例。");
      }
    } finally {
      clearTimeout(timer);
      if (pending === call) {
        pending = null;
        dailyButton.disabled = false;
      }
    }
  };
  get("save-selection").onclick = () => {
    if (receipt && !get("daily-record").hidden) {
      save("selection.json",JSON.stringify(receipt,null,2) + "\n","application/json");
    }
  };
  function load() {
    stopDaily();
    const daily = location.hash === "#daily";
    get("daily").hidden = !daily;
    get("paper-entry").hidden = daily;
    get("daily-record").hidden = true;
    if (location.hash === "#draw") {
      const picked = P.drawOne(pool.eligible, current);
      if (picked) {
        const url = new URL(location.href);
        url.hash = new URL(P.link(picked,lang)).hash;
        history.replaceState(null,"",url);
        document.body.classList.add("shared");
      }
    }
    const toggle = new URL(get("language").href);
    toggle.hash = location.hash;
    get("language").href = toggle;
    const editing = location.hash === "#organize";
    const quick = location.hash === "#zotero";
    const importing = location.hash === "#ris" || quick;
    document.body.classList.toggle("importing", importing);
    if (importing || daily) document.body.classList.remove("shared");
    // A bibliography link opens on the file picker, with the instructions
    // beside it. Keep manual entry first when opening any other paper.
    const next = get(importing ? "draw-paper" : "organize");
    if (get("ris").nextElementSibling !== next) next.before(get("ris"));
    group = P.readList(location.hash);
    get("reading").hidden = !group;
    get("save-card").hidden = get("single-run").hidden = !!group;
    get("club-status").textContent = "";
    get("pick").replaceChildren();
    if (daily) {
      show(null);
      scrollTo({top:0,behavior:"instant"});
      return;
    }
    if (importing) {
      get("ris").open = true;
      if (quick) openQuickCopy();
      get("organize").open = false;
      input.removeAttribute("aria-invalid");
      input.value = "";
      get("input-note").textContent = neutral;
      show(null);
      scrollTo({top:0,behavior:"instant"});
      return;
    }
    if (group) {
      get("organize").open = false;
      const {items, number} = group;
      if (receipt && receipt.link === P.listLink(items,lang)) {
        const time = receipt.retrieved_utc.slice(0,16).replace("T"," ") + " UTC";
        get("daily-note").textContent = "Daily Papers · " + time + " · " + receipt.selected.join(" / ");
        get("daily-record").hidden = false;
      }
      get("pick").replaceChildren(...items.map((item, index) => {
        const option = new Option((index + 1) + "/" + items.length + " · " + P.readingLabel(item), String(index + 1));
        option.title = item.label;
        return option;
      }));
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

  function startClub(url) {
    openList(url);
    get("organize").open = false;
    get("pick").focus({preventScroll:true});
    get("reading").scrollIntoView({block:"start"});
  }

  get("daily-sample").onclick = event => {
    if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    receipt = null;
    startClub(event.currentTarget.href);
  };

  // Compare identifiers with the embedded bibliography. Only an explicit
  // choice writes the selected IDs to the URL, never the file or a search.
  function setupBibliography() {
    const panel = get("ris"), file = get("ris-file"), status = get("ris-status");
    const form = get("ris-form"), results = get("ris-results"), filter = get("ris-filter");
    const pasted = get("bib-text"), paste = get("bib-paste"), toggle = get("bib-toggle");
    const use = get("ris-use"), error = get("ris-error"), selected = new Set();
    let ids = [], ordered = [], filtered = [], offset = 0, generation = 0;
    const title = id => pool.titles[identifiers.get(id.toLowerCase())] || "";
    function update() {
      const n = selected.size;
      error.textContent = n > P.limit ? t("Choose at most 20 papers.", "最多选择 20 篇论文。") : "";
      get("ris-reset").hidden = !n;
      const chosen = get("ris-chosen");
      chosen.replaceChildren();
      chosen.hidden = !n || n > P.limit;
      if (!chosen.hidden) for (const id of ids.filter(id => selected.has(id))) {
        const remove = document.createElement("button");
        remove.type = "button";
        remove.textContent = id;
        remove.setAttribute("aria-label",t("Remove ","移除 ") + id);
        remove.onclick = () => {
          selected.delete(id);
          update();
          render();
          (chosen.firstChild || filter).focus();
        };
        chosen.append(remove);
      }
      use.disabled = !n || n > P.limit;
      use.textContent = !n ? t("Select papers","请选择论文") : n === 1 ?
        t("Create task","生成题面") : t("Create list · " + n, "生成清单 · " + n + " 篇");
    }
    function more() {
      const batch = filtered.slice(offset,offset+30);
      for (const id of batch) {
        const label = document.createElement("label"), box = document.createElement("input");
        box.type = "checkbox";
        box.checked = selected.has(id);
        box.autocomplete = "off";
        box.onchange = () => {
          if (box.checked) selected.add(id);
          else selected.delete(id);
          update();
        };
        const line = document.createElement("span");
        line.textContent = title(id) || id;
        if (title(id)) {
          const hint = document.createElement("small");
          hint.textContent = t("With submissions · ","有投稿 · ") + id;
          line.append(hint);
        }
        label.append(box,line);
        results.append(label);
      }
      offset += batch.length;
      get("ris-more").hidden = offset >= filtered.length;
      if (!offset) results.textContent = t("No matching entries.", "没有匹配的条目。");
    }
    function render() {
      const q = filter.value.trim().toLowerCase();
      filtered = q ? ordered.filter(id => id.toLowerCase().includes(q) || title(id).toLowerCase().includes(q)) : ordered;
      results.replaceChildren();
      results.scrollTop = offset = 0;
      more();
    }
    function showPaste(open, focus = true) {
      paste.hidden = !open;
      toggle.setAttribute("aria-expanded", String(open));
      if (open && focus) pasted.focus();
      if (!open) pasted.value = "";
    }
    function reset(keepPaste = false) {
      generation++;
      if (!keepPaste) showPaste(false);
      ids = ordered = filtered = [];
      selected.clear();
      results.replaceChildren();
      filter.value = status.textContent = file.value = "";
      form.hidden = get("ris-clear").hidden = true;
      update();
    }
    async function readFile(source, fromPaste = false) {
      if (!source) return;
      reset(fromPaste);
      const currentRead = generation;
      if (source.size > P.risBytes) {
        status.textContent = t("File exceeds 2 MiB. Export fewer items.", "文件超过 2 MiB，请减少导出条数。");
        return;
      }
      get("ris-clear").hidden = false;
      status.textContent = t("Reading locally…","正在本地读取…");
      const bib = /\.bib(?:tex)?$/i.test(source.name || "") || source.type === "application/x-bibtex";
      let parsed;
      try {
        const bytes = await source.arrayBuffer();
        if (currentRead !== generation) return;
        const text = new TextDecoder("utf-8",{fatal:true}).decode(bytes);
        parsed = fromPaste ? P.quickCopy(text) : bib ? P.readBibTeX(text) : P.readRIS(text);
      } catch {
        if (currentRead !== generation) return;
      }
      if (!parsed?.ids.length) {
        if (fromPaste) {
          status.textContent = t("No IDs found. Set Quick Copy to RIS or BibTeX, then copy again. For BibTeX, check the DOI, arXiv eprint or versioned arXiv abstract URL.",
            "未读到编号。请将快速复制格式设为 RIS 或 BibTeX 后重新复制。BibTeX 请检查 DOI、arXiv eprint 或带版本号的 arXiv 摘要页网址。");
          return;
        }
        status.textContent = bib ? t("No supported IDs found. Check for complete UTF-8 entries with a DOI, arXiv eprint or versioned arXiv abstract URL.",
          "未找到可用编号。请检查 UTF-8 条目是否完整，是否含 DOI、arXiv eprint 或带版本号的 arXiv 摘要页网址。") :
          t("No supported DOI found. Check the UTF-8 RIS export for complete records with a DO field.",
          "没有找到可用的 DOI。请检查 UTF-8 编码的 RIS 文件，确认记录完整且含 DO 字段。");
        return;
      }
      ids = parsed.ids;
      const matches = ids.filter(title);
      ordered = matches.concat(ids.filter(id => !title(id)));
      status.textContent = t("Unique IDs " + ids.length + " · With submissions " + matches.length +
        " · Duplicates " + parsed.duplicates + " · Skipped " + parsed.skipped,
        "有效编号 " + ids.length + " · 有投稿 " + matches.length + " · 重复 " + parsed.duplicates + " · 跳过 " + parsed.skipped);
      form.hidden = false;
      render();
      if (fromPaste) {
        showPaste(false);
        filter.focus();
      }
    }
    toggle.onclick = () => showPaste(paste.hidden);
    get("paste-cancel").onclick = () => {
      if (form.hidden) reset();
      else showPaste(false);
      toggle.focus();
    };
    paste.onsubmit = event => {
      event.preventDefault();
      readFile(new Blob([pasted.value],{type:"text/plain"}), true);
    };
    file.onchange = () => readFile(file.files[0]);
    const example = document.querySelector('#organize a[href^="#set/"]').hash;
    get("import-example").href = example;
    get("import-example").onclick = event => {
      if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
      event.preventDefault();
      panel.open = false;
      startClub(get("import-example").href);
    };
    get("ris-sample").onclick = () => {
      const sample = P.readList(example);
      readFile(new Blob(sample.items.map(item => "TY  - JOUR\nDO  - " + item.id + "\nER  -\n")));
    };
    get("ris-clear").onclick = () => { reset(); file.focus(); };
    get("ris-reset").onclick = () => { selected.clear(); filter.value = ""; update(); render(); filter.focus(); };
    get("ris-more").onclick = () => {
      const first = offset;
      more();
      results.children[first]?.querySelector("input")?.focus();
    };
    filter.oninput = render;
    form.onsubmit = event => {
      event.preventDefault();
      if (use.disabled) return;
      const chosen = ids.filter(id => selected.has(id));
      if (chosen.length === 1) {
        panel.open = false;
        choose(chosen[0]);
        return;
      }
      const url = P.listLink(chosen.map(P.source),lang);
      if (!url) {
        error.textContent = t("The link is too long. Try fewer papers.","链接过长，请减少篇数。");
        return;
      }
      panel.open = false;
      startClub(url);
    };
    panel.hidden = false;
    return () => {
      get("ris-help").before(paste,status);
      showPaste(true,false);
    };
  }
  const openQuickCopy = setupBibliography();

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
    startClub(url);
  };
  get("pick").onchange = () => openList(P.listLink(group.items,lang,Number(get("pick").value)));
  get("copy-list").onclick = () => copy(P.listLink(group.items,lang),
    t("Reading list copied. Everyone starts at paper 1.", "已复制整组链接。打开时默认显示第 1 篇。"));
  get("save-list").onclick = () => save("journal-club-" + lang + ".md", P.readingSheet(group.items,lang), "text/markdown");
  get("save-prompts").onclick = () => {
    savePrompts(group.items);
    get("batch-run").open = true;
  };
  get("save-one-jsonl").onclick = () => savePrompts([current]);
  function savePrompts(items) {
    save("prompts-" + lang + ".jsonl", P.promptJSONL(items,template), "application/x-ndjson");
  }

  // Load the local encoder only on demand. Neither URL contains the reading list.
  function loadScript(path) {
    return new Promise((resolve,reject) => {
      const script = document.createElement("script");
      script.src = new URL(path,window.OSL.root);
      script.onload = resolve;
      script.onerror = reject;
      document.head.appendChild(script);
    });
  }
  let handout;
  async function cards(button, items, status) {
    const selected = current;
    if (!selected) return;
    if (status === get("notice")) feedback();
    button.disabled = true;
    status.textContent = t("Making QR cards…","正在生成扫码题卡…");
    try {
      await (handout ||= Promise.all([
        loadScript("vendor/qrcodegen.js"), loadScript("web/papers/paper-handout.js")
      ]).catch(error => { handout = null; throw error; }));
      if (selected !== current) return;
      const sheet = window.PaperHandout.render(items,lang);
      save("cards-" + lang + ".html",sheet,"text/html");
      status.textContent = t("Open the downloaded HTML to print on A4 or save as PDF. Each QR code opens one paper.",
        "打开下载的 HTML，按 A4 打印或另存为 PDF。每个二维码对应一篇论文。");
    } catch {
      if (selected === current) status.textContent = t("Could not make cards. Retry or copy the link.",
        "题卡生成失败，请重试或复制链接。");
    } finally {
      button.disabled = false;
    }
  }
  get("save-qr").onclick = event => cards(event.currentTarget,group.items,get("club-status"));
  get("save-card").onclick = event => cards(event.currentTarget,[current],get("notice"));

  const draw = get("draw-paper");
  draw.hidden = pool.eligible.length < 2;
  draw.textContent = t("Draw a paper · " + pool.eligible.length + " available",
    "盲抽一篇论文 · 共 " + pool.eligible.length + " 篇");
  draw.onclick = () => {
    const picked = P.drawOne(pool.eligible,current);
    if (picked) choose(picked.id);
  };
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
  get("copy-mcp").onclick = () => {
    if (!current) return;
    const args = JSON.stringify({reference:current.id,lang});
    const request = t(
      "Call OpenSciLang’s audit_reference with " + args + ". Return only the input field. If the tool is unavailable, say so. Do not switch papers or editions.",
      "调用 OpenSciLang 的 audit_reference，参数为 " + args + "。只返回 input 字段。若工具不可用，请直接说明。保留原论文和版本。");
    copy(request, t("Request copied. Use OpenSciLang MCP 0.2.0 or later.", "指令已复制，请使用 OpenSciLang MCP 0.2.0 或更高版本。"));
  };
  get("badge").onclick = () => copy(P.badge(current,lang), t("Badge copied. Paste the Markdown into your README.", "已复制徽章。把 Markdown 粘贴进你的 README。"));
  get("save").onclick = () => save("review-" + lang + (group ? "-" + group.number : "") + ".md", P.review(current,lang,prompt,answer.value,kindA.value), "text/markdown");
  get("save-pair").onclick = () => {
    remember();
    save("paired-review-" + lang + ".md",P.pairedReview(group?.items || [current],lang,template,drafts),"text/markdown");
  };
  get("pair-prompts").onclick = () => savePrompts(group?.items || [current]);
  for (const [side,name] of ["a","b"].entries()) {
    const button = get("pair-" + name);
    button.onclick = async () => {
      remember();
      button.disabled = true;
      const source = current;
      try {
        const jsonl = await P.agentJSONL(group?.items || [current],template,drafts,side);
        if (source === current) save("agent-" + name + "-" + lang + ".jsonl",jsonl,"application/x-ndjson");
      } catch (error) {
        if (source === current) get("pair-message").textContent = error.paper ?
          t("Paper " + error.paper + " exceeds 128 KiB. Keep the original in Markdown.",
            "第 " + error.paper + " 篇的记录超过 128 KiB。请下载 Markdown 保留原文。") :
          t("Cannot create this file. Use the HTTPS site or keep the Markdown draft.",
            "无法生成文件。请使用 HTTPS 网站或保留 Markdown 草稿。");
      } finally {
        button.disabled = false;
      }
    };
  }
  load();
})();
