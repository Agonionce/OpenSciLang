const test = require('node:test');
const assert = require('node:assert/strict');
const {lease,loadClaims,replay} = require('../web/desk/live.js');
const {select,lookup} = require('../desk.cjs');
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
function atlas(id) {
  return {id,issue:10,track:'wave'};
}
test('one registry replays independent task-specific leases',()=>{
  const tasks=['wave-a','wave-b','wave-c','wave-a-more'].map(atlas);
  const events=[
    comment(1,'Eva','/claim wave-a'), comment(2,'Tim','/claim wave-a'),
    comment(3,'Tim','/claim wave-b'), comment(4,'Tim','/renew wave-a',2),
    comment(5,'Eva','/release wave-b',2), comment(6,'Tim','/renew wave-b',4),
    comment(7,'Eva','/claim wave-c',2), comment(8,'Eva','/release wave-c',3),
    comment(9,'Leo','/claim wave-c',4), comment(10,'Tim','/release',5),
  ];
  const current=replay(tasks,events.toReversed(),5*3600000);
  assert.equal(current['wave-a'].user,'Eva');
  assert.equal(current['wave-b'].user,'Tim');
  assert.equal(current['wave-c'].user,'Leo');
  assert.equal(current['wave-a-more'].state,'open');
  const next=replay(tasks,events,6*3600000);
  assert.equal(next['wave-a'].state,'open');
  assert.equal(next['wave-b'].user,'Tim');
  assert.equal(next['wave-c'].user,'Leo');
  assert.equal(next['wave-b'].until,new Date(10*3600000).toISOString());
});
test('only a standalone command for the exact task can claim it',()=>{
  for (const body of ['/claim','/claim wave-ab','/claim wave-a /claim wave-b',
    'note\n/claim wave-a','/claim wave-a\n/claim wave-b','> /claim wave-a',
    '/claim WAVE-A','/claim  wave-a','/claim wave-a extra']) {
    const states=replay([atlas('wave-a'),atlas('wave-b')],[comment(1,'A',body)],1);
    assert.equal(states['wave-a'].state,'open',body);
    assert.equal(states['wave-b'].state,'open',body);
  }
  assert.equal(lease([comment(1,'A','/claim wave-a')],1).state,'open');
  const edited={...comment(1,'A','/claim wave-a'),updated_at:'later'};
  assert.equal(replay([atlas('wave-a')],[edited],1)['wave-a'].state,'open');
});
test('10,000 tasks and two pages of comments need one issue request and two comment requests',async t=>{
  const tasks=Array.from({length:10000},(_,i)=>atlas('wave-'+i));
  const issue={number:10,comments:101,state:'open'};
  const now=Date.now()/3600000-0.1;
  const comments=Array.from({length:101},(_,i)=>comment(i+1,'A','/claim wave-'+i,now));
  const fetch=t.mock.method(globalThis,'fetch',async url=>({ok:true,json:async()=>{
    if (!url.includes('comments')) return [issue];
    return url.endsWith('&page=1') ? comments.slice(0,100) : comments.slice(100);
  }}));
  const state=await loadClaims(tasks);
  assert.equal(fetch.mock.callCount(),3);
  assert.equal(state['wave-0'].user,'A');
  assert.equal(state['wave-100'].user,'A');
  assert.equal(state['wave-9999'].state,'open');
  const calls=[];
  const cli=lookup(tasks,path=>{
    calls.push(path);
    if (path==='/10') return issue;
    return path.endsWith('&page=1') ? comments.slice(0,100) : comments.slice(100);
  });
  assert.equal(calls.length,3);
  assert.deepEqual(cli,state);
});
test('an incomplete registry page, rate limit or closed issue is never shown as open',async t=>{
  const registry={number:10,state:'open',comments:2};
  const tasks=[atlas('wave-a'),atlas('wave-b')];
  let limited=false;
  const warning=[];
  t.mock.method(globalThis,'fetch',async url=>{
    if (!url.includes('comments')) return {ok:true,json:async()=>[registry]};
    if(limited) return {ok:false,status:429};
    return {ok:true,json:async()=>[comment(1,'A','/claim wave-a')]};
  });
  assert.equal((await loadClaims(tasks))['wave-b'].state,'unknown');
  limited=true;
  assert.equal((await loadClaims(tasks,msg=>warning.push(msg)))['wave-a'].state,'unknown');
  assert.match(warning[0],/限流/);
  registry.state='closed';
  assert.equal((await loadClaims(tasks))['wave-b'].state,'closed');
});
test('desk with no task ID keeps the original list',()=>{
  assert.deepEqual(select(),require('../catalog.json').tasks);
  assert.equal(select('ohm-source').length,1);
  assert.equal(select('../file').length,0);
});

