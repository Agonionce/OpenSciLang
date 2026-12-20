"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const read = file => fs.readFileSync(path.join(__dirname, "..", file), "utf8");

test("English labels agree with each count independently, including grouped search results", () => {
  const window = {};
  vm.runInNewContext(read("web/shared/lang.js"), {
    URL, window, location:{href:"https://example.org/conjectures.html?lang=en"},
    document:{
      documentElement:{lang:"en"},
      querySelectorAll:() => [],
      getElementById:() => ({addEventListener(){}})
    }
  });
  const {englishCount} = window.OSL;
  const {catalogRows, filterRows, groupedRows} = require("../web/desk/conjectures.js");
  const rows = catalogRows(JSON.parse(read("conjectures.json")));
  const counts = q => {
    const hits = filterRows(rows, {q});
    return [englishCount(groupedRows(hits).length, "group"), englishCount(hits.length, "record")];
  };
  assert.deepEqual(counts("rlmrf-30-2"), ["1 group", "1 record"]);
  assert.deepEqual(counts("cosmogen-2"), ["1 group", "2 records"]);
  assert.deepEqual(counts("missing-search-term"), ["0 groups", "0 records"]);
  assert.equal(englishCount(1, "source"), "1 source");
  assert.equal(englishCount(1200, "task"), "1,200 tasks");
  assert.equal(englishCount(0, "error"), "0 errors");
  assert.equal(englishCount(1, "error"), "1 error");
  assert.equal(englishCount(1n, "matrix", "matrices"), "1 matrix");
  assert.equal(englishCount(2n, "matrix", "matrices"), "2 matrices");
});

test("README navigation reaches the experiment and an expanded local handoff", () => {
  for (const zh of [false, true]) {
    const file = read(zh ? "README.zh-CN.md" : "README.md").replaceAll("\r\n", "\n");
    const nav = file.split("\n")[2];
    const heading = zh ? "带上自己的 Agent" : "Bring your own agent";
    assert.ok(nav.includes(zh ? "/zh/metrics.html#m1/" : "/metrics.html?lang=en#m1/"));
    assert.ok(nav.includes(`](#${heading.toLowerCase().replaceAll(" ", "-")})`));
    const [intro, body] = file.split("## " + heading + "\n");
    assert.ok(intro.lastIndexOf("</details>") > intro.lastIndexOf("<details>"));
    const section = body.split("\n## ")[0];
    assert.ok(section.includes(zh ? "swarm.py run --demo" : "swarm.py run --lang en --demo"));
    assert.ok(section.includes(zh ? "docs/agents.md" : "docs/agents-en.md"));
    assert.ok(section.includes("draft-circuit-proof.json"));
  }
});

test("both languages carry the experiment units and distinguish the two axis angles", () => {
  const {radius,pair} = require("../web/experiments/six-model.js").calculate("axes",0);
  const notes = JSON.parse(read("community.json")).records;
  const axes = notes["contributions/quake-908bbf75e17e/polarization-axes.json"];
  for (const [lang,folder] of [["en",""],["zh","zh/"]]) {
    assert.ok(axes[lang].includes(radius.toFixed(2) + "°"));
    assert.ok(axes[lang].includes(pair + "°"));
    for (const page of ["index.html","feed.xml","rods.html"]) {
      assert.ok(read(folder + page).includes("1,000 Hz"), folder + page);
    }
    const chart = read(folder + "one-degree.html").match(/<desc id="chart-desc"[^>]*>([^<]+)/)[1];
    assert.match(chart, /°C.*kJ/);
    assert.equal(/[\u4e00-\u9fff]/.test(chart), lang === "zh");
    assert.match(read(folder + "orbit.html"), /20 m\/s.*40 m\/s/);
  }
});

test("the speed experiment distinguishes zero absolute error from an undefined percentage", () => {
  for (const zh of [false,true]) {
    const elements = {};
    const get = id => elements[id] ??= {
      addEventListener(name, fn) { this[name] = fn; },
      setAttribute(){}, append(){}, style:{setProperty(){}}, parentElement:{classList:{toggle(){}}}
    };
    const set = (p,q) => {
      get("p").valueAsNumber = p;
      get("q").valueAsNumber = q;
      get("p").input?.();
    };
    set(0,0);
    vm.runInNewContext(read("web/experiments/domains.js"), {
      window:{OSL:{t:(en,cn) => zh ? cn : en}},
      document:{getElementById:get, querySelectorAll:() => [], createElementNS:() => ({setAttribute(){}})}
    });
    assert.equal(get("error").textContent, zh ? "未定义" : "Undefined");
    assert.equal(get("decision").textContent, zh ? "绝对误差为零" : "Zero absolute error");
    set(0,1);
    assert.equal(get("error").textContent, "0.00000%");
    set(5,13);
    assert.equal(get("decision").textContent, zh ? "相对误差不超过 0.1%" : "Within 0.1%");
    set(6,11);
    assert.equal(get("decision").textContent, zh ? "相对误差超过 0.1%" : "Exceeds 0.1%");
  }
});

