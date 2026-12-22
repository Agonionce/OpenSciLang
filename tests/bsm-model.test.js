"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const {count} = require("../web/experiments/bsm-model.js");
const papers = require("../web/papers/paper-source.js");

test("only v1 links to the two readings and the actual task stays source-only", () => {
  const item = papers.source("2612.27739v1");
  assert.equal(papers.comparison(item), "bsm.html");
  for (const id of ["2612.27739", "2612.27739v2"]) assert.equal(papers.comparison(papers.source(id)), undefined);
  const read = path => fs.readFileSync(require.resolve("../"+path),"utf8").replaceAll("\r\n","\n");
  for (const lang of ["en","zh"]) {
    const selected = papers.readList("#set/3/2612.23707v1,2612.22924v1,2612.27739v1");
    const rows = papers.promptJSONL(selected.items,read("prompts/paper-"+lang+".txt").trimEnd());
    const task = JSON.parse(rows.trimEnd().split("\n")[2]).input;
    assert.ok(task.startsWith(item.url+"\n\n"));
    assert.doesNotMatch(task,/bsm\.html|MSSM|doublet|希格斯|casebook|5,235|3,271/i);
    if (lang === "en") assert.equal(task,read("casebook/bsm/prompt-en.txt"));
  }
});

function realTotal([v1, v2, v3, v4, m, y, gauge]) {
  return v1 + v2 + v3 + v4 + 2 * (m + y) + gauge;
}

test("SM and second-doublet counts follow the Higgs bilinears and Yukawa matrices", () => {
  for (let g = 1; g <= 4; g++) {
    const y = 3 * g * g; // three independent complex matrices per allowed Higgs
    const sm = [0, 1, 0, 1, 0, y, 5];
    assert.deepEqual(count("sm", g), {all: sm, even: sm});
    // The four real bilinears split into two even and two odd. Of their
    // ten unordered products, three even-even and three odd-odd survive.
    const {all, even} = count("doublet", g);
    assert.deepEqual(all, [0, 4, 0, 10, 0, 2 * y, 5]);
    assert.deepEqual(even, [0, 2, 0, 6, 0, y, 5]);
    assert.equal(realTotal(all) - 2 * realTotal(sm), 5);
    assert.ok(realTotal(even) < 2 * realTotal(sm));
  }
});

test("three-generation counts agree with arXiv:2612.27739v1 Table 2 and §3.1", () => {
  const kinds = ["sm", "doublet", "mssm"];
  const rows = kinds.map(kind => count(kind, 3));
  assert.deepEqual(rows.map(row => realTotal(row.all)), [61, 127, 5235]);
  // Separate calculations with just the discrete symmetry imposed.
  assert.deepEqual(rows.map(row => realTotal(row.even)), [61, 67, 3271]);
  assert.deepEqual(rows[2].all, [0, 61, 348, 3885, 7, 461, 5]);
  assert.deepEqual(rows[2].even, [0, 49, 108, 2689, 4, 206, 5]);
});

test("R-parity removes Higgs-slepton mixing and excludes lepton-higgsino masses", () => {
  for (let g = 1; g <= 4; g++) {
    const {all, even} = count("mssm", g);
    // Five Hermitian sfermion mass matrices and four Higgs bilinears.
    assert.equal(even[1], 5 * g * g + 4);
    assert.equal(all[1] - even[1], 2 * 2 * g); // two complex mixings per lepton family
    assert.equal(even[2], 2 * 3 * 2 * g * g); // two Higgs choices per complex trilinear
    assert.equal(even[4], 3 + 1); // gauginos and one higgsino pairing
    assert.equal(all[4] - even[4], g);
    // Higgs–matter and sfermion–higgsino terms each give 6g². The five
    // species couple to 3+2+2+2+1 gauginos. Higgs–higgsino adds 2×2×2.
    assert.equal(even[5], (6 + 6 + 10) * g * g + 8);
  }
});

