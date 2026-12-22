"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const {ranges, calculate, coefficient} = require("../web/experiments/six-model.js");

const read = file => fs.readFileSync(path.join(__dirname, "..", file), "utf8");
// Compare saved observations and plain data only. No notebook code is evaluated.
const {cells} = JSON.parse(read("notebooks/six-checks.ipynb"));
const cell = name => cells.find(c => c.id === name + "-test");
const saved = name => cell(name).outputs[0].text.join("");
const signed = (x,digits) => (x >= 0 ? "+" : "") + x.toFixed(digits);

// Match one observation by its label, ignoring column padding and row order.
function checkRow(name,label,expected) {
  const rows = saved(name).split("\n").map(line => line.trim().replace(/\s+/g," "));
  assert.deepEqual(rows.filter(line => line.startsWith(label+" ")),[label+" "+expected],name+" "+label);
}

const near = (a,b,e=1e-12) => assert.ok(Math.abs(a-b) < e, a+" vs "+b);

test("the browser and Node accept the same six integer scales", () => {
  const context = {window:{}};
  vm.runInNewContext(read("web/experiments/six-model.js"),context);
  const browser = context.window.SixModel;
  assert.deepEqual(Object.keys(ranges), ["frames","axes","drag","soil","season","energy"]);
  for (const [slug,{min,max,step,initial}] of Object.entries(ranges)) {
    assert.deepEqual(JSON.parse(JSON.stringify(browser.calculate(slug,initial))),calculate(slug,initial));
    for (const bad of [min-1,max+1,min+0.1,String(initial),true,null,undefined,Infinity,NaN]) {
      assert.throws(() => calculate(slug,bad),RangeError);
    }
  }
  for (const bad of ["", "constructor", "__proto__", "toString", ["axes"], null]) {
    assert.throws(() => calculate(bad,0),RangeError);
  }
  assert.throws(() => calculate("frames",785),RangeError);
});

test("every frame step returns all nearest orders including both distinct half-period ties", () => {
  function nearest(d) {
    const all = [-2,-1,0,1,2].map(k => d + k * 1700);
    return all.filter(x => all.every(y => Math.abs(x) <= Math.abs(y)));
  }
  // Direct reaches half a period at 850 - 440 pm, via nitrogen at 850 pm.
  // Classify by these physical thresholds independently of the returned tracks.
  const counts = {"same-order":0, tie:0, different:0, "both-shifted":0};
  for (let d=0; d<=1000; d+=10) {
    const {via,last,direct,sameOrder,match} = calculate("frames",d);
    const expected = d < 410 ? "same-order" : d === 410 ? "tie"
      : d < 850 ? "different" : d === 850 ? "tie" : "both-shifted";
    assert.equal(sameOrder,d - (-440),d+" pm reference");
    assert.equal(match,expected,d+" pm order");
    counts[match]++;
    assert.deepEqual(last,nearest(d));
    assert.deepEqual(via,nearest(440).flatMap(x => nearest(d).map(y => x+y)));
    assert.deepEqual(direct,nearest(d+440));
  }
  assert.deepEqual(counts,{"same-order":41, tie:2, different:43, "both-shifted":15});
  for (const [d,reference,endpoint] of [[860,1300,-400],[900,1340,-360]]) {
    const {sameOrder,via,direct,match} = calculate("frames",d);
    assert.deepEqual([sameOrder,via,direct,match],[reference,[endpoint],[endpoint],"both-shifted"]);
  }
  assert.deepEqual(calculate("frames",410).direct,[-850,850]);
  assert.deepEqual(calculate("frames",850).via,[-410,1290]);
  for (const d of [780,850,900]) {
    const {last,direct} = calculate("frames",d);
    assert.ok(saved("valley").includes("[440] ["+last.join(", ")+"]\ndirect / 跳帧 ["+direct.join(", ")+"]"));
  }
  const row = calculate("frames",900);
  assert.ok(saved("valley").includes("Original / 原谷 "+row.sameOrder+" pm · Both tracks / 两条路径 "+row.via[0]+" pm"));
});

test("pair distance and axial radius can disagree, and a zero resultant has no mean", () => {
  for (const [i,axis,radius,pair] of [[0,128.55,25.55,37],[1,177.28,19.72,31],[2,177.28,19.72,31]]) {
    const row = calculate("axes",i);
    near(row.axis,axis,0.005);
    near(row.radius,radius,0.005);
    assert.equal(row.pair,pair);
    assert.ok(row.radius < 30 && row.pair > 30);
    if (i < 2) checkRow("axis",i === 0 ? "ESI21 L" : "ESI50 L",
      `mean ${row.axis.toFixed(2)}°, pair ${pair.toFixed(2)}°, radius ${row.radius.toFixed(2)}°`);
  }
  assert.deepEqual(calculate("axes",1).angles,[170,17,166]);
  assert.deepEqual(calculate("axes",2).angles,[170,197,166]);
  near(calculate("axes",1).axis,calculate("axes",2).axis);
  assert.deepEqual(calculate("axes",3),{angles:[0,60,120],axis:null,radius:null,pair:60});
});

