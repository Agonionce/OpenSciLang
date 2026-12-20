"use strict";

function checkedURL(value) {
  const url = new URL(value);
  if (url.protocol !== "https:" || url.username || url.password || /[\s\\\x00-\x1f]/.test(value))
    throw new Error("Invalid catalog URL");
  return url;
}

function catalogRows(data) {
  if (data.schema !== 2) throw new Error("Unknown catalog format");
  const byId = new Map(), positions = new Set(), groups = new Map();
  for (const source of data.collections) {
    const origin = checkedURL(source.url);
    if ("review" in source) throw new Error("Review must refer to a single entry");
    for (const entry of source.entries) {
      const id = source.id + "-" + entry.key;
      const url = checkedURL(entry.url);
      const position = JSON.stringify([url.href, entry.locator?.trim() ?? ""]);
      if (url.origin !== origin.origin || positions.has(position) || byId.has(id) ||
          !/^[a-z0-9][a-z0-9_-]{0,75}$/.test(id) || (entry.locator !== undefined && !entry.locator.trim()))
        throw new Error("Invalid reference");
      if (("model" in entry && !entry.model?.trim()) || ("variantOf" in entry && !entry.variantOf?.trim()))
        throw new Error("Invalid model or variant");
      const claimId = entry.variantOf ?? id;
      if (!groups.has(claimId)) groups.set(claimId, []);
      groups.get(claimId).push(id);
      positions.add(position);
      for (const item of entry.evidence ?? []) {
        if (!item.en?.trim() || !item.zh?.trim()) throw new Error("Incomplete evidence");
        checkedURL(item.url);
      }
      const reviewStatus = entry.review?.status ?? "unreviewed";
      if ("review" in entry) {
        const record = entry.review;
        if (!["supported","refuted","inconclusive"].includes(reviewStatus) ||
            !record.en?.trim() || !record.zh?.trim() || !/^\d{4}-\d{2}-\d{2}$/.test(record.date) ||
            !Number.isFinite(Date.parse(record.date)) || new Date(record.date).toISOString().slice(0,10) !== record.date)
          throw new Error("Incomplete review");
        checkedURL(entry.review.url);
      }
      const kind = source.kind ?? "hypothesis";
      const status = entry.sourceReport ?? entry.status ?? source.status ?? "unreported";
      if (!Object.hasOwn(data.kinds,kind) || !Object.hasOwn(data.statuses,status) ||
          !Object.hasOwn(data.reviews,reviewStatus) || ("sourceReport" in entry &&
            ("status" in entry || !["support","against","inconclusive"].includes(entry.sourceReport))))
        throw new Error("Invalid classification");
      const topic = data.topics[entry.topic], field = data.fields[source.field];
      const terms = [id, source.name, source.publisher, source.model, entry.model, entry.url, entry.en, entry.zh, entry.locator,
        topic.en, topic.zh, field.en, field.zh, entry.guide?.en, entry.guide?.zh, kind, status, reviewStatus,
        source.method?.en, source.method?.zh, ...(entry.evidence ?? []).flatMap(item => [item.en,item.zh]),
        ...Object.values(data.kinds[kind]), ...Object.values(data.statuses[status]), ...Object.values(data.reviews[reviewStatus])];
      byId.set(id, {...entry, id, claimId, source, kind, status, reviewStatus, subject:topic,
        search:terms.join(" ").normalize("NFKC").toLowerCase()});
    }
  }
  for (const row of byId.values()) {
    const primary = byId.get(row.claimId);
    if (!primary || primary.variantOf || primary.source !== row.source || primary.topic !== row.topic)
      throw new Error("Invalid variant group");
    row.relatedIds = groups.get(row.claimId).filter(id => id !== row.id);
  }
  return Array.from(byId.values());
}

// Group after filtering. A link to a specific variant must still open that record.
function groupedRows(rows, target = "") {
  const chosen = new Map();
  for (const row of rows) {
    if (!chosen.has(row.claimId) || row.id === target) chosen.set(row.claimId, row);
  }
  return Array.from(chosen.values());
}

