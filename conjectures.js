"use strict";

function catalogRows(data) {
  if (data.schema !== 1) throw new Error("Unknown catalog format");
  const ids = new Set();
  return data.collections.flatMap(source => {
    const origin = new URL(source.url);
    if (origin.protocol !== "https:" || origin.username || origin.password) throw new Error("Invalid catalog URL");
    return source.entries.map(entry => {
      const id = source.id + "-" + entry.key;
      const url = new URL(entry.url);
      if (url.origin !== origin.origin || url.protocol !== "https:" || url.username || url.password ||
          ids.has(id) || !/^[a-z0-9][a-z0-9_-]{0,79}$/.test(id)) throw new Error("Invalid reference");
      ids.add(id);
      const topic = data.topics[entry.topic], field = data.fields[source.field];
      const terms = [id, source.name, source.publisher, source.model, entry.url, entry.en, entry.zh,
        topic.en, topic.zh, field.en, field.zh, entry.guide?.en, entry.guide?.zh];
      return {...entry, id, source, subject:topic, search:terms.join(" ").normalize("NFKC").toLowerCase()};
    });
  });
}

function filterRows(rows, {q = "", collection, field, topic, mode}) {
  const search = q.normalize("NFKC").toLowerCase().trim();
  const words = search.split(/\s+/);
  return rows.filter(row => {
    if (collection && collection !== row.source.id || field && field !== row.source.field ||
        topic && topic !== row.topic) return false;
    if (mode === "guide" && !row.guide || mode === "exercise" && !row.guide?.exercise ||
        mode === "report" && !row.sourceReport) return false;
    if (/^#?\d+$/.test(search)) return row.key === search.replace("#", "");
    return words.every(w => row.search.includes(w));
  });
}

function proportion(extra) {
  return 100 * 4080 / (4080 + 141 + extra);
}

function startCatalog(data) {
  const {lang, t, locale} = window.OSL;
  const $ = id => document.getElementById(id);
  const rows = catalogRows(data);
  const fields = ["q", "collection", "field", "topic", "mode"];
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
  const n = format(rows.length);
  $("scope").textContent = t(n + " entries in English and Chinese. ", "中英文收录 " + n + " 条猜想。");
  for (const c of data.collections) {
    $("scope").append(link(c.name + " · " + data.fields[c.field][lang] + " ↗", c.url), " ");
    $("collection").add(new Option(c.name, c.id));
  }
  $("collection").hidden = data.collections.length === 1;
  for (const [id, list] of [["field",data.fields],["topic",data.topics]]) {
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
    label.append(element("span",row.source.model + "  /  " + row.subject[lang],"topic-label"));
    const kind = row.guide?.exercise ? t("Exercise","交互练习") : row.guide ? t("Reading guide","精选导读") : "";
    summary.append(element("span","#" + row.key,"number"),label,element("span",kind,"kind"));
    const content = element("div","","reading");
    const c = row.source;
    const report = {support:t("experimental support","有实验支持"), against:t("contrary evidence","有相反证据"),
      inconclusive:t("inconclusive","结果未定")}[row.sourceReport];
    const subtitle = element("p",row[t("zh","en")],"alternate");
    subtitle.lang = t("zh-CN","en");
    content.append(subtitle,element("p",c.publisher + " · " + c.name + " · " + data.fields[c.field][lang] +
      t(" · Published "," · 发布于 ") + c.published + t(" · Indexed "," · 收录于 ") + c.accessed,"fine"));
    content.append(element("p",(report ? t("Publisher reports ","原站标注") + report + " · " : "") +
      t("OpenSciLang review pending","OpenSciLang 待独立复核"),"status-line"));
    if (row.guide) content.append(element("p",row.guide.locator + "　" + row.guide[lang],"guide"));
    const links = element("div","","resources");
    links.append(link(t("Read original ↗","查看原文 ↗"),row.url));
    if (examples.includes(row)) links.append(button(t("Try exercise ↑","进入交互练习 ↑"),() => {
      exercise(row);
      $("exercises").querySelector('[aria-pressed="true"]').focus({preventScroll:true});
      $("workbench").scrollIntoView({block:"center"});
    }));
    const permalink = new URL(location.href);
    permalink.search = "";
    if (!window.OSL.zh) permalink.searchParams.set("lang","en");
    permalink.hash = row.id;
    const direct = element("a",t("Permalink","条目链接"),"jump");
    direct.href = permalink.href;
    links.append(direct);
    const command = "python swarm.py brief " + row.id;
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
    const pages = Math.ceil(shown.length / perPage);
    const index = target ? shown.findIndex(r => r.id === target) : -1;
    if (index >= 0) page = Math.floor(index / perPage) + 1;
    page = Math.max(1, Math.min(page,pages));
    $("page").textContent = page + " / " + pages;
    $("prev").disabled = page === 1;
    $("next").disabled = page >= pages;
    $("page").parentElement.hidden = pages < 2;
    $("count").textContent = format(shown.length) + " / " + n;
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

if (typeof module !== "undefined") module.exports = {catalogRows, filterRows, proportion};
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
