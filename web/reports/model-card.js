"use strict";

// Only solver results and the numeric replay URL enter the Markdown.
const ModelCard = (() => {
  const fmt = n => n.toLocaleString("en-US");
  const range = (lo, hi) => lo === hi ? fmt(lo) : fmt(lo) + "–" + fmt(hi);

  function line(count, detail, url, lang) {
    if (lang === "zh") return "舍入后的报告 · " + fmt(count) + " 张相容矩阵 · " +
      detail + " · [用 OpenSciLang 复算](" + url + ")";
    return "Rounded report · " + fmt(count) + (count === 1n ? " compatible matrix" : " compatible matrices") +
      " · " + detail + " · [Replay in OpenSciLang](" + url + ")";
  }

  function binary(result, url, lang = "en") {
    if (!result?.count) return "";
    const errors = m => m[0][1] + m[1][0];
    const lo = errors(result.best), hi = errors(result.worst);
    const value = range(lo, hi);
    const detail = lang === "zh" ? "可能的错误数 " + value :
      value + (lo === 1 && hi === 1 ? " possible error" : " possible errors");
    return line(result.count, detail, url, lang);
  }

  function three(result, i, j, url, lang = "en") {
    if (!result?.count) return "";
    const value = range(result.min[i][j], result.max[i][j]);
    const a = "ABC"[i], b = "ABC"[j];
    const detail = lang === "zh" ? "真实 " + a + "、预测 " + b + " 的样本数 " + value :
      "Actual " + a + " → predicted " + b + " · " + value;
    return line(result.count, detail, url, lang);
  }

  return {binary, three};
})();
if (typeof module !== "undefined") module.exports = ModelCard;
