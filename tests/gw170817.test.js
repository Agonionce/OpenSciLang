"use strict";
const test=require("node:test");
const assert=require("node:assert/strict");
const fs=require("node:fs");
const path=require("node:path");
const {createHash}=require("node:crypto");
const {examine,measure,gate}=require("../web/experiments/gw170817-model.js");
const read=name=>fs.readFileSync(path.join(__dirname,"..",name));
const bytes=read("audits/gw170817/slices.json");
const data=JSON.parse(bytes);

test("GW170817 release alignment, quality flags and literal gate prediction",()=>{
  assert.equal(createHash("sha256").update(bytes).digest("hex"),"7325d147d25de343d3fbc07b0482c86da56c58ca61c1034ff1ca6e229237dc76");
  for (const site of ["L1","H1"]) {
    const {v1,v2}=data[site];
    assert.equal((v2.start-v1.start)*data.rate,843776);
    for (const v of [v1,v2]){
      assert.deepEqual(v.mask,site==="L1"?[127,127,127,31,127,127,127]:Array(7).fill(127));
      assert.equal(v.samples.length,7);
      for (const row of v.samples) assert.equal(row.length,1024);
    }
  }
  assert.deepEqual(gate(data),{count:819,nonzero:819});
  const zeroed=structuredClone(data);
  zeroed.L1.v2.samples[3].fill(0,103,922);
  assert.deepEqual(gate(zeroed),{count:819,nonzero:0});
  assert.throws(()=>examine({...data,firstSample:1082},"L1",4));
});

test("include 80 Hz and exclude 160 Hz, normalize a unit sinusoid and remove a pure ramp",()=>{
  const wave=f=>Array.from({length:1024},(_,i)=>Math.sin(2*Math.PI*f*i/4096));
  assert.ok(Math.abs(measure(wave(80),0)-0.5)<1e-12);
  assert.ok(measure(wave(160),0)<1e-22);
  for(const p of [0,2,4]) assert.ok(Math.abs(measure(wave(100),p)-0.5)<1e-12);
  const ramp=Array.from({length:1024},(_,i)=>i);
  assert.ok(measure(ramp,0)>measure(ramp,4));
  assert.equal(measure(ramp,0,true),0);
});

test("direct frequency sums match all twelve independent NumPy ratios and retain the crossover",()=>{
  const expected={
    L1:[[0.745274426,103152.137,252765.069],[30.1472208,139988.18,252641.027]],
    H1:[[0.057508675,0.669417312,0.572346749],[0.830463516,0.682885696,0.572362007]]
  };
  for (const site of ["L1","H1"]) for (const bridge of [false,true]) for(const p of [0,2,4]) {
    const {ratio,values}=examine(data,site,p,bridge);
    assert.ok(Math.abs(ratio/expected[site][Number(bridge)][p/2]-1)<1e-8);
    assert.ok(values.every(x=>x>1e-48 && x<1e-39)); // fixed log axis
  }
  const r=examine(data,"L1",0);
  assert.equal(r.offsets[r.values.indexOf(r.control)],-4);
  assert.ok(Math.abs(r.values[3]/1.24737992e-41-1)<1e-8);
  assert.ok(Math.abs(examine(data,"L1",4).values[3]/2.38220444e-41-1)<1e-8);
});

test("the two independent tasks have only primary sources and no worked answer",()=>{
  const metadata=read("metadata.yml").toString();
  for(const lang of ["en","zh"]) {
    const prefix=lang==="en"?"":"zh/";
    const address="https://ephemeral6.github.io/OpenSciLang/";
    const task="prompts/gw170817-"+lang+".txt";
    const prompt=read(task).toString();
    assert.deepEqual(prompt.match(/https:\S+/g),["https://arxiv.org/abs/1710.05832",
      ...["v1","v2"].map(v=>"https://gwosc.org/eventapi/html/O1_O2-Preliminary/GW170817/"+v+"/")]);
    assert.doesNotMatch(prompt,/252,?765|0\.745|glitch|gate|window|端点|门控|窗函数|#406|819/);
    for(const page of ["gw170817.html","research.html"]) assert.ok(read(prefix+page).includes(address+task));
    assert.ok(metadata.includes("id: "+address+prefix+"gw170817.html"));
    assert.ok(metadata.includes("image: "+address+"art/social/gw170817-"+lang+".png"));
  }
});
