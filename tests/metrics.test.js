"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const table = require("../web/reports/metrics.js");
const read = name => fs.readFileSync(path.join(__dirname, "..", name), "utf8");

test("check the published matrix and the synthetic control", () => {
  for (const [key, row, published] of [["figure9", table(2938,2475,150227), true],
                                      ["control", table(2940,2940,98000), false]]) {
    assert.deepEqual(row.counts, JSON.parse(read("audits/transit-metrics/" + key + ".json")));
    assert.equal(row.published, published);
    assert.equal(row.accOK, true);
    assert.equal(row.tssOK, !published);
  }
  assert.equal(table(2938,2475,150227).tss.toFixed(6), "0.980434");
  for (const args of [[2938,2939,150227],[2990,0,150227],[2938,0,0],[2938,1.5,98000]])
    assert.throws(() => table(...args), RangeError);
});

test("all allowed error assignments at the published class totals violate the TSS display", () => {
  for (let e = 2900; e <= 2970; ++e) {
    for (let fn = 0; fn <= e; ++fn) {
      const r = table(e, fn, 150227);
      assert.equal(r.accOK, e >= 2925 && e <= 2955);
      assert.equal(r.tssOK, false);
    }
  }
  // Coverage of both inclusive midpoint boundaries for TSS.
  assert.equal(table(2940,2940,84000).tssOK, true);
  assert.equal(table(2940,2940,83999).tssOK, false);
  assert.equal(table(2940,2940,117600).tssOK, true);
  assert.equal(table(2940,2940,117601).tssOK, false);
});

test("four exact rounding rules meet their sharp last possible class size", () => {
  for (const [rule,lo,hi,cap,eq] of [
    ["nearest",2925,2955,118200,true],["half-up",2926,2955,118199,false],
    ["half-even",2925,2955,118199,false],["truncate",2911,2940,146999,false]
  ]) {
    assert.deepEqual(table.boundary(rule), {errors:hi,positives:cap});
    for (let e=2900;e<=2970;e++)
      assert.equal(table(e,e,cap,rule).accOK, lo<=e && e<=hi);
    const fits=table(hi,hi,cap,rule), next=table(hi,hi,cap+1,rule);
    assert.ok(fits.accOK && fits.tssOK);
    assert.ok(next.accOK && !next.tssOK);
    assert.ok(read("metrics.html").includes("#m1/"+[rule,hi,hi,cap].join("/")));
    // At cap+1 the most extreme allowed allocation already fails.
    // Independently check every allocation permitted by the accuracy interval.
    for (let e=lo;e<=hi;e++) for(let fn=0;fn<=e;fn++)
      assert.equal(table(e,fn,cap+1,rule).tssOK,false);
    if (rule!=="truncate") {
      assert.equal(table(2940,2940,117600,rule).tssOK,eq);  // 0.975
      assert.equal(table(2940,2940,84000,rule).tssOK,rule!=="half-even"); // 0.965
    }
  }
  const a=table(2940,2940,146999,"truncate"), b=table(2940,2940,147000,"truncate");
  assert.equal(a.tss.toFixed(6),b.tss.toFixed(6));
  assert.equal(a.tss.toFixed(9),"0.979999864");
  assert.equal(b.tss.toFixed(9),"0.980000000");
  assert.throws(()=>table(2940,2940,147000,"bogus"), RangeError);
});

test("the minimum preset minimizes TSS over all accuracy-compatible Figure 9 splits", () => {
  for (const rule of ["nearest","half-up","half-even","truncate"]) {
    const {reset, minimum, control} = table.examples(rule);
    assert.deepEqual(reset, table(2938,2475,150227,rule));
    assert.deepEqual(control, table(2940,2940,98000,rule));
    let lowest = reset;
    for (let e = 2900; e <= 2970; e++) {
      if (!table(e,0,150227,rule).accOK) continue;
      for (let fn = 0; fn <= e; fn++) {
        const row = table(e,fn,150227,rule);
        if (row.tss < lowest.tss) lowest = row;
      }
    }
    assert.deepEqual(minimum, lowest);
    assert.ok(minimum.accOK && !minimum.tssOK);
    assert.ok(control.accOK && control.tssOK);
  }
});

