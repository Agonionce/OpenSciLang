"use strict";
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const test = require("node:test");
const vm = require("node:vm");

const html = fs.readFileSync(path.join(__dirname, "../casebook/review-template.html"), "utf8");
const script = html.match(/<script>([\s\S]*?)<\/script>/)[1];
const batch = "a".repeat(64);

function sheet(confirm) {
  const fields = {};
  const element = () => ({
    selectedIndex: 0, children: [], add() {}, prepend() {}, setAttribute() {},
    get selectedOptions() { return this.children.slice(this.selectedIndex, this.selectedIndex + 1); },
    set id(name) { fields[name] = this; },
    append(...items) { this.children.push(...items); },
    replaceChildren(...items) { this.children = items; }
  });
  const get = id => fields[id] ??= element();
  get("run-data").textContent = JSON.stringify({batch, lang: "en", rows: [
    {id: "p", status: "reply", input: "Paper\nhttps://example.org/", reply: "Synthetic answer"}
  ]});
  vm.runInNewContext(script, {
    URL, TextDecoder, confirm, location: {href: "file:///review.html", hash: ""},
    Option: class { constructor(text, value) { this.text = text; this.value = value; } },
    window: {addEventListener() {}},
    document: {documentElement: {}, getElementById: get, createElement: element,
      querySelector: element, querySelectorAll: () => []}
  });
  return fields;
}

function review(rating = "supported", version = "review-1") {
  const keys = ["attribution", "assumptions", "rivals", "control", "reproduction"];
  const p = Object.fromEntries(keys.map(k => [k, {
    rating: k === "control" ? rating : "supported", reason: "Sample reason"
  }]));
  return new Blob([JSON.stringify({version, batch, reviews: {p}})]);
}

function delayed(file, fail) {
  let resume;
  return {
    size: file.size,
    async arrayBuffer() {
      await new Promise(resolve => { resume = resolve; });
      if (fail) throw new Error("old read failed");
      return file.arrayBuffer();
    },
    release() { assert.equal(typeof resume, "function"); resume(); }
  };
}

test("a current comparison reports one disagreement and clears on a file change", async () => {
  const page = sheet();
  page["review-a"].files = [review()];
  page["review-b"].files = [review("partial")];
  await page.compare.onclick();
  assert.match(page.message.textContent, /1 \/ 5$/);
  assert.equal(page.result.children.length, 1);
  page["review-a"].files = [];
  page["review-a"].onchange();
  assert.equal(page.message.textContent, "");
  assert.equal(page.result.children.length, 0);
});

for (const side of ["review-a", "review-b"]) {
  for (const outcome of ["success", "failure", "clear"]) {
    test(`${side}: ignore a late read after changing files (${outcome})`, async () => {
      const page = sheet();
      const input = page[side];
      page["review-a"].files = [review()];
      page["review-b"].files = [review()];
      // The old pair agrees. Hold one read until the new selection has taken effect.
      const pending = delayed(input.files[0], outcome === "failure");
      input.files = [pending];
      const old = page.compare.onclick();
      input.files = outcome === "clear" ? [] : [review("partial")];
      input.onchange();
      if (outcome !== "clear") {
        await page.compare.onclick();
        assert.match(page.message.textContent, /1 \/ 5$/);
      }
      pending.release();
      await old;
      assert.match(page.message.textContent, outcome === "clear" ? /^$/ : /1 \/ 5$/);
      assert.equal(page.result.children.length, outcome === "clear" ? 0 : 1);
    });
  }
}

test("an old success cannot hide an error in the current comparison", async () => {
  const page = sheet();
  const pending = delayed(review());
  page["review-a"].files = [pending];
  page["review-b"].files = [review()];
  const old = page.compare.onclick();
  page["review-a"].files = [review("partial", "draft-1")];
  page["review-a"].onchange();
  await page.compare.onclick();
  assert.match(page.message.textContent, /Choose two complete review files/);
  pending.release();
  await old;
  assert.match(page.message.textContent, /Choose two complete review files/);
  assert.equal(page.result.children.length, 0);
});

for (const outcome of ["success", "failure"]) {
  test(`resuming a newer draft ignores a late ${outcome} without prompting`, async t => {
    const confirm = t.mock.fn(() => true);
    const page = sheet(confirm);
    const pending = delayed(review("supported", "draft-1"), outcome === "failure");
    page.resume.files = [pending];
    const old = page.resume.onchange();
    page.resume.files = [review("partial", "draft-1")];
    await page.resume.onchange();
    assert.equal(page["rating-control"].value, "partial");
    pending.release();
    await old;
    assert.deepEqual([confirm.mock.callCount(), page["rating-control"].value, page["draft-note"].textContent],
                     [0, "partial", "Draft loaded."]);
  });
}

test("only a confirmed draft replaces an existing note", async () => {
  const decisions = [false, true];
  const page = sheet(() => decisions.shift());
  const reason = page["reason-control"];
  reason.value = "Keep this note";
  reason.oninput();
  page.resume.files = [review()];
  await page.resume.onchange();
  assert.match(page["draft-note"].textContent, /Choose a draft/);
  for (const expected of ["Keep this note", "Sample reason"]) {
    page.resume.files = [review("partial", "draft-1")];
    await page.resume.onchange();
    assert.equal(page["reason-control"].value, expected);
    assert.equal(page["draft-note"].textContent, decisions.length ? "" : "Draft loaded.");
  }
  assert.equal(decisions.length, 0);
});
