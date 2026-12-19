// EN is the static fallback. Explicit links override a saved preference or browser locale.
(() => {
  const url = new URL(location.href);
  let preferred;
  try { preferred = localStorage.getItem("osl-language"); } catch { /* Optional. */ }
  const requested = url.searchParams.get("lang");
  const lang = ["zh","en"].includes(requested) ? requested :
    preferred || (navigator.language.toLowerCase().startsWith("zh") ? "zh" : "en");
  const zh = lang === "zh";
  const t = (en, cn) => zh ? cn : en;
  document.documentElement.lang = t("en","zh-CN");
  window.OSL = {lang, zh, t, locale: document.documentElement.lang};
  if (zh) {
    for (const node of document.querySelectorAll("[data-zh]")) node.textContent = node.dataset.zh;
    for (const attr of ["aria-label", "placeholder", "title", "alt", "content"]) {
      for (const node of document.querySelectorAll("[data-zh-" + attr + "]")) {
        node.setAttribute(attr, node.getAttribute("data-zh-" + attr));
      }
    }
  }
  for (const link of document.querySelectorAll('a[href^="./"]')) {
    const target = new URL(link.href);
    if (!target.pathname.endsWith("/") && !target.pathname.endsWith(".html")) continue;
    target.searchParams.set("lang",lang);
    link.href = target;
  }
  const toggle = document.getElementById("language");
  toggle.textContent = t("中文", "English");
  toggle.lang = t("zh-CN","en");
  toggle.addEventListener("click", () => {
    const next = t("zh","en");
    const destination = new URL(location.href);
    destination.searchParams.set("lang",next);
    try { localStorage.setItem("osl-language",next); } catch { /* The URL works without storage. */ }
    // Restore form values and the reading position only on a language switch.
    const inputs = [...document.querySelectorAll("input[id],select[id]")].map(el => [el.id, el.value]);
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
        if (input && !input.closest("#library")) input.value = value;
      }
      window.addEventListener("load", () => {
        if (!location.hash) scrollTo({top:state.y, behavior:"instant"});
      });
    }
  } catch { /* Optional. */ }
})();