test('a new claim just past a full page cannot leave the registry looking vacant',async t=>{
  const tasks=[atlas('wave-a')];
  const issue={number:10,comments:100,state:'open'};
  const now=Date.now()/3600000-0.1;
  const first=Array.from({length:100},(_,i)=>comment(i+1,'A','note',now));
  const extra=[comment(101,'Eva','/claim wave-a',now)];
  const read=url=>url.endsWith('&page=1') ? first : extra;
  t.mock.method(globalThis,'fetch',async url=>({ok:true,json:async ()=>
    url.includes('/comments?') ? read(url) : [issue]}));
  async function expectState(expected) {
    const web=await loadClaims(tasks);
    const cli=lookup(tasks,path=>path==='/10' ? issue : read(path));
    assert.equal(web['wave-a'].state,expected);
    assert.deepEqual(cli,web);
  }
  await expectState('unknown'); // comment count changed while fetching
  issue.comments=101;
  await expectState('claimed');
  extra.length=0;
  issue.comments=100;
  await expectState('open'); // a confirmed empty final page is fine
  issue.comments=99;
  await expectState('unknown'); // even the first page exceeds this count
});

test('a failed page affects only its own issue on both desks',async t=>{
  const tasks=[atlas('wave-a'),{id:'solo',issue:1}];
  const issues=[{number:10,comments:101,state:'open'},{number:1,comments:0,state:'open'}];
  const read=url=>{
    if (!url.includes('/comments?')) return issues;
    if (url.endsWith('&page=1')) return Array.from({length:100},(_,i)=>comment(i+1,'A','note'));
    throw Error('page unavailable');
  };
  t.mock.method(globalThis,'fetch',async url=>({ok:true,json:async()=>read(url)}));
  const web=await loadClaims(tasks);
  assert.equal(web['wave-a'].state,'unknown');
  assert.equal(web.solo.state,'open');
  assert.deepEqual(lookup(tasks,read),web);
});

test('missing and repeated comment IDs cannot establish a vacancy',async t=>{
  const tasks=[atlas('wave-a')];
  const issue={number:10,comments:2,state:'open'};
  const events=[comment(1,'A','note'),comment(undefined,'B','note')];
  t.mock.method(globalThis,'fetch',async url=>({ok:true,json:async()=>
    url.includes('/comments?') ? events : [issue]}));
  for (const id of [undefined,1]) {
    events[1].id=id;
    const web=await loadClaims(tasks);
    assert.equal(web['wave-a'].state,'unknown');
    assert.deepEqual(lookup(tasks,path=>path==='/10' ? issue : events),web);
  }
});

test('malformed timestamps or non-finite now cannot invert claim order',()=>{
  const bad={id:2,user:{login:'bad'},body:'/claim wave-a',created_at:'not-a-date',updated_at:'not-a-date'};
  const events=[comment(1,'late','/claim',2),bad,comment(3,'early','/claim',1)];
  assert.equal(lease(events,3*3600000).user,'early');
  assert.equal(lease([null,...events],3*3600000).user,'early');
  assert.equal(lease(events,NaN).state,'open');
  const shared=[comment(1,'late','/claim wave-a',2),bad,comment(3,'early','/claim wave-a',1)];
  assert.equal(replay([atlas('wave-a')],shared,3*3600000)['wave-a'].user,'early');
});
