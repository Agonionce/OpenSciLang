// Only the selected set goes in the URL. Replies are plain JSON and stay on the page.
(() => {
  "use strict";
  const {lang, t, pageURL} = window.OSL;
  const get = id => document.getElementById(id);
  const answer = get("answer");
  const field = get("seed");
  const valid = value => /^\d{1,3}$/.test(value);
  const param = new URL(location.href).searchParams.get("seed");
  let seed = valid(param) ? Number(param) : null;
  let timer;
  const setName = () => seed === null ? t("Starter set", "入门题") : t("Seed ", "种子 ") + seed;
  const link = language => {
    const url = pageURL("agent.html", language);
    if (seed !== null) url.searchParams.set("seed", seed);
    return url.href;
  };

  async function copy(text, done) {
    try {
      await navigator.clipboard.writeText(text);
      clearTimeout(timer);
      get("notice").textContent = done;
      timer = setTimeout(() => { get("notice").textContent = ""; }, 2700);
    } catch {
      get("selection").value = text;
      get("manual").showModal();
      get("selection").select();
    }
  }

  function edited() {
    get("report").hidden = true;
    get("error").textContent = "";
    answer.removeAttribute("aria-invalid");
    get("sample").hidden = Boolean(answer.value);
    get("clear").hidden = !answer.value;
  }
  function clearAnswer() {
    answer.value = "";
    answer.readOnly = false;
    edited();
  }

  function showSet() {
    field.value = "";
    get("seed-error").textContent = "";
    get("reset").hidden = seed === null;
    get("set-name").textContent = setName();
    get("questions").value = AgentCheck.prompt(seed, lang);
    get("questions").scrollTop = 0;
    get("language").href = link(t("zh", "en"));
    clearAnswer();
  }

  function selectSet(next) {
    if (next === seed) {
      get("seed-error").textContent = t("This set is already open.", "已经是这组题了。");
      return;
    }
    seed = next;
    const url = new URL(location.href);
    if (seed === null) url.searchParams.delete("seed");
    else url.searchParams.set("seed", seed);
    history.replaceState(null, "", url);
    showSet();
  }
  const seedError = t("Enter a seed from 0 to 999.", "请输入 0 到 999 之间的整数种子。");
  get("choose").addEventListener("submit", event => {
    event.preventDefault();
    const value = field.value.trim();
    if (value && !valid(value)) {
      get("seed-error").textContent = seedError;
      field.focus();
      return;
    }
    // A random draw skips the active triplet and any overlapping neighbours.
    let next = Number(value);
    if (!value) {
      const seeds = Array.from({length:1000}, (_, i) => i).filter(n => seed === null || Math.abs(seed - n) >= 3);
      next = seeds[Math.floor(Math.random() * seeds.length)];
    }
    selectSet(next);
  });
  get("reset").onclick = () => selectSet(null);
  get("copy").onclick = () => copy(get("questions").value, t("All three questions copied.", "已复制三道题。"));
  get("share").onclick = () => copy(link(), t("Set link copied without answers.", "已复制本组题目链接，不含答案。"));
  get("clear").onclick = () => { clearAnswer(); answer.focus(); };
  answer.addEventListener("input", edited);

  const verdict = {
    correct: t("Correct", "正确"),
    miss: t("Missed error", "漏报"),
    false_alarm: t("False alarm", "误报"),
    not_a_witness: t("Inconclusive input", "这组输入无法区分")
  };
  const decision = value => value === "accept" ? t("accept","接受") :
    value === "reject" ? t("reject","拒绝") : value;
  const fmt = n => n.toLocaleString("en-US");

  function renderCase(row) {
    const card = document.createElement("article");
    card.className = row.verdict;
    function add(tag, text) {
      const node = document.createElement(tag);
      node.textContent = text;
      card.append(node);
    }
    function compare(label, point, output) {
      add("p", label + " " + JSON.stringify(point));
      add("code", t("Expected ", "应为 ") + decision(output.expected) + t(" · Got ", " · 实际 ") + decision(output.actual));
    }
    add("code", row.id);
    add("h3", verdict[row.verdict]);
    add("p", fmt(row.mismatches) + " / " + fmt(row.tested) + t(" inputs give different results.", " 组输入产生不同结果。"));
    if (row.observed) compare(t("Submitted", "提交的输入"), row.answer, row.observed);
    else add("p", t("The reply claimed there was no counterexample.", "回复称没有反例。"));
    if (!row.witness) add("p", t("Both rules agree everywhere on this grid.", "整个网格上两条规则都一致。"));
    else if (row.verdict !== "correct") compare(t("A counterexample", "一个有效反例"), row.witness, row.example);
    return card;
  }

  function grade(sample) {
    let result;
    try {
      result = AgentCheck.grade(answer.value, seed, lang);
    } catch (error) {
      get("report").hidden = true;
      get("error").textContent = error.message;
      answer.setAttribute("aria-invalid", "true");
      answer.focus();
      return;
    }
    const {correct, cases} = result;
    const tested = fmt(cases.reduce((n, row) => n + row.tested, 0));
    const score = t(correct + " / 3 correct", "答对 " + correct + " / 3 题");
    get("mode").textContent = (sample ? t("Sample reply · ", "示例回复 · ") : t("Your result · ", "判题结果 · ")) + setName();
    get("score").textContent = score;
    get("coverage").textContent = t("Checked all " + tested + " inputs across three rules.",
      "已逐一检查三题共 " + tested + " 组输入。");
    get("cases").replaceChildren(...cases.map(renderCase));
    get("invite").hidden = sample;
    get("invite").onclick = () => copy("OpenSciLang · " + setName() + " · " + score + "\n" +
      t("Can your AI tell a real error from a false alarm?", "你的 AI 能分清错误和误报吗？") + "\n" + link(),
      t("Score and link copied. No answers included.", "已复制成绩和链接，不含答案。"));
    get("report").hidden = false;
    get("score").focus({preventScroll:true});
    get("report").scrollIntoView({block:"start"});
  }

  get("grade").onclick = () => grade(answer.readOnly);
  get("sample").onclick = () => {
    // A deliberately simple baseline states that all three rules agree.
    const ids = seed === null ? ["x024", "velocity", "threshold"] : [0,1,2].map(n => "variant-" + (seed + n));
    answer.value = JSON.stringify(Object.fromEntries(ids.map(id => [id, null])), null, 2);
    answer.readOnly = true;
    edited();
    grade(true);
  };
  showSet();
  if (param !== null && !valid(param)) {
    get("seed-error").textContent = t("Invalid link. Showing the starter set. ", "链接中的种子无效，已显示入门题。") + seedError;
  }
  get("workspace").hidden = false;
})();