function filterRows(rows, {q = "", collection, field, topic, mode, kind, status, review}) {
  const search = q.normalize("NFKC").toLowerCase().trim();
  const words = search.split(/\s+/);
  return rows.filter(row => {
    if (collection && collection !== row.source.id || field && field !== row.source.field ||
        topic && topic !== row.topic || kind && kind !== row.kind || status && status !== row.status ||
        review && review !== row.reviewStatus) return false;
    if (mode === "submitted" && !row.submissions ||
        mode === "guide" && !row.guide || mode === "exercise" && !row.guide?.exercise ||
        mode === "report" && row.status === "unreported" || mode === "evidence" && !row.evidence?.length) return false;
    if (/^(?:#[a-z0-9_-]+|\d+[a-z]?)$/.test(search)) return row.key === search.replace("#", "");
    return words.every(w => row.search.includes(w));
  });
}

function proportion(extra) {
  return 100 * 4080 / (4080 + 141 + extra);
}

function startCatalog(data) {
  const {lang, t, englishCount, locale, briefCommand} = window.OSL;
  const $ = id => document.getElementById(id);
  const rows = catalogRows(data);
  const counts = JSON.parse($("submission-counts").textContent);
  for (const row of rows) row.submissions = counts[row.id] || 0;
  const fields = ["q", "collection", "field", "topic", "kind", "status", "review", "mode", "view"];
  const byId = new Map(rows.map(r => [r.id,r]));
  const perPage = 15;
  let page = 1, shown = [], active = null;
  const format = n => n.toLocaleString(locale);
  const element = (tag, text, className) => {
    const node = document.createElement(tag);
    if (text) node.textContent = text;
    if (className) node.className = className;
    return node;
  };
  function link(text, href) {
    const a = element("a", text, "jump");
    a.href = href;
    a.target = "_blank";
    a.rel = "noopener noreferrer";
    return a;
  }
  function button(text, action) {
    const b = element("button", text);
    b.type = "button";
    b.addEventListener("click", action);
    return b;
  }
  const groupCount = groupedRows(rows).length;
  $("scope").textContent = t(
    [englishCount(rows.length, "record"), englishCount(groupCount, "group"), englishCount(data.collections.length, "source")].join(" · "),
    data.collections.length + " 个来源 · " + format(rows.length) + " 条记录 · 归并为 " + format(groupCount) + " 组");
  for (const [key, label] of Object.entries(data.fields)) {
    const count = rows.filter(r => r.source.field === key).length;
    if (!count) continue;
    const b = button(label[lang], () => {
      for (const k of fields) if (k !== "view") $(k).value = "";
      $("field").value = key;
      page = 1;
      render();
      $("library").scrollIntoView();
    });
    b.append(element("span",format(count)));
    b.dataset.field = key;
    $("disciplines").append(b);
  }
  for (const c of data.collections) {
    $("collection").add(new Option(c.model + " · " + format(c.entries.length), c.id));
  }
  $("collection").hidden = data.collections.length === 1;
  for (const [id, list] of [["field",data.fields],["topic",data.topics],["kind",data.kinds],
                            ["status",data.statuses],["review",data.reviews]]) {
    for (const [key, labels] of Object.entries(list)) $(id).add(new Option(labels[lang],key));
    $(id).hidden = Object.keys(list).length < 2;
  }

  // Exercises use only the quantities quoted in each guide's figure.
  const cases = {
    share: t("Shark smell","鲨鱼嗅觉"),
    baseline: t("Inner ear","内耳基因"),
    independence: t("Sleep MRI","睡眠 MRI")
  };
  const examples = rows.filter(r => r.guide?.exercise && Object.hasOwn(cases, r.guide.exercise));
  function exercise(row) {
    const box = $("experiment");
    const key = row.guide.exercise;
    for (const b of $("exercises").children) b.setAttribute("aria-pressed", String(b.dataset.id === row.id));
    const title = element("h2");
    const prompt = element("p");
    const controls = element("div", "", "choices");
    const outcome = element("output");
    outcome.setAttribute("aria-live", "polite");
    const note = element("p", "", "takeaway");
    const source = link("#" + row.key + " · " + row.guide.locator + " ↗",row.url);
    box.replaceChildren(title, prompt, controls, outcome, note, source);
    function choices(labels, change) {
      function choose(i) {
        [...controls.children].forEach((b,j) => b.setAttribute("aria-pressed",String(i === j)));
        change(i);
      }
      labels.forEach((s,i) => controls.append(button(s, () => choose(i))));
      choose(0);
    }
    if (key === "share") {
      title.textContent = t("When does the majority disappear?", "什么时候不再占多数？");
      prompt.textContent = t("One zebra shark sample has 4,080 TPM of GPR139-like RNA and 141 TPM of classical receptors. Count more candidate RNA in the total.",
        "斑马鲨样本中，GPR139 类与经典受体的转录本丰度分别是 4,080 和 141 TPM。试着扩大统计范围。");
      const caption = element("label");
      caption.htmlFor = "extra";
      const slider = element("input");
      Object.assign(slider, {type:"range", id:"extra", min:"0", max:"7878", step:"1", value:"0"});
      controls.append(caption,slider);
      function update() {
        const extra = slider.valueAsNumber;
        caption.textContent = t("Hypothetical addition  +","假设再计入  +") + format(extra) + " TPM";
        slider.style.setProperty("--position", (extra / 7878 * 100) + "%");
        const status = extra < 3939 ? t("majority","过半") : extra === 3939 ? t("half","恰好一半") : t("minority","不足一半");
        outcome.textContent = proportion(extra).toFixed(2) + "%  ·  " + status;
      }
      slider.addEventListener("input",update);
      update();
      note.textContent = t("The midpoint adds 3,939 TPM. RNA abundance alone cannot establish a role in smell.","滑到中点时增加 3,939 TPM。转录本丰度本身不能确认嗅觉功能。");
    } else if (key === "baseline") {
      title.textContent = t("Does the control change the verdict?", "换一组对照，结论还成立吗？");
      prompt.textContent = t("Six genes show 72 joint losses out of 104. Compare this fraction with the highest value in two sets of controls.",
        "这六个基因共丢失 104 次，其中 72 次符合共同丢失的定义。与两种对照中最高的比例比较。");
      choices([t("Random sets","随机选组"),t("Selected for co-loss","按共同丢失筛选")], i => {
        outcome.textContent = (100 * 72 / 104).toFixed(1) + "% " + (i ? "< 92%" : "> 55%");
        note.textContent = i ? t("A selected control can exceed the reported rate. Selection alone could explain the excess.","同样经过筛选的对照可以超过原组。选择偏差可能解释这个差异。") :
          t("The comparison favors the six genes. Was the same selection rule used on both sides?","原组高于随机对照。两组用的是同样的筛选规则吗？");
      });
    } else {
      title.textContent = t("How many independent datasets?", "这是几份独立数据？");
      prompt.textContent = t("MRI phase slopes are 0.67 for ten sleepers and 0.64 for five more from the same study. Count the datasets behind the two estimates.",
        "睡眠 MRI 相位斜率的估计值分别为 0.67 和 0.64。第一组有 10 人，第二组是同一数据集里的另外 5 人。");
      choices([t("Count people","按参与者计数"),t("Count datasets","按数据集计数")], i => {
        outcome.textContent = i ? t("1 dataset","1 份数据集") : t("15 participants","15 名参与者");
        note.textContent = i ? t("Both groups come from one dataset. External replication remains a separate question.","两组来自同一数据集。能否在外部数据中复现，仍需另行检验。") :
          t("The groups have different participants. What do they share?","两组受试者没有重叠。还有哪些条件是两组共有的？");
      });
    }
  }
  for (const row of examples) {
    const b = button(cases[row.guide.exercise], () => exercise(row));
    b.dataset.id = row.id;
    $("exercises").append(b);
  }
  if (examples.length) {
    $("workbench").hidden = false;
    exercise(examples[0]);
  }

  function setURL(id = "") {
    const url = new URL(location.href);
    for (const key of fields) {
      if ($(key).value) url.searchParams.set(key,$(key).value);
      else url.searchParams.delete(key);
    }
    if (page > 1) url.searchParams.set("page",page);
    else url.searchParams.delete("page");
    url.hash = id;
    history.replaceState(null,"",url);
  }
  function card(row) {
    const d = element("details");
    d.id = row.id;
    const summary = element("summary");
    const label = element("span",row[lang],"task-title");
    const attribution = !row.model ? row.source.model :
      row.source.model.split(" / ").some(model => row.model.startsWith(model)) ? row.model :
      row.source.model + " · " + row.model;
    label.append(element("span",attribution + "  /  " + row.subject[lang],"topic-label"));
    if (row.relatedIds.length) {
      const size = row.relatedIds.length + 1;
      label.lastChild.append(t(" · " + size + " related records"," · 同组 " + size + " 条"));
    }
    const extra = row.guide?.exercise ? t("Exercise","交互练习") : row.guide ? t("Guide","导读") : "";
    if (extra) label.lastChild.append("  ·  " + extra);
    if (row.submissions) label.lastChild.append(t(" · Community submission", " · 有社区投稿"));
    const badge = element("span",data.statuses[row.status][lang],"kind");
    badge.dataset.status = row.status;
    summary.append(element("span","#" + row.key,"number"),label,badge);
    const content = element("div","","reading");
    const c = row.source;
    const subtitle = element("p",row[t("zh","en")],"alternate");
    subtitle.lang = t("zh-CN","en");
    content.append(subtitle,element("p",c.publisher + " · " + c.name + " · " + data.fields[c.field][lang] +
      " · " + data.kinds[row.kind][lang] + t(" · Edition "," · 来源版本 ") + c.published +
      t(" · Indexed "," · 收录于 ") + c.accessed,"fine"));
    if (c.method) content.append(element("p",c.method[lang],"fine"));
    content.append(element("p",t("Source · ","原站 · ") + data.statuses[row.status][lang] +
      "　 OpenSciLang · " + data.reviews[row.reviewStatus][lang],"status-line"));
    if (row.review) content.append(link(row.review.date + " · " + row.review[lang] + " ↗",row.review.url));
    if (row.submissions) {
      const note = element("p","","fine");
      const label = t("Read " + englishCount(row.submissions,"submission") + " ↗",
        "查看 " + row.submissions + " 份社区投稿 ↗");
      note.append(link(label, window.OSL.pageURL("community.html#task/" + row.id)),
        t(" · Submissions do not change the review status.", " · 收录投稿不改变项目复核状态。"));
      content.append(note);
    }
    if (row.guide) content.append(element("p",row.guide[lang],"guide"));
    if (row.evidence?.length) {
      const evidence = element("div","","leads");
      evidence.append(element("strong",t("Evidence and related work · check scope","证据与相关资料 · 需核对适用范围")));
      for (const item of row.evidence) evidence.append(link(item[lang] + " ↗",item.url));
      content.append(evidence);
    }
    const links = element("div","","resources");
    links.append(link(t("Read original ↗","查看原文 ↗"),row.url));
    if (window.OSL.review) links.append(window.OSL.review.button(() => ({
      target:window.OSL.trail.conjecture(row), title:row[lang], url:row.url, acceptDraft:true,
      byline:c.name + " · " + c.accessed + "　" + t("Source · ","原站 · ") + data.statuses[row.status][lang] +
        "　OpenSciLang · " + data.reviews[row.reviewStatus][lang]
    })));
    const locator = row.locator || row.guide?.locator;
    if (locator) links.append(element("span",locator,"fine"));
    if (c.url !== row.url) links.append(link(t("Collection ↗","来源目录 ↗"),c.url));
    if (examples.includes(row)) links.append(button(t("Try exercise ↓","进入交互练习 ↓"),() => {
      exercise(row);
      $("workbench").open = true;
      $("exercises").querySelector('[aria-pressed="true"]').focus({preventScroll:true});
      $("workbench").scrollIntoView({block:"center"});
    }));
    const permalink = window.OSL.pageURL("conjectures.html");
    permalink.hash = row.id;
    const direct = element("a",t("Permalink","条目链接"),"jump");
    direct.href = permalink.href;
    links.append(direct);
    if (row.relatedIds.length) {
      const variants = element("div","","leads");
      variants.append(element("strong",t("Compare records in this group","同组记录 · 分别查看证据与复核状态")));
      for (const id of row.relatedIds) {
        const sibling = byId.get(id);
        const a = element("a","#" + sibling.key + " · " + sibling[lang],"jump");
        const url = new URL(permalink);
        url.hash = id;
        a.href = url.href;
        variants.append(a);
      }
      content.append(variants);
    }
    const command = briefCommand(row.id);
    const code = element("code", command);
    const copy = button(t("Copy command","复制命令"),async () => {
      try {
        await navigator.clipboard.writeText(command);
        copy.textContent = t("Copied","已复制");
      } catch {
        const range = document.createRange();
        range.selectNodeContents(code);
        getSelection().removeAllRanges();
        getSelection().addRange(range);
        copy.textContent = t("Selected · copy manually","已选中，请手动复制");
      }
    });
    links.append(code,copy);
    content.append(links);
    d.append(summary,content);
    d.addEventListener("toggle", () => {
      if (!d.isConnected) return;
      if (d.open) {
        if (active && active !== d) active.open = false;
        active = d;
        setURL(d.id);
      } else if (active === d) {
        active = null;
        setURL();
      }
    });
    return d;
  }
  function render(target = "") {
    active = null;
    shown = filterRows(rows, Object.fromEntries(fields.map(k => [k,$(k).value])));
    const raw = shown.length;
    const grouped = $("view").value !== "records";
    if (grouped) shown = groupedRows(shown,target);
    for (const b of $("disciplines").children)
      b.setAttribute("aria-pressed", String(b.dataset.field === $("field").value));
    // Surface one result from each collection ahead of the long source runs.
    const first = new Map();
    for (const row of shown) if (!first.has(row.source.id)) first.set(row.source.id, row);
    shown = [...first.values(), ...shown.filter(row => first.get(row.source.id) !== row)];
    const pages = Math.ceil(shown.length / perPage);
    const index = target ? shown.findIndex(r => r.id === target) : -1;
    if (index >= 0) page = Math.floor(index / perPage) + 1;
    page = Math.max(1, Math.min(page,pages));
    $("page").textContent = page + " / " + pages;
    $("prev").disabled = page === 1;
    $("next").disabled = page >= pages;
    $("page").parentElement.hidden = pages < 2;
    $("count").textContent = grouped
      ? t(englishCount(shown.length, "group") + " · " + englishCount(raw, "record"),
          format(shown.length) + " 组 · " + format(raw) + " 条记录")
      : format(raw) + " / " + format(rows.length);
    $("message").textContent = target && index < 0 ? t("Entry not found in these results.","当前结果中找不到这条猜想。") :
      shown.length ? "" : t("No matches. Try fewer filters.","没有匹配的条目，请减少筛选条件。");
    $("entries").replaceChildren(...shown.slice((page-1)*perPage, page*perPage).map(card));
    if (index >= 0) {
      const row = shown[index];
      active = $(target);
      active.open = true;
      if (examples.includes(row)) exercise(row);
      active.scrollIntoView({block:"start"});
    }
    setURL(index >= 0 ? target : "");
  }
  const params = new URLSearchParams(location.search);
  $("advanced-filters").open = ["collection", "topic", "kind", "mode"].some(k => params.get(k));
  for (const k of fields) {
    $(k).value = params.get(k) || "";
    if ($(k).selectedIndex === -1) $(k).selectedIndex = 0;
    $(k).addEventListener("input", () => { page = 1; render(); });
  }
  $("clear").onclick = () => {
    for (const k of fields) $(k).value = "";
    page = 1;
    render();
    $("q").focus();
  };
  for (const [id,delta] of [["prev",-1],["next",1]]) $(id).onclick = () => {
    page += delta;
    render();
    $("library").scrollIntoView();
  };
  page = parseInt(params.get("page"),10) || 1;
  $("finder").hidden = false;
  window.addEventListener("hashchange", () => {
    if (location.hash !== "#main") render(location.hash.slice(1));
  });
  render(location.hash === "#main" ? "" : location.hash.slice(1));
}

if (typeof module !== "undefined") module.exports = {catalogRows, filterRows, groupedRows, proportion};
else {
  fetch(new URL("conjectures.json",window.OSL.root))
    .then(response => {
      if (!response.ok) throw new Error("Catalog unavailable");
      return response.json();
    }).then(startCatalog).catch(() => {
      document.getElementById("count").textContent = window.OSL.t(
        "Cannot read the catalog. Use the JSON download or serve the project over HTTP.",
        "无法载入目录。可下载 JSON，或通过 HTTP 打开本站。");
    });
}
