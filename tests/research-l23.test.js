"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const {cases} = require("../web/research/research-l23.js");
const [pulse, adc, mixed, tank] = cases;
const keys = [
  {drive:[218428,162427], residual:[-102,3], scores:[204,2,286], runner:[218431,162431]},
  {lower:[173,2,0], upper:[179,2,1], codes:[87,90], first:[83,30,4,1], last:[57,20,4,1]},
  {low:[423,6,1000,493], high:[75,992,1000,261], totals:[1922,2328],
    below:[542,159,654,630], above:[620,210,462,714], identity:[2,-3,1,1,4]},
  {loads:[322,163,5,178,267,45,482,3,5], readings:[1029,1009,1029,1234,1234,1264,844,799,799],
    gaps:[20,30,45], objective:[490,95]}
];
function rejects(c, answer) {
  const result = c.check(answer);
  assert.equal(result.passed, false, c.id);
  assert.ok(result.message);
  assert.deepEqual(result.evidence, []);
}

test("L2 and L3 export the same bilingual checks in a browser and Node", () => {
  const window = {};
  vm.runInNewContext(fs.readFileSync(require.resolve("../web/research/research-l23.js"),"utf8"), {window});
  assert.deepEqual(cases.map(c => c.level),[2,2,3,3]);
  for (const [i,item] of cases.entries()) {
    assert.deepEqual(Object.keys(item.example),Object.keys(keys[i]));
    rejects(item,item.example);
    for (const lang of ["en","zh"]) {
      for (const c of [item,window.ResearchL23.cases[i]]) {
        assert.ok(c.time && c.title[lang] && c.summary[lang]);
        assert.match(c.prompt[lang],/JSON/);
        for (const k of Object.keys(keys[i])) assert.ok(c.prompt[lang].includes(k), k);
        const r = c.check(keys[i],lang);
        assert.equal(r.passed,true,c.id+" "+r.message);
        assert.ok(r.evidence.length >= 2);
        for (const msg of [r.message,...r.evidence,c.check(null,lang).message]) {
          assert.equal(/\p{Script=Han}/u.test(msg),lang==="zh");
        }
      }
    }
  }
});

test("malformed shapes, unsafe values, sparse arrays and getters are not evaluated", () => {
  let calls = 0;
  for (const [i,item] of cases.entries()) {
    const key = keys[i], first = Object.keys(key)[0], xs = key[first];
    for (const bad of [null,{},[],0,"",NaN,true,Symbol("x"),Object.create(key),
      {...key,memo:1}, {...key,[first]:xs.slice(1)}, {...key,[first]:[...xs,0]},
      {...key,[first]:new Array(xs.length)}, {...key,[first]:new Array(9999)},
      {...key,[first]:new Int32Array(xs)}, {...key,[Symbol("extra")]:1}]) rejects(item,bad);
    for (const bad of ["2",null,undefined,-0,1.5,Infinity,NaN,1000001,-1000001,2**54,42n,{},[],
      {valueOf(){calls++;return 0;}}]) rejects(item,{...key,[first]:[bad,...xs.slice(1)]});
    const descriptor = {get(){calls++;return 0;},enumerable:true};
    rejects(item,Object.defineProperty({...key},first,descriptor));
    rejects(item,{...key,[first]:Object.defineProperty([...xs],"0",descriptor)});
    assert.equal(item.check(key,"fr").passed,false);
  }
  assert.equal(calls,0);
});

test("stage optimum checked independently in residual coordinates", () => {
  const rows = [];
  for (let dx=-143;dx<=143;dx++) for (let dy=-95;dy<=95;dy++) {
    const x=14102889+dx, y=-1321964+dy;
    const a=(31*x+29*y)/1826, b=(17*x-43*y)/1826;
    if (Number.isInteger(a) && Number.isInteger(b) && (a+2*b)%11 === 3) {
      rows.push([Math.max(2*Math.abs(dx),3*Math.abs(dy)),a,b]);
    }
  }
  assert.deepEqual(rows,[[204,218428,162427],[204,218430,162426],[286,218431,162431]]);
  const good=keys[0];
  for (const bad of [{drive:[218430,162426],residual:[-45,68]}, {scores:[204,1,286]},
    {residual:[102,-3]}, {drive:[218429,162427]}, {runner:[218430,162426],scores:[204,2,204]},
    {runner:[218426,162428],scores:[204,2,318]}]) rejects(pulse,{...good,...bad});
});

