"use strict";
const {test} = require("node:test");
const assert = require("node:assert/strict");
const {spawnSync} = require("node:child_process");
const {readFileSync, readdirSync} = require("node:fs");
const path = require("node:path");
const {budget, front, sensorGrid, sensorState} = require("../web/research/research-field.js");
const {discovery} = require("../web/research/research-layer.js");
const {cases} = require("../web/research/research-l5.js");

test("source-only CLI matches the website for every edition and language", () => {
  const cli = (...args) => spawnSync(process.execPath, [require.resolve("../research.cjs"), "discover", ...args], {encoding:"utf8"});
  const list = discovery(cases);
  const dir = path.join(__dirname,"..","prompts","discovery");
  const index = readFileSync(path.join(dir,"README.md"),"utf8");
  assert.equal(readdirSync(dir).filter(f => f.endsWith(".txt")).length, list.length*2);
  const lines = cli().stdout.trimEnd().split("\n");
  assert.equal(lines.length, 9);
  assert.equal(list[4].id, "discovery-5");
  assert.match(list[4].sources[0].url, /acp-19-5005-2019.pdf$/);
  assert.equal(list[5].id, "discovery-6");
  assert.match(list[5].sources[0].url, /10\/14\/2455$/);
  assert.equal(list[6].id, "discovery-7");
  assert.equal(list[7].id, "discovery-8");
  assert.equal(list[8].id, "discovery-9");
  assert.match(list[8].sources[0].url, /amt-12-6465-2019.pdf$/);
  assert.deepEqual(list[7].sources, [{
    label:"Zhang et al. · Sensors (2020)", url:"https://www.mdpi.com/1424-8220/20/5/1490"
  }]);
  assert.deepEqual(list[6].sources, [{
    label:"Susanto, Pan & Devlin · Remote Sensing 11 (2019)",
    url:"https://www.mdpi.com/2072-4292/11/1/5"
  }]);
  for (const [i, paper] of list.entries()) {
    assert.equal(lines[i], [i+1,paper.title.en,paper.sources[0].url].join("\t"));
    for (const lang of ["en","zh"]) {
      const result = cli(String(i+1),lang);
      assert.equal(result.status,0);
      assert.equal(result.stdout.trimEnd(),paper.prompt[lang]);
      const name = String(i+1).padStart(2,"0")+"-"+lang+".txt";
      const plain = readFileSync(path.join(dir,name),"utf8");
      assert.equal(plain,result.stdout);
      assert.deepEqual(plain.match(/https?:\/\/\S+/g),[paper.sources[0].url]);
      assert.ok(index.includes("https://ephemeral6.github.io/OpenSciLang/prompts/discovery/"+name));
    }
  }
  for (const args of [["0"], ["10"], ["07"], ["1","constructor"], ["7","en","answer"]]) {
    const result = cli(...args);
    assert.equal(result.status,2);
    assert.equal(result.stdout,"");
  }
});

test("sensor completions preserve the published cross and test both open ends", () => {
  for (let t = 0; t <= 333; t++) {
    const {cells, positive, decreasing} = sensorGrid(t);
    assert.equal(cells.flat().filter(c => c.printed).length,8);
    assert.deepEqual(cells[0].map(c => c.value), [446,439,399,360]);
    assert.deepEqual(cells.map(row => row[1].value), [439,437,420,395,333]);
    assert.equal(cells[4][3].value,t);
    assert.equal(positive,t > 0);
    assert.equal(decreasing,t < 333);
    for (const [i,row] of cells.entries()) for (const [j,cell] of row.entries()) {
      assert.equal(cell.printed, i === 0 || j === 1);
      if (i) assert.ok(cell.value < cells[i-1][j].value);
      if (j) assert.equal(cell.value < row[j-1].value, i !== 4 || t !== 333);
    }
  }
  for (const bad of [-1,334,1.5,"254",false,NaN]) assert.throws(()=>sensorGrid(bad),RangeError);
});

test("the best missing measurement separates the two fixed models by 53", () => {
  const a = sensorGrid(254).cells.flat(), b = sensorGrid(307).cells.flat();
  const gaps = b.map((c,i) => Math.abs(c.value - a[i].value));
  assert.equal(Math.max(...gaps),53);
  assert.equal(gaps.indexOf(53),19);
  assert.equal(gaps.filter(d=>d===53).length,1);
  for (const [i,c] of b.entries()) {
    assert.equal(c.contrast, a[i].contrast);
    assert.ok(Math.abs(c.value - a[i].value - c.contrast) < 1e-12);
  }
  assert.equal(b[19].contrast/8,6.625);
  assert.equal(4*6.625,53-4*6.625);
  assert.ok(b[16].contrast < 0);
});

