// Authenticated read-only alternative to the public desk. gh handles credentials.
'use strict';
const {execFileSync} = require('node:child_process');
const {lease} = require('./live.js');
const {tasks} = require('./catalog.json');
function get(path) {
  const args=['api','--hostname','github.com','--method','GET','--paginate','--slurp',
    'repos/Ephemeral6/OpenSciLang/issues'+path];
  return JSON.parse(execFileSync('gh',args,{encoding:'utf8',timeout:60000,maxBuffer:16*1024*1024})).flat();
}
try {
  const issues = get('?state=all&per_page=100');
  for (const task of tasks) {
    const issue = issues.find(row=>!row.pull_request && row.number===task.issue);
    let status = {state:'unknown'};
    if (issue?.state==='closed') status.state='closed';
    if (issue?.state==='open') {
      const events = issue.comments ? get('/'+issue.number+'/comments?per_page=100') : [];
      if (events.length>=issue.comments) status=lease(events);
    }
    console.log('#'+task.issue, task.id, status.state, status.user ? '@'+status.user+' until '+status.until : '');
    if(status.state==='unknown') process.exitCode=1;
  }
} catch {
  console.error('Could not read public tasks. Check gh auth status or read the Issues on GitHub.');
  process.exitCode=1;
}