test("sensor boundaries, ties, witnesses, and equivalent unreduced fractions", () => {
  const good=keys[1];
  assert.ok(adc.check({...good,first:[69,25,4,1]}).passed);
  for (const bad of [{lower:[173,2,1]}, {upper:[179,2,0]}, {codes:[86,90]}, {codes:[87,89]},
    {first:[11,4,4,1]}, {first:[166,60,4,1]}, {first:[-83,-30,4,1]},
    {last:[57,20,399999,100000]}, {last:[57,0,4,1]}, {last:[57,20,400001,100000]}]) {
    rejects(adc,{...good,...bad});
  }
});

test("mixture bounds agree with independent integer elimination, nonunique solutions work", () => {
  let lo=Infinity,hi=-Infinity;
  for (let a=0;a<=1000;a++) for (let b=0;b<=1000;b++) {
    const p=7886-a-2*b,q=5620-5*a-2*b;
    const c=(7*q-p)/17,d=(3*p-4*q)/17;
    if (Number.isInteger(c) && Number.isInteger(d) && Math.min(c,d)>=0 && Math.max(c,d)<=1000) {
      lo=Math.min(lo,a+b+c+d); hi=Math.max(hi,a+b+c+d);
    }
  }
  assert.deepEqual([lo,hi],keys[2].totals);
  assert.ok(mixed.check({...keys[2],low:[424,6,998,494],high:[76,992,998,262]}).passed);
  for (const bad of [{identity:[1,-3,1,1,4]}, {identity:[2,-6,2,2,8]}, {identity:[2,0,0,0,0]},
    {low:keys[2].below,totals:[1985,2328]}, {above:keys[2].high}, {above:[594,193,526,686]},
    {below:[1,2,3,4]}, {low:[422,6,1002,492]}]) rejects(mixed,{...keys[2],...bad});
});

test("diagnostic design rejects collinear improvements, wrong order and suboptimal designs", () => {
  const good=keys[3];
  const row=(init,signal,g,total) => ({...good, loads:[322,163,5,...init,482,3,5],
    readings:[1029,1009,1029,...signal,844,799,799], gaps:[20,g,45], objective:[490,total]});
  // Better score, but all three preparations have c=5.
  rejects(tank,row([194,291,5],[1177,1177,1213],36,101));
  rejects(tank,row([162,243,85],[1291,1291,1315],24,89));
  rejects(tank,{...good,readings:[1009,1029,1029,...good.readings.slice(3)]});
  rejects(tank,{...good,loads:[321,164,5,...good.loads.slice(3)]});
  rejects(tank,{...good,gaps:[20,30,46],objective:[490,96]});
  rejects(tank,Object.fromEntries(Object.entries(good).map(([k,a])=>[k,a.map(x=>2*x)])));
});

test("direct tank search over loads, independent of the inverse-design solver", () => {
  let optimum;
  for (let n=3;n<=490;n++) {
    const rows=[[],[],[]];
    for (let a=1;a<=n-2;a++) for (let b=1;b<n-a;b++) {
      const c=n-a-b;
      if ((3*a-2*b)%10 || (5*b-3*c)%16) continue;
      const u=(3*a-2*b)/10, v=(5*b-3*c)/16;
      const fresh=(5*(b+u)-3*c)/16, reverse=(3*a-2*(b-v))/10;
      if (!Number.isInteger(fresh) || !Number.isInteger(reverse) ||
          Math.min(u,v,fresh,reverse,a-u,b-v,b+u-fresh,a-reverse)<0) continue;
      const F=a-u+3*(b+u-fresh)+4*(c+fresh);
      const S=a-u+3*(b+u-v)+4*(c+v);
      const T=a-reverse+3*(b-v+reverse)+4*(c+v);
      const g=Math.max(F,S,T)-Math.min(F,S,T);
      if (g<18) continue;
      if (F===T) rows[0].push([a,b,g]);
      if (F===S) rows[1].push([a,b,g]);
      if (S===T) rows[2].push([a,b,g]);
    }
    let max=0;
    for (const [a,b,g] of rows[0]) for (const [x,y,h] of rows[1]) for (const [p,q,i] of rows[2]) {
      if ((x-a)*(q-b)!==(p-a)*(y-b)) max=Math.max(max,g+h+i);
    }
    if (max) { optimum=[n,max]; break; }
  }
  assert.deepEqual(optimum,keys[3].objective);
});

test("the four worked certificates stay in sync with the checker", () => {
  const text=fs.readFileSync(require.resolve("../docs/research-l23.md"), "utf8");
  const answers=[...text.matchAll(/\x60{3}json\s*([^\x60]+)\x60{3}/g)].map(m=>JSON.parse(m[1]));
  assert.equal(answers.length,cases.length);
  for (const [i,answer] of answers.entries()) assert.ok(cases[i].check(answer).passed);
});
