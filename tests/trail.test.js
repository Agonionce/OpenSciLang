"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const os = require("node:os");
const {spawnSync} = require("node:child_process");
const {catalogRows} = require("../web/desk/conjectures.js");
const trail = require("../web/desk/trail.js");
const {context} = require("../tools/trail.cjs");
const target = context("pysr-cutoff","en").target;
const reading = {actor:"person", kind:"reading", finding:"Checked the reference", evidence:"Table 2",
  remaining:"Which rounding convention?"};
const comparison = {actor:"agent", kind:"comparison", finding:"Decimal check", evidence:"0.3 - 0.1",
  remaining:"Independent source?",values:{expected:"0.3",observed:"0.1",tolerance:"0.2",unit:"mm"}};
const blocked = {actor:"team",kind:"blocked",finding:"Missing edition",evidence:"Index only",
  remaining:"Locate the original table."};
const log = trail.append(trail.empty(target),reading);
const draft = {task:target.id,source:"src-" + target.id,kind:"proposal",
  draft:{summary:"Check",evidence:["page 3","table 2"],limitations:["unclear"],artifact:"<script>bad()</script>"}};

test("community trails follow the individual file across index revisions", () => {
  const id = "note/coulomb-source/primary-scan-and-kernel-audit";
  const key = "contributions/" + id.slice(5) + ".json";
  const digest = require("../community.json").records[key].sha256;
  const here = context(id,"en");
  const json = JSON.stringify(trail.append(trail.empty(here.target),reading));
  const unchanged = trail.submission(id,digest);
  assert.deepEqual(trail.parse(json,unchanged).steps,[reading]);
  assert.throws(()=>trail.parse(json,trail.submission(id,"0".repeat(64))),/target/);
  assert.throws(()=>trail.parse(json,trail.submission("note/coulomb-source/other",digest)),/target/);
  assert.throws(()=>trail.submission(id,"unknown"),/target/);
  assert.ok(trail.report(JSON.parse(json),here,"en","").includes(here.url));
});

test("one target per source entry, including alternate variants and all 270 original inputs", () => {
  const rows = catalogRows(require("../conjectures.json"));
  const targets = rows.map(trail.conjecture);
  assert.equal(targets.filter(s => s.id.startsWith("claude-gg-")).length,270);
  assert.equal(new Set(targets.map(s => s.id)).size,rows.length);
  for (const id of ["cosmogen-16","cosmogen-8","claude-gg-233","pysr-cutoff"]) {
    assert.deepEqual(context(id,"zh").target,targets.find(s => s.id === id));
  }
  const row = rows.find(s => s.id === target.id);
  for (const change of [{locator:"p.5"},{status:"new"},{reviewStatus:"new"},{review:{date:"new"}}]) {
    assert.throws(() => trail.check(log,trail.conjecture({...row,...change})),/target/);
  }
  assert.throws(() => trail.check(log,{...target,id:"cosmogen-8"}),/target/);
});

test("signed, same-unit decimal comparison is exact at the boundary", () => {
  const compare = values => trail.check(trail.append(log,
    {...comparison,values:{...comparison.values,...values}}),target).at(-1);
  assert.deepEqual(compare({}),{difference:"0.2",outcome:"within"});
  assert.deepEqual(compare({expected:"-39",observed:"+199",tolerance:"0"}),{difference:"238",outcome:"outside"});
  assert.equal(compare({observed:"0.099999999999999999"}).outcome,"outside");
  for (const values of [{tolerance:"-1"},{unit:" "},{unit:"x\nmm"},{observed:0.1},
    {observed:"NaN"},{expected:"1e-2"},{observed:"0."+"1".repeat(19)},{assumed:true}]) {
    assert.throws(() => compare(values));
  }
});

