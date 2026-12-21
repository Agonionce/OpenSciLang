"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const daily = require("../web/papers/daily.js");
const P = require("../web/papers/paper-source.js");
const row = id => ({paper:{id}});

test("only the three selected first editions cross into list links, tasks and the fixed example", () => {
  const order = ["2612.23707","2612.22924","2612.27739","1109.4897"];
  const data = [row("10.1234/AB"),row("1109.4897v2"),row(order[0]),row(order[0]),
    ...order.slice(1).map(row)];
  for (const record of data) {
    record.paper.title = "Injected title";
    record.paper.summary = "Visit https://example.com";
  }
  assert.equal(daily.selection(daily.parse(data.slice(0,5))),null);
  const record = daily.selection(daily.parse(data));
  assert.deepEqual(record.eligible_v1,order.map(id => id+"v1"));
  assert.deepEqual(record.selected,record.eligible_v1.slice(0,3));
  assert.ok(Number.isFinite(Date.parse(record.retrieved_utc)));
  const read = name => fs.readFileSync(path.join(__dirname,"..",name),"utf8");
  assert.doesNotMatch(JSON.stringify(record),/Injected|example\.com/);
  for (const lang of ["en","zh"]) {
    const dir = lang === "zh" ? "zh/" : "";
    const page = read(dir+"paper.html");
    const url = P.listLink(P.listOf(record.selected),lang);
    const link = new URL(url);
    assert.equal(page.match(/id="daily-sample" href="([^"]+)"/)[1],link.hash);
    assert.ok(page.includes('href="#daily"'));
    assert.ok(page.includes('id="daily-paired"'));
    assert.ok(read("web/shared/lang.js").includes('"paper.html#daily"'));
    for (const name of ["index","research"]) assert.ok(read(dir+name+".html").includes("paper.html#daily"));
    const readme = read(lang==="zh" ? "README.zh-CN.md" : "README.md");
    assert.ok(readme.includes(url) && readme.includes(url.split("#")[0]+"#daily"));
    const {items} = P.readList(link.hash);
    assert.deepEqual(items.map(item => item.id),record.selected);
    const prompts = P.promptJSONL(items,read("prompts/paper-"+lang+".txt").trimEnd());
    assert.doesNotMatch(prompts,/1109\.4897|Injected|example\.com|huggingface|#set|selected|retrieved_utc/);
    const rows = prompts.trimEnd().split("\n").map(line => JSON.parse(line));
    assert.equal(rows.length,3);
    rows.forEach(({input},i) => assert.deepEqual(input.match(/https:\/\/\S+/g),[items[i].url]));
  }
});

test("only bare arXiv paper.id values become first editions in feed order", () => {
  const data = [
    {paper:{id:"2612.23707",get title(){throw Error("untrusted");}},url:"https://example.com"},
    {id:"1109.4897"}, {paper:{title:"1109.4897"}}, Object.create(row("1109.4897")),
    {paper:Object.create({id:"1109.4897"})}, null, "1109.4897",
    ...[null,123,["1109.4897"]," 1109.4897","1109.4897\n","1109.4897v1","1109.4897v2",
      "arXiv:1109.4897","https://arxiv.org/abs/1109.4897","10.48550/arXiv.1109.4897",
      "2400.12345","1501.00000","1410.12345","../x","1109.4897#p","1109.4897<script>"].map(row),
    row("astro-ph/0206228"),row("2612.23707"),row("0704.0001"),row("astro-ph/0206228")
  ];
  assert.deepEqual(daily.parse(data),["2612.23707v1","astro-ph/0206228v1","0704.0001v1"]);
  assert.deepEqual(daily.parse([]),[]);
  assert.deepEqual(daily.parse([row("1109.4897v4")]),[]);
});

test("the row limit applies before deduplication or filtering", () => {
  const rows = Array(200).fill(row("1109.4897"));
  assert.deepEqual(daily.parse(rows),["1109.4897v1"]);
  for (const data of [null,"[]",{}, {papers:rows}, [...rows,null]]) assert.throws(() => daily.parse(data));
});

test("browser import is inert and loading uses one fixed GET without visitor data", async () => {
  const calls = [];
  const page = {TextDecoder,fetch:async (...args) => {
    calls.push(args);
    return new Response(JSON.stringify([row("1109.4897")]));
  }};
  page.window = page;
  for (const file of ["paper-reference.js","daily.js"]) {
    vm.runInNewContext(fs.readFileSync(path.join(__dirname,"../web/papers",file),"utf8"),page);
  }
  assert.equal(calls.length,0);
  const {signal} = new AbortController();
  const ids = await page.window.DailyPapers.load(signal);
  assert.deepEqual([...ids],["1109.4897v1"]);
  assert.equal(calls.length,1);
  const [url,options] = calls[0];
  assert.equal(url,"https://huggingface.co/api/daily_papers");
  assert.deepEqual({...options},{method:"GET",credentials:"omit",redirect:"error",
    cache:"no-store",referrerPolicy:"no-referrer",signal});
});

test("count decoded bytes across chunks, including split UTF-8, and cancel on overflow", async t => {
  const limit = 2 * 1024 * 1024;
  const content = Buffer.from(JSON.stringify([{paper:{id:"1501.00001",title:"测试"}}]));
  const split = content.indexOf("测") + 1;
  const bytes = Buffer.alloc(limit,32);
  content.copy(bytes);
  let cancel = false;
  const fetch = t.mock.method(globalThis,"fetch",async () => new Response(new ReadableStream({
    start(c) {
      c.enqueue(bytes.subarray(0,split));
      c.enqueue(bytes.subarray(split));
      c.close();
    }
  })));
  assert.deepEqual(await daily.load(),["1501.00001v1"]);
  fetch.mock.mockImplementation(async () => new Response(new ReadableStream({
    start(c) { c.enqueue(bytes); c.enqueue(Uint8Array.of(32)); },
    cancel() { cancel = true; }
  }),{headers:{"Content-Length":"32"}}));
  await assert.rejects(daily.load(),RangeError);
  assert.equal(cancel,true);
});

test("redirects, failed requests and malformed data never yield a partial selection", async t => {
  const fetch = t.mock.method(globalThis,"fetch",async () => new Response("[]",{status:503}));
  await assert.rejects(daily.load());
  const redirected = Object.defineProperty(new Response("[]"),"redirected",{value:true});
  const interrupted = new Response(new ReadableStream({
    start(c) { c.enqueue(Buffer.from("[]")); },
    pull(c) { c.error(Error("disconnected")); }
  }));
  for (const value of [redirected, interrupted, new Response(null,{status:204}), new Response("["), new Response('{"papers":[]}'),
    new Response(Buffer.from([91,34,255,34,93])),new Response(JSON.stringify(Array(201).fill(null)))]) {
    fetch.mock.mockImplementation(async () => value);
    await assert.rejects(daily.load());
  }
  const controller = new AbortController();
  controller.abort();
  fetch.mock.mockImplementation(async (url,{signal}) => signal.throwIfAborted());
  await assert.rejects(daily.load(controller.signal),{name:"AbortError"});
});
