// Authenticated read-only alternative to the public desk. gh handles credentials.
'use strict';
const {execFileSync} = require('node:child_process');
const {replay,commentPages,completeHistory} = require('./web/desk/live.js');
const catalog = require('./catalog.json');
function get(path) {
  const args=['api','--hostname','github.com','--method','GET',
    'repos/Ephemeral6/OpenSciLang/issues'+path];
  return JSON.parse(execFileSync('gh',args,{encoding:'utf8',timeout:60000,maxBuffer:16*1024*1024}));
}
function select(id) {
  if (id === undefined) return catalog.tasks;
  const task = catalog.tasks.find(t=>t.id===id) ||
    (catalog.atlas === 'atlas.json' && require('./atlas.json').tasks.find(t=>t.id===id));
  return task ? [task] : [];
}
function lookup(tasks, request=get) {
  const states=Object.fromEntries(tasks.map(t=>[t.id,{state:'unknown',user:null,until:null}]));
  const groups=new Map();
  for (const task of tasks) {
    if (!Number.isSafeInteger(task.issue) || task.issue<1) continue;
    if (!groups.has(task.issue)) groups.set(task.issue,[]);
    groups.get(task.issue).push(task);
  }
  const first=groups.size>1 ? request('?state=all&sort=created&direction=asc&per_page=100') : [];
  for (const [number, group] of groups) {
    let issue;
    try {
      issue = first.find(row=>row.number===number) || request('/'+number);
    } catch { continue; }
    if (!issue) continue;
    if (issue.number!==number || issue.pull_request) continue;
    if (issue.state==='closed') {
      for (const t of group) states[t.id].state='closed';
    } else if (issue.state==='open' && Number.isSafeInteger(issue.comments) && issue.comments>=0) {
      const events=[];
      // An unavailable page affects this issue only. The CLI still exits nonzero.
      try {
        for (let page=1;page<=commentPages(issue.comments);page++) {
          const part=request('/'+number+'/comments?per_page=100&page='+page);
          if (!Array.isArray(part)) throw Error('Invalid comment page');
          events.push(...part);
          if (part.length<100) break;
        }
      } catch { continue; }
      if (!completeHistory(events,issue.comments)) continue;
      const results=replay(group,events);
      for (const t of group) states[t.id]=results[t.id];
    }
  }
  return states;
}
if (require.main===module) {
  try {
    const tasks=select(process.argv[2]);
    if (!tasks.length || process.argv.length>3) {
      console.error('Usage: node desk.cjs [task-id]  (choose an ID from the desk or atlas)');
      process.exitCode=2;
    } else {
      const states=lookup(tasks);
      for (const task of tasks) {
        const status=states[task.id];
        console.log('#'+task.issue, task.id, status.state, status.user ? '@'+status.user+' until '+status.until : '');
        if(status.state==='unknown') process.exitCode=1;
      }
    }
  } catch {
    console.error('Could not read tasks. Check gh auth status or read the Issues on GitHub.');
    process.exitCode=1;
  }
}
module.exports={select,lookup};
