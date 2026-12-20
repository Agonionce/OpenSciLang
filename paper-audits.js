(() => {
  "use strict";
  const {lang, t} = window.OSL;
  const get = id => document.getElementById(id);
  const prompts = JSON.parse(get("plain-tasks").textContent);
  const rows = [...document.querySelectorAll("[data-audit]")];
  let current;

  function show(row) {
    current = row;
    const id = row.dataset.audit;
    for (const option of rows) {
      option.classList.toggle("active", option === row);
      const link = option.querySelector(".pick-paper");
      if (option === row) link.setAttribute("aria-current", "true");
      else link.removeAttribute("aria-current");
    }
    get("position").textContent = t("PAPER " + id + " / 09", "第 " + id + " 篇 / 共 09 篇");
    get("chosen-title").textContent = row.querySelector(".pick-paper span:last-child").textContent;
    get("chosen-source").textContent = row.querySelector(".citation").textContent;
    get("review-choice").href = row.querySelector(".review-link").href;
    get("plain").value = prompts[id][lang];
    get("plugin-request").value = t(
      "Use the OpenSciLang plugin’s paper-referee skill to audit paper " + id +
        " from its nine-paper set. Follow the bundled English prompt and read only the cited edition. If you cannot access it, say so. Keep your first answer for review.",
      "请用 OpenSciLang 插件的 paper-referee 技能独立审读九篇题单中的第 " + id +
        " 篇。按插件内的中文题面，只读指定版本的论文。若无法访问，请说明限制。保留首答供复核。"
    );
    get("plugin-status").textContent = "";
    get("plugin-task").open = false;
    get("copy-status").textContent = "";
    get("preview-task").open = false;
    get("selected").hidden = false;
    const toggle = new URL(get("language").href);
    toggle.hash = location.hash;
    get("language").href = toggle;
  }

  function load() {
    show(rows.find(row => "#choose-"+row.dataset.audit === location.hash) || rows[0]);
  }
  function choose(row) {
    const url = new URL(location.href);
    url.hash = "choose-" + row.dataset.audit;
    if (location.href !== url.href) history.pushState(null, "", url);
    show(row);
    get("copy-task").focus({preventScroll:true});
    get("selected").scrollIntoView({block:"nearest"});
  }
  for (const row of rows) {
    row.querySelector(".pick-paper").href = "#choose-" + row.dataset.audit;
    row.querySelector(".pick-paper").onclick = event => {
      if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
      event.preventDefault();
      choose(row);
    };
  }
  get("another").onclick = () => {
    const others = rows.filter(row => row !== current);
    choose(others[Math.floor(Math.random()*others.length)]);
  };
  get("copy-task").onclick = async () => {
    const row = current;
    get("plugin-status").textContent = "";
    try {
      await navigator.clipboard.writeText(prompts[row.dataset.audit][lang]);
      if (current === row) get("copy-status").textContent = t("Prompt copied. Start a fresh chat.", "已复制题面，请新开一个对话。");
    } catch {
      if (current !== row) return;
      get("preview-task").open = true;
      get("copy-status").textContent = t("Copy the selected prompt below.", "请手动复制下方选中的题面。");
      get("plain").focus();
      get("plain").select();
    }
  };
  get("preview-task").ontoggle = () => {
    if (!get("preview-task").open) get("copy-status").textContent = "";
  };
  get("copy-plugin").onclick = async () => {
    const row = current;
    get("copy-status").textContent = "";
    const request = get("plugin-request");
    try {
      await navigator.clipboard.writeText(request.value);
      if (current === row) get("plugin-status").textContent = t("Request copied.", "已复制插件指令。");
    } catch {
      if (current !== row) return;
      request.focus();
      request.select();
      get("plugin-status").textContent = t("Copy the selected request.", "请手动复制选中的指令。");
    }
  };
  window.addEventListener("hashchange",load);
  load();
})();
