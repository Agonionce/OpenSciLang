"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const table = require("../web/reports/metrics.js");
const read = file => fs.readFileSync(path.join(__dirname, "..", file), "utf8");

test("the card preserves the exact experiment without revealing the answer", () => {
  const card = table.figureCard;
  for (const rule of ["nearest","truncate","half-up","half-even"]) {
    for (const row of [...Object.values(table.examples(rule)),table(2940,1496,130047,rule)]) {
      for (const zh of [true,false]) {
        const link = card(row,zh,"link");
        assert.deepEqual(table.parseTrial(new URL(link).hash), row);
        assert.equal(new URL(link).searchParams.get("lang"),zh?"zh":"en");
        const html = card(row,zh,"html");
        assert.ok(html.includes('src="' + link + '"') && html.includes('href="' + link + '"'));
        assert.match(html, /sandbox="allow-scripts allow-popups allow-popups-to-escape-sandbox"/);
        assert.ok(!html.includes("allow-same-origin"));
        assert.ok(card(row,zh,"jupyter").includes(html));
        assert.ok(card(row,zh,"markdown").includes("](" + link + ")"));
        assert.equal(html.includes(zh ? "图 9 原表" : "Figure 9"),row.published);
        assert.ok(!html.includes(row.tss.toFixed(6)));
      }
    }
  }
  const row = table.examples().control;
  assert.throws(()=>card({...row,rule:"invalid"},false,"html"),RangeError);
  assert.throws(()=>card({...row,counts:{...row.counts,fn:"2940"}},false,"jupyter"),RangeError);
  assert.throws(()=>card(row,true,"unknown"),RangeError);
  const extra = {...row, published:true,counts:{...row.counts,tss:"'''",tn:"<a>"}};
  assert.equal(card(extra,false,"jupyter"),card(row,false,"jupyter"));
});

test("the notebook and both readmes use the same published counts", () => {
  const {reset} = table.examples();
  const book = JSON.parse(read("notebooks/figure9.ipynb"));
  const code = book.cells.find(c=>c.id==="quiz").source.join("");
  assert.equal(code,table.figureCard(reset,false,"jupyter"));
  for (const zh of [false,true]) {
    const doc = read(zh?"README.zh-CN.md":"README.md");
    assert.ok(doc.includes(table.figureCard(reset,zh,"link")));
    const page = read((zh?"zh/":"")+"metrics.html");
    for(const id of ["embed","card-format","card-code","copy-card","card-preview","card-fallback"])
      assert.ok(page.includes('id="'+id+'"'));
  }
});

// Same two scripts as the iframe, with no main-site DOM, network or storage.
function openFrame(url) {
  const html = read("web/reports/figure9.html");
  const elements = new Map();
  for (const [,id] of html.matchAll(/ id="([^"]+)"/g)) {
    elements.set(id,{
      focus(){}, setAttribute(key,value){this[key]=value;},
      addEventListener(name,fn){this[name]=fn;}
    });
  }
  const document = {
    documentElement:{}, getElementById:id=>elements.get(id),
    querySelectorAll:()=>[],querySelector:()=>({})
  };
  const location = new URL(url);
  const window = {addEventListener(name,fn){this[name]=fn;}};
  const context = vm.createContext({window,document,location,URL});
  for (const [,file] of html.matchAll(/<script defer src="([a-z0-9]+\.js)"/g))
    vm.runInContext(read("web/reports/"+file),context);
  return {get:document.getElementById,window,location};
}

test("an isolated reader can answer, compare, return and change languages near a rounding cut", () => {
  for (const zh of [true,false]) {
    const row = table(2940,2940,146999,"truncate");
    const {get,window,location} = openFrame(table.figureCard(row,zh,"link"));
    assert.equal(get("feedback").hidden,true);
    get("yes").click();
    assert.equal(get("feedback").hidden,false);
    assert.match(get("verdict").textContent,/Correct|答对/);
    assert.ok(get("language").href.endsWith(location.hash));
    get("swap").click();
    assert.equal(get("feedback").hidden,true);
    assert.equal(get("replay").href,table.trialLink(table.examples("truncate").reset,zh));
    get("swap").click();
    assert.equal(get("replay").href,table.trialLink(row,zh));
    location.hash = "#m1/truncate/2940/2940/147000";
    window.hashchange();
    get("yes").click();
    assert.match(get("verdict").textContent,/Look again|再看/);
    location.hash = "#m1/bad";
    window.hashchange();
    assert.equal(get("invalid").hidden,false);
    assert.equal(get("replay").href,table.trialLink(table.examples().reset,zh));
  }
});
