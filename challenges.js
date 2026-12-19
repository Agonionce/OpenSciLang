"use strict";
(() => {
  const {t, lang} = window.OSL;
  const {cases, evaluate, grade} = window.challengeRules;
  const $ = id => document.getElementById(id);
  const links = [...document.querySelectorAll(".cases a")];
  const sessionKey = "osl-practice-v1";
  const initial = () => cases.map(c => ({inputs: [...c.initial], attempts: 0, solved: false}));
  let run = initial(), index, item, state, timer;
  // Keep one private practice run per tab. Shared URLs carry no scores or answers.
  try {
    const data = JSON.parse(sessionStorage.getItem(sessionKey));
    if (Array.isArray(data) && data.length === cases.length && cases.every((c, i) => {
      const s = data[i];
      evaluate(c.id, s.inputs);
      return Number.isSafeInteger(s.attempts) && s.attempts >= 0 && typeof s.solved === "boolean";
    })) run = data;
  } catch { /* Storage can be disabled. */ }

  function save() {
    try { sessionStorage.setItem(sessionKey, JSON.stringify(run)); } catch { /* Practice still works. */ }
  }

  function fraction(n, d) {
    while (d > 1 && n % 2 === 0) { n /= 2; d /= 2; }
    return d === 1 ? String(n) : n + "/" + d;
  }

  function question() {
    const d = item.denominator;
    $("case-label").textContent = [
      t("Historical error · X024", "历史错例 · X024"),
      t("Special relativity", "狭义相对论"),
      t("Discrete mathematics", "离散数学")
    ][index];
    $("question").textContent = [
      t("The sum is right. Is the split?", "总和对了，分法就对吗？"),
      t("When does a shortcut fail?", "速度相加，什么时候误差会超标？"),
      t("Does one extra unit matter?", "阈值放宽了 1，结果一定会变吗？")
    ][index];
    $("description").textContent = !index
      ? t("Split a total of 1/2 in proportion q and 1 − q. The candidate always passes the sum check. Move the slider to find an input where the split is wrong.",
          "把 1/2 按 q 和 1 − q 的比例分成两份。候选程序通过了所有总和检查。拖动滑杆，试着让它算错。")
      : t("For two collinear speeds p/256 and q/256 in units of light speed, the error budget is 1/" + d + ". Find inputs where the two rules disagree, or decide that no such pair exists.",
          "两个同向共线速度分别为 p/256 和 q/256 倍光速。在 1/" + d + " 的误差预算下，寻找让两种判断不同的整数输入，或判断这样的输入不存在。");
    $("rule").textContent = !index ? "z₇ = q × 1/2\nz₈ = 1/2 − z₇"
      : d + " × p × q ≤ 65,536\n" + t("Candidate", "候选规则") + "   p × q ≤ " + item.threshold;
    $("explanation").textContent = !index
      ? t("In 2018 Aoyama, Kinoshita and Nio described a mapping error in X024. This exercise reconstructs one parameter split with q = k/256. It does not recompute the integral or electron g−2.",
          "Aoyama、Kinoshita 和 Nio 在 2018 年论文中披露了 X024 的映射错误。这里只用 q = k/256 重建拆分步骤，没有重算积分或电子 g−2。")
      : t("Let a = p/256 and b = q/256 be velocities in successive inertial frames along the same axis and direction. Classical G = a + b and relativistic E = G/(1 + ab) satisfy G − E = Eab. The test " + d + " × |G − E| ≤ E reduces to the integer inequality above. At the origin both vanish.",
          "在相继的惯性系中，取同向共线速度 a = p/256 和 b = q/256。经典结果 G = a + b，相对论参考值 E = G/(1 + ab)。由 G − E = Eab 可知，要求 " + d + " × |G − E| ≤ E 等价于上面的整数判据。原点两者都为零。");
    $("experiment").href = (index ? "./domains.html" : "./x024.html") + "?lang=" + lang;
    $("experiment").textContent = index ? t("Explore the 0.1% boundary →", "探索千分之一误差边界 →") : t("Explore X024 →", "探索 X024 →");
    $("paper").href = index ? "https://github.com/Ephemeral6/OpenSciLang/blob/main/docs/parallel.md"
      : "https://link.aps.org/pdf/10.1103/PhysRevD.97.036001#page=13";
    $("paper").textContent = index ? t("Reference tests ↗", "对照实验 ↗") : t("Original paper, §V ↗", "原论文第 V 节 ↗");
  }

  function allocation(label, n) {
    return '<div class="pair"><b>' + label + '</b><output>' + t("Sum", "总和") +
      ' = 1/2</output></div><div class="split" aria-hidden="true"><i style="width:' +
      n * 100 / 256 + '%"></i></div><div class="values"><span>' +
      fraction(n, 512) + '</span><span>' + fraction(256 - n, 512) + '</span></div>';
  }

  function decision(label, expression, pass) {
    return '<div class="pair"><b>' + label + '</b><output class="' + (pass ? 'yes' : 'no') + '">' +
      (pass ? t("Accept", "允许") : t("Reject", "拒绝")) + '</output></div><p class="calculation">' + expression + '</p>';
  }

  function draw() {
    const [p,q] = state.inputs;
    const {expected, actual, product} = evaluate(item.id, state.inputs);
    if (!index) {
      $("ratio").textContent = "q = " + fraction(p, 256);
      $("k").setAttribute("aria-valuetext", fraction(p, 256));
      $("comparison").innerHTML = allocation(t("Required split", "按比例分配"), expected) +
        allocation(t("Candidate", "候选程序"), actual);
      $("caption").textContent = t("Both pairs add up to 1/2. Compare the individual parts.", "两组数的总和都是 1/2。比较各自的分量。");
    } else {
      const scaled = item.denominator * product;
      $("comparison").innerHTML = decision(t("Exact criterion", "精确判据"),
        item.denominator + " × " + product + " = " + scaled + (expected ? " ≤ " : " > ") + "65536", expected)
        + decision(t("Candidate", "候选程序"), p + " × " + q + " = " + product + (actual ? " ≤ " : " > ") + item.threshold, actual);
      $("caption").textContent = t("Accept means the rule allows classical addition for these inputs.", "允许表示该规则同意在这组输入下直接相加速度。");
    }
  }

  function score() {
    return run.filter(s => s.solved && s.attempts === 1).length;
  }

  function practiceCard(complete) {
    const preview = $("card-preview"), download = $("download-card");
    if (!complete) {
      preview.removeAttribute("src");
      download.removeAttribute("href");
    } else if (!preview.hasAttribute("src")) {
      const result = score() + "/" + cases.length;
      const done = run.filter(s => s.solved).length;
      try {
        const png = window.renderPracticeCard(document.createElement("canvas"), lang, score(), done, cases.length);
        if (png.startsWith("data:image/png;base64,")) {
          preview.alt = t("OpenSciLang practice results. " + done + " completed. " + result + " correct on first try.",
            "OpenSciLang 练习成绩。完成 " + done + " 题，首次答对 " + result + "。");
          preview.src = download.href = png;
          download.download = "OpenSciLang-practice-" + lang + ".png";
        }
      } catch { /* Text sharing still works if the browser blocks canvas export. */ }
    }
    const available = preview.hasAttribute("src");
    download.hidden = preview.hidden = !available;
    $("progress").classList.toggle("with-card", available);
    $("advance").className = available ? "jump" : "btn primary";
    // Keep tab order aligned with the actions as they change from play to sharing.
    if (available) $("share").after($("advance"));
    else $("share").before($("advance"));
  }

  function feedback() {
    const complete = run.every(s => s.solved);
    practiceCard(complete);
    $("answers").hidden = state.solved;
    $("progress").hidden = !state.solved;
    $("feedback").hidden = !state.attempts;
    $("feedback").classList.toggle("retry", !state.solved);
    if (!state.attempts) return;
    const summary = !state.solved ? t("Try again.", "再试一次。")
      : index === 2 ? t("Correct. The rules are equivalent here.", "正确，两条规则在这里等价。")
      : t("Counterexample found.", "你找到了反例。");
    const reason = !state.solved ? [
      t("Try a proportion other than one half.", "试试不等于一半的比例。"),
      t("Compare products of 65 and 66.", "比较乘积为 65 和 66 时的结果。"),
      t("For the rules to disagree, the two integers must multiply to exactly 257.", "想让两种判断不同，两个整数的乘积必须恰好是 257。")
    ][index] : [
      t("The old mapping always halved the total, losing the 11th integration variable. Only the midpoint hides this error among the 257 slider positions at this fixed total.",
        "旧程序总是平分，漏掉了决定比例的第 11 个积分变量。固定总量为 1/2 时，257 个滑杆位置中只有中点会掩盖错误。"),
      t("A product of 66 exceeds the budget, yet the shortcut accepts it. Exactly 8 of 65,536 ordered pairs reveal this difference.",
        "乘积 66 超出误差预算，候选程序却允许直接相加。65,536 个有序输入对中恰有 8 对能暴露这个问题。"),
      t("Only a product of 257 could distinguish these rules. Because 257 is prime, one factor would have to be 257, outside the range 0–255.",
        "两种规则只可能在乘积为 257 时不同。257 是质数，其中一个因子必须为 257，超出了 0 到 255 的范围。")
    ][index];
    const title = document.createElement("strong");
    title.textContent = summary;
    if (complete) {
      const result = document.createElement("span");
      result.textContent = t("First try · ", "首次答对 ") + score() + "/" + cases.length;
      title.append(result);
    }
    $("feedback").replaceChildren(title, document.createTextNode(reason));
    if (state.solved) {
      const research = document.createElement("a");
      research.className = "jump";
      research.href = index ? "./?lang=" + lang + "#task-velocity-attack" : $("experiment").href;
      research.textContent = index ? t("Investigate velocity addition in task #9 →", "参与速度合成研究任务 #9 →")
        : t("Reproduce the X024 mapping error →", "复现 X024 积分映射错误 →");
      $("feedback").append(research);
    }
    if (complete) {
      const bonus = document.createElement("a");
      bonus.className = "jump";
      bonus.href = "./rods.html?lang=" + lang;
      bonus.textContent = t("Bonus experiment · Two rods, one frequency →", "加试实验 · 两根圆杆，同一频率 →");
      $("feedback").append(bonus);
    }
    $("advance").textContent = complete ? t("Explore research tasks →", "探索研究任务 →") : t("Next challenge →", "下一题 →");
    $("share").textContent = complete ? t("Copy score and link", "复制成绩和挑战链接") : t("Copy challenge link", "复制挑战链接");
  }

  function show() {
    index = Math.max(0, cases.findIndex(c => "#" + c.id === location.hash));
    item = cases[index];
    state = run[index];
    links.forEach((a,i) => {
      if (i === index) a.setAttribute("aria-current","step");
      else a.removeAttribute("aria-current");
      a.classList.toggle("solved", run[i].solved);
    });
    $("split-input").hidden = index !== 0;
    $("velocity-input").hidden = index === 0;
    if (!index) $("k").value = state.inputs[0];
    else ["p","q"].forEach((name,i) => { $(name).value = $(name+"-slider").value = state.inputs[i]; });
    for (const input of document.querySelectorAll(".inputs input,.marks button")) input.disabled = state.solved;
    document.querySelector(".explain").open = false;
    $("submit").disabled = false;
    question();
    draw();
    feedback();
  }

  function change() {
    if (state.solved) return;
    if (index && (!$("p").checkValidity() || !$("q").checkValidity())) {
      $("submit").disabled = true;
      $("caption").textContent = t("Enter whole numbers from 0 to 255.", "请输入 0 到 255 的整数。");
      $("comparison").replaceChildren();
      return;
    }
    $("submit").disabled = false;
    state.inputs = index ? [$("p").valueAsNumber, $("q").valueAsNumber] : [$("k").valueAsNumber];
    $("feedback").hidden = true;
    save();
    draw();
  }
  $("k").oninput = change;
  for (const button of document.querySelectorAll("[data-k]")) {
    button.onclick = () => { $("k").value = button.dataset.k; change(); };
  }
  for (const id of ["p","q"]) {
    const number = $(id), range = $(id+"-slider");
    number.oninput = () => { if (number.checkValidity()) range.value = number.value; change(); };
    range.oninput = () => { number.value = range.value; change(); };
  }

  function check(none) {
    if (state.solved) return;
    if (index && (!$("p").reportValidity() || !$("q").reportValidity())) return;
    state.attempts++;
    state.solved = grade(item.id, state.inputs, none);
    save();
    if (state.solved) {
      show();
      ($("download-card").hidden ? $("advance") : $("download-card")).focus({preventScroll:true});
    } else feedback();
    if (state.solved) $("feedback").scrollIntoView({block:"start"});
    else $("feedback").scrollIntoView({block:"nearest"});
  }
  $("submit").onclick = () => check(false);
  $("none").onclick = () => check(true);
  $("advance").onclick = () => {
    const next = run.findIndex(s => !s.solved);
    if (next < 0) location.href = "./?lang=" + lang + "#tasks";
    else location.hash = cases[next].id;
  };
  $("restart").onclick = () => {
    run = initial();
    save();
    location.hash = "x024";
    show();
    window.scrollTo(0,0);
  };

  async function copy(text) {
    try {
      await navigator.clipboard.writeText(text);
      $("notice").textContent = t("Copied to clipboard", "已复制到剪贴板");
      clearTimeout(timer);
      timer = setTimeout(() => { $("notice").textContent = ""; }, 2500);
    } catch {
      $("prompt").value = text;
      $("manual").showModal();
      $("prompt").select();
    }
  }
  $("agent").onclick = () => {
    const question = !index
      ? t("Total = 1/2, q = k/256 for an integer k in [0,256]. The first part must be q/2 and the second part the remainder. The candidate always returns (1/4,1/4).",
          "总量为 1/2，q = k/256，k 是 0 到 256 的整数。要求第一份为 q/2，第二份为剩余量。候选程序总是输出 (1/4,1/4)。")
      : t("For integers p,q in [0,255], ", "对 0 到 255 的整数 p、q，") +
        "a=p/256, b=q/256, G=a+b, E=(a+b)/(1+ab). " + t("Accept exactly when ", "仅当 ") +
        item.denominator + " × |G−E| ≤ E" + t(". The candidate accepts iff ", " 时允许。候选程序的允许条件为 ") + "pq ≤ " + item.threshold + ".";
    copy(question + t(" Give a legal input where the candidate disagrees with the specification and show both results, or prove that none exists.", " 给出让候选程序违反要求的合法输入并写出两边的结果。如果不存在，请证明原因。"));
  };
  $("share").onclick = () => {
    const link = new URL(location.pathname, location.origin);
    link.searchParams.set("lang",lang);
    link.hash = item.id;
    const result = run.every(s => s.solved) ? t("I got " + score() + "/3 right on the first try in the OpenSciLang practice challenges. ", "我在 OpenSciLang 反例练习中首次答对了 " + score() + "/3。") : "";
    copy(result + t("Can you find a counterexample? ", "你能找出反例吗？ ") + link.href);
  };
  window.addEventListener("hashchange", () => {
    show();
    window.scrollTo(0,0);
    $("question").focus({preventScroll:true});
  });
  show();
})();