test("both README charts and replay links reproduce the three interactive presets", () => {
  const chart = require("../tools/readme-chart.cjs");
  for (const zh of [false,true]) {
    const doc = read(zh ? "README.zh-CN.md" : "README.md");
    const intro = doc.split("<details>")[0];
    const counts = [...intro.matchAll(/\| \*{0,2}(\d{1,3}(?:,\d{3})?)\*{0,2} (?=\|)/g)].map(m=>Number(m[1].replace(",","")));
    const {tn,fp,fn,tp} = table(2938,2475,150227).counts;
    assert.deepEqual(counts,[tn,fp,fn,tp]);
    assert.ok(!intro.includes("0.980434"));
    assert.ok(intro.includes("prompts/paper-") && intro.includes("#m1/nearest/2938/2475/150227"));
    const html = read((zh ? "zh/" : "") + "metrics.html");
    const file = "art/transit-" + (zh ? "zh" : "en") + ".svg";
    const svg = read(file).replace(/\r\n/g, "\n");
    assert.equal(svg, chart(zh), "Regenerate charts with node tools/readme-chart.cjs");
    assert.ok(doc.includes("](" + file + ")"));
    assert.match(svg, /prefers-reduced-motion: no-preference/);
    for (const [id, row] of Object.entries(table.examples())) {
      const url = table.trialLink(row,zh);
      assert.ok(html.includes('id="' + id + '"'));
      assert.ok(svg.includes(">" + row.tss.toFixed(6) + "</text>"));
      assert.ok(doc.includes("](" + url + ")"));
      assert.deepEqual(table.parseTrial(new URL(url).hash), row);
    }
  }
});

test("rounded text keeps a near miss distinct from an exact TSS cut", () => {
  for (const [rule,e,fn,p,shown,ok] of [
    ["truncate",2940,1496,130047,"0.9799999999919",true],
    ["truncate",2911,886,83076,"0.9800000000266",false],
    ["truncate",2926,2137,80953,"0.9699999998720",false],
    ["half-up",2940,1530,82645,"0.9749999999652",true],
    ["half-up",2940,1673,87935,"0.9750000002346",false],
    ["truncate",2940,2940,147000,"0.980000000",false],
    ["nearest",2955,2955,118200,"0.975000000",true]
  ]) {
    const row = table(e,fn,p,rule);
    assert.equal(row.tssOK,ok);
    for (const zh of [true,false]) assert.ok(table.evidence(row,zh).includes("≈ " + shown + " ·"));
  }
});

test("replays recover exact inputs in either language and recompute provenance", () => {
  for (const row of [table(2938,2475,150227), table(2940,2940,146999,"truncate"),
                     table(2955,0,220000,"half-even"),table(2900,2899,80000,"half-up")]) {
    for (const zh of [false,true]) {
      const link=table.trialLink(row,zh);
      assert.ok(link.startsWith("https://ephemeral6.github.io/OpenSciLang/" +
        (zh?"zh/metrics.html":"metrics.html?lang=en") + "#m1/"));
      const copy=table.parseTrial(new URL(link).hash);
      assert.deepEqual(copy,row);
      const note=table.evidence(copy,zh);
      assert.ok(note.includes(link) && note.includes("10.3390/axioms12040348"));
      assert.ok(note.includes(copy.rule) && note.includes(copy.tss.toFixed(9)));
      assert.equal(note.includes(zh?"合成对照":"Synthetic control"),!row.published);
      assert.ok(note.includes("FN = "+row.counts.fn));
      const {download, href} = table.evidenceFile(copy,zh);
      assert.ok(download.startsWith((row.published ? "figure9-" : "synthetic-") + row.rule + "-"));
      assert.ok(download.endsWith(zh ? "-zh.md" : "-en.md"));
      assert.ok(href.startsWith("data:text/markdown;charset=utf-8,"));
      assert.equal(decodeURIComponent(href.split(",")[1]),note+"\n");
      assert.ok(note.includes(table.auditCommand(row,zh)));
      assert.ok(note.includes("pp. 11–12, Fig. 9 & Eq. (12)"));
    }
  }
  for (const bad of ["#m1/fake/2940/0/146999", "#m1/nearest/2940/2941/147000",
    "#m1/nearest/2940/00/147000", "#m1/nearest/2940/1/220001",
    "#m1/nearest/2940/1/147000\n", "#m1/nearest/2940/1/147000?published",
    "#m1/truncate/2940/2940/1e5", "#m1/truncate/2940/2940/146999/",
    "#m1/half-even/2900/2300/70000", "#m1/nearest/2899/0/80000"])
    assert.equal(table.parseTrial(bad),null,bad);
  for(const [prefix,lang] of [["","en"],["zh/","zh"]]){
    const page=read(prefix+"metrics.html");
    assert.ok(page.includes("OpenSciLang/pull/246"));
    assert.ok(page.includes("one-sample-"+lang+".png"));
    const png=fs.readFileSync(path.join(__dirname,"..","art","one-sample-"+lang+".png"));
    assert.deepEqual([png.readUInt32BE(16),png.readUInt32BE(20)],[1080,1350]);
  }
});