test("the two analytic drag slopes agree with independent centered differences", () => {
  const u = 7.95, h = 0.0001;
  for (let i=-30; i<=30; i++) {
    const {low,high,bend,full,increment} = calculate("drag",i);
    assert.equal(bend,i/100);
    assert.equal(low,0.7);
    assert.equal(high,0.7);
    near(coefficient((u + 13.06)/2,bend),0.70 + bend/4);
    function slope(offset) {
      const force = x => coefficient(x,bend) * (x*x - offset*offset) / 2;
      return (force(u+h) - force(u-h)) / (2*h*u);
    }
    near(full,slope(0),1e-9);
    near(increment,slope(u),1e-9);
    if (i % 15 === 0 && Math.abs(i) <= 15) {
      checkRow("drag",signed(bend,2),
        [low.toFixed(2),high.toFixed(2),full.toFixed(4),increment.toFixed(4)].join(" "));
    }
  }
  assert.throws(() => coefficient(NaN,0),RangeError);
  assert.throws(() => coefficient(9,"0.15"),RangeError);
});

test("power ranking agrees with the magnitude of the complex reflection amplitude", () => {
  function power(a,b) {
    const magnitude = (a*a+b*b)**0.25, phase = Math.atan2(-b,a)/2;
    const x = magnitude*Math.cos(phase), y = magnitude*Math.sin(phase);
    return (Math.hypot(1-x,y)/Math.hypot(1+x,y))**2;
  }
  for (let i=197; i<=237; i++) {
    const {real,lossy,lossless} = calculate("soil",i);
    assert.equal(real,i/10);
    near(lossy,power(real,10)-power(22.8,5.7));
    near(lossless,power(real,0)-power(22.8,0));
    if (i === 217 || i === 200) {
      const label = "HP real "+real.toFixed(1)+" loss × ";
      checkRow("soil",label+"1","HP − OECP "+signed(lossy,6));
      checkRow("soil",label+"0","HP − OECP "+signed(lossless,6));
      assert.equal(lossy * lossless < 0,i === 217);
    }
  }
});

test("all four seasons use the published 14 rows in hundredths of a degree", () => {
  const rows = new Map();
  for (const line of cell("ocean").source) {
    const match = line.match(/^\s*(\d{4}): (\[[0-9, -]+\]),/);
    if (match) rows.set(Number(match[1]),JSON.parse(match[2]));
  }
  assert.equal(rows.size,14);
  for (let start=7; start<=10; start++) {
    const {gap,epw,cpw} = calculate("season",start);
    assert.deepEqual(epw.map(r => r.year),[1965,1972,1976,1982,1987,1997,2015]);
    assert.deepEqual(cpw.map(r => r.year),[1963,1969,1991,1994,2002,2004,2009]);
    for (const {year,value} of [...epw,...cpw]) {
      const window = rows.get(year).slice(start-7,start-4);
      near(value,window.reduce((a,b) => a+b,0)/300);
    }
    near(gap,Math.min(...epw.flatMap(a => cpw.map(b => a.value-b.value))));
    near(gap,[64,84,40,-57][start-7]/300);
    if (start === 7 || start === 10) checkRow("ocean",`months ${start}–${start+2}`,
      `margin ${signed(gap,4)} °C separable ${gap > 0 ? "True" : "False"}`);
  }
  const all = month => {
    const {epw,cpw} = calculate("season",month);
    return [...epw,...cpw];
  };
  const late = all(10);
  const changed = all(7).filter((r,i) => r.value * late[i].value < 0).map(r => r.year);
  assert.deepEqual(changed,[1969,2002,2009]);
  checkRow("ocean","changes of sign / 变号","["+changed.join(", ")+"]");
});

test("one conditional reconstruction can disagree locally even with a zero-gap control", () => {
  for (const i of [0,1]) {
    const {u,v,w,stored,estimate,gap} = calculate("energy",i);
    near((u+v+w)/2,stored);
    near(estimate-stored,(v-w)/2);
    near(gap,(v-w)/(2*stored));
    assert.ok(saved("wake").includes("inferred W "+w.toFixed(6)+"   estimate "+estimate.toFixed(6)+" m²/s²   gap +"+(100*gap).toFixed(1)+"%"));
  }
  near(calculate("energy",0).gap,166477/633846);
  assert.equal(calculate("energy",1).gap,0);
});