test("featured tasks, sources and field notes have an English reading guide", () => {
  const {tasks, sources} = JSON.parse(read("catalog.json"));
  const window = {};
  vm.runInNewContext(read("web/desk/catalog-en.js"), {window});
  const en = window.featuredEN;
  for (const task of tasks) {
    assert.ok(en.tasks[task.id]?.title && en.tasks[task.id]?.brief, task.id);
    if (task.example) assert.ok(en.notes[task.id]?.summary, task.id);
  }
  for (const source of sources) assert.ok(en.sources[source.id], source.id);
});

test("challenge links match across both READMEs, the homepage and the lab", () => {
  const {cases} = require("../web/research/rules.js");
  for (const {id} of cases) {
    for (const [name,lang] of [["README.md","en"],["README.zh-CN.md","zh"]]) {
      const address = lang === "zh" ? "/zh/challenges.html" : "/challenges.html?lang=en";
      assert.ok(read(name).includes(address + "#" + id));
    }
    assert.ok(read("index.html").includes('href="./challenges.html#' + id + '"'));
    assert.ok(read("challenges.html").includes('href="#' + id + '"'));
  }
});

test("the agent lab is reachable and the controls exist in both languages", () => {
  for (const name of ["index.html", "zh/index.html", "README.md", "README.zh-CN.md", "docs/lab.md"]) {
    assert.ok(read(name).includes("agent.html"), name);
  }
  for (const name of ["agent.html", "zh/agent.html"]) {
    const html = read(name);
    for (const [,id] of read("web/research/agent.js").matchAll(/\bget\("([^"]+)"\)/g)) {
      assert.ok(html.includes('id="' + id + '"'), id);
    }
    const scripts = [...html.matchAll(/<script defer src="\.{1,2}\/([^"]+)"/g)];
    assert.deepEqual(scripts.map(match => match[1]),
      ["web/shared/lang.js", "web/research/rules.js", "web/research/agent-data.js", "web/research/agent-check.js", "web/research/agent.js"]);
  }
});

test("the community experiment is discoverable and controls have unique targets", () => {
  const html = read("rods.html");
  const ids = [...html.matchAll(/\bid="([^"]+)"/g)].map(match => match[1]);
  assert.equal(new Set(ids).size, ids.length);
  for (const id of read("web/experiments/rods.js").matchAll(/\$\("([^"]+)"\)/g)) assert.ok(ids.includes(id[1]), id[1]);
  for (const file of ["index.html", "sitemap.xml", "README.md", "README.zh-CN.md", "web/research/challenges.js", "web/desk/explorer.js"]) {
    assert.ok(read(file).includes("rods.html"), file);
  }
  assert.ok(html.includes("OpenSciLang/pull/82"));
  assert.ok(html.includes("task-elastic-88988747ee18"));
  assert.ok(read("art/rods.png").length > 0);
});

test("skip links focus the content without losing the experiment setting", () => {
  for (const page of ["six-checks.html?lang=en#drag/-15","zh/six-checks.html#soil/228"]) {
    const html = read(page.split(/[?#]/)[0]);
    const href = "https://example.org/OpenSciLang/" + page;
    const location = new URL(href);
    const skip = new EventTarget();
    skip.hash = html.match(/<a class="skip" href="(#[^"]+)"/)[1];
    skip.href = new URL(skip.hash,href).href;
    skip.getAttribute = name => name === "href" ? skip.hash : null;
    assert.equal(skip.hash,"#main");
    assert.match(html,/<main [^>]*id="main"/);
    const calls = [];
    const attrs = new Map();
    const main = Object.assign(new EventTarget(), {
      getAttribute:name => attrs.get(name),
      hasAttribute:name => attrs.has(name),
      setAttribute:(name,value) => attrs.set(name,String(value)),
      removeAttribute:name => attrs.delete(name),
      focus() { calls.push(attrs.has("tabindex") ? "focus" : "unfocusable"); },
      scrollIntoView() { calls.push("scroll"); }
    });
    const elements = {language:new EventTarget(), main};
    const document = {
      documentElement:{lang:html.match(/<html lang="([^"]+)"/)[1]},
      getElementById:id => elements[id] || null,
      querySelectorAll:selector => selector.includes(".skip") ? [skip] : []
    };
    vm.runInNewContext(read("web/shared/lang.js"), {URL,window:{},location,document});
    function activate(options,handled) {
      calls.length = 0;
      const event = Object.assign(new Event("click",{cancelable:true}),{button:0,detail:1},options);
      skip.dispatchEvent(event);
      assert.equal(event.defaultPrevented,handled,page + JSON.stringify(options));
      assert.deepEqual(calls.sort(),handled ? ["focus","scroll"] : []);
      assert.equal(location.href,href);
    }
    activate({detail:0},true); // Enter generates a click with detail zero.
    main.dispatchEvent(new Event("blur"));
    assert.equal(attrs.has("tabindex"),false);
    activate({},true);
    main.setAttribute("tabindex","0"); // Set by a component while the target has focus.
    main.dispatchEvent(new Event("blur"));
    assert.equal(attrs.get("tabindex"),"0");
    activate({},true);
    main.dispatchEvent(new Event("blur"));
    assert.equal(attrs.get("tabindex"),"0");
    for (const key of ["altKey","ctrlKey","metaKey","shiftKey"]) activate({[key]:true},false);
    activate({button:1},false);
    delete elements.main;
    activate({},false);
  }
});