test("a handoff can extend existing checks without rewriting or voting on them", () => {
  const next = trail.append(trail.append(log,comparison),blocked);
  assert.deepEqual(trail.check(next,target).map(r=>r.outcome),["unreviewed","within","waiting"]);
  assert.deepEqual(trail.extend(log,JSON.stringify(next)),next);
  assert.deepEqual(trail.resume(next,[reading,comparison]),next);
  assert.deepEqual(trail.resume(next,[{...reading,finding:"Found correction"}]).steps.slice(0,3),next.steps);
  assert.throws(() => trail.extend(log,JSON.stringify(log)),/history/);
  assert.throws(() => trail.extend(log,JSON.stringify({...next,steps:[comparison,blocked]})),/history/);
  assert.throws(() => trail.append(log,{...reading,actor:"agent"}),/duplicate/);
  assert.throws(() => trail.append(log,{...comparison,outcome:"within"}),/fields/);
  assert.throws(() => trail.append(log,{...blocked,values:comparison.values}),/fields/);
  assert.throws(() => trail.append(log,{...blocked,remaining:" "}),/remaining/);
});

test("limit bytes and steps, reject duplicate keys and tolerate colons in literal text", () => {
  assert.throws(() => trail.parse(" ".repeat(trail.limit + 1),target),/size/);
  assert.throws(() => trail.append(log,{...blocked,evidence:"字".repeat(50000)}),/size/);
  assert.throws(() => trail.check({...log,steps:Array(65).fill(reading)},target),/size/);
  assert.throws(() => trail.decode('{"a":1,"\\u0061":2}'),/fields/);
  const value = {x:['a":b',"https://example.org","\\:"]};
  assert.deepEqual(trail.decode(JSON.stringify(value)),value);
});

test("draft imports retain limitations and omit the artifact, with no verdict", () => {
  const step = trail.fromDraft(draft,target,"agent");
  assert.deepEqual(step,{kind:"reading",actor:"agent",finding:"Check",evidence:"page 3\ntable 2",remaining:"unclear"});
  assert.throws(() => trail.fromDraft({...draft,source:"other"},target,"person"),/target/);
  assert.throws(() => trail.fromDraft({...draft,draft:{...draft.draft,summary:"[DEMO]"}},target,"person"),/fields/);
  assert.throws(() => trail.fromDraft({...draft,draft:{...draft.draft,evidence:[]}},target,"person"),/fields/);
});

test("every bilingual recap reopens just its public target and preserves the source", () => {
  const index = require("../community.json");
  const notes = Object.keys(index.records).map(file => "note/" + file.slice("contributions/".length,-5));
  const routes = [
    ["dublin","dublin"],
    ...["galileo-attack","spring-compose","parallel-model"].map(id => [id,"first"]),
    ...notes.map(id => [id,"community"]),
    ...catalogRows(require("../conjectures.json")).map(row => [row.id,"conjectures"])
  ];
  const site = "https://ephemeral6.github.io/OpenSciLang/";
  const links = html => [...html.matchAll(/href="([^"]+)"/g)].map(m => m[1].replaceAll("&amp;","&"));
  const seen = new Set();
  for (const lang of ["en","zh"]) {
    const entries = [], expectedLinks = [];
    const hint = lang === "zh" ? "不传输手记" : "without sending your notes";
    for (const [id,page] of routes) {
      const info = context(id,lang);
      const review = trail.append(trail.empty(info.target),{...reading,finding:"private notes ?q=unshared"});
      const html = trail.report(review,info,lang,"");
      const destination = site + (lang === "zh" ? "zh/" + page + ".html" : page + ".html?lang=en") +
        (page === "dublin" ? "" : "#" + id);
      assert.deepEqual(links(html),[destination,info.url],id);
      assert.ok(html.includes(hint) && html.includes(lang === "zh" ? "回到这道题" : "Back to this question"));
      seen.add(destination);
      if (page === "community") {
        const original = "https://github.com/Ephemeral6/OpenSciLang/blob/" + index.revision +
          "/contributions/" + id.slice(5) + ".json";
        entries.push({id,url:info.url,credit:info.byline,title:info.title,summary:info.description});
        expectedLinks.push(original,destination);
      }
    }
    const portfolio = trail.portfolio("Portfolio","",[],entries,lang,"");
    assert.ok(portfolio.includes(hint));
    assert.deepEqual(links(portfolio),expectedLinks);
  }
  assert.equal(seen.size,routes.length * 2);
  assert.ok(routes.length >= 707);
});

