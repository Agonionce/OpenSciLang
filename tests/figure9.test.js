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
    const quiz = table.figureCard(reset,zh,"link");
    assert.ok(doc.split("## ")[0].includes("](art/social/figure9-quiz.png)](" + quiz + ")"));
    const page = read((zh?"zh/":"")+"metrics.html");
    for(const id of ["embed","card-format","card-code","copy-card","card-preview","card-fallback"])
      assert.ok(page.includes('id="'+id+'"'));
  }
});

// Same two scripts as the iframe, with no main-site DOM, network or storage.
function openFrame(url, {embedded=true, blocked=false, navigator}={}) {
  const html = read("web/reports/figure9.html");
  const elements = new Map();
  for (const [,id] of html.matchAll(/ id="([^"]+)"/g)) {
    elements.set(id,{
      focus(){document.activeElement=this;}, select(){this.selected=true;},
      setAttribute(key,value){this[key]=value;},
      addEventListener(name,fn){this[name]=fn;}
    });
  }
  const document = {
    documentElement:{}, getElementById:id=>elements.get(id),
    querySelectorAll:()=>[],querySelector:()=>({})
  };
  const location = new URL(url);
  const replacements = [];
  const history = {replaceState(state,title,target) {
    replacements.push(target);
    if (blocked) throw new Error("History unavailable");
    location.href = new URL(target,location).href;
  }};
  const window = {location,history,navigator,addEventListener(name,fn){this[name]=fn;}};
  window.self = window;
  window.top = embedded ? {} : window;
  const context = vm.createContext({window,document,location,URL,history,self:window,top:window.top});
  for (const [,file] of html.matchAll(/<script defer src="([a-z0-9]+\.js)"/g))
    vm.runInContext(read("web/reports/"+file),context);
  return {get:document.getElementById,window,location,document,replacements};
}

test("invite a second reader to the visible table without forwarding a prediction or URL extras", async () => {
  for (const zh of [true,false]) for (const rule of ["nearest","truncate","half-up","half-even"]) {
    const {reset,control}=table.examples(rule);
    const url=new URL(table.figureCard(reset,zh,"link"));
    url.searchParams.set("private","note");
    const copied=[];
    const {get}=openFrame(url,{embedded:false,blocked:true,navigator:{
      clipboard:{writeText:value=>copied.push(value)}
    }});
    assert.equal(get("share").hidden,false);
    for (const row of [reset,control]) {
      get("yes").click();
      await get("share").click();
      assert.equal(copied.pop(),table.figureCard(row,zh,"link"));
      assert.ok(get("share-note").textContent);
      get("swap").click();
      assert.equal(get("share-note").textContent,"");
    }
    const frame=openFrame(url);
    assert.equal(frame.get("share").hidden,true);
    frame.get("swap").click();
    assert.equal(frame.get("open-quiz").href,table.figureCard(control,zh,"link"));
  }
});

test("native cancel leaves the clipboard alone and stale failures never expose another table", async () => {
  const {reset,control}=table.examples();
  const url=table.figureCard(reset,false,"link");
  let sent, copied=false;
  const {get}=openFrame(url,{embedded:false,navigator:{
    share:async payload=>{sent=payload;throw {name:"AbortError"};},
    clipboard:{writeText:()=>{copied=true;}}
  }});
  get("swap").click();
  get("no").click();
  await get("share").click();
  assert.equal(sent.url,table.figureCard(control,false,"link"));
  assert.equal(copied,false);
  assert.equal(get("manual-link").hidden,true);
  const manual=openFrame(url,{embedded:false}).get;
  await manual("share").click();
  assert.equal(manual("manual-link").value,url);
  assert.ok(manual("manual-link").selected);
  manual("swap").click();
  assert.equal(manual("manual-link").value,"");
  assert.equal(manual("manual-link").hidden,true);
  let deny;
  const stale=openFrame(url,{embedded:false,navigator:{
    share:()=>new Promise((_,reject)=>{deny=reject;})
  }}).get;
  const action=stale("share").click();
  stale("swap").click();
  deny(new Error("Denied"));
  await action;
  assert.equal(stale("manual-link").hidden,true);
});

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

test("a standalone swap shares the visible table and returns to the original trial", () => {
  const {reset,control} = table.examples();
  for (const [first,other,zh] of [[reset,control,false],
      [table(2940,2940,146999,"truncate"),table.examples("truncate").reset,true]]) {
    const url = new URL(table.figureCard(first,zh,"link"));
    url.searchParams.set("lesson","9");
    const page = openFrame(url,{embedded:false});
    const {get,location} = page;
    for (const row of [other,first]) {
      get("yes").click();
      get("swap").focus();
      get("swap").click();
      url.hash = new URL(table.trialLink(row,zh)).hash;
      assert.equal(location.href,url.href);
      assert.equal(get("feedback").hidden,true);
      assert.equal(page.document.activeElement,get("yes"));
      assert.equal(get("replay").href,table.trialLink(row,zh));
      assert.ok(get("language").href.endsWith(url.hash));
      const fresh = openFrame(location.href,{embedded:false});
      for (const id of ["tn","fp","fn","tp","assumptions"])
        assert.equal(fresh.get(id).textContent,get(id).textContent);
      assert.equal(fresh.get("feedback").hidden,true);
    }
    assert.equal(page.replacements.length,2);
  }
});

test("embedded and history-blocked readers can still swap and answer", () => {
  const {reset,control} = table.examples();
  const url = table.figureCard(reset,false,"link");
  for (const embedded of [true,false]) {
    const {get,location,replacements} = openFrame(url,{embedded,blocked:true});
    get("swap").click();
    assert.equal(location.href,url);
    if (embedded) assert.equal(replacements.length,0);
    assert.equal(get("replay").href,table.trialLink(control,false));
    get("yes").click();
    assert.match(get("verdict").textContent,/Correct/);
    get("swap").click();
    assert.equal(get("replay").href,table.trialLink(reset,false));
  }
});
