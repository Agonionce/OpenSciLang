(() => {
  "use strict";
  const {t, pageURL, lang} = window.OSL;
  const el = id => document.getElementById(id);
  const lab = el("bench");
  const embedded = lab && new URL(location.href).searchParams.get("embed") === "1";
  const choices = el("glow-choices"), result = el("glow-outcome");
  choices.hidden = false;
  for (const button of choices.children) {
    button.addEventListener("click", () => {
      choices.hidden = true;
      result.hidden = false;
      const feedback = button.value === "yes" ?
        t("Look at these two samples.", "还有另一组样本。") :
        t("Right.", "答对了。");
      el("glow-feedback").textContent = feedback + t(
        " Two mixtures match all four readings, then give 17 and 18.",
        "两组样本的前四次读数完全一致，第五次分别为 17 和 18。");
      result.focus({preventScroll:true});
    });
  }
  el("glow-again").addEventListener("click", () => {
    choices.hidden = false;
    result.hidden = true;
    choices.firstElementChild.focus({preventScroll:true});
  });
  if (!lab) return;
  if (embedded) {
    document.body.classList.add("glow-embed");
    el("glow-next").target = "_blank";
    el("glow-next").rel = "noopener";
    el("glow-full").hidden = false;
    return;
  }
  const {sample, check} = window.Afterglow;
  const slider = el("retention"), vanish = el("vanish");
  slider.min = vanish.checked ? "0" : "1";
  const fixed = sample(64).readings;

  function row(table, values) {
    const tr = table.insertRow();
    values.forEach((value, i) => {
      const cell = document.createElement(i ? "td" : "th");
      if (!i) cell.scope = "row";
      cell.textContent = String(value);
      tr.append(cell);
    });
  }
  function show(v) {
    return v.d === 1n ? String(v) : String(v) + " ≈ " + Number(v).toFixed(4);
  }
  function draw() {
    const {components, readings} = sample(Number(slider.value), vanish.checked);
    el("factor").textContent = String(components[0].q);
    slider.setAttribute("aria-valuetext", String(components[0].q));
    slider.style.setProperty("--position", 100*(slider.value-slider.min)/(slider.max-slider.min) + "%");
    const rows = el("glow-rows"), weights = el("glow-weights");
    rows.replaceChildren();
    weights.replaceChildren();
    readings.forEach((value,i) => row(rows, [i, fixed[i], show(value)]));
    components.forEach(({q,weight}) => row(weights, [q, weight]));
    el("glow-diff").textContent = readings[4].minus(fixed[4]).n === 0n ?
      t("The samples now coincide. Move s to separate them.", "两组样本现在相同。调节 s 让它们分开。") :
      t("Same first four. Difference at 4 s is ", "前四次一致。第 4 秒相差 ") + show(readings[4].minus(fixed[4]));
  }
  slider.addEventListener("input", draw);
  vanish.addEventListener("change", () => {
    slider.min = vanish.checked ? "0" : "1";
    slider.value = slider.min;
    draw();
  });
  el("match-a").addEventListener("click", () => { slider.value = slider.max; draw(); });
  lab.hidden = false;
  draw();

  const form = el("glow-check");
  const feedback = {
    syntax:t("Use an interval with integer or fractional endpoints.", "请用整数或分数填写区间。"),
    bounds:t("Check the bounds.", "请复核上下界。"),
    ends:t("Check which endpoints occur.", "请复核端点能否达到。"),
    match:t("Interval matches. Review the proof separately.", "区间正确。仍需另行评阅证明。")
  };
  form.hidden = false;
  form.addEventListener("input", () => { el("glow-score").textContent = ""; });
  form.addEventListener("submit", event => {
    event.preventDefault();
    el("glow-score").textContent = "A · " + feedback[check(el("set-a").value, false)] +
      "\nB · " + feedback[check(el("set-b").value, true)];
  });

  function reveal() {
    const id = location.hash.slice(1);
    if (id !== "proof" && id !== "bench") return;
    el(id).open = true;
    el(id).scrollIntoView({behavior:"instant"});
  }
  el("glow-next").href = "#bench";
  el("glow-next").addEventListener("click", () => { lab.open = true; });
  window.addEventListener("hashchange", reveal);
  reveal();

  // Share the clean question, never the reader's answer, scroll or slider.
  const url = pageURL("afterglow.html");
  const embedURL = new URL(url);
  embedURL.searchParams.set("embed","1");
  const image = new URL("art/social/afterglow-" + lang + ".png", window.OSL.root);
  const title = el("glow-question").textContent;
  const snippets = {
    url:url.href,
    prompt:[...el("glow-prompt").children].map(p => p.textContent).join("\n\n"),
    md:"[![" + title + "](" + image.href + ")](" + url.href + ")",
    embed:'<iframe title="' + title + '" src="' + embedURL.href.replaceAll("&","&amp;") +
      '" width="100%" height="620" loading="lazy" style="border:0"></iframe>'
  };
  let timer;
  el("glow-copy").hidden = false;
  el("glow-share").hidden = false;
  for (const button of document.querySelectorAll("[data-copy]")) {
    button.addEventListener("click", async () => {
      const value = snippets[button.dataset.copy];
      try {
        await navigator.clipboard.writeText(value);
        const status = el("glow-message");
        status.hidden = false;
        status.textContent = button.textContent + t(" · Copied", " · 已复制");
        clearTimeout(timer);
        timer = setTimeout(() => { status.hidden = true; }, 2500);
      } catch {
        el("glow-text").value = value;
        el("glow-manual").showModal();
        el("glow-text").select();
      }
    });
  }
})();