test("home and README share the unmodified casebook task with no hints from either example", () => {
  const record = "exoplanet-c4f1b6670ac4/table1-radius-mismatch";
  const input = name => read("casebook/" + name + ".jsonl").trim().split(/\r?\n/).map(JSON.parse);
  const source = input("records").find(row => row.record === record).source;
  const row = table(2938,2475,150227);
  for (const [lang, prefix, doc] of [["en","","README.md"], ["zh","zh/","README.zh-CN.md"]]) {
    const expected = input("sources-" + lang).find(row => row.id === source).input;
    const prompt = "prompts/paper-" + lang + ".txt";
    assert.equal(read(prompt).replace(/\r\n/g, "\n"), expected + "\n");
    assert.doesNotMatch(expected, /99\.02|0\.97|TSS|Figure 9|Table 1|图 9|表 1|radius-mismatch/);
    const html = read(prefix + "index.html").replace(/\r\n/g, "\n");
    assert.ok(html.includes('<pre id="paper-' + lang + '" hidden>' + expected + '</pre>'));
    assert.ok(html.includes('href="' + (prefix ? "../" : "./") + prompt + '"'));
    for (const page of [html, read(doc)]) {
      assert.ok(page.includes("#record=" + record));
      assert.ok(page.includes("/" + prompt));
    }
    const check = html.split('class="paper-check"')[1].split("</section>")[0];
    assert.ok(check.includes("axioms-12-00348-v4.pdf#page=11"));
    const cells = [...check.matchAll(/<td[^>]*>([\d,]+)<\/td>/g)].map(m => Number(m[1].replaceAll(",", "")));
    assert.deepEqual(cells, ["tn", "fp", "fn", "tp"].map(key => row.counts[key]));
    assert.ok(check.includes(row.accuracy.toFixed(2) + "%"));
    assert.ok(check.includes(row.tss.toFixed(6)));
  }
});

test("edits turn a direct experiment link into a replay without replacing unrelated anchors", () => {
  const row = table(2940,2940,146999,"truncate");
  for (const from of ["#test","#m1/nearest/2938/2475/150227"]) {
    const hash = table.editedTrialHash(from,row);
    assert.deepEqual(table.parseTrial(hash),row);
    for (const zh of [true,false]) assert.equal(new URL(table.trialLink(row,zh)).hash,hash);
  }
  for (const hash of ["","#proof","#one-sample","#test-other","#independent"])
    assert.equal(table.editedTrialHash(hash,row), hash);
});

