// No login or tokens in the browser. GitHub is the public coordination log.
(function (root) {
  'use strict';
  const base = 'https://api.github.com/repos/Ephemeral6/OpenSciLang/issues';
  const hours = 6 * 3600 * 1000;

  function lease(events, now = Date.now()) {
    let user = null, until = 0;
    const ordered = [...events].sort((a,b) =>
      Date.parse(a.created_at) - Date.parse(b.created_at) || a.id - b.id);
    for (const ev of ordered) {
      const time = Date.parse(ev.created_at);
      if (!Number.isFinite(time) || time > now || !ev.user?.login || ev.updated_at !== ev.created_at) continue;
      const command = (ev.body || '').trim();
      if (time >= until) user = null;
      if ((!user && command === '/claim') ||
          (user === ev.user.login && command === '/renew')) {
        user = ev.user.login;
        until = time + hours;
      } else if (user === ev.user.login && command === '/release') {
        user = null;
      }
    }
    return user && now < until
      ? {state:'claimed', user, until:new Date(until).toISOString()}
      : {state:'open', user:null, until:null};
  }

  async function pages(endpoint, params, complete) {
    const entries = [];
    for (let i = 1; i <= 10; ++i) {
      const res = await fetch(endpoint + '?' + params + 'per_page=100&page=' + i, {
        credentials:'omit', referrerPolicy:'no-referrer', signal:AbortSignal.timeout(7000)
      });
      if (!res.ok) {
        if (res.status === 429 || (res.status === 403 && res.headers?.get('x-ratelimit-remaining') === '0')) {
          const epoch = Number(res.headers.get('x-ratelimit-reset'));
          const resume = epoch > 0 ? new Date(epoch*1000).toLocaleTimeString('zh-CN') : '';
          const message = 'GitHub 匿名请求已限流' + (resume ? '，可在本地时间 ' + resume + ' 后重试' : '');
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
    let all;
    try {
      all = await pages(base, 'state=all&sort=created&direction=asc&',
        rows=>tasks.every(t=>rows.some(issue=>issue.number===t.issue)));
    } catch (e) { if (e.rateLimit) warn(e.rateLimit); return result; }
    await Promise.all(tasks.map(async task=>{
      const entry = all.find(x=>x.number===task.issue && !x.pull_request);
      if (!entry) return;
      if (entry.state === 'closed') { result[task.id].state = 'closed'; return; }
      if (entry.state !== 'open' || !Number.isSafeInteger(entry.comments)) return;
      try {
        const events = entry.comments ? await pages(base + '/' + entry.number + '/comments', '') : [];
        if (events.length >= entry.comments) result[task.id] = lease(events);
      } catch (e) { if (e.rateLimit) warn(e.rateLimit); }
    }));
    return result;
  }

  if (typeof module !== 'undefined') module.exports = {lease,loadClaims};
  else root.loadClaims = loadClaims;
})(globalThis);