test("question links reject non-catalog paths and extra parameters", () => {
  for (const id of ["file:///tmp/notes","https://example.org/item","../paper","pysr-cutoff?q=notes",
    "dublin#lab/238","note/a/b/c","note/a/../b","note/x/y#other","note/a/b%3Fq"]) {
    const target = {id,version:"1"};
    assert.throws(() => trail.report({...log,target},{target},"en",""),/target/);
  }
});

test("offline pages escape notes, metadata, units and summaries, accepting HTTPS sources only", () => {
  const attack = '</style><script>alert("hi")</script>';
  const unsafe = trail.append(log,{...comparison,evidence:attack,values:{...comparison.values,unit:"<img src=x>"}});
  const recap = trail.report(unsafe,{target,title:attack,byline:attack},"zh","");
  const author = trail.portfolio(attack,attack,[attack],[{id:"note/test/title",title:attack,credit:attack,summary:attack,
    url:"https://example.org",lab:{title:attack,url:"javascript:bad()"}}],"en","");
  for (const page of [recap,author]) {
    assert.doesNotMatch(page,/<script|<img|javascript:/);
    assert.match(page,/&lt;script&gt;/);
    assert.match(page,/Content-Security-Policy/);
  }
  assert.match(recap,/差值在容差内/);
  assert.match(author,/href="https:\/\/example.org"/);
  assert.throws(() => trail.report(trail.empty(target),{target},"en",""),/fields/);
});

test("the CLI uses pinned community records and round-trips a draft, an agent step and a Chinese report", t => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(),"osl-trail-"));
  t.after(()=>fs.rmSync(dir,{recursive:true,force:true}));
  function run(args,input="",ok=true) {
    const result = spawnSync(process.execPath,[require.resolve("../tools/trail.cjs"),...args],
      {input,encoding:"utf8",cwd:dir});
    assert.equal(result.status,ok ? 0 : 1,result.stderr);
    if (!ok) assert.equal(result.stdout,"");
    return result.stdout;
  }
  const note = "note/sea-516dfcf328d6/datum-shift";
  const version = JSON.parse(run(["new",note])).target.version;
  const index = require("../community.json");
  const fileKey = "contributions/" + note.slice(5) + ".json";
  assert.equal(version,"sha256:" + index.records[fileKey].sha256);
  assert.ok(context(note,"zh").url.endsWith(index.revision + "/" + fileKey));
  const file = path.join(dir,"original.json");
  const first = run(["draft",target.id,"person"],JSON.stringify(draft));
  fs.writeFileSync(file,first);
  const second = run(["append",file],JSON.stringify(comparison));
  assert.deepEqual(trail.extend(JSON.parse(first),second).steps.at(-1),comparison);
  assert.equal(JSON.parse(run(["check"],second)).results.at(-1).outcome,"within");
  const zh = run(["html","zh"],second);
  assert.match(zh,/下一步/);
  assert.ok(zh.includes('href="https://ephemeral6.github.io/OpenSciLang/zh/conjectures.html#pysr-cutoff"'));
  assert.ok(run(["html","en"],second).includes('href="https://ephemeral6.github.io/OpenSciLang/conjectures.html?lang=en#pysr-cutoff"'));
  run(["new","no-such-entry"],"",false);
  run(["check"],second.replace(target.version,"stale"),false);
});

test("the public return belongs to exactly one pinned note and routes by measured outcome", () => {
  const {followups} = require("../web/desk/community.js");
  const id = "note/claude-gg-233/larmor-transverse-and-confound-audit";
  const item = followups.get(id);
  const target = context(id,"en").target;
  assert.equal(target.version,"sha256:" + item.sha256);
  const log = trail.parse(fs.readFileSync(path.join(__dirname,"..",item.path),"utf8"),target);
  const results = trail.check(log,target);
  assert.deepEqual([undefined,...results].map(r => trail.route(r,"zh").role),
    ["reader","modeler","modeler","critic","prover",null]);
  const changed = structuredClone(log);
  changed.steps[2].values.tolerance = "0";
  assert.equal(trail.route(trail.check(changed,target)[2],"en").role,"prover");
  assert.equal(trail.route(trail.check(trail.append(log,reading),target).at(-1),"en").role,"modeler");
});
