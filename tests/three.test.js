"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const {parse, solve, normalized, encode, decode} = require("../web/reports/three-core.js");

test("both public experiments and downloads match the printed three-class report", () => {
  const read = name => require("node:fs").readFileSync(require("node:path").join(__dirname,"..",name),"utf8");
  for (const [prefix, lang, doc] of [["","en","README.md"],["zh/","zh","README.zh-CN.md"]]) {
    const html = read(prefix + "three-classes.html");
    const sample = html.match(/<textarea id="report"[^>]*>([^<]+)/)[1];
    const out = solve(parse(sample));
    assert.equal(out.count,11n);
    assert.deepEqual(out.witness(0,1,"max"), [[90,10,0],[0,90,10],[10,0,90]]);
    assert.deepEqual(out.witness(0,1,"min"), [[90,0,10],[10,90,0],[0,10,90]]);
    assert.ok(html.includes("art/social/three-classes-" + lang + ".png"));
    assert.match(html, /id="verdict"[^>]*>11 /);
    for (const file of [doc, prefix+"index.html", prefix+"feed.xml", prefix+"classification-report.html"])
      assert.ok(read(file).includes("three-classes.html"),file);
  }
});

// Independent oracle. Enumerate every row composition and score each full
// matrix with integer fractions. All products on these tiny supports fit in Number.
const sum = row => row.reduce((x, y) => x + y, 0);
function ratios(m) {
  const n = m.map(sum);
  const scores = m.map((row, i) => {
    const hit = row[i], predicted = sum(m.map(r => r[i]));
    return [[hit, predicted || 1], [hit, n[i]], [2 * hit, n[i] + predicted]];
  });
  function mean(weights) {
    return [0, 1, 2].map(j => {
      const d = scores.reduce((a, r) => a * r[j][1], 1);
      return [sum(scores.map((r, i) => weights[i] * r[j][0] * (d / r[j][1]))), d * sum(weights)];
    });
  }
  return [...scores.flat(), [sum(m.map((r, i) => r[i])), sum(n)], ...mean([1, 1, 1]), ...mean(n)];
}

function rows(n) {
  const out = [];
  for (let x = 0; x <= n; x++) for (let y = 0; y <= n - x; y++) out.push([x, y, n - x - y]);
  return out;
}

test("all cell endpoints and their witnesses match direct enumeration, with every summary subset", () => {
  for (const n of [[1,1,1], [1,2,3], [2,3,1], [3,1,2], [2,2,2]]) {
    const all = [];
    for (const a of rows(n[0])) for (const b of rows(n[1])) for (const c of rows(n[2])) {
      const m = [a,b,c];
      all.push({m, ratios: ratios(m)});
    }
    for (const [k, item] of all.entries()) {
      const display = item.ratios.map(([p,q], i) => {
        const digits = k % 4 === 0 ? 0 : (k+i) % 3, scale = 10 ** digits;
        const value = Math.floor((2*p*scale + q) / (2*q));
        return {scale, value, text: (value / scale).toFixed(digits)};
      });
      const lines = [], used = [];
      ["A","B","C","accuracy","macro avg","weighted avg"].forEach((label, j) => {
        if (j >= 3 && !(k & (1 << (j-3)))) return;
        const start = [0,3,6,9,10,13][j];
        const indices = j === 3 ? [start] : [start,start+1,start+2];
        used.push(...indices);
        lines.push([label, ...indices.map(i => display[i].text), n[j] || sum(n)].join(" "));
      });
      const valid = all.filter(v => used.every(i => {
        const [p,q] = v.ratios[i], {scale, value} = display[i];
        return 2 * Math.abs(p*scale - value*q) <= q;
      }));
      const text = lines.join("\n"), z = solve(parse(text));
      assert.equal(z.status, "compatible", text);
      assert.equal(z.count, BigInt(valid.length), text);
      const witnesses = new Set(valid.map(v => JSON.stringify(v.m)));
      for (let i = 0; i < 3; i++) for (let j = 0; j < 3; j++) {
        const values = valid.map(v => v.m[i][j]);
        for (const side of ["min","max"]) {
          const m = z.witness(i,j,side);
          assert.equal(z[side][i][j], Math[side](...values), text);
          assert.equal(m[i][j], z[side][i][j], text);
          assert.ok(witnesses.has(JSON.stringify(m)), text);
        }
      }
    }
  }
});

const full = "A 0.40 0.67 0.50 3\nB 0.50 0.50 0.50 4\nC 1.00 0.60 0.75 5\n" +
  "accuracy 0.58 12\nmacro avg 0.63 0.59 0.58 12\nweighted avg 0.68 0.58 0.60 12";

