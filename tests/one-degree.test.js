"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const {heat, interval, design} = require("../web/experiments/one-degree.js");

test("the two heating runs distinguish totals from local absorption", () => {
  assert.equal(heat(4400,4500,210,600),443600);
  assert.equal(heat(4400,4600,210,600),443400);
  assert.equal(heat(4500,4500)-heat(4500,4600),210100);
  assert.equal(design(4500,0).gap,210100);
  assert.equal(design(4480,20).gap,126060);
  assert.deepEqual(design(4600,20).a,[171920,216900]);
  assert.deepEqual(design(4600,20).b,[171880,216900]);
  assert.equal(design(4500,20).gap,125460);
  assert.throws(()=>design(4444.5,20));
  assert.throws(()=>design(4500,-1));
});

// Independent central-cell quadrature over constant heat capacities.
// Every change in slope occurs on an integer centidegree here.
function independent(start,latent) {
  const energy = Array(5300).fill(0);
  for (let i=4000;i<5299;i++) {
    const c = i < start ? 1900 : i < start+200 ? 1950+500*latent : 2000;
    energy[i+1]=energy[i]+2*c/100;
  }
  return i => energy[i+100]-energy[i];
}
test("the analytic envelope includes the interior kinks for every legal setting", () => {
  for (const start of [4500,4600]) {
    const lo = independent(start,210), hi = independent(start,213);
    for (let x=4400;x<=4900;x++) {
      let low=Infinity, high=-Infinity;
      for(let d=0;d<=60;d++) {
        low=Math.min(low,lo(x-d),lo(x+d));
        high=Math.max(high,hi(x-d),hi(x+d));
        assert.deepEqual(interval(x,start,d),[low,high]);
      }
    }
  }
});
test("grid regression for the continuous bound, uniqueness and loss of identifiability", () => {
  for (let d=0;d<=60;d++) {
    const gaps=Array.from({length:501},(_,i)=>design(4400+i,d).gap);
    const best=Math.max(...gaps);
    assert.equal(best,design(4400,d).bound);
    assert.equal(gaps.filter(g=>g===best).length,d<50?1:501);
    if(d<50) assert.equal(gaps.indexOf(best),100-d);
  }
});
