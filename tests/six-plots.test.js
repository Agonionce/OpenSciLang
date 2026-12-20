"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const {ranges} = require("../web/experiments/six-model.js");
const {render,signed} = require("../web/experiments/six-plots.js");

test("all settings produce finite geometry and preserve the two possible valley tracks at ties", () => {
  for (const [slug,{min,max,step}] of Object.entries(ranges)) {
    for (let value=min; value<=max; value+=step) {
      for(const lang of ["en","zh"]) {
        const svg = render(slug,value,lang);
        assert.doesNotMatch(svg,/NaN|Infinity|undefined|null|href|<script/);
        assert.match(svg,/<line /);
        if(slug==="frames") {
          assert.equal(svg.match(/<circle /g).length,value===410 || value===850 ? 5 : 4);
          assert.equal(svg.includes(lang==="zh"?">原谷<":">Original<"),value>850);
        }
        if(slug==="season") assert.match(svg,/1987[\s\S]*1963/);
      }
    }
  }
  assert.throws(()=>render("frames",411,"zh"),RangeError);
  assert.equal(signed(-0.000011205,6),"−0.000011");
  assert.equal(signed(0,6),"0.000000");
  assert.equal(signed(1220),"+1220");
  assert.match(render("axes",3,"en"),/Undefined/);
  assert.match(render("axes",3,"zh"),/无唯一均轴/);
});

test("experiment links, headings, feeds and the Python comparison exist without script execution", () => {
  const read = file => fs.readFileSync(path.join(__dirname,"..",file),"utf8");
  for(const prefix of ["","zh/"]) {
    const page = read(prefix+"six-checks.html");
    const ids = [...page.matchAll(/<article id="([^"]+)"/g)].map(match=>match[1]);
    assert.deepEqual(ids,Object.keys(ranges));
    for(const id of ids) {
      assert.ok(page.includes('href="#'+id+'"'));
      assert.ok(page.includes('id="'+id+'-title"'));
    }
    assert.ok(read(prefix+"index.html").includes('href="./six-checks.html#frames/900"'));
    assert.ok(page.includes("https://github.com/Ephemeral6/OpenSciLang/pull/479"));
    assert.ok(page.includes("−800 − (−440) = −360 pm"));
    assert.ok(read(prefix+"feed.xml").includes('/OpenSciLang/'+prefix+'six-checks.html'));
    assert.ok(page.includes("notebooks/six-checks.ipynb"));
    assert.ok(page.includes("10.5281/zenodo.1193656"));
    assert.ok(page.includes("CC BY-NC 4.0"));
    assert.ok(!page.includes("qrcodegen.js"));
  }
});
