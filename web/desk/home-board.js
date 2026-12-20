"use strict";

(() => {
  const { t, zh, root, pageURL } = window.OSL;
  const byId = id => document.getElementById(id);

  const kindLabels = {
    counterexample: t("Counterexamples", "反例"),
    replication: t("Replications", "复现"),
    proposal: t("Proposals", "提案"),
    "negative-result": t("Negative results", "阴性结果")
  };
  const kindSingle = {
    counterexample: t("counterexample", "反例"),
    replication: t("replication", "复现"),
    proposal: t("proposal", "提案"),
    "negative-result": t("negative", "阴性结果")
  };

  const joinBtn = byId("join-copy-btn");
  if (joinBtn) {
    let joinTimer;
    const client = byId("join-client");
    const guide = byId("join-guide");
    const label = joinBtn.querySelector(".join-copy-text");
    const original = label.textContent;
    client.disabled = false;
    joinBtn.parentElement.hidden = false;
    function updateJoin() {
      clearTimeout(joinTimer);
      label.textContent = original;
      guide.href = pageURL(SkillSetup.setupPath(client.value, "site", "figure9"));
      guide.textContent = t("Setup guide →", "接入指南 →");
    }
    client.onchange = updateJoin;
    updateJoin();
    joinBtn.addEventListener("click", async () => {
      const id = client.value;
      const joinCmd = SkillSetup.command(id, "site");
      try {
        await navigator.clipboard.writeText(joinCmd);
        if (id !== client.value) return;
        label.textContent = t("Copied", "已复制");
        guide.textContent = t("First check →", "首次复算 →");
        clearTimeout(joinTimer);
        joinTimer = setTimeout(() => { label.textContent = original; }, 2400);
      } catch {
        if (id !== client.value) return;
        byId("prompt").value = joinCmd;
        byId("manual").showModal();
        byId("prompt").select();
      }
    });
  }

  // Use the same panel state for tabs, native scroll snapping and deep links.
  const expTrack = byId("exp-track");
  const tabButtons = [...document.querySelectorAll("[data-exp-tab]")];
  const expCards = [...document.querySelectorAll("[data-exp-panel]")];
  const prevExpBtn = byId("exp-prev");
  const nextExpBtn = byId("exp-next");
  let activeSlide = 0;

  function setSlideState(idx) {
    activeSlide = Math.max(0, Math.min(expCards.length - 1, idx));
    const activeName = expCards[activeSlide].dataset.expPanel;
    for (const btn of tabButtons) {
      const on = btn.dataset.expTab === activeName;
      btn.setAttribute("aria-selected", String(on));
      btn.tabIndex = on ? 0 : -1;
      byId(btn.getAttribute("aria-controls")).inert = !on;
    }
    if (prevExpBtn) prevExpBtn.disabled = activeSlide <= 0;
    if (nextExpBtn) nextExpBtn.disabled = activeSlide >= expCards.length - 1;
  }

  function scrollToSlide(idx, instant) {
    if (!expTrack || !expCards.length) return;
    const clamped = Math.max(0, Math.min(expCards.length - 1, idx));
    const card = expCards[clamped];
    const padLeft = parseFloat(getComputedStyle(expTrack).paddingLeft) || 0;
    expTrack.scrollTo({
      left: Math.max(0, card.offsetLeft - padLeft),
      behavior: instant || matchMedia("(prefers-reduced-motion: reduce)").matches ? "instant" : "smooth"
    });
    setSlideState(clamped);
  }

  function activateSlideByName(name, instant) {
    const idx = expCards.findIndex(c => c.dataset.expPanel === name);
    if (idx >= 0) scrollToSlide(idx, instant);
  }

  for (const btn of tabButtons) {
    const card = expCards.find(c => c.dataset.expPanel === btn.dataset.expTab);
    btn.id = "tab-" + btn.dataset.expTab;
    btn.setAttribute("aria-controls", card.id);
    card.setAttribute("role", "tabpanel");
    card.setAttribute("aria-labelledby", btn.id);
    btn.addEventListener("click", () => activateSlideByName(btn.dataset.expTab, false));
    btn.addEventListener("keydown", e => {
      const i = tabButtons.indexOf(btn);
      const n = tabButtons.length;
      const keys = {ArrowRight:(i+1)%n, ArrowLeft:(i+n-1)%n, Home:0, End:n-1};
      if (!Object.hasOwn(keys, e.key)) return;
      e.preventDefault();
      scrollToSlide(keys[e.key], false);
      tabButtons[activeSlide].focus({preventScroll:true});
    });
  }
  if (prevExpBtn) prevExpBtn.addEventListener("click", () => scrollToSlide(activeSlide - 1, false));
  if (nextExpBtn) nextExpBtn.addEventListener("click", () => scrollToSlide(activeSlide + 1, false));

  if (expTrack) {
    let scrollTimer;
    expTrack.addEventListener("scroll", () => {
      clearTimeout(scrollTimer);
      scrollTimer = setTimeout(() => {
        const padLeft = parseFloat(getComputedStyle(expTrack).paddingLeft) || 0;
        const cur = expTrack.scrollLeft + padLeft;
        let best = 0;
        let bestDist = Infinity;
        for (let i = 0; i < expCards.length; i++) {
          const d = Math.abs(expCards[i].offsetLeft - cur);
          if (d < bestDist) { bestDist = d; best = i; }
        }
        setSlideState(best);
        if (location.hash === "#exp-heading" || expCards.some(card => "#" + card.id === location.hash)) {
          history.replaceState(null, "", "#" + expCards[best].id);
        }
      }, 80);
    }, { passive: true });
  }

  function syncTabFromHash() {
    const h = location.hash;
    if (h === "#experiment-index" || h === "#follow" || h === "#experiment-heading") {
      byId("experiment-index").open = true;
      byId(h.slice(1)).scrollIntoView({block:"start"});
    }
    if (h === "#rattle") activateSlideByName("rattle", true);
    else if (h === "#table1-audit") activateSlideByName("table1", true);
    else if (h === "#challenges") activateSlideByName("warmups", true);
    else if (h === "#afterglow-section" || h === "#afterglow") activateSlideByName("afterglow", true);
  }
  window.addEventListener("hashchange", syncTabFromHash);
  syncTabFromHash();
  for (const link of document.querySelectorAll('a[href="#rattle"], a[href="#challenges"], a[href="#afterglow-section"], a[href="#table1-audit"]')) {
    link.addEventListener("click", () => {
      const target = link.getAttribute("href");
      if (target === "#rattle") activateSlideByName("rattle", false);
      else if (target === "#table1-audit") activateSlideByName("table1", false);
      else if (target === "#challenges") activateSlideByName("warmups", false);
      else activateSlideByName("afterglow", false);
    });
  }
  setSlideState(activeSlide);

  for (const trigger of document.querySelectorAll('[data-open]')) {
    const dialog = byId(trigger.dataset.open);
    trigger.addEventListener('click', () => dialog.showModal());
    dialog.addEventListener('click', event => {
      if (event.target.closest('a')) dialog.close();
    });
  }

  const feed = byId("cb-feed");
  const title = record => zh ? record.zh : record.en;
  const recordURL = record => pageURL("casebook.html#record=" + record.record);
  function element(tag, content, className) {
    const node = document.createElement(tag);
    node.textContent = content;
    if (className) node.className = className;
    return node;
  }

  function showCasebook(records) {
    records.sort((a, b) => (b.pr || 0) - (a.pr || 0));
    const counts = {counterexample:0, replication:0, proposal:0, "negative-result":0};
    const authors = new Map();
    for (const record of records) {
      counts[record.kind]++;
      if (!record.submitted_by) continue;
      if (!authors.has(record.submitted_by)) authors.set(record.submitted_by, {latest:record, count:0});
      authors.get(record.submitted_by).count++;
    }
    byId("source-total").textContent = new Set(records.map(r => r.source)).size;
    byId("record-total").textContent = records.length;
    byId("counter-total").textContent = counts.counterexample;
    byId("case-stats").hidden = false;
    byId("kind-summary").textContent = Object.entries(counts).map(([kind, n]) => n + " " + kindLabels[kind]).join(" · ");
    feed.replaceChildren();
    for (const record of records.slice(0,4)) {
      const row = element("a", "", "cb-row");
      row.href = recordURL(record);
      const author = record.submitted_by ? "@" + record.submitted_by : t("Initial example", "初始示例");
      const meta = element("span", "", "cb-row-meta");
      meta.append(element("span", kindSingle[record.kind], "cb-kind"),
        element("span", author + " · " + (zh ? record.field : record.area)));
      row.append(element("span", title(record), "cb-q"), meta);
      feed.append(row);
    }
    for (const [name, {latest, count}] of authors) {
      const row = document.createElement("tr");
      const author = element("a", "@" + name);
      author.href = pageURL("casebook.html?terms=" + encodeURIComponent(name));
      const note = element("a", title(latest));
      note.href = recordURL(latest);
      row.insertCell().append(author);
      row.insertCell().append(note);
      row.insertCell().textContent = count;
      byId("contrib-rows").append(row);
    }
    byId("contrib-fallback").hidden = authors.size > 0;
  }

  async function loadCasebook() {
    let records;
    try {
      const response = await fetch(new URL("casebook/records.jsonl", root));
      if (!response.ok) throw new Error("Casebook " + response.status);
      records = (await response.text()).trim().split("\n").map(line => JSON.parse(line));
    } catch {
      byId("case-stats").hidden = true;
      feed.textContent = t("Records unavailable. Open the casebook to try again.", "记录暂时无法加载，请前往案例库查看。");
      return;
    }
    showCasebook(records);
  }
  loadCasebook();
})();
