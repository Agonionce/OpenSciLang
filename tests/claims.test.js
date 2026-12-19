const test = require('node:test');
const assert = require('node:assert/strict');
const {lease,loadClaims} = require('../live.js');
function comment(id,login,body,h=0) {
  const time = new Date(h*3600000).toISOString();
  return {id,user:{login},body,created_at:time,updated_at:time};
}
test('order, simultaneous claims, expiry, renewal, release',()=>{
  const a = comment(1,'A','/claim'), b=comment(2,'B','/claim');
  assert.equal(lease([b,a],1).user,'A');
  assert.equal(lease([a,b],6*3600000).state,'open');
  const history=[a,comment(3,'B','/release',2),comment(4,'A','/renew',4)];
  assert.equal(lease(history,7*3600000).user,'A');
  assert.equal(lease([...history,comment(5,'A','/release',5),comment(6,'B','/claim',5)],6*3600000).user,'B');
  assert.equal(lease([a,comment(7,'A','/renew',6)],7*3600000).state,'open');
});
test('ignore edited comments and quoted commands',()=>{
  assert.equal(lease([{...comment(1,'A','/claim'),updated_at:'new'},comment(2,'B','> /claim')],1).state,'open');
});
test('anonymous limits show an explicit warning and no vacant claims',async t=>{
  t.mock.method(globalThis,'fetch',async()=>({ok:false,status:403,
    headers:new Headers({'x-ratelimit-remaining':'0','x-ratelimit-reset':'1800000000'})}));
  let warning='';
  const status=await loadClaims([{id:'test',issue:1}],message=>{warning=message});
  assert.match(warning,/限流/);
  assert.equal(status.test.state,'unknown');
});
test('partial or unavailable GitHub results are not open tasks',async t=>{
  t.mock.method(globalThis,'fetch',async()=>({ok:true,json:async()=>[
    {number:1,comments:0,state:'open'},{number:2,state:'closed'}]}));
  const actual=await loadClaims([1,2,3].map(issue=>({id:String(issue),issue})));
  assert.deepEqual(Object.values(actual).map(x=>x.state),['open','closed','unknown']);
});
