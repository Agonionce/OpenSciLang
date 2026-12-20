// No login or tokens in the browser. GitHub is the public coordination log.
(function (root) {
  'use strict';
  const base = 'https://api.github.com/repos/Ephemeral6/OpenSciLang/issues';
  const hours = 6 * 3600 * 1000;

  // Process the whole issue exactly once. A shared issue can host thousands of
  // unrelated task IDs. Never reuse a bare /claim as a claim on all of them.
  function replay(tasks, events, now = Date.now()) {
    const active = new Map();
    const ordered = [];
    for (const ev of events) {
      const time = Date.parse(ev?.created_at);
      if (!Number.isFinite(time) || !(time <= now) || !ev.user?.login || ev.updated_at !== ev.created_at) continue;
      ordered.push({ev, time, id: Number.isFinite(ev.id) ? ev.id : Infinity});
    }
    ordered.sort((a,b) => a.time - b.time || (a.id === b.id ? 0 : a.id - b.id));
    for (const {ev, time} of ordered) {
      const parsed = /^\/(claim|renew|release)(?: ([a-z0-9][a-z0-9_-]{0,79}))?$/.exec((ev.body || '').trim());
      if (!parsed) continue;
      const [, command, id = ''] = parsed;
      const previous = active.get(id);
      const owner = previous && time < previous.until ? previous.user : null;
      if ((!owner && command === 'claim') ||
          (owner === ev.user.login && command === 'renew')) {
        active.set(id, {user:ev.user.login, until:time+hours});
      } else if (owner === ev.user.login && command === 'release') {
        active.delete(id);
      }
    }
    return Object.fromEntries(tasks.map(t=>{
      const item = active.get(Object.hasOwn(t, 'track') ? t.id : '');
      return [t.id, item && now < item.until
        ? {state:'claimed', user:item.user, until:new Date(item.until).toISOString()}
        : {state:'open', user:null, until:null}];
    }));
  }

  function lease(events, now = Date.now()) {
    return replay([{id:'single'}], events, now).single;
  }

  // A full page may hide a new claim appended after the issue count was read.
  // Probe one more page at exact multiples of 100. Never chase a moving count.
  function commentPages(count) {
    return count === 0 ? 0 : Math.floor(count / 100) + 1;
  }

  function completeHistory(events, count) {
    return events.length === count &&
      events.every(ev=>Number.isSafeInteger(ev?.id) && ev.id > 0) &&
      new Set(events.map(ev=>ev.id)).size === count;
  }

  async function pages(endpoint, params, complete, limit = 10) {
    const entries = [];
    for (let i = 1; i <= limit; ++i) {
      const res = await fetch(endpoint + '?' + params + 'per_page=100&page=' + i, {
        credentials:'omit', referrerPolicy:'no-referrer', signal:AbortSignal.timeout(7000)
      });
      if (!res.ok) {
        if (res.status === 429 || (res.status === 403 && res.headers?.get('x-ratelimit-remaining') === '0')) {
          const epoch = Number(res.headers?.get('x-ratelimit-reset'));
          const resume = epoch > 0 ? new Date(epoch*1000).toLocaleTimeString(root.OSL?.locale || 'zh-CN') : '';
          const message = root.OSL?.lang === 'en'
            ? 'GitHub rate limit reached' + (resume ? '. Retry after ' + resume + ' local time' : '')
            : 'GitHub 匿名请求已限流' + (resume ? '，可在本地时间 ' + resume + ' 后重试' : '');
          throw Object.assign(Error(message), {rateLimit:message});
        }
        throw Error('GitHub ' + res.status);
      }
      const page = await res.json();
      if (!Array.isArray(page)) throw Error('Invalid GitHub data');
      entries.push(...page);
      if (page.length < 100 || complete?.(entries)) return entries;
    }
    throw Error('Incomplete page set');
  }

  async function loadClaims(tasks, warn = () => {}) {
    const result = Object.fromEntries(tasks.map(t=>[t.id, {state:'unknown',user:null,until:null}]));
    if (!tasks.length) return result;
    const groups = new Map();
    for (const task of tasks) {
      if (!groups.has(task.issue)) groups.set(task.issue, []);
      groups.get(task.issue).push(task);
    }
    const numbers = [...groups.keys()];
    let all;
    try {
      all = await pages(base, 'state=all&sort=created&direction=asc&',
        rows=>numbers.every(n=>rows.some(issue=>issue.number===n)));
    } catch (e) { if (e.rateLimit) warn(e.rateLimit); return result; }
    await Promise.all(numbers.map(async number=>{
      const entry = all.find(x=>x.number===number && !x.pull_request);
      const group = groups.get(number);
      if (!entry) return;
      if (entry.state === 'closed') {
        for (const task of group) result[task.id].state = 'closed';
        return;
      }
      if (entry.state !== 'open' || !Number.isSafeInteger(entry.comments) || entry.comments < 0) return;
      try {
        const events = entry.comments ? await pages(base + '/' + number + '/comments', '',
          null, commentPages(entry.comments)) : [];
        if (!completeHistory(events, entry.comments)) return;
        const states = replay(group, events);
        for (const task of group) result[task.id] = states[task.id];
      } catch (e) { if (e.rateLimit) warn(e.rateLimit); }
    }));
    return result;
  }

  if (typeof module !== 'undefined') module.exports = {lease,loadClaims,replay,commentPages,completeHistory};
  else root.loadClaims = loadClaims;
})(globalThis);
