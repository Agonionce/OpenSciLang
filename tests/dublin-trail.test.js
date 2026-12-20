"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const Dublin = require("../web/experiments/dublin-model.js");
const trail = require("../web/desk/trail.js");

// Run the actual page handlers. Capture what each action sends to the review dialog.
function page(hash) {
  const buttons = {};
  const node = () => ({setAttribute(){}, replaceChildren(){}, append(){}, focus(){}, reset(){}});
  const elements = new Map();
  const get = id => {
    if (!elements.has(id)) elements.set(id,node());
    return elements.get(id);
  };
  const guess = {...node(),value:"unknown",textContent:"Can't tell yet"};
  const preset = {...node(),dataset:{shift:"238"}};
  get("choices").querySelectorAll = () => [guess];
  get("share-view").before = make => {buttons.replay = make;};
  get("share-question").after = make => {buttons.resume = make;};
  const document = {
    getElementById:get, createElementNS:node,
    querySelectorAll:selector => selector === "[data-shift]" ? [preset] : [],
  };
  const root = new URL("https://example.org/");
  const location = new URL("dublin.html"+hash, root);
  const OSL = {root,lang:"en",t:en=>en,pageURL:file=>new URL(file,root),review:{button:make=>make,forget(){}}};
  const window = {OSL,addEventListener(){}};
  vm.runInNewContext(fs.readFileSync(path.join(__dirname,"../web/experiments/dublin.js"),"utf8"),
    {window,location,document,Dublin,URL,matchMedia:()=>({matches:false}),history:{replaceState(){}}});
  return {buttons,guess,preset,get};
}

test("a shared Dublin setting is not counted as a personal check before import", () => {
  const sender = page("");
  sender.guess.onclick();
  sender.preset.onclick();
  const {initial,target} = sender.buttons.replay();
  assert.deepEqual(Array.from(initial,s=>s.values?.observed),[undefined,"199","-39"]);
  const json = JSON.stringify(trail.resume(trail.empty(target),initial));
  const recipient = page("#lab/238");
  assert.equal(recipient.get("shift").value,238);
  assert.equal(recipient.buttons.replay().initial.length,0);
  recipient.preset.onclick();
  assert.equal(recipient.buttons.replay().initial.length,1);
  const resumed = recipient.buttons.resume();
  assert.equal(resumed.initial.length,0);
  const first = trail.resume(trail.empty(resumed.target),resumed.initial);
  assert.equal(trail.extend(first,json).steps.length,3);
});
