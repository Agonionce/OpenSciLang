// Static Chinese pages live in zh/. The original ?lang= links remain usable.
(() => {
  const url = new URL(location.href);
  const chinesePage = document.documentElement.lang === "zh-CN";
  const root = new URL(chinesePage ? "../" : "./", url);
  let preferred;
  try { preferred = localStorage.getItem("osl-language"); } catch { /* Optional. */ }
  const requested = url.searchParams.get("lang");
  const valid = s => s === "en" || s === "zh";
  const lang = chinesePage ? "zh" : valid(requested) ? requested :
    valid(preferred) ? preferred : (navigator.language.toLowerCase().startsWith("zh") ? "zh" : "en");
  const zh = lang === "zh";
  const t = (en, cn) => zh ? cn : en;
  const englishCount = (n, one, many = one + "s") =>
    n.toLocaleString("en-US") + " " + (n === 1 || n === 1n ? one : many);
  document.documentElement.lang = t("en","zh-CN");
  function pageURL(file, language = lang) {
    const destination = new URL(file, language === "zh" ? new URL("zh/", root) : root);
    if (language === "en") destination.searchParams.set("lang", "en");
    return destination;
  }
  const briefCommand = id => "python swarm.py brief " + id + t(" --lang en", "");
  window.OSL = {lang, zh, t, englishCount, root, pageURL, briefCommand, locale: document.documentElement.lang};
  if (zh && !chinesePage) {
    const atom = document.querySelector('link[type="application/atom+xml"]');
    if (atom) {
      atom.href = new URL("zh/feed.xml", atom.href);
      atom.title = "OpenSciLang 科学实验";
    }
    const links = "a[data-paper-run][data-zh-href], a[data-lesson][data-zh-href], a.repo[data-zh-href], a[data-agent-guide][data-zh-href]";
    for (const link of document.querySelectorAll(links)) {
      link.href = link.dataset.zhHref;
    }
    for (const node of document.querySelectorAll("[data-zh]")) node.textContent = node.dataset.zh;
    for (const attr of ["aria-label", "placeholder", "title", "alt", "content"]) {
      for (const node of document.querySelectorAll("[data-zh-" + attr + "]")) {
        node.setAttribute(attr, node.getAttribute("data-zh-" + attr));
      }
    }
  }
  for (const link of document.querySelectorAll('a[href^="./"]')) {
    if (link.id === "language") continue;
    const target = new URL(link.href);
    if (!target.pathname.endsWith("/") && !target.pathname.endsWith(".html")) continue;
    link.href = pageURL(link.getAttribute("href"));
  }
  const plainClick = event => !(event.defaultPrevented || event.button !== 0 ||
    event.metaKey || event.ctrlKey || event.shiftKey || event.altKey);
  // Skip to the content without replacing the experiment state in the URL.
  for (const link of document.querySelectorAll('a.skip[href="#main"]')) {
    link.addEventListener("click", event => {
      if (!plainClick(event)) return;
      const main = document.getElementById("main");
      if (!main) return;
      event.preventDefault();
      if (!main.hasAttribute("tabindex")) {
        main.setAttribute("tabindex", "-1");
        main.addEventListener("blur", () => {
          if (main.getAttribute("tabindex") === "-1") main.removeAttribute("tabindex");
        }, {once:true});
      }
      main.focus({preventScroll:true});
      main.scrollIntoView();
    });
  }
  const toggle = document.getElementById("language");
  toggle.textContent = t("中文", "English");
  toggle.lang = t("zh-CN","en");
  const next = t("zh","en");
  function switchedURL() {
    const current = new URL(location.href);
    current.searchParams.delete("lang");
    const name = current.pathname.split("/").pop();
    return pageURL((name || "./") + current.search + current.hash, next);
  }
  toggle.href = switchedURL();
  toggle.addEventListener("click", event => {
    if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    const destination = switchedURL();
    try { localStorage.setItem("osl-language",next); } catch { /* The URL works without storage. */ }
    // Restore form values and the reading position only on a language switch.
    // File names and local bibliography searches stay on the current page.
    const inputs = [...document.querySelectorAll("input[id],select[id]")]
      .filter(el => el.type !== "file" && !el.closest("#ris")).map(el =>
      [el.id, el.type === "checkbox" ? el.checked : el.value]);
    try {
      sessionStorage.setItem("osl-switch", JSON.stringify({href:destination.href, y:scrollY, inputs}));
    } catch { /* Optional. */ }
    location.replace(destination.href);
  });
  try {
    const state = JSON.parse(sessionStorage.getItem("osl-switch"));
    if (state?.href === location.href) {
      sessionStorage.removeItem("osl-switch");
      for (const [id,value] of state.inputs) {
        const input = document.getElementById(id);
        if (!input || input.type === "file" || input.closest("#library,#ris")) continue;
        if (input.type === "checkbox") input.checked = value === true;
        else input.value = value;
      }
      window.addEventListener("load", () => {
        if (!location.hash) scrollTo({top:state.y, behavior:"instant"});
      });
    }
  } catch { /* Optional. */ }

  // Keep the static links as a no-JavaScript navigation, then present one
  // consistent set of routes on every page when scripting is available.
  const nav = document.querySelectorAll(".masthead nav")[0];
  if (nav) {
    const stylesheet = document.createElement("link");
    stylesheet.rel = "stylesheet";
    stylesheet.href = new URL("web/shared/nav.css", root);
    document.head.append(stylesheet);

    const groups = [
      [t("Explore", "实验室"), [
        ["./#experiments", t("Featured experiments", "精选实验")],
        ["./#experiment-index", t("All experiments", "全部实验")],
        ["community.html", t("Community experiments", "社区实验")],
        ["challenges.html", t("Try the challenges", "亲自挑战")],
        ["agent.html", t("Test your agent", "测试 Agent")],
        ["research.html", t("L1–L5 challenges", "L1–L5 研究挑战")],
        ["replay.html", t("Answers & blind review", "回答与盲评")],
        ["afterglow.html", t("Afterglow", "余辉实验")],
        ["domains.html", t("Velocity limits", "速度合成")],
        ["x024.html", t("X024 mapping", "X024 参数分配")],
        ["one-degree.html", t("One-degree heat test", "一度升温实验")],
        ["rods.html", t("Two rods", "双圆杆实验")]
      ]],
      [t("Research", "研究"), [
        ["casebook.html", t("Casebook", "科学复核案例")],
        ["conjectures.html", t("Conjectures", "科学猜想")],
        ["metrics.html", t("Paper audit", "论文复算")],
        ["classification-report.html", t("Classification report tool", "分类报告工具")],
        ["paper-audits.html", t("Paper audits", "论文审计")],
        ["paper.html", t("Read a paper", "阅读论文")],
        ["paper.html#daily", t("Compare two agents", "对照两个 Agent")],
        ["./#notes", t("Featured research", "精选研究")],
        ["featured.html#sources", t("Primary sources", "原始文献")],
        ["./#principle-title", t("Scope of verification", "核验边界")]
      ]],
      [t("Contribute", "参与"), [
        ["first.html", t("First contribution", "首次贡献")],
        ["./#tasks", t("Featured desk", "精选认领台")],
        ["featured.html", t("All featured tasks", "全部精选任务")],
        ["explorer.html", t("Candidate task atlas", "候选任务库")],
        ["https://github.com/Ephemeral6/OpenSciLang/blob/main/AGENTS.md", t("Agent protocol ↗", "Agent 协议 ↗")]
      ]]
    ];
    // Keep page-specific routes that the common navigation does not cover.
    const existing = [...nav.querySelectorAll("a[href]")];
    const destinations = new Set(groups.flatMap(([, links]) => links.map(([href]) =>
      (href.startsWith("https://") ? new URL(href) : pageURL(href)).href)));
    const additional = existing.filter(a => !destinations.has(a.href));
    nav.classList.add("site-navigation");
    nav.setAttribute("aria-label", t("Main navigation", "网站导航"));
    nav.replaceChildren();
    const menus = groups.map(([label, links]) => {
      const details = document.createElement("details");
      details.className = "nav-group";
      const summary = document.createElement("summary");
      summary.textContent = label;
      details.append(summary);
      const list = document.createElement("ul");
      list.className = "nav-menu";
      for (const [href, text] of links) {
        const li = document.createElement("li");
        const a = document.createElement("a");
        a.href = href.startsWith("https://") ? href : pageURL(href);
        // Keep the in-memory replies when opening the comparison from a bare paper URL.
        if (href === "paper.html#daily" && a.pathname === location.pathname) a.href = "#daily";
        a.textContent = text;
        if (!a.hash && a.pathname === location.pathname) a.setAttribute("aria-current", "page");
        if (href.startsWith("https://")) {
          a.target = "_blank";
          a.rel = "noopener noreferrer";
        }
        li.append(a);
        list.append(li);
      }
      details.append(list);
      nav.append(details);
      return details;
    });
    if (additional.length) {
      const list = menus[1].querySelector("ul");
      for (const a of additional) {
        const li = document.createElement("li");
        li.append(a);
        list.append(li);
      }
    }
    function closeMenus(except) {
      for (const menu of menus) if (menu !== except) menu.open = false;
    }
    for (const menu of menus) {
      menu.addEventListener("toggle", () => { if (menu.open) closeMenus(menu); });
    }
    nav.addEventListener("click", event => {
      if (event.target.closest("a")) closeMenus();
    });
    document.addEventListener("click", event => {
      if (!nav.contains(event.target)) closeMenus();
    });
    nav.addEventListener("keydown", event => {
      if (event.key !== "Escape") return;
      const open = menus.find(menu => menu.open);
      if (open) {
        event.preventDefault();
        open.open = false;
        open.querySelector("summary").focus();
      }
    });
  }
  const footer = document.querySelectorAll("body:not(.home-page) footer")[0];
  if (footer) {
    const github = "https://github.com/Ephemeral6/OpenSciLang";
    const related = document.createElement("div");
    related.className = "wrap page-related";
    for (const a of footer.querySelectorAll("a")) {
      if (a.textContent.trim() === "OpenSciLang" || a.href === github ||
          a.hash === "#top" ||
          a.href === pageURL("featured.html#sources").href) continue;
      related.append(a);
    }
    const row = document.createElement("div");
    row.className = "wrap";
    row.append(document.querySelector(".masthead .brand").cloneNode(true));
    for (const [href, label] of [
      [pageURL("featured.html#sources"), t("Sources", "原始文献")],
      [github + "/blob/main/AGENTS.md", t("Protocol", "协作协议")],
      [github, "GitHub"],
      ["#top", t("Back to top ↑", "回到顶部 ↑")]
    ]) {
      const a = document.createElement("a");
      a.href = href;
      a.textContent = label;
      // Like the skip link, keep the experiment state in the URL.
      if (href === "#top") a.addEventListener("click", event => {
        if (!plainClick(event)) return;
        event.preventDefault();
        document.querySelector(".masthead .brand").focus({preventScroll:true});
        window.scrollTo({top:0});
      });
      row.append(a);
    }
    footer.className = "page-footer";
    footer.replaceChildren();
    if (related.childElementCount) footer.append(related);
    footer.append(row);
    if (footer.closest("main")) footer.closest("main").after(footer);
  }
})();
