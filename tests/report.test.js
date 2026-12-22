"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const {parse, solve, encode, decode, normalized, compareMatrix} = require("../web/reports/report-core.js");
const read = name => fs.readFileSync(path.join(__dirname, "..", name), "utf8");
const reportText = name => read(name).match(/<textarea id="report"[^>]*>([^<]+)/)[1];
const demo = reportText("classification-report.html");
const one = "A 0.86 0.90 0.88 20\nB 0.89 0.85 0.87 20\naccuracy 0.88 40\n" +
            "macro avg 0.88 0.88 0.87 40\nweighted avg 0.88 0.88 0.87 40";

test("both locales display the same 2,500-solution puzzle and proof", () => {
  const x = solve(parse(demo));
  assert.equal(x.count, 2500n);
  assert.deepEqual(x.best, [[9999,0],[0,9999]]);
  assert.deepEqual(x.worst, [[9950,49],[49,9950]]);
  for (const name of ["classification-report.html","zh/classification-report.html"]) {
    assert.equal(reportText(name).replaceAll("\r\n","\n"), demo.replaceAll("\r\n","\n"));
    assert.deepEqual(solve(parse(reportText(name))), x);
    assert.ok(read(name).includes("9,949 / 9,999"));
  }
  for (const file of ["README.md","README.zh-CN.md","index.html","zh/index.html","metrics.html","zh/metrics.html"]) {
    assert.ok(read(file).includes("classification-report.html"));
  }
});

test("all thirteen scores count, including optional averages", () => {
  const solution = solve(parse(one));
  assert.equal(solution.count, 1n);
  assert.deepEqual(solution.best, [[18,2],[3,17]]);
  let n = 0;
  for (const m of one.matchAll(/0\.\d{2}/g)) {
    const changed = one.slice(0,m.index) + "0.99" + one.slice(m.index + 4);
    assert.equal(solve(parse(changed)).count, 0n, changed);
    const conflicts = compareMatrix(parse(changed), "[[18,2],[3,17]]");
    assert.equal(conflicts.length, 1);
    assert.equal(conflicts[0].expected, "0.99");
    n++;
  }
  assert.equal(n,13);
  assert.equal(solve(parse("no 0 0.1 0 3\nyes 1 1 1 2")).reason,"recallA");
  assert.equal(solve(parse(one.replace("accuracy 0.88", "accuracy 0.99"))).reason,"accuracy");
});

test("ties, zero denominators, integer-looking floats and billion-sample tables", () => {
  for (const s of ["0.12", "0.13"]) {
    const match = solve(parse("A 1.00 " + s + " 0.22 8.0\nB 0.50 1.00 0.67 7.0"));
    assert.deepEqual(match.best, [[1,7],[0,7]]);
  }
  assert.equal(solve(parse("A 0 0 0 1.0\nB 0 0 0 1.0")).count, 1n);
  assert.deepEqual(solve(parse("A 0.00 0.00 0.00 2\nB .50 1.00 .67 2")).best, [[0,2],[0,2]]);
  const all = solve(parse("A 1 1 1 1000000000\nB 1 1 1 1000000000"));
  assert.equal(all.count, 500000001n ** 2n);
  assert.throws(() => solve(parse("A 1 1 1 1000000000\nB 1 1 1 1000000000\naccuracy 0.90 2000000000")), /budget/);
});

test("matrix comparisons allow either rounding tie, zero predictions and plain counts only", () => {
  for (const s of ["0.12", "0.13"])
    assert.deepEqual(compareMatrix(parse("A 1.00 " + s + " 0.22 8\nB 0.50 1.00 0.67 7"), "[[1,7],[0,7]]"), []);
  assert.deepEqual(compareMatrix(parse("A 0.00 0.00 0.00 2\nB .50 1.00 .67 2"), "[[0,2],[0,2]]"), []);
  for (const s of ["null","[]","[[1,1],[2]]","[[1,1],[1,1,1]]","[[1,1],{}]",
    ...['"1"',"-1","1e0","1.00000000000000001","1.5","1000000001","0x10","null","true"]
      .map(x => "[[18,"+x+"],[3,17]]")]) assert.throws(() => compareMatrix(parse(one),s), /matrix/);
  const large = parse("A 1 1 1 1000000000\nB 1 1 1 1000000000\nweighted avg 1 1 1 2000000000");
  assert.deepEqual(compareMatrix(large,"[[1000000000,0],[0,1000000000]]"),[]);
});