test("every score including the seven summary scores can rule out a report", () => {
  const unique = solve(parse(full));
  assert.equal(unique.count, 1n);
  assert.deepEqual(unique.min, [[2,1,0],[2,2,0],[1,1,3]]);
  for (const m of full.matchAll(/[01]\.\d{2}/g)) {
    const changed = full.slice(0,m.index) + "0.00" + full.slice(m.index+4);
    const z = solve(parse(changed));
    assert.equal(z.status, "incompatible", changed);
    assert.equal(z.count, 0n);
    assert.equal(z.min, null);
    assert.equal(z.max, null);
  }
  // Each class has feasible margins and the column totals add up. The
  // three misses in row A cannot fit into the two free slots in B and C.
  const impossible = "A .25 .25 .25 4\nB .50 .50 .50 2\nC .50 .50 .50 2";
  assert.equal(solve(parse(impossible)).count, 0n);
});

test("both rounding ties and zero precision for an empty column", () => {
  for (const r of ["0.12","0.13"]) {
    const z = solve(parse("A 1.00 " + r + " .22 8.0\nB .50 1.00 .67 7.0\nC 1.00 1.00 1.00 2.0"));
    assert.equal(z.count, 1n);
    assert.deepEqual(z.min, [[1,7,0],[0,7,0],[0,0,2]]);
  }
  const z = solve(parse("A 0.00 0.00 0.00 2\nB .50 1.00 .67 2\nC 1.00 1.00 1.00 1"));
  assert.deepEqual(z.max, [[0,2,0],[0,2,0],[0,0,1]]);
});

function uniform(score,n) {
  return ["A","B","C","macro avg","weighted avg"].map((name,i) =>
    [name,score,score,score,i < 3 ? n : 3*n].join(" ")).join("\n");
}

test("billion-scale exact counts, sub-ULP near misses and a bounded search", () => {
  const z = solve(parse(uniform("0.900000000",1000000000)));
  assert.equal(z.count, 100000001n);
  assert.deepEqual(z.witness(0,1,"min"), [[9e8,0,1e8],[1e8,9e8,0],[0,1e8,9e8]]);
  assert.deepEqual(z.witness(0,1,"max"), [[9e8,1e8,0],[0,9e8,1e8],[1e8,0,9e8]]);
  // 499999999 / 999999999 falls just below 0.4999999995.
  assert.equal(solve(parse(uniform("0.500000000",999999999))).count, 0n);
  // The first search admits witnesses before hitting the work limit.
  // Neither a partial count nor partial extrema should escape.
  for (const n of [1000,1000000000]) {
    const wide = solve(parse(uniform("1",n)));
    assert.equal(wide.status, "unresolved");
    for (const field of ["min","max","count"]) assert.equal(wide[field], null);
    assert.throws(() => wide.witness(0,1,"max"), RangeError);
  }
});

test("numeric replay strips labels, preserves zeros and rejects malformed links", () => {
  for (const text of [full, full.split("\n").slice(0,3).join("\n")]) {
    const privateText = text.replace("A ","private label ").replace("C ","第三类 ").replaceAll("\n","\r\n");
    const r = parse(" precision recall f1-score support\n\n" + privateText), hash = encode(r);
    assert.match(hash, /^#t1\/[0-9.,/-]+$/);
    assert.equal(normalized(r), normalized(parse(text)));
    assert.equal(decode(hash), normalized(r));
    assert.match(decode(hash), /0\.40 /);
    for (const link of [hash+"/",hash+"?foo=1",hash.replace("0.40","0.4.0"),"#t1/1/2"])
      assert.throws(() => decode(link), RangeError);
  }
});

test("reject invalid class counts, duplicated labels, totals, scores and supports", () => {
  const classes = full.split("\n").slice(0,3).join("\n");
  for (const text of ["", full.split("\n").slice(0,2).join("\n"), classes + "\nD 1 1 1 5",
    full.replace("C ","A "), full.replace("C ","accuracy "), full.replace("macro avg","micro avg"),
    full.replace("12","11"), classes + "\naccuracy 0.58 12\naccuracy 0.58 12",
    classes + "\nweighted avg 1 1 1 12\nweighted avg 1 1 1 12",
    ...["-1","95%","0.1000000000","1.1","NaN","1e-3"].map(x => full.replace("0.40",x)),
    ...["0","-2","3.5","1000000001"].map(x => classes.replace(" 3\n"," "+x+"\n"))])
    assert.throws(() => parse(text), RangeError);
});
