"use strict";
// Rebuild both README charts with node tools/readme-chart.cjs.
const fs = require("node:fs");
const path = require("node:path");
const table = require("../web/reports/metrics.js");

function chart(zh) {
  const t = (en, cn) => zh ? cn : en;
  const labels = [t("Figure 9", "论文图 9"), t("Minimum¹", "最低值¹"), t("Synthetic", "合成对照")];
  const examples = Object.values(table.examples());
  // A single linear TSS scale, not a bar chart with a truncated baseline.
  const x = value => +(214 + (value - 0.96) * 15800).toFixed(3);
  const ticks = [0.96,0.965,0.97,0.975,0.98,0.985];
  const low = x(0.965), high = x(0.975);
  const axis = ticks.map((v,i) => {
    const cx = x(v), edge = i === 1 || i === 3;
    return `<path d="M${cx} 131V300" stroke="${edge?"#438275":"#becfc5"}" stroke-dasharray="${edge?"4 3":"2 5"}"/>
<text x="${cx}" y="324" text-anchor="middle" font-size="18">${v.toFixed(3)}</text>`;
  }).join("\n");
  const rows = examples.map((example,i) => {
    const cx = x(example.tss), cy = 161 + 55*i;
    const color = example.tssOK ? "#116453" : "#a9411f";
    const marker = example.tssOK
      ? `<path d="M${cx} ${cy-11}l11 11-11 11-11-11Z"/>`
      : `<circle cx="${cx}" cy="${cy}" r="10"/>`;
    return `<g>
  <text x="26" y="${cy+7}" font-weight="600" font-size="22">${labels[i]}</text>
  <path d="M214 ${cy}H609" stroke="#9cb1a5"/>
  <g fill="${color}" class="reveal row${i}">
    <g stroke="#fffcf3" stroke-width="2">${marker}</g>
    <text x="748" y="${cy+8}" text-anchor="end" font-size="24" font-weight="bold" font-family="Consolas,monospace">${example.tss.toFixed(6)}</text>
  </g>
</g>`;
  }).join("\n");
  return `<svg xmlns="http://www.w3.org/2000/svg" width="780" height="386" viewBox="0 0 780 386" role="img" aria-labelledby="title info" lang="${zh?"zh-CN":"en"}">
<title id="title">${t("Can 99.02% accuracy and 0.97 TSS agree?", "99.02% 的准确率与 0.97 的 TSS 能同时成立吗？")}</title>
<desc id="info">${t("The published table and even the minimum for its class sizes are above the target band. A synthetic table with different class sizes fits both scores.", "论文原表和固定两类样本数时的最低值都高于目标区间。改变类别比例后，一张合成表可以同时满足两项指标。")}</desc>
<style>
@media (prefers-reduced-motion: no-preference) {
  @keyframes appear {from {opacity:0} to {opacity:1}}
  .reveal {animation:appear .55s ease-out backwards}
  .row1 {animation-delay:.85s}
  .row2 {animation-delay:1.7s}
}
</style>
<rect width="780" height="386" fill="#faf9f2" rx="12"/>
<g fill="#173933" font-family="Arial, Microsoft YaHei, PingFang SC, sans-serif">
  <text x="26" y="36" font-size="16" font-weight="bold" letter-spacing="1.4" fill="#96411e">${t("PLANET DETECTION   /   300,000 SIMULATED LIGHT CURVES", "行星检测   /   30 万条模拟光变曲线")}</text>
  <text x="26" y="81" font-family="Georgia, Songti SC, SimSun, serif" font-weight="bold" font-size="32">${t("99.02% accuracy. Can TSS round to 0.97?", "准确率 99.02%，TSS 能舍入为 0.97 吗？")}</text>
  <rect x="${low}" y="108" width="${high-low}" height="192" rx="4" fill="#d5e9da"/>
  <text x="${x(0.97)}" y="128" text-anchor="middle" font-weight="bold" font-size="16" fill="#155848">${t("0.97 target band", "0.97 目标区间")}</text>
  <text x="748" y="128" text-anchor="end" font-size="17" font-weight="bold">TSS</text>
  ${axis}
  ${rows}
  <path d="M26 341H752" stroke="#bdc8bc"/>
  <text x="26" y="369" font-size="17">${t("¹ Same class sizes as Figure 9. Round to nearest, allowing either choice at a tie.", "¹ 固定图 9 两类的样本数。舍入到最近值，恰在中点时可向任一侧取舍。")}</text>
</g>
</svg>\n`;
}

if (require.main === module) {
  for (const lang of ["en","zh"]) {
    const file = path.join(__dirname, "..", "art", "transit-" + lang + ".svg");
    fs.writeFileSync(file, chart(lang === "zh"));
  }
}
module.exports = chart;
