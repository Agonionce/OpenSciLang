"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const P = require("../web/papers/paper-source.js");
const {render} = require("../web/papers/paper-handout.js");
const read = file => fs.readFileSync(path.join(__dirname,"..",file),"utf8");
const QR = vm.runInNewContext(read("vendor/qrcodegen.js") + "\nqrcodegen.QrCode");

function checkImage(card, url) {
  // Read the actual black modules in the SVG, including the four-module quiet zone.
  const qr = QR.encodeText(url, QR.Ecc.MEDIUM);
  const side = qr.size + 8;
  assert.ok(card.includes('viewBox="0 0 ' + side + ' ' + side + '"'));
  const d = card.match(/<path fill="black" d="([^"]+)"/)[1];
  const rows = Array.from({length:side},() => Array(side).fill(false));
  const residue = d.replace(/M(\d+) (\d+)h(\d+)v1H(\d+)z/g, (_,x,y,len,end) => {
    assert.equal(x,end);
    assert.ok(+x + +len <= side);
    rows[y].fill(true,+x,+x + +len);
    return "";
  });
  assert.equal(residue,"");
  rows.forEach((row,y) => row.forEach((dark,x) => assert.equal(dark,qr.getModule(x-4,y-4))));
}

test("each printed card links and scans to just its own unspoiled task", () => {
  const items = P.listOf(["10.1234/A(B)/C;D:7","1109.4897v2","astro-ph/0206228v1"]);
  for (const lang of ["en","zh"]) {
    const html = render(items, lang, QR);
    assert.ok(html.includes(lang === "zh" ? '<html lang="zh-CN">' : '<html lang="en">'));
    assert.doesNotMatch(html, /<small>|#set\/|research\.html|community\.html/);
    const cards = html.split("<article>").slice(1);
    assert.equal(cards.length,items.length);
    cards.forEach((card,i) => {
      const url = P.link(items[i],lang);
      assert.equal(card.match(/href="([^"]+)"/)[1],url);
      assert.ok(card.includes(items[i].label));
      assert.ok(card.includes("<b>0" + (i+1) + "</b> / 03"));
      checkImage(card,url);
    });
  }
});

test("one unpinned preprint keeps its warning and leaves metadata and drafts behind", () => {
  for (const id of ["1109.4897", "10.48550/arXiv.1109.4897"]) {
    const item = {id, label:"<script>private</script>",url:"https://private.local",title:"private title",
      filename:"private.bib",answer:"private draft",kind:"private"};
    for (const lang of ["en","zh"]) {
      const html = render([item],lang,QR);
      assert.equal(html,render([P.source(id)],lang,QR));
      assert.ok(html.includes(lang === "zh" ? "未指定版本" : "No fixed edition"));
      assert.match(html,/default-src 'none'/);
      assert.doesNotMatch(html,/private|<script|<link|<img|\bsrc=|@import|url\(/i);
    }
  }
});

test("A4 groups carry two papers each and preserve odd and maximum class sizes", () => {
  const papers = Array.from({length:P.limit},(_,i) => P.source("10.1234/paper-"+i));
  for (const n of [1,3,9,20]) {
    const html = render(papers.slice(0,n),"en",QR);
    assert.match(html,/@page\s*\{size:A4 portrait/);
    const pages = html.split('<div class="page">').slice(1);
    assert.equal(pages.length,Math.ceil(n/2));
    pages.forEach((page,i) => assert.equal(page.match(/<svg /g).length,Math.min(2,n-2*i)));
    assert.deepEqual([...html.matchAll(/href="([^"]+)"/g)].map(m => m[1]),
      papers.slice(0,n).map(item => P.link(item,"en")));
  }
});

test("reject partial lists, duplicates and unchecked IDs before making a card", () => {
  const item = P.source("10.1234/ABC");
  for (const items of [null, [], [item,null], new Array(2), Array(21).fill(item),
    [item,P.source("10.1234/abc")], [{id:"10.1234/<script>"}], [{id:item.url}], [{id:" "+item.id}]]) {
    assert.throws(() => render(items,"en",QR),/paper count|canonical paper IDs/);
  }
  assert.throws(() => render([item],"fr",QR),/en or zh/);
});

test("browser module supports a late local QR encoder and the longest accepted DOI", () => {
  const context = vm.createContext({PaperSource:P});
  vm.runInContext(read("web/papers/paper-handout.js"),context);
  const item = P.source("10.1234/" + ")".repeat(312));
  assert.throws(() => context.PaperHandout.render([item],"en"),/QR encoder unavailable/);
  context.qrcodegen = {QrCode:QR};
  const html = context.PaperHandout.render([item],"en");
  checkImage(html,P.link(item,"en"));
});
