"use strict";
// Optional browser check. Supply playwright-core via NODE_PATH and install Chrome
// or set CHROME_PATH. From the repository root run: node tools/check_mobile.cjs
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const {chromium} = require("playwright-core");

const origin = "http://127.0.0.1:8765/";
const pages = fs.readdirSync("zh").filter(f => f.endsWith(".html"))
  .flatMap(f => [f + "?lang=en", "zh/" + f]);
pages.push(...fs.readdirSync("lesson").filter(f => f.endsWith(".html")).map(f => "lesson/" + f));
for (const file of ["casebook/arxiv/review.html", "casebook/pilot/review.html", "zotero/locate.html"]) {
  for (const lang of ["en", "zh"]) pages.push(file + "?lang=" + lang);
}

// Keep the check offline, including pages that normally read the GitHub registry.
async function localFile(route) {
  const url = new URL(route.request().url());
  if (url.origin !== new URL(origin).origin) return route.abort();
  const file = path.resolve(decodeURIComponent(url.pathname.slice(1)));
  if (!file.startsWith(process.cwd() + path.sep) || !fs.existsSync(file) || !fs.statSync(file).isFile()) {
    return route.fulfill({status:404, body:""});
  }
  return route.fulfill({path:file});
}

function layoutIssues() {
  const issues = [];
  const root = document.documentElement;
  if (root.scrollWidth > innerWidth) issues.push("page overflow");
  const ctx = document.createElement("canvas").getContext("2d");
  for (const el of document.querySelectorAll("select,input[placeholder]")) {
    if (el.disabled || !el.checkVisibility() || !el.clientWidth) continue;
    const choice = el.selectedOptions?.[0]?.text;
    const text = choice || el.value || el.placeholder;
    if (!text) continue;
    if (el.id === "source" && el.closest(".picker")) {
      const label = document.querySelector("#selection");
      if (label.innerText !== choice || label.scrollWidth > label.clientWidth) issues.push("citation");
      continue;
    }
    const s = getComputedStyle(el);
    ctx.font = [s.fontWeight, s.fontSize, s.fontFamily].join(" ");
    const padding = parseFloat(s.paddingLeft) + parseFloat(s.paddingRight);
    const available = el.clientWidth - padding - (choice ? 18 : 0);
    if (ctx.measureText(text).width > available + 1) issues.push(el.id + " clips " + text);
  }
  for (const svg of document.querySelectorAll("svg[viewBox]")) {
    const bounds = svg.getBoundingClientRect(), seen = [];
    for (const text of svg.querySelectorAll("text")) {
      const r = text.getBoundingClientRect();
      if (!r.width || !text.checkVisibility({visibilityProperty:true})) continue;
      if (r.left < bounds.left - 1 || r.right > bounds.right + 1 ||
          r.top < bounds.top - 1 || r.bottom > bounds.bottom + 1) issues.push("outside plot: " + text.textContent);
      for (const b of seen) {
        if (Math.min(r.right,b.right) - Math.max(r.left,b.left) > 2 &&
            Math.min(r.bottom,b.bottom) - Math.max(r.top,b.top) > 3) issues.push("label overlap: " + text.textContent);
      }
      seen.push(r);
    }
  }
  return issues;
}

async function check(browser, file) {
  const page = await browser.newPage({isMobile:true, hasTouch:true, viewport:{width:320,height:640}});
  try {
    const errors = [];
    page.on("pageerror", e => errors.push(e.message));
    await page.route("**/*", localFile);
    assert.equal((await page.goto(origin + file)).status(), 200);
    if (file.includes("explorer.html")) await page.locator("#total").filter({hasText:"10,000"}).waitFor();
    if (file.includes("conjectures.html")) await page.locator("#entries details").first().waitFor();
    await page.evaluate(async () => {
      document.documentElement.style.scrollBehavior = "auto";
      document.querySelectorAll("details").forEach(el => el.open = true);
      await document.fonts.ready;
    });
    for (const [width,height] of [[320,640],[390,844],[844,390]]) {
      await page.setViewportSize({width,height});
      assert.equal(await page.evaluate(() => innerWidth), width, file);
      assert.deepEqual(await page.evaluate(layoutIssues), [], file + " at " + width);
    }
    await page.setViewportSize({width:320,height:640});
    for (const field of await page.locator(".criteria-row select, .filters select, .picker #source").all()) {
      const index = await field.evaluate(el => {
        const ctx = document.createElement("canvas").getContext("2d");
        ctx.font = getComputedStyle(el).font;
        const widths = Array.from(el.options, o => ctx.measureText(o.text).width);
        return widths.indexOf(Math.max(...widths));
      });
      await field.selectOption({index});
      assert.deepEqual(await page.evaluate(layoutIssues), [], file + " " + await field.getAttribute("id"));
      await field.selectOption({index:0});
    }
    if (file.includes("rounding.html")) {
      await page.locator("#chart button").last().tap();
      const slider = page.locator("#mistakes");
      assert.equal(await slider.inputValue(), "12");
      await slider.tap();
      const selected = await page.locator('#chart [aria-pressed="true"] span').innerText();
      assert.notEqual(selected, "12");
      assert.equal(await slider.inputValue(), selected);
      assert.ok(page.url().endsWith("/" + selected));
    }
    if (file.includes("six-checks.html")) {
      for (const link of await page.locator("nav.chips a").all()) {
        await link.tap();
        for (const end of ["min","max"]) {
          await page.locator("#value").evaluate((el, key) => {
            el.value = el[key];
            el.dispatchEvent(new Event("input", {bubbles:true}));
          }, end);
          assert.deepEqual(await page.evaluate(layoutIssues), [], file + " " + await link.innerText());
        }
      }
    }
    assert.deepEqual(errors, [], file);
  } finally {
    await page.close();
  }
}

(async () => {
  const browser = await chromium.launch(process.env.CHROME_PATH ?
    {executablePath:process.env.CHROME_PATH} : {channel:"chrome"});
  try {
    for (const file of pages) await check(browser, file);
    console.log("Mobile layout and interaction checks passed for " + pages.length + " pages.");
  } finally {
    await browser.close();
  }
})().catch(error => { console.error(error); process.exitCode = 1; });