test("round trip shares only scores and counts, preserving decimal places", () => {
  const r = parse(one.replace("A ", "a private label ").replace("B ", "另一类 ").replaceAll("\n","\r\n"));
  const hash = encode(r);
  assert.ok(/^#r1\/[0-9.,/-]+$/.test(hash));
  assert.equal(decode(hash), normalized(parse(one)));
  assert.deepEqual(solve(parse(decode(hash))),solve(r));
  for (const link of ["#r1/1/2", hash+".",hash+"/",hash+"?label=text",hash.replace("0.90","0.9.0")])
    assert.throws(() => decode(link));
});

test("refuse ambiguous formats, extra classes, invalid displays and totals", () => {
  for (const text of ["", "A 1 1 1 10", demo + "\nmore 1 1 1 1",
    "A 1 1 1 1\nA 1 1 1 1", one + "\naccuracy 0.88 40", one + "\nmacro avg 1 1 1 40",
    one.replace("macro avg","micro avg"), one.replace("40","41"),"A".repeat(17000),
    ...["1.1","1e-3","NaN","-1","0.0000000000","95%"].map(x => one.replace("0.86",x)),
    ...["-1","0","5.1","1000000001"].map(x => one.replace("20",x))]) {
    assert.throws(() => parse(text));
  }
});

// Independent small-table oracle. All fraction products here fit exactly in Number.
function fractions(a,b,x,y) {
  const u = a-x, v = b-y;
  const A = [[u,u+y||1],[u,a],[2*u,2*u+x+y]];
  const B = [[v,v+x||1],[v,b],[2*v,2*v+x+y]];
  function mean(c,d) {
    return A.map(([p,q], i) => {
      const [r,s] = B[i];
      return [c*p*s + d*r*q, (c+d)*q*s];
    });
  }
  return [...A,...B,[u+v,a+b],...mean(1,1),...mean(a,b)];
}

test("compare full feasible sets with a brute-force oracle on small supports", () => {
  let multi = 0;
  for (let a=1; a<=9; a++) for (let b=1; b<=9; b++) {
    const all = [];
    for (let x=0; x<=a; x++) for (let y=0; y<=b; y++)
      all.push({x,y,ratios:fractions(a,b,x,y)});
    for (const {x,y,ratios} of all) {
      const digits = (x+y)%3;
      const scores = ratios.map(([p,q]) => (p/q).toFixed(digits));
      const rows = ["A","B","accuracy","macro avg","weighted avg"].map((label,i) => {
        const start = [0,3,6,7,10][i];
        return [label,...scores.slice(start,start+(i===2?1:3)),[a,b,a+b,a+b,a+b][i]].join(" ");
      });
      const valid = all.filter(item => item.ratios.every(([p,q],i) =>
        2*Math.abs(p*10**digits - Number(scores[i].replace(".",""))*q) <= q));
      const r = parse(rows.join("\n")), z = solve(r);
      for (const choice of all) {
        const candidate = [[a-choice.x,choice.x],[choice.y,b-choice.y]];
        assert.equal(compareMatrix(r,JSON.stringify(candidate)).length === 0, valid.includes(choice));
      }
      assert.equal(z.count, BigInt(valid.length));
      const totals = valid.map(v => v.x+v.y);
      const e = matrix => matrix[0][1]+matrix[1][0];
      assert.equal(e(z.best), Math.min(...totals));
      assert.equal(e(z.worst), Math.max(...totals));
      for (const m of [z.best,z.worst])
        assert.ok(valid.some(t => t.x===m[0][1] && t.y===m[1][0]));
      if (z.count > 1n) {
        multi++;
        assert.notDeepEqual(z.best,z.worst);
      }
    }
  }
  assert.ok(multi > 100);
});
