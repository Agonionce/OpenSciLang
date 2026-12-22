"use strict";

const {test} = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const {experiment, readShift, interval, max} = require("../web/experiments/dublin-model.js");
const read = file => fs.readFileSync(path.join(__dirname,"..",file),"utf8");

test("the Dublin controls undo the datum change once and only once", () => {
  assert.deepEqual(experiment(0).heights,[2086,2137,2336,2346]);
  assert.deepEqual(experiment(238).heights.map(h=>h+4815),[6901,6952,6913,6923]);
  assert.equal((3803+870-3838-913)/2,experiment(238).step);
  for (const [s,delta,rate] of [[0,199,97.9],[230,-31,5.9],[236,-37,3.5],[238,-39,2.7],[476,-277,-92.5]]) {
    assert.equal(experiment(s).step,delta);
    assert.equal(experiment(s).slope,rate);
  }
});

test("all slider settings agree with pairwise regression under a common translation", () => {
  for (let s=0; s<=max; s++) {
    const {heights, step, slope, fit} = experiment(s);
    const y = [6901-4815,6952-4815,6913-4577-s,6923-4577-s].map(v=>v+701);
    let num = 0, den = 0;
    for(let i=0;i<4;i++) for(let j=0;j<i;j++) {
      num += (i-j)*(y[i]-y[j]);
      den += (i-j)**2;
    }
    assert.equal(slope,num/den);
    assert.equal(step,y[2]-y[1]);
    assert.equal(step<0 && slope>0, s>199 && s<244.75);
    const residual = heights.map((h,i)=>h-fit[i]);
    assert.ok(Math.abs(residual.reduce((a,b)=>a+b,0))<1e-9);
    assert.ok(Math.abs(residual.reduce((a,b,i)=>a+i*b,0))<1e-9);
    assert.equal(readShift("#lab/"+s),s);
  }
});

test("real endpoints are strict and exact even between slider ticks", () => {
  for (const [a,b] of [["199","244.75"],["199.0","979/4"],["398/2","244.750"]])
    assert.equal(interval("(",a,b,")"),true);
  for (const bound of ["245","244","244.750000000001","979/0","NaN","0xf4","244.75 mm",""])
    assert.equal(interval("(","199",bound,")"),false);
  assert.ok(!interval("[","199","244.75",")"));
  assert.ok(!interval("(","199","244.75","]"));
  assert.ok(!interval("(","199.000000000001","244.75",")"));
  for (const s of [-1,477,1.5,NaN,Infinity,true,null,"0"]) assert.throws(()=>experiment(s),RangeError);
  for (const s of ["", "#lab/","123","#lab/007","#lab/477","#lab/23?file=x","#lab/-1"]) assert.equal(readShift(s),null);
});

test("the two editions have a clean challenge, a source trail and a DOI comparison", () => {
  const doi = "10.5194/os-18-511-2022";
  const paper = require("../web/papers/paper-source.js");
  assert.equal(paper.comparison({kind:"doi",id:doi}),"dublin.html");
  for (const lang of ["en","zh"]) {
    const resource = "prompts/dublin-"+lang+".txt";
    const prompt = read(resource);
    assert.ok(prompt.includes(doi));
    assert.doesNotMatch(prompt,/244\.75|4815|4577|−39|-39|datum-shift|openscilang/i);
    const html = read((lang==="zh"?"zh/":"")+"dublin.html");
    for (const part of [resource,"432.rlrdata","6338475","pull/511","audits/dublin",doi,"/by/4.0/","dublin-model.js"])
      assert.ok(html.includes(part),part);
  }
});
