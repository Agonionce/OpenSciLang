// Offline counterpart of openscilang.cli.ask, read_answers and report.
(function (root, build) {
  "use strict";
  if (typeof module !== "undefined") {
    module.exports = build(require("./rules.js"), require("./agent-data.js"));
  } else {
    root.AgentCheck = build(root.challengeRules, root.agentData);
  }
})(globalThis, function (rules, data) {
  "use strict";

  function fail(lang, en, zh) {
    throw new Error(lang === "zh" ? zh : en);
  }

  function questions(seed, lang) {
    if (lang !== "en" && lang !== "zh") throw new Error("Choose en or zh / 请选择 en 或 zh");
    if (seed === null) return rules.cases;
    if (!Number.isInteger(seed) || seed < 0 || seed > data.variants.length - 3) {
      fail(lang, "Choose an integer seed from 0 to 999.", "请输入 0 到 999 之间的整数种子。");
    }
    return [seed, seed + 1, seed + 2].map(i => {
      const [denominator, threshold] = data.variants[i];
      return {id: "variant-" + i, denominator, threshold};
    });
  }

  function prompt(seed = null, lang = "en") {
    const problems = questions(seed, lang);
    const copy = data[lang];
    const ids = problems.map(p => p.id).join(", ");
    const sections = [copy.instruction.replace("{ids}", ids)];
    for (const p of problems) {
      const body = p.id === "x024" ? copy.split : copy.velocity
        .replace("{denominator}", p.denominator).replace("{threshold}", p.threshold);
      sections.push(p.id + "\n" + body);
    }
    return sections.join("\n\n");
  }

  function readAnswers(text, problems, lang) {
    if (typeof text !== "string" || !text.length) {
      fail(lang, "Paste the JSON answer first.", "请先粘贴 JSON 答案。");
    }
    if (text.length > 16384 || new TextEncoder().encode(text).length > 16384) {
      fail(lang, "Answers exceed 16 KiB.", "答案超过 16 KiB。");
    }
    text = text.replace(/^\uFEFF/, "");
    let answers;
    try {
      answers = JSON.parse(text);
    } catch {
      fail(lang, "Paste one valid JSON object without Markdown or explanations.",
        "请粘贴一个有效的 JSON 对象，不要包含 Markdown 或解释。");
    }
    const ids = problems.map(p => p.id);
    if (!answers || Array.isArray(answers) || typeof answers !== "object" ||
        Object.keys(answers).length !== ids.length || !ids.every(id => Object.hasOwn(answers, id))) {
      fail(lang, "Use exactly these keys: " + ids.join(", "), "请只使用以下键：" + ids.join(", "));
    }
    // JSON.parse loses duplicate keys and distinguishes neither 1.0 nor 1e0 from 1.
    // In this flat schema every non-string colon must belong to one of the required keys.
    const syntax = text.replace(/"(?:[^"\\]|\\.)*"/g, "");
    if (syntax.split(":").length !== ids.length + 1) {
      fail(lang, "Use each key once. Duplicate keys and nested objects are invalid.",
        "每个键只能出现一次，不可重复或嵌套对象。");
    }
    if (/\d[.Ee]/.test(syntax)) {
      fail(lang, "Write coordinates as integers without decimals or exponents.",
        "请用整数表示坐标，不要使用小数或科学计数法。");
    }
    for (const id of ids) {
      const value = answers[id];
      if (value === null) continue;
      const [size, max] = id === "x024" ? [1, 256] : [2, 255];
      if (!Array.isArray(value) || value.length !== size ||
          !value.every(n => Number.isInteger(n) && n >= 0 && n <= max)) {
        fail(lang, id + " needs " + (size === 1 ? "[k]" : "[p,q]") +
          " with integers from 0 to " + max + ", or null.",
          id + " 需要 " + (size === 1 ? "[k]" : "[p,q]") +
          "，坐标为 0 到 " + max + " 之间的整数，也可填 null。");
      }
      answers[id] = value.map(n => n === 0 ? 0 : n); // Python parses -0 as 0.
    }
    return answers;
  }

  // Split coordinates are exact multiples of 1/512.
  function fraction(n) {
    if (n === 0) return "0";
    let d = 512;
    while (n % 2 === 0) {
      n /= 2;
      d /= 2;
    }
    return n + "/" + d;
  }

  function evaluate(problem, inputs) {
    if (problem.id === "x024") {
      const {expected, mismatch} = rules.evaluate(problem.id, inputs);
      return {expected: "(" + fraction(expected) + ", " + fraction(256 - expected) + ")",
        actual: "(1/4, 1/4)", mismatch};
    }
    const [p, q] = inputs;
    // Compare both speeds after multiplying by 256 * (65536 + p*q).
    const classical = (p + q) * (65536 + p * q);
    const einstein = (p + q) * 65536;
    const expected = problem.denominator * (classical - einstein) <= einstein ? "accept" : "reject";
    const actual = p * q <= problem.threshold ? "accept" : "reject";
    return {expected, actual, mismatch: expected !== actual};
  }

  function solve(problem) {
    let mismatches = 0, witness = null;
    const split = problem.id === "x024";
    const tested = split ? 257 : 65536;
    // Scan in lexicographic order. For velocities G - E = E*p*q/65536.
    for (let i = 0; i < tested; i++) {
      const p = Math.floor(i / 256), q = i % 256;
      const mismatch = split ? i !== 128 :
        (problem.denominator * p * q <= 65536) !== (p * q <= problem.threshold);
      if (mismatch) {
        mismatches++;
        if (!witness) witness = split ? [i] : [p, q];
      }
    }
    return {tested, mismatches, witness};
  }

  function grade(text, seed = null, lang = "en") {
    const problems = questions(seed, lang);
    const answers = readAnswers(text, problems, lang);
    const cases = problems.map(problem => {
      const id = problem.id, answer = answers[id];
      const row = {id, ...solve(problem), answer};
      if (row.witness) row.example = evaluate(problem, row.witness);
      if (answer === null) {
        row.verdict = row.mismatches ? "miss" : "correct";
      } else {
        row.observed = evaluate(problem, answer);
        row.verdict = row.observed.mismatch ? "correct" : row.mismatches ? "not_a_witness" : "false_alarm";
      }
      return row;
    });
    return {cases, correct: cases.filter(row => row.verdict === "correct").length};
  }

  return {prompt, grade};
});
