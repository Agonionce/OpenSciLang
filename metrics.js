"use strict";

// Fixed 300k demo. All products used in decisions are exact integers below 2^53.
function transitTable(errors, fn, positives) {
  if (![errors, fn, positives].every(Number.isSafeInteger) || errors < 2900 || errors > 2970 ||
      fn < 0 || fn > errors || positives < 80000 || positives > 220000) throw RangeError("Out of range");
  const n = 300000, negatives = n - positives;
  const fp = errors - fn, tp = positives - fn, tn = negatives - fp;
  const score = tp * negatives - fp * positives, denom = positives * negatives;
  return {
    counts: {tn, fp, fn, tp, accuracy_pct: "99.02", tss: "0.97"},
    accuracy: (tn + tp) * 100 / n, tss: score / denom,
    accOK: Math.abs((tn + tp) * 20000 - 19804 * n) <= n,
    tssOK: Math.abs(score * 200 - 194 * denom) <= denom,
    published: errors === 2938 && fn === 2475 && positives === 150227
  };
}

if (typeof module !== "undefined") module.exports = transitTable;
if (typeof window !== "undefined") {
  const { t } = window.OSL;
  const get = id => document.getElementById(id);
  const total = get("total"), miss = get("miss"), positives = get("positives");
  const fmt = n => n.toLocaleString("en-US");
  function showMatch(id, value) {
    const node = get(id);
    node.textContent = value ? t("Matches", "相符") : t("Misses target", "不符");
    node.classList.toggle("miss", !value);
  }

  function refresh() {
    const e = +total.value, p = +positives.value;
    miss.max = e;
    const row = transitTable(e, +miss.value, p);
    const {tn, fp, fn, tp} = row.counts;
    get("kind").textContent = get("status").textContent = row.published ?
      t("FIG. 9 · PUBLISHED", "图 9 · 原始计数") : t("SYNTHETIC TABLE", "合成对照 · 假设计数");
    for (const [id, value] of Object.entries({tn, fp, fn, tp, errors:e})) get(id).textContent = fmt(value);
    for (const el of [total, miss, positives]) get("num-" + el.id).textContent = fmt(+el.value);
    get("accuracy").textContent = row.accuracy.toFixed(6) + "%";
    get("score").textContent = row.tss.toFixed(6);
    get("acc-eq").textContent = "100 × (" + tn + " + " + tp + ") / 300000";
    get("tss-eq").textContent = tp + " / " + p + " − " + fp + " / " + (300000 - p);
    showMatch("acc-check", row.accOK);
    showMatch("tss-check", row.tssOK);
    const save = get("save");
    save.href = "data:application/json;charset=utf-8," + encodeURIComponent(JSON.stringify(row.counts, null, 2));
    save.hidden = false;
  }

  function load(e, fn, p) {
    total.value = miss.max = e;
    miss.value = fn;
    positives.value = p;
    refresh();
  }

  for (const el of [total, miss, positives]) el.addEventListener("input", refresh);
  get("reset").addEventListener("click", () => load(2938, 2475, 150227));
  get("control").addEventListener("click", () => load(2940, 2940, 98000));
  refresh();
}
