"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const {reviewSheet} = require("../web/desk/community.js");
const {catalogRows, filterRows} = require("../web/desk/conjectures.js");
const {revision,records} = require("../community.json");
const groups = new Map();
for (const [filename,note] of Object.entries(records)) {
  const [,task,slug] = filename.split("/");
  if (!groups.has(task)) groups.set(task,[]);
  groups.get(task).push({id:"note/" + task + "/" + slug.slice(0,-5), user:note.submitted_by || "",
    pr:note.pr ? String(note.pr) : "",source:note.url,filename});
}
const read = name => fs.readFileSync(path.join(__dirname,"..",name),"utf8");

test("each worksheet lists every exact pinned record and source with attribution", () => {
  for (const [task,rows] of groups) {
    for (const zh of [false,true]) {
      const md = reviewSheet(task,rows,revision,zh);
      assert.equal(md.split("/blob/"+revision+"/").length-1,rows.length);
      assert.equal(md.includes(zh?"对照复核记录":"Compare the checks"),rows.length>1);
      for (const row of rows) {
        assert.ok(md.includes("/blob/"+revision+"/"+row.filename+")"));
        assert.ok(md.includes("<"+new URL(row.source).href+">"));
        if (row.pr) {
          assert.ok(md.includes("@"+row.user));
          assert.ok(md.includes("/pull/"+row.pr+")"));
        } else assert.ok(md.includes(zh?"初始示例":"Initial example"));
      }
    }
  }
});

test("invalid revisions, unrelated records and injected links never enter worksheets", () => {
  const id = "cooling-attack", rows=groups.get(id);
  assert.ok(rows.some(row=>row.pr==="522"));
  assert.throws(()=>reviewSheet(id,rows,"main",false));
  assert.throws(()=>reviewSheet(id,[],revision,false));
  assert.throws(()=>reviewSheet(id,groups.get("coulomb-source"),revision,false));
  for (const fields of [{id:"note/cooling-attack/../raw"},{user:"name]("},{source:"javascript:alert(1)"},{pr:"52#"}])
    assert.throws(()=>reviewSheet(id,[{...rows[0],...fields}],revision,true));
});

test("all community task links, first checks and conjectures agree without changing review labels", () => {
  for (const dir of ["","zh/"]) {
    const page=read(dir+"community.html");
    const catalog=read(dir+"conjectures.html");
    const counts=JSON.parse(catalog.split('id="submission-counts">')[1].split("</script>")[0]);
    const rows=catalogRows(require("../conjectures.json"));
    for (const row of rows) {
      row.submissions=counts[row.id] || 0;
      assert.equal(row.submissions,groups.get(row.id)?.length || 0);
    }
    assert.ok(counts["bns-disk-eq-11"] && counts["bns-disk-eq-3"]);
    assert.equal(counts["bns-disk-eq-12"],undefined);
    assert.deepEqual(filterRows(rows,{mode:"submitted"}).map(row=>row.id).sort(),Object.keys(counts).sort());
    for (const [task,group] of groups) {
      const cls=group.length>1?"compare-link":"sheet-link";
      assert.equal(page.split('class="'+cls+'" href="#task/'+task+'"').length-1,group.length);
      assert.equal(page.split('href="./conjectures.html#'+task+'"').length-1,counts[task] || 0);
    }
    const first=read(dir+"first.html");
    for (const id of ["galileo-attack","parallel-model","spring-compose"])
      assert.ok(groups.has(id) && first.includes('href="./community.html#task/'+id+'"'));
  }
});
