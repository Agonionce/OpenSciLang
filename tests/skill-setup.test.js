"use strict";

const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const {command, verify, setupPath} = require("../web/shared/skill-setup.js");
const site = "https://ephemeral6.github.io/OpenSciLang";
const clients = ["codex", "claude-code", "github-copilot", "cursor", "gemini-cli", "opencode"];
const tasks = ["report", "figure9", "digits", "diffusion", "paper", "draw"];
const read = file => fs.readFileSync(path.join(__dirname, "..", file), "utf8");

test("skill links reproduce every install and task without sharing other state", () => {
  for (const client of clients) {
    const dir = client === "claude-code" ? ".claude" : ".agents";
    assert.equal(verify(client), "python -I " + dir + "/skills/openscilang/scripts/lab.py reconstruct --demo --json");
    for (const source of ["site", "repo"]) {
      const url = source === "site" ? site : "Ephemeral6/OpenSciLang";
      assert.equal(command(client, source), "npx skills add " + url + " --skill openscilang --agent " + client);
      for (const task of tasks) {
        const link = new URL(setupPath(client, source, task), site + "/");
        assert.equal(link.pathname, "/OpenSciLang/research.html");
        assert.equal(link.hash, "#skill");
        const query = {task, agent:client};
        if (source === "repo") query.install = source;
        assert.deepEqual(Object.fromEntries(link.searchParams), query);
      }
    }
  }
});

test("arbitrary link fields never enter shell commands or shared URLs", () => {
  for (const bad of [undefined, "cursor --global", "repo&path=local", "toString", "draw\n", "codex;echo bad", "__proto__"]) {
    assert.equal(command(bad, bad), command("codex", "site"));
    assert.equal(verify(bad), verify("codex"));
    assert.equal(setupPath(bad, bad, bad), "research.html?task=report&agent=codex#skill");
  }
});

test("each language links the additional clients to the same paper and ships both entry points", () => {
  for (const prefix of ["", "zh/"]) {
    const readme = read(prefix ? "README.zh-CN.md" : "README.md");
    const html = read(prefix + "research.html");
    for (const page of [html, read(prefix + "index.html")]) assert.match(page, /web\/shared\/skill-setup\.js/);
    for (const task of tasks) assert.ok(html.includes('value="' + task + '"'));
    for (const client of clients.slice(2)) {
      const link = site + "/" + prefix + "research.html?" + (prefix ? "" : "lang=en&") + "task=figure9&agent=" + client + "#skill";
      for (const doc of [readme, read("docs/lab.md")]) assert.ok(doc.includes(link), link);
    }
  }
  assert.ok(read("tools/package_research.py").includes('"web/shared/skill-setup.js"'));
});
