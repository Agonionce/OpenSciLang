"use strict";
const test=require("node:test");
const assert=require("node:assert/strict");
const fs=require("node:fs");
const path=require("node:path");
const vm=require("node:vm");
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

test("reject a missing control sample before subtraction and a null gate sample before counting",()=>{
  const control=structuredClone(data);
  control.L1.v2.samples[0][512]=null; // Coercion to zero flips the sin² ratio below one.
  assert.throws(()=>examine(control,"L1",2));
  const center=structuredClone(data);
  center.L1.v2.samples[3][512]=null;
  assert.throws(()=>gate(center));

  const other=structuredClone(data);
  other.H1.v1.samples[6][1023]="0";
  assert.throws(()=>examine(other,"H1",2));
  assert.deepEqual(examine(other,"L1",2),examine(data,"L1",2));
});

test("a bad H1 switch hides the old L1 result until a valid hash redraws it",async()=>{
  const slices=structuredClone(data);
  slices.H1.v2.samples[0][512]=null;
  const location=new URL("https://example.test/gw170817.html#L1/0/0");
  const window={OSL:{t:en=>en,root:location,locale:"en",pageURL:p=>new URL(p,location)},
    addEventListener(name,fn){this[name]=fn;}};
  const radios=["L1","H1","0","2","4"].map(value=>({name:["L1","H1"].includes(value)?"site":"taper",value}));
  const lab={addEventListener:window.addEventListener,querySelectorAll:()=>radios,
    querySelector:q=>radios.find(r=>r.checked && q.includes('"'+r.name+'"'))};
  const elements={"gw-lab":lab,"gw-plot":{replaceChildren(){},append(){}},
    "gw-table":{replaceChildren(){},insertRow:()=>({insertCell:()=>({})})}};
  const get=id=>elements[id]??={};
  await vm.runInNewContext(read("web/experiments/gw170817.js").toString(),{
    window,location,URL,GW170817:{gate,examine},fetch:async()=>({ok:true,json:async()=>slices}),
    history:{replaceState:(_,__,hash)=>{location.hash=hash;}},
    document:{getElementById:get,createElement:()=>({style:{},append(){}})}
  });
  const loading=get("gw-loading"), ratio=get("gw-ratio");
  assert.deepEqual([lab.hidden,loading.hidden,ratio.textContent],[false,true,"0.7453×"]);
  for(const r of radios) if(r.name==="site") r.checked=r.value==="H1";
  lab.change();
  assert.equal(location.hash,"#H1/0/0"); // Returning to L1 must fire hashchange.
  assert.deepEqual([lab.hidden,loading.hidden],[true,false]);
  assert.match(loading.textContent,/load the samples/);
  location.hash="#L1/2/0";
  window.hashchange();
  assert.deepEqual([lab.hidden,loading.hidden,ratio.textContent],[false,true,"103,152×"]);
});

test("gate needs only L1 v2 and the grid, including all seven complete windows",()=>{
  const {rate,gpsSecond,firstSample,offsets,L1:{v2}}=data;
  assert.deepEqual(gate({rate,gpsSecond,firstSample,offsets,L1:{v2}}),{count:819,nonzero:819});
  for(const change of [
    {rate:4095},{gpsSecond:gpsSecond+1},{firstSample:firstSample+1},{offsets:offsets.slice().reverse()}
  ]) {
    assert.throws(()=>gate({...data,...change}));
    assert.throws(()=>examine({...data,...change},"L1",2));
  }
  function rejectEdit(edit) {
    const copy=structuredClone(data);
    edit(copy.L1.v2.samples);
    assert.throws(()=>gate(copy));
    assert.throws(()=>examine(copy,"L1",2));
  }
  rejectEdit(rows=>rows.pop());
  rejectEdit(rows=>rows.push(rows[0]));
  rejectEdit(rows=>delete rows[0]);
  rejectEdit(rows=>rows[6].pop());
  rejectEdit(rows=>rows[6].push(0));
  rejectEdit(rows=>delete rows[6][0]);
  for(const x of [false,"0",NaN,Infinity]) rejectEdit(rows=>{rows[6][0]=x;});
});

test("measure accepts numeric typed arrays and rejects coercion, holes and invalid options",()=>{
  const row=data.L1.v2.samples[0];
  const typed=Float64Array.from(row);
  assert.equal(measure(typed,2,true),measure(row,2,true));
  typed[1023]=NaN;
  assert.throws(()=>measure(typed,2,true));
  for(const x of [null,false,"0",NaN,-Infinity]) {
    const copy=row.slice();
    copy[512]=x;
    assert.throws(()=>measure(copy,2));
  }
  const sparse=row.slice();
  delete sparse[512];
  for(const x of [sparse,row.slice(1),row.concat(0),"0".repeat(1024)]) assert.throws(()=>measure(x,2));
  for(const p of [1,"2",null]) assert.throws(()=>measure(row,p));
  for(const flag of [0,"false",null]) {
    assert.throws(()=>measure(row,2,flag));
    assert.throws(()=>examine(data,"L1",2,flag));
  }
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
