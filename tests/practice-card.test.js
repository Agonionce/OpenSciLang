"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const path = require("node:path");

// Capture the labels sent to the canvas without giving the renderer access
// to a browser document, session, network or submitted answers.
const context = {Path2D: class {}};
vm.runInNewContext(fs.readFileSync(path.join(__dirname, "../web/research/practice-card.js"), "utf8"), context);
for (const lang of ["en", "zh"]) {
  test("practice card exports only public labels and aggregate scores in " + lang, () => {
    const labels = [];
    const ctx = {
      fillText(text) { labels.push(text); },
      createLinearGradient() { return {addColorStop() {}}; },
      fillRect() {}, save() {}, restore() {}, scale() {}, translate() {},
      beginPath() {}, lineTo() {}, stroke() {}
    };
    const canvas = {getContext: () => ctx, toDataURL: type => type};
    for (const score of [0, 2, 3]) {
      labels.length = 0;
      assert.equal(context.renderPracticeCard(canvas, lang, score, 3, 3), "image/png");
      assert.deepEqual([canvas.width, canvas.height], [1200, 630]);
      assert.deepEqual(labels, [
        "OpenSciLang",
        lang === "zh" ? "练习成绩" : "Practice results",
        lang === "zh" ? "科学反例挑战" : "Counterexample Lab",
        score + " / 3",
        lang === "zh" ? "首次答对" : "Correct on first try",
        lang === "zh" ? "已完成 3/3 题" : "3/3 completed",
        "ephemeral6.github.io/OpenSciLang",
        lang === "zh" ? "你也来挑战" : "Your turn"
      ]);
    }
  });
}
