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
  // Skip to the content without replacing the experiment state in the URL.
  for (const link of document.querySelectorAll('a.skip[href="#main"]')) {
    link.addEventListener("click", event => {
      if (event.defaultPrevented || event.button !== 0 || event.metaKey || event.ctrlKey ||
          event.shiftKey || event.altKey) return;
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
})();