test("terminal replays use the paper only for its original table and retain every display rule", () => {
  for (const rule of ["nearest","half-up","half-even","truncate"]) {
    for (const zh of [true,false]) {
      const suffix = (rule === "nearest" ? "" : " --round " + rule) + (zh ? " --lang zh" : "");
      const {reset, minimum, control} = table.examples(rule);
      assert.equal(table.auditCommand(reset,zh), "python -m openscilang audit --demo" + suffix);
      for (const row of [minimum, control, table(2938,2474,150227,rule), table(2900,0,80000,rule),
                         table(2970,2970,220000,rule), table(2940,2940,146999,rule)]) {
        const text = table.auditCommand(row,zh);
        assert.equal(text, "echo '" + JSON.stringify(row.counts) + "' | python -m openscilang audit -" + suffix);
      }
    }
  }
  const row = table.examples().control;
  assert.throws(() => table.auditCommand({...row,rule:"unknown"}), RangeError);
  assert.throws(() => table.auditCommand({...row,counts:{...row.counts,fn:"2940"}}), RangeError);
  assert.equal(table.auditCommand({...row,counts:{...row.counts,tss:"extra'"}},false),table.auditCommand(row,false));
});

test("the first action opens the working sliders and both scores share one live region", () => {
  for (const prefix of ["", "zh/"]) {
    const home = read(prefix + "index.html");
    const actions = home.split('class="actions"')[1].split("</div>")[0];
    assert.ok(actions.includes('href="./metrics.html#test"'));
    assert.ok(actions.includes('id="copy-paper"'));
    assert.ok(home.includes('class="paper-play" href="./metrics.html#test"'));
    const page = read(prefix + "metrics.html");
    const trial = page.split('<section id="test"')[1].split("</section>")[0];
    const navigation = trial.split('class="replay-cite"')[1].split("</div>")[0];
    assert.ok(navigation.includes('href="https://github.com/Ephemeral6/OpenSciLang"'));
    assert.ok(navigation.includes('axioms-12-00348-v4.pdf#page=11'));
    for (const id of ["pip-install","pip-replay"]) {
      assert.ok(trial.includes('id="'+id+'"'));
      assert.ok(trial.includes('data-copy="'+id+'"'));
    }
    const scores = trial.split('class="trial-live" aria-live="polite" aria-atomic="true"')[1]
      .split('class="trial-math"')[0];
    for (const id of ["accuracy","score","acc-check","tss-check","status"]) {
      assert.ok(scores.includes('id="'+id+'"'));
      assert.equal(page.split('id="'+id+'"').length, 2);
    }
    for (const id of ["total","miss","positives"])
      assert.ok(trial.includes('id="'+id+'" type="range"'));
  }
});

test("the lab cites the article as its source in both languages", () => {
  for (const prefix of ["", "zh/"]) {
    for (const [name,doi,title] of [
      ["metrics", "10.3390/axioms12040348", "One-Dimensional Convolutional Neural Networks for Detecting Transiting Exoplanets"],
      ["dublin", "10.5194/os-18-511-2022", "A newly reconciled dataset for identifying sea level rise and variability in Dublin Bay"],
    ]) {
      const html = read(prefix + name + ".html");
      assert.ok(html.includes('itemtype="https://schema.org/WebPage"'));
      const cite = html.split('itemprop="citation" itemscope itemtype="https://schema.org/ScholarlyArticle">')[1].split("</p>")[0];
      assert.ok(cite.includes('itemprop="name">' + title + "</cite>"));
      assert.ok(cite.includes('href="https://doi.org/' + doi + '"'));
      assert.ok(cite.includes('itemprop="identifier">' + doi + "</span>"));
    }
    const compare = read(prefix + "paper.html").split('<details id="compare" hidden>')[1].split('</details>')[0];
    assert.ok(compare.includes('id="figure-comparison" hidden>'));
    assert.ok(compare.includes('href="./metrics.html"'));
  }
});

test("both versions link the source-only task, evidence, proof and offline lab", () => {
  for (const prefix of ["", "zh/"]) {
    const html = read(prefix + "metrics.html");
    for (const id of ["#source=ref-c4f1b6670ac4", "axioms-12-00348-v4.pdf#page=11",
                      "2955 / 149773", "openscilang.pyz", "counts.json", 'id="save-evidence"']) assert.ok(html.includes(id));
    for (const doc of ["index.html", "research.html"]) assert.ok(read(prefix + doc).includes("metrics.html"));
  }
});
