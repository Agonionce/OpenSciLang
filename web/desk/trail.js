// A portable review log. Only observations cross the boundary. Always recompute feedback.
(function (root, build) {
  "use strict";
  const api = build();
  if (typeof module !== "undefined") module.exports = api;
  else root.OSL.trail = api;
})(globalThis, function () {
  "use strict";
  const format = "openscilang-trail/1";
  const limit = 128 * 1024;
  const actors = ["person", "agent", "team"];
  const kinds = ["reading", "comparison", "blocked"];
  const noteID = /^note\/[a-z0-9][a-z0-9_-]{0,79}\/[a-z0-9][a-z0-9-]{0,63}$/;

  function requireField(ok, field) {
    if (!ok) throw new Error(field);
  }
  function fields(value, keys) {
    requireField(value && typeof value === "object" && !Array.isArray(value) &&
      Object.keys(value).length === keys.length && keys.every(k => Object.hasOwn(value, k)), "fields");
  }
  function literal(value, field) {
    requireField(typeof value === "string" && value.trim().length > 0 && !value.includes("\0"), field);
    return value.trim();
  }

  // Keep decimal lexemes. A binary float could flip a decision at the boundary.
  function compare(values) {
    fields(values, ["expected", "observed", "tolerance", "unit"]);
    const unit = literal(values.unit, "unit");
    requireField(unit.length <= 32 && !/[\r\n]/.test(unit), "unit");
    const decimals = ["expected", "observed", "tolerance"].map(k => {
      const s = literal(values[k], k);
      requireField(/^[+-]?\d{1,24}(?:\.\d{1,18})?$/.test(s), k);
      return s;
    });
    const places = Math.max(...decimals.map(s => (s.split(".")[1] || "").length));
    const [expected, observed, tolerance] = decimals.map(s => {
      const [whole, part = ""] = s.split(".");
      return BigInt(whole + part.padEnd(places, "0"));
    });
    requireField(tolerance >= 0n, "tolerance");
    const delta = observed >= expected ? observed - expected : expected - observed;
    const digits = delta.toString().padStart(places + 1, "0");
    const difference = places ? digits.slice(0,-places) + "." + digits.slice(-places) : digits;
    return {difference, outcome:delta > tolerance ? "outside" : "within"};
  }

  // Unrelated changes to the community index must not invalidate a handoff.
  function submission(id, digest) {
    requireField(typeof id === "string" && noteID.test(id) &&
      typeof digest === "string" && /^[a-f0-9]{64}$/.test(digest), "target");
    return {id, version:"sha256:" + digest};
  }

  function conjecture(row) {
    return {id:row.id, version:[row.source.accessed, row.url, row.locator || row.guide?.locator || "",
      row.status, row.reviewStatus, row.review?.date || ""].join("|")};
  }

  function empty(target) {
    return {format, target, steps:[]};
  }

  // The target is supplied by the page or the caller. Never follow a link from a file.
  function check(log, target) {
    fields(log, ["format","target","steps"]);
    fields(log.target, ["id","version"]);
    requireField(log.format === format && log.target.id === target.id &&
      log.target.version === target.version, "target");
    requireField(Array.isArray(log.steps) && log.steps.length <= 64 &&
      new TextEncoder().encode(JSON.stringify(log) + "\n").length <= limit, "size");
    const seen = new Set();
    return log.steps.map(step => {
      const keys = ["actor","kind","finding","evidence","remaining"];
      if (step?.kind === "comparison") keys.push("values");
      fields(step, keys);
      requireField(actors.includes(step.actor) && kinds.includes(step.kind), "fields");
      const text = ["finding","evidence","remaining"].map(k => literal(step[k], k));
      const result = step.kind === "comparison" ? compare(step.values) :
        {outcome:step.kind === "blocked" ? "waiting" : "unreviewed"};
      // Changing the actor alone does not provide independent evidence.
      const key = JSON.stringify([step.kind, ...text, ...["expected","observed","tolerance","unit"]
        .map(k => step.values?.[k]?.trim())]);
      requireField(!seen.has(key), "duplicate");
      seen.add(key);
      return result;
    });
  }

  function decode(text) {
    requireField(new TextEncoder().encode(text).length <= limit, "size");
    let keys = 0, data;
    try {
      data = JSON.parse(text, (_, value) => {
        if (value && typeof value === "object" && !Array.isArray(value)) keys += Object.keys(value).length;
        return value;
      });
    } catch { throw new Error("fields"); }
    // A repeated key disappears in JSON.parse. Count colons outside strings too.
    requireField(text.replace(/"(?:[^"\\]|\\.)*"/g, "").split(":").length === keys + 1, "fields");
    return data;
  }

  function parse(text, target) {
    const log = decode(text);
    check(log, target);
    return log;
  }

  function fromDraft(record, target, actor) {
    fields(record, ["task","source","kind","draft"]);
    requireField(record.task === target.id && record.source === "src-" + target.id, "target");
    requireField(["proposal","counterexample","replication","negative-result"].includes(record.kind), "fields");
    const d = record.draft;
    fields(d, ["summary","evidence","artifact","limitations"]);
    literal(d.artifact, "fields");
    requireField(!literal(d.summary,"fields").startsWith("[DEMO"), "fields");
    function list(items) {
      requireField(Array.isArray(items) && items.length, "fields");
      return items.map(v => literal(v,"fields")).join("\n");
    }
    // Summarize only. Never render, evaluate or carry a draft's artifact forward.
    return {kind:"reading", actor, finding:d.summary, evidence:list(d.evidence), remaining:list(d.limitations)};
  }

  function append(log, step) {
    const next = {...log, steps:[...log.steps, step]};
    check(next, log.target);
    return next;
  }

  // Reopening an exercise may add readings. Keep earlier notes and imports intact.
  function resume(log, initial) {
    for (const step of initial) {
      try { log = append(log,step); }
      catch (error) { if (error.message !== "duplicate") throw error; }
    }
    return log;
  }

  // Imported logs can extend a session, never replace or silently fork earlier work.
  function extend(log, text) {
    const next = parse(text, log.target);
    const same = (a,b) => a === b || (a && b && typeof a === "object" && typeof b === "object" &&
      Object.keys(a).length === Object.keys(b).length && Object.keys(a).every(k => same(a[k], b[k])));
    requireField(next.steps.length > log.steps.length &&
      log.steps.every((s,i) => same(s,next.steps[i])), "history");
    return next;
  }

  function labels(lang) {
    const t = (en,zh) => lang === "zh" ? zh : en;
    return {
      person:t("Person","个人"), agent:"Agent", team:t("Person + agent","人 × Agent"),
      within:t("Within tolerance","差值在容差内"), outside:t("Outside tolerance","差值超出容差"),
      unreviewed:t("Reading recorded","已记录解读"), waiting:t("Waiting for evidence","等待证据"),
      next:{
        within:t("Check whether the two readings share a source or assumption.","核对两次读数是否依赖同一来源或假设。"),
        outside:t("Check the unit, reference point and rounding before interpreting the difference.","先核对单位、基准和舍入方式，再解释差异。"),
        unreviewed:t("Ask another reader to check the passage independently.","请另一位读者独立核对原文。"),
        waiting:t("Pause here until the missing evidence is available.","先暂停，等缺失的证据到位再继续。")
      },
      heading:t("Review trail","复核手记"), evidence:t("Source or calculation","依据或计算"),
      remaining:t("Open question","还缺什么"), expected:t("Reference","参照值"), observed:t("Your value","复算值"),
      difference:t("Absolute difference","绝对差"), tolerance:t("Tolerance","容差"),
      nextTitle:t("Next check","下一步"), local:t("Local notes · no submission","本地记录 · 尚未提交"),
      scope:t("Only the entered numbers are compared. Sources, units and scientific conclusions still need review.",
        "只比较填写的数字。来源、单位和科学结论仍需复核。")
    };
  }

  // Derive the assignment locally. A returned file cannot supply a command or verdict.
  function route(last, lang) {
    const [role, en, cn] = {
      start:["reader","Locate the reported inputs and identify one unresolved assumption.",
        "找到原文中的输入，指出一个尚待核对的假设。"],
      unreviewed:["modeler","Check the passage, then quantify one implication under explicit assumptions.",
        "先复核原文，再写明假设，算出一个可以检验的结果。"],
      within:["critic","Try changing one assumption. Can the result leave this tolerance?",
        "改变一个假设，检查结果是否会超出容差。"],
      outside:["prover","Check units and rounding, then bound when the discrepancy matters.",
        "核对单位和舍入，再求出差异影响判断的边界。"],
      waiting:[null,"Wait for a reader to supply new evidence before running another worker.",
        "等待参与者补充新证据，再继续自动复核。"]
    }[last?.outcome || "start"];
    return {role, instruction:lang === "zh" ? cn : en};
  }

  function advice(context,last,lang) {
    if (!context.target.id.startsWith("note/") && !context.acceptDraft) return labels(lang).next[last.outcome];
    const {role,instruction} = route(last,lang);
    return (role ? role + " · " : "") + instruction;
  }

  // Escape every participant-supplied string, including units, in both renderers.
  const escape = s => String(s).replaceAll("&","&amp;").replaceAll("<","&lt;")
    .replaceAll(">","&gt;").replaceAll('"',"&quot;").replaceAll("'","&#39;");
  function overview(log,lang) {
    if (log.steps.length < 2) return "";
    const l = labels(lang);
    const results = check(log,log.target);
    const last = log.steps.length - 1;
    const firstNumber = log.steps.findIndex(s => s.values);
    // Keep the first human handoff in a compact recap of an agent-led run.
    const person = log.steps.findIndex(s => s.actor !== "agent");
    const start = person > 0 && person < firstNumber ? person : 0;
    const indexes = [...new Set([start,firstNumber,last-1,last].filter(i => i >= 0))].sort((a,b) => a-b);
    return indexes.map(i => {
      const {values} = log.steps[i];
      return '<div><span>' + String(i+1).padStart(2,"0") + ' · ' + l[log.steps[i].actor] +
        '</span><strong>' + (values ? escape(values.observed) + ' ' + escape(values.unit) :
          log.steps[i].finding.length <= 36 ? escape(log.steps[i].finding) : l[results[i].outcome]) + '</strong><span>' +
        (values ? l[results[i].outcome] : '') + '</span></div>';
    }).join("");
  }
  function timeline(log, lang) {
    const l = labels(lang);
    const results = check(log,log.target);
    return log.steps.map((step,i) => {
      const {outcome,difference} = results[i];
      const v = step.values;
      const numbers = v ? '<dl class="tr-values">' +
        ["expected","observed","difference","tolerance"].map(k =>
          '<div><dt>' + l[k] + '</dt><dd>' + escape(k === "difference" ? difference : v[k]) +
          ' ' + escape(v.unit) + '</dd></div>').join("") + '</dl>' : "";
      return '<li class="tr-step" data-outcome="' + outcome + '"><div class="tr-meta">' +
        String(i+1).padStart(2,"0") + ' · ' + l[step.actor] + ' <b>' + l[outcome] + '</b></div>' +
        '<p class="tr-finding">' + escape(step.finding) + '</p>' + numbers +
        '<p><strong>' + l.evidence + '</strong> ' + escape(step.evidence) + '</p>' +
        '<p><strong>' + l.remaining + '</strong> ' + escape(step.remaining) + '</p></li>';
    }).join("");
  }

  function documentHTML(title, body, lang, style) {
    return '<!doctype html><html lang="' + (lang === "zh" ? "zh-CN" : "en") +
      '"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">' +
      '<meta name="referrer" content="no-referrer">' +
      '<meta http-equiv="Content-Security-Policy" content="default-src &apos;none&apos;; style-src &apos;unsafe-inline&apos;">' +
      '<title>' + escape(title) + '</title><style>' + style + '</style>' +
      '<body class="tr-offline"><main class="tr-book">' + body + '</main></body></html>';
  }

  // Use only a validated public target. The current page, source URL and notes stay out of the link.
  function returnLink(id, lang) {
    requireField(typeof id === "string", "target");
    let page;
    if (id === "dublin") page = "dublin";
    else if (noteID.test(id)) page = "community";
    else if (["galileo-attack","spring-compose","parallel-model"].includes(id)) page = "first";
    else {
      requireField(/^[a-z0-9][a-z0-9_-]{0,75}$/.test(id) && id.includes("-"), "target");
      page = "conjectures";
    }
    const url = "https://ephemeral6.github.io/OpenSciLang/" + (lang === "zh" ? "zh/" : "") +
      page + ".html" + (lang === "zh" ? "" : "?lang=en") + (page === "dublin" ? "" : "#" + id);
    return '<a class="tr-link" href="' + escape(url) + '">' +
      (lang === "zh" ? "回到这道题 ↗" : "Back to this question ↗") + '</a>';
  }

  function handoffHint(lang) {
    return '<p class="tr-fine">' + (lang === "zh" ?
      "回到题目的链接只定位条目，不传输手记。要继续复核，请导入同一版本的手记 JSON。" :
      "Question links open the item without sending your notes. To continue a review, import the trail JSON for the same edition.") +
      '</p>';
  }

  function portfolio(title, intro, totals, entries, lang, style) {
    const link = (url, caption) => /^https:\/\//.test(url)
      ? '<a class="tr-link" href="' + escape(url) + '">' + escape(caption) + '</a>' : "";
    const list = entries.map(row => '<li class="tr-step"><div class="tr-meta">' +
      escape(row.credit) + ' ' + link(row.url, lang === "zh" ? "投稿原文 ↗" : "Original record ↗") +
      ' ' + returnLink(row.id,lang) +
      '</div><p class="tr-finding">' + escape(row.title) + '</p><p>' + escape(row.summary) + '</p>' +
      (row.lab ? link(row.lab.url,row.lab.title) : "") + '</li>').join("");
    return documentHTML(title, '<div class="tr-kicker">OpenSciLang</div><h1>' + escape(title) +
      '</h1><p>' + escape(intro) + '</p>' + handoffHint(lang) + '<p class="tr-kicker">' + escape(totals.join("　")) +
      '</p><ol class="tr-line">' + list + '</ol>',lang,style);
  }

  function report(log, context, lang, style) {
    const l = labels(lang);
    const last = check(log,context.target).at(-1);
    requireField(last, "fields");
    const source = /^https:\/\//.test(context.url) ?
      '<a class="tr-link" href="' + escape(context.url) + '">' +
      (lang === "zh" ? "查看来源 ↗" : "View source ↗") + '</a>' : "";
    return documentHTML(l.heading + " · " + log.target.id,
      '<div class="tr-kicker">OpenSciLang　/　' + l.heading + '</div><h1>' +
      escape(context.title) + '</h1><p>' + escape(context.byline) +
      '</p>' + (context.description ? '<p>' + escape(context.description) + '</p>' : '') +
      '<p class="tr-meta">' + returnLink(context.target.id,lang) + ' ' + source + '</p>' + handoffHint(lang) +
      '<p class="tr-fine">' + escape(log.target.id) + ' · ' + escape(log.target.version) +
      '</p><div class="tr-overview">' + overview(log,lang) + '</div><ol class="tr-line">' + timeline(log,lang) + '</ol>' +
      '<div class="tr-next"><strong>' + l.nextTitle + '</strong> ' + advice(context,last,lang) +
      '<p>' + escape(log.steps.at(-1).remaining) + '</p></div><p class="tr-fine">' + l.local +
      ' · ' + l.scope + '</p>',lang,style);
  }

  return {limit, actors, kinds, conjecture, submission, empty, append, resume, check, decode, parse, fromDraft,
    extend, labels, overview, timeline, report, portfolio, route, advice};
});