test("a different construction and a multiplicative sensor model also fit", () => {
  const a = [439,437,420,395,333], b = [446,439,399,360];
  // Scale the multiplicative model by 439. Keep the comparison exact.
  const ratios = a.map(x => b.map(y => x*y));
  const gaps = ratios.flatMap((row,i) => row.map((v,j) => Math.abs(v-439*(a[i]+b[j]-439))));
  assert.equal(ratios[4][3],119880);
  assert.equal(Math.max(...gaps),8374);
  assert.equal(gaps.indexOf(8374),19);
  assert.equal(gaps.filter(g=>g===0).length,8);
  // At e=3 the four-reading intervals overlap for multiplication but not for #410.
  assert.ok(8374 < 8*3*439 && 8*3 < 53);
  // Sample fractional corners arbitrarily close to the boundaries of the open interval.
  for (const x of [0.000001,254,119880/439,307,332.999999]) {
    const bottom = [340,333,(333+x)/2,x];
    const rows = a.map(r => b.map((top,j) => ((r-333)*top+(439-r)*bottom[j])/106));
    assert.deepEqual(rows[0],b);
    assert.deepEqual(rows.map(row => row[1]),a);
    assert.ok(Math.abs(rows[4][3]-x)<1e-12);
    for (const [i,row] of rows.entries()) for (const [j,v] of row.entries()) {
      assert.ok(v>0 && (!i || v<rows[i-1][j]) && (!j || v<row[j-1]));
    }
  }
});

test("the two printed schedules disagree independently of clamp spacing", () => {
  const step = Math.PI / (6*90);
  assert.equal((4*Math.PI/3)/(Math.PI/6),8);
  assert.equal(57/9.5,6);
  // Conditional secant from an agent's approximate plot reading, not a regression.
  assert.equal((41.5/(16*step)).toFixed(1),"445.8");
  assert.equal((1/(16*step)).toFixed(1),"10.7");
});

test("only valid sensor replays open the comparison", () => {
  assert.deepEqual(sensorState("#sensor"),[254,2,2]);
  assert.deepEqual(sensorState("#sensor/333/0/1"),[333,0,1]);
  assert.deepEqual(sensorState("#sensor/0/4/0"),[0,4,0]);
  for (const hash of ["#discovery-8","#sensor/334/1/0","#sensor/0/5/3","#sensor/2/3/4",
    "#sensor/-1/0/1","#sensor/100/2/2/x","#sensor/3.5/1/1"]) assert.equal(sensorState(hash),null);
});

test("Table 5 liquid cases exclude 9 and 12 and retain the half-digit tie", () => {
  const rows = budget(100);
  assert.deepEqual(rows.map(r => r.id), [1,2,3,4,5,6,7,8,10,11,13]);
  assert.deepEqual(rows.map(r => r.gain/100), [107,178,135,122,183,239,108,113,276,130,190]);
  assert.deepEqual(rows.map(r => r.supply/100), [281,290,100,144,290,262,776,169,241,139,411]);
  assert.deepEqual(rows.filter(r => r.low > 0).map(r => [r.id,r.excess,r.low]), [[3,3500,3350],[10,3500,3350]]);
  for (let d = 50; d <= 120; ++d) {
    const data = budget(d);
    assert.equal(data.some(r => r.excess > 0), d > 10000/135);
    assert.equal(data.some(r => r.low > 0), d > 75);
    assert.equal(data[2].low, 134*d - 10050);
  }
  assert.equal(budget(75)[2].excess,125);
  assert.equal(budget(75)[2].low,0);
  for (const invalid of [49,121,75.1,"75",NaN]) assert.throws(() => budget(invalid),RangeError);
});

test("the printed power and the moving-frame equation differ even after restoring time", () => {
  const {height, time} = front(12,true);
  assert.equal(height,1);
  const hzz = -1/(3*time);
  // At z=0 the slope vanishes. Compare the second derivatives in Eq. 17 and Eq. 22.
  assert.equal(2*height*hzz,-16/81);
  assert.equal(hzz/(2*Math.sqrt(height)),-4/81);
});

test("the frame changes both profiles, leaves the lab residual invariant and preserves area", () => {
  for (let i=4; i<=16; ++i) {
    const lab = front(i,false), shifted = front(i,true);
    for (const f of [lab,shifted]) {
      assert.equal((f.right - f.left) * f.height * 2/3,6);
      assert.equal(f.centre - f.control,f.time);
      assert.equal(f.centre - f.left,3*f.s);
      // At x=s, for the untranslated control evaluate h_t + h_x - h_x² - h h_xx.
      const x = f.s, t = f.time;
      const ht = -0.5/t**(4/3) + x*x/(6*t*t);
      const h = f.height - x*x/(6*t), hx = -x/(3*t);
      assert.ok(Math.abs(f.residual - (ht + hx - hx*hx + h/(3*t))) < 1e-13);
    }
    assert.equal(lab.left-shifted.left,lab.time);
    assert.equal(shifted.centre,0);
    assert.equal(lab.control,0);
    assert.equal(Math.sign(lab.speed),Math.sign(i-8));
    assert.ok(shifted.speed < 0);
  }
  assert.deepEqual([4,8,16].map(i => front(i,false).left), [-11/8,-2,2]);
  for (const invalid of [0,3,4.2,17,Infinity]) assert.throws(() => front(invalid,true),RangeError);
});
