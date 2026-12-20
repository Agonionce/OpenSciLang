// Build printable cards from public IDs only. Each QR opens one blind task.
(function (root) {
  "use strict";
  const commonJS = typeof module !== "undefined" && module.exports;
  const P = commonJS ? require("./paper-source.js") : root.PaperSource;
  const number = n => String(n).padStart(2,"0");

  function qrImage(url, QrCode) {
    const qr = QrCode.encodeText(url, QrCode.Ecc.MEDIUM);
    const side = qr.size + 8;
    // One path per QR, one rectangle per horizontal run, four clear modules at each edge.
    let path = "";
    for (let y = 0; y < qr.size; y++) {
      for (let x = 0; x < qr.size;) {
        if (!qr.getModule(x,y)) { x++; continue; }
        const start = x;
        do { x++; } while (x < qr.size && qr.getModule(x,y));
        path += `M${start+4} ${y+4}h${x-start}v1H${start+4}z`;
      }
    }
    return `<svg viewBox="0 0 ${side} ${side}" aria-hidden="true" shape-rendering="crispEdges">
<rect width="${side}" height="${side}" fill="white"/><path fill="black" d="${path}"/></svg>`;
  }

  const style = `
* {box-sizing:border-box}
:root {--ink:#16332d;--rust:#a13d1f;--line:#a4b6ac;--serif:Georgia,"Songti SC",SimSun,serif}
body {margin:0 auto;max-width:52rem;background:#f5f4ec;color:var(--ink);font:1rem/1.5 system-ui,"Microsoft YaHei",sans-serif}
h1,h2,h3,p,ul {margin:0}
.intro {padding:1.6rem 1rem}
h1 {font:700 1.8rem/1.2 var(--serif);margin-bottom:.45rem}
.page {margin:0 .7rem}
article {display:flex;flex-direction:column;margin-bottom:1.5rem;padding:clamp(1rem,4vw,2rem);background:white;border-top:4px solid}
header,h2 {display:flex;align-items:baseline;gap:.65em}
header {border-bottom:1px solid var(--line);padding-bottom:.55rem;flex-wrap:wrap}
strong {font:700 1.35rem/1 var(--serif);letter-spacing:-.05em}
header span,h2 {font-size:.78rem;letter-spacing:.09em;text-transform:uppercase}
h2 {margin-left:auto;color:var(--rust)}
b {font:700 1.3rem/1 var(--serif)}
a {display:grid;grid-template-columns:minmax(0,1fr) 11rem;align-items:center;gap:1rem;margin:1rem 0;color:inherit;text-decoration:none}
a:focus-visible {outline:3px solid var(--rust);outline-offset:4px}
h3 {font:700 1.7rem/1.18 var(--serif)}
code {display:block;font:600 .94rem/1.4 Consolas,"Liberation Mono",monospace;overflow-wrap:anywhere;margin:.5rem 0}
small {display:block;color:var(--rust);margin-bottom:.4rem;font-size:.95em}
.scan {text-align:center;color:var(--rust);font-weight:700;text-decoration:underline;text-underline-offset:.2em}
a:hover .scan {color:var(--ink)}
svg {display:block;width:100%;height:auto}
ul {display:grid;flex:1;grid-auto-rows:1fr;gap:.75rem;padding:0;list-style:none}
li {font-size:.94em;font-weight:600;padding-bottom:1.65rem;border-bottom:1px solid var(--line)}
@media screen and (max-width:36rem) {
  header span {display:none}
  a {grid-template-columns:minmax(0,1fr)}
  .scan {width:min(14rem,100%);margin:auto}
}
@page {size:A4 portrait;margin:11mm}
@media print {
  body {font-size:10pt;line-height:1.36;max-width:none;background:white}
  .intro {display:none}
  .page {margin:0;break-inside:avoid}
  .page + .page {break-before:page}
  article {height:131mm;padding:4mm 4mm 5mm;margin:0;break-inside:avoid;border-top:2pt solid}
  article + article {position:relative;margin-top:10mm}
  article + article::before {content:"";position:absolute;inset:-5.4mm 0 auto;border-top:.6pt dashed var(--line)}
  header {padding-bottom:2.6mm}
  strong {font-size:15pt}
  header span,h2 {font-size:9pt}
  b {font-size:14pt}
  a {grid-template-columns:minmax(0,1fr) 44mm;gap:6mm;margin:3mm 0 4mm}
  h3 {font-size:17pt}
  code {font-size:9pt;line-height:1.26;margin:2mm 0}
  .scan {text-decoration:none}
  ul {gap:2mm}
  li {padding:0}
  .solo article {height:269mm}
  .solo a {grid-template-columns:minmax(0,1fr) 53mm;margin:8mm 0}
  .solo li {position:relative;font-size:11pt}
  .solo li::after {content:"";position:absolute;inset:42% 0 29%;border-block:1px solid var(--line)}
}`;

  function render(items, lang, QrCode = root.qrcodegen?.QrCode) {
    if (lang !== "en" && lang !== "zh") throw new TypeError("Expected en or zh");
    if (!Array.isArray(items) || !items.length || items.length > P.limit) throw new RangeError("Invalid paper count");
    // Reparse even singletons. The canonical ID grammar excludes HTML delimiters.
    const ids = Array.from(items, item => item?.id);
    const papers = ids.length === 1 ? [P.source(ids[0])] : P.listOf(ids);
    if (!papers || papers.some((p,i) => !p || p.id !== ids[i])) throw new TypeError("Expected distinct canonical paper IDs");
    if (!QrCode) throw new Error("QR encoder unavailable");

    const t = (en, zh) => lang === "zh" ? zh : en;
    const title = t("Paper review cards","论文审读卡");
    const notes = [
      t("Claim and source location · page, figure or equation","命题与原文位置 · 页码、图号或公式"),
      t("Model and key assumption · inputs, units and prediction","模型与关键假设 · 输入、单位与预测"),
      t("Counterexample and control · what changed?","反例与对照 · 改动了什么，结论如何变化？")
    ];
    function card(paper, i) {
      const url = P.link(paper,lang);
      const n = number(i+1);
      const warning = P.needsEdition(paper) ? `<small>${t("No fixed edition. Record the arXiv version you read.","未指定版本，请记下实际阅读的 arXiv 版本。")}</small>` : "";
      return `<article>
<header><strong>OpenSciLang</strong><span>${t("Journal club","论文读书会")}</span>
<h2>${t("Paper","论文")} <b>${n}</b> / ${number(papers.length)}</h2></header>
<a href="${url}" rel="noreferrer" aria-labelledby="open-${n} ref-${n}">
<div>
<h3>${t("What could change the result?","什么会改变结论？")}</h3>
<code id="ref-${n}">${paper.label}</code>
${warning}
<p>${t("Choose a testable claim. Reproduce the calculation, then change one assumption. Save your first answer for another reader to check.","选一个可检验的命题。先复算，再只改变一个假设。保留首答，交给另一位读者复核。")}</p>
</div>
<div class="scan">${qrImage(url,QrCode)}<span id="open-${n}">${t("Open task ","打开题面 ")}${n} ↗</span></div>
</a>
<ul>${notes.map(note => `<li>${note}</li>`).join("")}</ul>
</article>`;
    }
    const pages = [], cards = papers.map(card);
    for (let i = 0; i < cards.length; i += 2) {
      pages.push(`<div class="page">${cards[i]}${cards[i+1] || ""}</div>`);
    }
    return `<!doctype html>
<html lang="${t("en","zh-CN")}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="referrer" content="no-referrer">
<meta http-equiv="Content-Security-Policy" content="default-src 'none';style-src 'unsafe-inline';base-uri 'none';form-action 'none'">
<title>${title} · OpenSciLang</title>
<style>${style}</style>
</head>
<body>
<main class="${papers.length === 1 ? "solo" : "club"}">
<div class="intro"><h1>${title}</h1>
<p>${t("Click a card to open its task online. To share on paper, print on A4 and scan the code.","点击题卡在线打开题面。用 A4 纸打印后，可扫码独立作答。")}</p></div>
${pages.join("\n")}
</main>
</body>
</html>\n`;
  }

  if (commonJS) module.exports = {render};
  else root.PaperHandout = {render};
})(globalThis);
