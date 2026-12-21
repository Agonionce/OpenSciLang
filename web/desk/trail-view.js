// One in-memory review per exact target. Nothing is posted or placed in a URL.
(() => {
  "use strict";
  const {t,lang,trail} = window.OSL;
  if (!trail) return;
  const l = trail.labels(lang);
  const sessions = new Map();
  const text = {
    reading:t("Reading a source","核对原文"), comparison:t("Comparing numbers","比较数值"),
    blocked:t("Missing evidence","缺少证据")
  };
  const errors = {
    target:t("This file belongs to a different item or edition.","文件对应其他条目或版本。"),
    history:t("Keep the existing steps and add a new one. This file would replace or repeat them.",
      "请保留前面的步骤并增加一条新记录。这份文件会覆盖或重复现有内容。"),
    duplicate:t("This check is already in the trail. What new evidence do you have?","已有相同记录。还有什么新依据？"),
    size:t("Use at most 64 steps and 128 KiB.","最多 64 步、128 KiB。"),
    fields:t("Check the review JSON and required fields.","请核对手记 JSON 和必填字段。"),
    file:t("Could not read this file.","无法读取该文件。"),
    unit:t("Use the same unit for all three inputs, up to 32 characters.","三个数须使用同一单位，单位限 32 个字符。")
  };
  function explain(error) {
    if (Object.hasOwn(errors,error.message)) return errors[error.message];
    if (["expected","observed","tolerance"].includes(error.message)) {
      return l[error.message] + t(" needs a decimal with up to 24 whole and 18 fractional digits. Tolerance must be nonnegative.",
        "请填写十进制数，整数最多 24 位、小数最多 18 位。容差不能为负。");
    }
    return errors.fields;
  }

  function save(name, content, type) {
    const url = URL.createObjectURL(new Blob([content],{type:type+";charset=utf-8"}));
    const a = document.createElement("a");
    a.href = url;
    a.download = name;
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 30000);
  }

  function saveHTML(stem, render) {
    let style = "";
    try {
      const sheet = document.querySelector("link[href$='/trail.css'],style[data-trail]").sheet;
      style = Array.from(sheet.cssRules,r => r.cssText).join("\n");
    } catch { /* Local file URLs may disallow stylesheet access. The text still works. */ }
    save(stem + ".html",render(style),"text/html");
  }

  function open(context) {
    const {target,title,byline,initial = []} = context;
    // Keep a blind local reading separate from a published follow-up on the same file.
    const key = context.published ? "published:" + target.id : target.id;
    let log = sessions.get(key) || trail.empty(target);
    const dialog = document.createElement("dialog");
    dialog.className = "tr-book";
    dialog.setAttribute("aria-labelledby","tr-title");
    // Static bilingual labels only. Render user inputs through textContent or trail.timeline.
    dialog.innerHTML = `
      <div class="tr-top">
        <span class="tr-kicker">OpenSciLang　/　${l.heading}</span>
        <button type="button" data-close>${t("Close ×","关闭 ×")}</button>
      </div>
      <div class="tr-body">
        <h2 id="tr-title" tabindex="-1" autofocus></h2>
        <p data-credit></p>
        <p data-detail class="tr-fine"></p>
        <a class="tr-link" data-source target="_blank" rel="noopener noreferrer"></a>
        <div class="tr-overview"></div>
        <div class="tr-controls">
          <button type="button" data-save>${t("Save recap · HTML","保存复盘 · HTML")}</button>
          <button type="button" data-json>${t("Save for handoff · JSON","导出接力 · JSON")}</button>
          <button type="button" data-load>${t("Continue from JSON","导入接力记录")}</button>
          <input type="file" accept=".json,application/json" hidden>
        </div>
        <ol class="tr-line"></ol>
        <div class="tr-next" role="status" tabindex="-1" hidden></div>
        <p class="tr-fine">${t("In memory until you leave. Files include your notes. Review before sharing.",
          "记录只保留在当前页，离开前请导出。文件包含你的笔记，分享前请检查。")}</p>
        <details class="tr-box">
          <summary></summary>
          <form autocomplete="off">
            <div class="tr-options">
              <label>${t("Who did the check?","谁做了这次复核？")}<select name="actor"></select></label>
              <label>${t("What did you do?","做了什么？")}<select name="kind"></select></label>
            </div>
            <button type="button" data-draft hidden>${t("Import a contribution for this item","导入这条猜想的投稿 JSON")}</button>
            <label>${t("What did you find or fail to find?","你发现了什么，或没能查到什么？")}
              <textarea name="finding" rows="2" required></textarea></label>
            <div class="tr-options tr-numbers" hidden></div>
            <label>${t("Where did you look? Cite a page, figure or calculation.","你查了哪里？写下页码、图号或计算过程。")}
              <textarea name="evidence" rows="2" required></textarea></label>
            <label>${t("What is still open for the next reader?","下一位还需要核对什么？")}
              <textarea name="remaining" rows="2" required></textarea></label>
            <div class="tr-controls"><button type="submit">${t("Add to my trail →","加入手记 →")}</button></div>
          </form>
        </details>
        <p role="alert"></p>
        <p class="tr-fine">${l.local} · ${l.scope}</p>
      </div>`;
    const $ = selector => dialog.querySelector(selector);
    const form = $("form"), file = $('input[type="file"]');
    const {actor,kind} = form.elements;
    const alert = $("[role=alert]");
    function warn(error) {
      alert.textContent = explain(error);
      alert.scrollIntoView({block:"center"});
    }
    $("h2").textContent = title;
    $("[data-credit]").textContent = byline;
    $("[data-detail]").textContent = context.description || target.id;
    $("[data-source]").href = context.url;
    $("[data-source]").textContent = t("See source ↗","查看来源 ↗");
    for (const k of trail.actors) actor.add(new Option(l[k], k));
    for (const k of trail.kinds) kind.add(new Option(text[k], k));
    const numbers = $(".tr-numbers");
    for (const name of ["expected","observed","tolerance","unit"]) {
      const label = document.createElement("label");
      label.textContent = l[name] || t("Shared unit","共同单位");
      const input = document.createElement("input");
      input.name = name;
      input.required = true;
      label.append(input);
      numbers.append(label);
    }
    function selectKind() {
      numbers.hidden = kind.value !== "comparison";
      for (const input of numbers.querySelectorAll("input")) input.disabled = numbers.hidden;
    }
    kind.onchange = selectKind;
    selectKind();

    function show(next, focus) {
      const last = trail.check(next,target).at(-1);
      log = next;
      sessions.set(key,log);
      alert.textContent = "";
      $(".tr-overview").innerHTML = trail.overview(log,lang);
      $(".tr-line").innerHTML = trail.timeline(log,lang);
      const panel = $(".tr-next");
      panel.hidden = $("[data-save]").hidden = !last;
      $("summary").textContent = last ? t("Add another check","接着复核") : t("Start a local review","写下第一条复核记录");
      $("details").open = !last;
      if (!last) return;
      const heading = document.createElement("strong"), question = document.createElement("p");
      heading.textContent = l.nextTitle + " · " + l[last.outcome];
      question.textContent = log.steps.at(-1).remaining;
      panel.replaceChildren(heading,trail.advice(context,last,lang),question);
      if (focus) {
        panel.focus({preventScroll:true});
        panel.scrollIntoView({block:"center"});
      }
    }
    form.onsubmit = event => {
      event.preventDefault();
      const {expected,observed,tolerance,unit,...step} = Object.fromEntries(new FormData(form));
      if (step.kind === "comparison") step.values = {expected,observed,tolerance,unit};
      try {
        show(trail.append(log,step),true);
        form.reset();
        selectKind();
      } catch (error) { warn(error); }
    };
    const stem = target.id.replaceAll("/","-") + "-trail";
    $("[data-json]").onclick = () => save(stem + ".json",JSON.stringify(log),"application/json");
    $("[data-save]").onclick = () => saveHTML(stem, style => trail.report(log,context,lang,style));
    let asDraft = false;
    $("[data-load]").onclick = () => { asDraft = false; file.click(); };
    if (context.acceptDraft) {
      $("[data-draft]").hidden = false;
      $("[data-draft]").onclick = () => { asDraft = true; file.click(); };
    }
    file.onchange = async () => {
      const item = file.files[0];
      if (!item) return;
      file.value = "";
      try {
        if (item.size > trail.limit) throw new Error("size");
        const source = asDraft, who = actor.value;
        const data = new TextDecoder("utf-8",{fatal:true}).decode(await item.arrayBuffer());
        if (!dialog.open) return;
        const next = source ? trail.append(log,trail.fromDraft(trail.decode(data),target,who))
          : trail.extend(log,data);
        show(next,true);
      } catch (error) { warn(error); }
    };
    $("[data-close]").onclick = () => dialog.close();
    dialog.addEventListener("close", () => dialog.remove(), {once:true});
    document.body.append(dialog);
    try { show(trail.resume(log,initial),false); }
    catch (error) { show(log,false); alert.textContent = explain(error); }
    dialog.showModal();
  }
  function button(context, label = t("Start a review →","复盘与接力 →")) {
    const b = document.createElement("button");
    b.type = "button";
    b.className = "tr-open";
    b.textContent = label;
    b.onclick = () => open(context());
    return b;
  }
  window.OSL.review = {open,button,saveHTML,forget:id => sessions.delete(id)};
})();