test("window.BSM and CommonJS agree across all 12 inputs, with nonnegative integral sectors", () => {
  const window = {};
  vm.runInNewContext(fs.readFileSync(require.resolve("../web/experiments/bsm-model.js"), "utf8"), {window});
  for (const kind of ["sm", "doublet", "mssm"]) {
    for (let g = 1; g <= 4; g++) {
      const row = count(kind, g);
      assert.deepEqual(JSON.parse(JSON.stringify(window.BSM.count(kind, g))), row);
      assert.equal(row.all.length, 7);
      assert.equal(row.even.length, 7);
      for (const [i, n] of row.all.entries()) {
        assert.ok(Number.isSafeInteger(n) && Number.isSafeInteger(row.even[i]));
        assert.ok(n >= row.even[i] && row.even[i] >= 0);
      }
    }
  }
});

test("the bounded field inventory rejects unknown kinds and invalid generation counts", () => {
  for (const kind of ["", "SM", "constructor", "__proto__", ["sm"], null, undefined]) {
    assert.throws(() => count(kind, 3), RangeError);
  }
  for (const g of [-1, 0, 1.5, 5, 1e9, "3", true, null, undefined, Infinity, NaN]) {
    assert.throws(() => count("mssm", g), RangeError);
  }
});

// The real shared script and page controller on the page's own ids. #top is built by lang.js.
function openPage(lang, hash) {
  const read = path => fs.readFileSync(require.resolve("../"+path),"utf8");
  const element = () => Object.assign(new EventTarget(), {
    children:[], style:{}, dataset:{}, classList:{toggle() {}}, textContent:"",
    append(...nodes) { this.children.push(...nodes); },
    replaceChildren(...nodes) { this.children = nodes; },
    insertCell:element, cloneNode:element, setAttribute() {}, closest:() => null, querySelectorAll:() => [],
    focus() {}, select() {}
  });
  const ids = new Map([...read("bsm.html").matchAll(/\bid="([^"]+)"/g)].map(([,id]) => [id,element()]));
  const footer = element(), brand = element(), window = new EventTarget(), clipboard = {};
  const location = new URL("https://example.org/OpenSciLang/" + (lang === "zh" ? "zh/" : "") + "bsm.html" + hash);
  vm.runInNewContext(["web/shared/lang.js","web/experiments/bsm-model.js","web/experiments/bsm.js"].map(read).join("\n"), {
    URL, window, location, navigator:{language:"en",clipboard}, history:{replaceState(_s,_t,url) { location.hash = url; }},
    addEventListener:window.addEventListener.bind(window),
    document:{
      documentElement:{lang:lang === "zh" ? "zh-CN" : "en"}, createElement:element,
      getElementById:id => ids.get(id) || null, querySelector:() => brand,
      querySelectorAll:selector => selector.endsWith(" footer") ? [footer] : []
    }
  });
  window.scrollTo = () => {};
  const top = footer.children.flatMap(row => row.children).find(link => link.href === "#top");
  return {get:id => ids.get(id), window, location, clipboard, top};
}

test("Back to top keeps the inventory a shared link opened", () => {
  for (const lang of ["en","zh"]) {
    const {get,window,location,top} = openPage(lang,"#b1/mssm/3/1");
    assert.equal(get("total").textContent,"3,271");
    const click = Object.assign(new Event("click",{cancelable:true}),{button:0});
    if (top.dispatchEvent(click)) { // Follow the link as a browser would.
      location.hash = top.href;
      window.dispatchEvent(new Event("hashchange"));
    }
    assert.equal(location.hash,"#b1/mssm/3/1");
    assert.equal(get("total").textContent,"3,271");
  }
});

test("copying without clipboard access says what to do, and a later success clears the fallback", async () => {
  const {get,clipboard} = openPage("en","#b1/mssm/3/1");
  const copy = async writeText => {
    clipboard.writeText = writeText;
    await get("copy-state").onclick();
    return [get("feedback").textContent,get("manual").hidden];
  };
  const denied = async () => { throw Error("denied"); };
  assert.deepEqual(await copy(denied),["Copy the selected link below.",false]);
  assert.match(get("manual").value,/bsm\.html\?lang=en#b1\/mssm\/3\/1$/);
  assert.deepEqual(await copy(async () => {}),["Experiment link copied.",true]);
  assert.deepEqual(await copy(denied),["Copy the selected link below.",false]);
});
