"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

const M = require("../web/experiments/cooling-identifiability-model.js");
const read = file => fs.readFileSync(path.join(__dirname, "..", file), "utf8");
const near = (a, b, eps = 1e-6) => assert.ok(Math.abs(a - b) <= eps, `${a} vs ${b}`);

test("all six presets match exact fixtures, radiation flags, kernel verdicts, and rescaling", () => {
  assert.deepEqual(M.PRESET_ORDER, [
    "minimal", "iron", "convection", "reservoir", "slab-surface", "aliasing"
  ]);

  const expected = {
    minimal: {
      samples: [5, 3, 2], times: [0, 1, 2], hasRadiation: false,
      raw: "Radiative", sRat: "1", rRat: "1/2", k: 1n, triple: [4n, 2n, 1n], u16: true, drop: null
    },
    iron: {
      samples: [990, 472, 324, 244], times: [0, 200, 400, 600], hasRadiation: true,
      raw: "Radiative", sRat: "1324/5", rRat: "2/7", k: 5n, triple: [3626n, 1036n, 296n], u16: true,
      drop: "Radiative", predD3Rat: "1972/7", gapD3Rat: "264/7"
    },
    convection: {
      samples: [1296, 81, 16, 5.0625], times: [0, 1, 2, 3], hasRadiation: false,
      raw: "Radiative", sRat: "567/46", rRat: "13/243", k: 46n, triple: [59049n, 3159n, 169n], u16: true,
      drop: "Radiative", predD3Rat: "3043/243", gapD3Rat: "29005/3888"
    },
    reservoir: {
      samples: [8, 6, 5, 4.5], times: [0, 1, 2, 3], hasRadiation: false,
      raw: "Radiative", sRat: "4", rRat: "1/2", k: 1n, triple: [4n, 2n, 1n], u16: true,
      drop: "Geometric", predD3Rat: "9/2", gapD3Rat: "0"
    },
    "slab-surface": {
      samples: [7466, 5287, 4441, 3884], times: [0.02, 0.12, 0.22, 0.32], hasRadiation: false,
      raw: "Radiative", sRat: "5204137/1333", rRat: "846/2179", k: 1333n, triple: [4748041n, 1843434n, 715716n], u16: false,
      drop: "Radiative"
    },
    aliasing: {
      samples: [16, 4, 1], times: [0, 2, 4], hasRadiation: false,
      raw: "Geometric", sRat: "0", rRat: "1/4", k: 1n, triple: [16n, 4n, 1n], u16: true, drop: null
    }
  };

  for (const id of M.PRESET_ORDER) {
    const exp = expected[id];
    const preset = M.getPreset(id);
    assert.deepEqual([...preset.samples], exp.samples, id + " samples");
    assert.deepEqual([...preset.times], exp.times, id + " times");
    assert.equal(preset.hasRadiation, exp.hasRadiation, id + " hasRadiation");

    const base = M.analyzePreset(id, 0);
    assert.equal(base.rawTriple.verdict, exp.raw, id);
    assert.equal(base.inverse.exists, true, id);
    assert.equal(base.inverse.inPositiveDomain, true, id);
    assert.equal(base.inverse.sStarRat.text, exp.sRat, id);
    assert.equal(base.inverse.rStarRat.text, exp.rRat, id);
    assert.equal(base.inverse.rescaleFactor, exp.k, id);
    assert.deepEqual(base.inverse.rescaledTriple, exp.triple, id);
    assert.equal(base.inverse.fitsU16, exp.u16, id);

    // Exact BigInt geometric identity on rescaled triple: t1^2 == t0 * t2
    const [t0, t1, t2] = base.inverse.rescaledTriple;
    assert.equal(t1 * t1, t0 * t2, id);

    // Explicit canonical snap always yields Geometric
    const snapped = M.analyzePreset(id, base.inverse.sStar, {snapped: true});
    assert.equal(snapped.isExactSnap, true, id);
    assert.equal(snapped.shiftedTriple.verdict, "Geometric", id);

    // Shifting strictly past s* (when below d2 - 1) crosses into SubGeometric
    if (base.inverse.sStar + 0.5 <= base.bounds.max) {
      const above = M.analyzePreset(id, base.inverse.sStar + 0.5);
      assert.equal(above.shiftedTriple.verdict, "SubGeometric", id);
    }

    if (exp.drop === null) {
      assert.equal(base.drops, null, id);
    } else {
      assert.equal(base.drops.verdict, exp.drop, id);
      if (exp.predD3Rat) assert.equal(base.drops.predictedD3Rat.text, exp.predD3Rat, id);
      if (exp.gapD3Rat) assert.equal(base.drops.gapD3Rat.text, exp.gapD3Rat, id);
    }
  }
});

test("RK4 solver hits arbitrary strictly increasing times exactly and responds to dt", () => {
  // Exact cardinality and distinct strictly decreasing finite values on sub-dt and non-grid times
  const sub = M.solveIronSlabRK4([0, 0.005, 0.01], 0.01);
  assert.equal(sub.length, 3);
  assert.ok(sub.every(Number.isFinite));
  assert.ok(sub[0] > sub[1] && sub[1] > sub[2], `expected strictly decreasing: ${sub}`);

  const irregular = M.solveIronSlabRK4([0, 0.006, 0.009, 0.02], 0.01);
  assert.equal(irregular.length, 4);
  assert.ok(irregular.every(Number.isFinite));
  assert.ok(
    irregular[0] > irregular[1] && irregular[1] > irregular[2] && irregular[2] > irregular[3],
    `expected 4 distinct strictly decreasing values: ${irregular}`
  );

  // Step-size sensitivity (kills mutations that ignore supplied dt)
  const fine = M.solveIronSlabRK4([0, 200], 0.01);
  const coarse = M.solveIronSlabRK4([0, 200], 50);
  assert.ok(Math.abs(coarse[1] - fine[1]) > 1e-2, `dt ignored: fine=${fine[1]}, coarse=${coarse[1]}`);

  // Irregular times with fractional remainder steps verified against fine-step reference
  // (kills mutations that halve/drop the remainder step or downgrade RK4 to 2nd-order midpoint)
  const irregTimes = [0, 37.5, 200];
  const refIrreg = M.solveIronSlabRK4(irregTimes, 0.01);
  const rk4Irreg = M.solveIronSlabRK4(irregTimes, 5);
  assert.equal(rk4Irreg.length, 3);
  near(rk4Irreg[1], refIrreg[1], 2e-5);
  near(rk4Irreg[2], refIrreg[2], 2e-5);

  // RK4 4th-order convergence rate check: error(dt) / error(dt/2) ~ 16 (2nd-order midpoint gives ~4)
  const ref200 = M.solveIronSlabRK4([0, 200], 0.01)[1];
  const err2 = Math.abs(M.solveIronSlabRK4([0, 200], 2)[1] - ref200);
  const err1 = Math.abs(M.solveIronSlabRK4([0, 200], 1)[1] - ref200);
  const err05 = Math.abs(M.solveIronSlabRK4([0, 200], 0.5)[1] - ref200);
  assert.ok(err2 > 0 && err1 > 0 && err05 > 0, `expected nonzero truncation errors: ${err2}, ${err1}, ${err05}`);
  const ratio2to1 = err2 / err1;
  const ratio1to05 = err1 / err05;
  assert.ok(ratio2to1 > 14 && ratio2to1 < 20, `expected O(dt^4) ratio ~16, got ${ratio2to1}`);
  assert.ok(ratio1to05 > 14 && ratio1to05 < 19, `expected O(dt^4) ratio ~16, got ${ratio1to05}`);

  // Workload & physical-domain hardening: reject negative times, infinite/excessive step counts & unstable coarse steps
  assert.throws(() => M.solveIronSlabRK4([-1, 0, 200], 0.01), RangeError);
  assert.throws(() => M.solveIronSlabRK4([-1e-9], 0.01), RangeError);
  assert.throws(() => M.solveIronSlabRK4([1], Number.MIN_VALUE), RangeError);
  assert.throws(() => M.solveIronSlabRK4([0, 600], 1e-5), RangeError);
  assert.throws(() => M.solveIronSlabRK4([0, 200], 200), RangeError);
  assert.throws(() => M.solveIronSlabRK4([0, 300], 300), RangeError);
  assert.throws(() => M.solveIronSlabRK4([0, 400], 400), RangeError);
  assert.throws(() => M.solveIronSlabRK4([0, 600], 600), RangeError);

  // Unrounded ODE and rounded u16 refutation gaps
  const iron = M.analyzePreset("iron", 0);
  const u = iron.preset.unroundedSamples;
  assert.equal(u.length, 4);
  near(u[0], 990.0, 1e-12);
  near(u[1], 472.232796, 1e-4);
  near(u[2], 324.367449, 1e-4);
  near(u[3], 243.616315, 1e-4);
  assert.deepEqual(u.map(Math.round), [990, 472, 324, 244]);

  near(iron.unroundedInverse.sStar, 265.259444, 1e-3);
  near(iron.unroundedDrops.predictedD3, 282.139667, 1e-2);
  near(iron.unroundedDrops.gapD3, 38.523352, 1e-2);
  assert.equal(iron.unroundedDrops.verdict, "Radiative");
  assert.equal(iron.unroundedDrops.refutesShiftedExponential, true);

  assert.deepEqual(iron.drops.drops, [518, 148, 80]);
  assert.equal(iron.drops.predictedD3Rat.text, "1972/7");
  assert.equal(iron.drops.gapD3Rat.text, "264/7");
  near(iron.drops.predictedD3, 1972 / 7, 1e-12);
  near(iron.drops.gapD3, 264 / 7, 1e-12);
});

test("rounding exact geometric readings can make both cooling tests Radiative", () => {
  const exact = [0, 1, 2, 3].map(n => (73 / 4) * 2 ** -n);
  const rounded = exact.map(Math.round);
  assert.deepEqual(rounded, [18, 9, 5, 2]);
  assert.equal(M.classifyTriple(...exact.slice(0, 3)).verdict, "Geometric");
  assert.equal(M.dropTest(exact).verdict, "Geometric");
  assert.equal(M.classifyTriple(...rounded.slice(0, 3)).verdict, "Radiative");
  const drops = M.dropTest(rounded);
  assert.deepEqual([...drops.drops], [9, 4, 3]);
  assert.equal(drops.verdict, "Radiative");
});

test("dropTest is exact and shift-invariant on binary64 dyadics, large integers, and near-boundary gaps", () => {
  // Exact binary64 shift-invariance: a vs a + 0.5 have identical exact drops and product margin +1
  const a = [17049156, 13524578, 11346269, 10000000];
  const b = a.map(x => x + 0.5);
  const da = M.dropTest(a);
  const db = M.dropTest(b);
  assert.equal(da.verdict, "Radiative");
  assert.equal(db.verdict, "Radiative");
  assert.equal(da.exactVerdict, "Radiative");
  assert.equal(db.exactVerdict, "Radiative");
  assert.equal(da.refutesShiftedExponential, true);
  assert.equal(db.refutesShiftedExponential, true);
  assert.deepEqual(da.dropsRat.map(r => r.text), ["3524578", "2178309", "1346269"]);
  assert.deepEqual(db.dropsRat.map(r => r.text), ["3524578", "2178309", "1346269"]);
  assert.equal(da.marginRat.text, "1");
  assert.equal(db.marginRat.text, "1");

  // Near-boundary nonzero gap (-1e-13) MUST NOT silently collapse to Geometric
  const nearGap = M.dropTest([5, 3, 2, 1.5000000000001]);
  assert.equal(nearGap.verdict, "SubGeometric");
  assert.equal(nearGap.exactVerdict, "SubGeometric");
  assert.equal(nearGap.refutesShiftedExponential, true);
  assert.ok(nearGap.gapD3 < 0, `expected negative gapD3, got ${nearGap.gapD3}`);
  near(nearGap.gapD3, -1e-13, 1e-15);

  // Large safe-integer product comparisons differing by 1 where IEEE-754 Number multiplication loses the difference
  // Fibonacci Cassini identity: F43*F41 - F42^2 = +1, F42*F40 - F41^2 = -1 (both products > 2^53)
  assert.equal(165580141 * 165580141, 267914296 * 102334155); // Number rounding collides!
  const fibSub = M.classifyTriple(267914296, 165580141, 102334155);
  assert.equal(fibSub.verdict, "SubGeometric");
  assert.equal(fibSub.exactBigInt.margin, -1n);
  assert.equal(fibSub.marginRat.text, "-1");

  assert.equal(267914296 * 267914296, 433494437 * 165580141); // Number rounding collides!
  const fibRad = M.classifyTriple(433494437, 267914296, 165580141);
  assert.equal(fibRad.verdict, "Radiative");
  assert.equal(fibRad.exactBigInt.margin, 1n);
  assert.equal(fibRad.marginRat.text, "1");

  // Same Cassini witness inside dropTest (both integer and +0.5 dyadic shift)
  const fibSeq = [1000000000, 1000000000 - 433494437, 1000000000 - 433494437 - 267914296, 1000000000 - 433494437 - 267914296 - 165580141];
  assert.equal(M.dropTest(fibSeq).verdict, "Radiative");
  assert.equal(M.dropTest(fibSeq).marginRat.text, "1");
  assert.equal(M.dropTest(fibSeq.map(x => x + 0.5)).verdict, "Radiative");
  assert.equal(M.dropTest(fibSeq.map(x => x + 0.5)).marginRat.text, "1");

  // Exact dyadic translated geometric sequences classify Geometric with margin 0
  for (const seq of [
    [8, 6, 5, 4.5],
    [8, 6, 5, 4.5].map(v => v + 0.25),
    [8, 6, 5, 4.5].map(v => v + 1024),
    [10008.2, 10006.2, 10005.2, 10004.7],
    [8, 6, 5, 4.5].map(v => v + Math.PI)
  ]) {
    const res = M.dropTest(seq);
    assert.equal(res.verdict, "Geometric", JSON.stringify(seq));
    assert.equal(res.exactVerdict, "Geometric", JSON.stringify(seq));
    assert.equal(res.marginRat.text, "0", JSON.stringify(seq));
    assert.equal(res.refutesShiftedExponential, false, JSON.stringify(seq));
  }

  // Non-dyadic binary64 floats (where JS 0.2/0.3 != 2/10, 3/10) separate exact vs approximate tolerance
  // and still compute exact rational gapD3Rat & nonzero gapD3 matching (u0*u2 - u1^2)/u0
  const nonDyadic82 = M.dropTest([8.2, 6.2, 5.2, 4.7]);
  assert.equal(nonDyadic82.exactVerdict, "SubGeometric");
  assert.equal(nonDyadic82.marginRat.text, "-1/2251799813685248");
  assert.equal(nonDyadic82.exactRefutesShiftedExponential, true);
  assert.ok(nonDyadic82.gapD3Rat !== null);
  assert.equal(nonDyadic82.gapD3Rat.text, "-1/4503599627370494");
  assert.ok(nonDyadic82.gapD3 < 0 && Number.isFinite(nonDyadic82.gapD3));
  assert.equal(
    nonDyadic82.gapD3Rat.num * nonDyadic82.dropsRat[0].num * nonDyadic82.marginRat.den,
    nonDyadic82.marginRat.num * nonDyadic82.gapD3Rat.den * nonDyadic82.dropsRat[0].den
  );
  const d3ExactRat = M.float64ToRat(4.7);
  assert.equal(
    nonDyadic82.predictedD3Rat.num * d3ExactRat.den * nonDyadic82.gapD3Rat.den,
    (d3ExactRat.num * nonDyadic82.gapD3Rat.den + nonDyadic82.gapD3Rat.num * d3ExactRat.den) * nonDyadic82.predictedD3Rat.den
  );

  for (const seq of [
    [8.2, 6.2, 5.2, 4.7],
    [8.3, 6.3, 5.3, 4.8],
    [8, 6, 5, 4.5].map(v => v + 1 / 3)
  ]) {
    const exactRes = M.dropTest(seq);
    assert.equal(exactRes.approxVerdict, "Geometric", JSON.stringify(seq));
    assert.ok(exactRes.gapD3Rat !== null, JSON.stringify(seq));
    const approxRes = M.dropTest(seq, {tolerance: 1e-12});
    assert.equal(approxRes.verdict, "Geometric", JSON.stringify(seq));
    assert.equal(approxRes.refutesShiftedExponential, false, JSON.stringify(seq));
  }

  // Reject non-positive drops (including strictly decreasing drops ending at 0 or < 0)
  for (const badDropSeq of [
    [5, 5, 3, 2],   // drops (0, 2, 1)
    [10, 6, 3, 3],  // drops (4, 3, 0) — ordered u2 < u1 < u0, fails u2 > 0
    [10, 6, 3, 4]   // drops (4, 3, -1) — ordered u2 < u1 < u0, fails u2 > 0
  ]) {
    const res = M.dropTest(badDropSeq);
    assert.equal(res.verdict, "Invalid", JSON.stringify(badDropSeq));
    assert.equal(res.exactVerdict, "Invalid", JSON.stringify(badDropSeq));
    assert.equal(res.refutesShiftedExponential, true, JSON.stringify(badDropSeq));
  }

  // Exact BigInt subtraction in classifyShiftedTriple without Number overflow at MAX_SAFE_INTEGER
  const maxN = Number.MAX_SAFE_INTEGER;
  const maxShift = M.classifyShiftedTriple(maxN, maxN - 1, maxN - 2, -2);
  assert.equal(maxShift.exactInteger, true);
  assert.equal(maxShift.verdict, "SubGeometric");
  assert.equal(maxShift.marginRat.text, "-1");
  assert.equal(maxShift.exactBigInt.margin, -1n);
  assert.equal(maxShift.exactBigInt.rhs - maxShift.exactBigInt.lhs, -1n);
  assert.equal(maxShift.u16Valid, false);

  // Snapped exact-rational branch derives u16Valid, exactInteger, and exactBigInt from reduced rationals
  const minSnap = M.analyzePreset("minimal", 1, {snapped: true});
  const minUnsnap = M.analyzePreset("minimal", 1);
  assert.equal(minSnap.shiftedTriple.exactInteger, true);
  assert.equal(minSnap.shiftedTriple.u16Valid, true);
  assert.equal(minSnap.shiftedTriple.exactBigInt.lhs, 4n);
  assert.equal(minSnap.shiftedTriple.exactBigInt.rhs, 4n);
  assert.equal(minSnap.shiftedTriple.exactBigInt.margin, 0n);
  assert.equal(minUnsnap.shiftedTriple.exactInteger, true);
  assert.equal(minUnsnap.shiftedTriple.u16Valid, true);
  assert.equal(M.analyzePreset("reservoir", 4, {snapped: true}).shiftedTriple.u16Valid, true);
  const ironSnapCheck = M.analyzePreset("iron", 264.8, {snapped: true});
  assert.equal(ironSnapCheck.shiftedTriple.exactInteger, false);
  assert.equal(ironSnapCheck.shiftedTriple.u16Valid, false);
  assert.equal(ironSnapCheck.shiftedTriple.exactBigInt, null);

  // Exact dyadic collinear vs binary64 non-collinear (0.4, 0.3, 0.2) in inverseFakeAmbient
  assert.equal(M.inverseFakeAmbient(0.5, 0.375, 0.25).exists, false);
  const dec0432 = M.inverseFakeAmbient(0.4, 0.3, 0.2);
  assert.equal(dec0432.inPositiveDomain, false);
  assert.equal(dec0432.sStarRat, null);

  // Genuine near-equality deviations still separate cleanly
  const nearRad = M.dropTest([8.2, 6.2, 5.2, 4.7 - 1e-6]);
  assert.equal(nearRad.verdict, "Radiative");
  assert.equal(nearRad.refutesShiftedExponential, true);

  const nearSub = M.dropTest([8.2, 6.2, 5.2, 4.7 + 1e-6]);
  assert.equal(nearSub.verdict, "SubGeometric");
  assert.equal(nearSub.refutesShiftedExponential, true);

  // Non-Radiative refutation: SubGeometric and Invalid drops also refute shifted single-exponential
  const subDrops = M.dropTest([10, 6, 3, 1]); // drops = (4, 3, 2), 9 > 8 => SubGeometric
  assert.equal(subDrops.verdict, "SubGeometric");
  assert.equal(subDrops.refutesShiftedExponential, true);

  const invDrops = M.dropTest([10, 9, 7, 4]); // drops = (1, 2, 3), ascending => Invalid
  assert.equal(invDrops.verdict, "Invalid");
  assert.equal(invDrops.refutesShiftedExponential, true);

  // Convection exact 4th-sample drop check (kills mutations to 5.0625)
  const convDrops = M.dropTest(M.getPreset("convection").samples);
  assert.deepEqual([...convDrops.drops], [1215, 65, 10.9375]);
  assert.equal(convDrops.verdict, "Radiative");
  assert.equal(convDrops.refutesShiftedExponential, true);

  // 4-sample drop test invariance under arbitrary shifts on iron samples
  const baseSamples = [990, 472, 324, 244];
  const baseDrop = M.dropTest(baseSamples);
  for (const shift of [-500, 0, 17, 273.15, 1000]) {
    const shifted = baseSamples.map(v => v + shift);
    const d = M.dropTest(shifted);
    assert.equal(d.verdict, baseDrop.verdict);
    for (let i = 0; i < 3; i++) near(d.drops[i], baseDrop.drops[i], 1e-9);
  }

  // Drop-test exactInteger, u16Valid, and exactBigInt are strictly translation-invariant
  const dInt = M.dropTest([9, 5, 3, 2]);
  const dHalf = M.dropTest([9.5, 5.5, 3.5, 2.5]);
  for (const res of [dInt, dHalf]) {
    assert.equal(res.verdict, "Geometric");
    assert.equal(res.classification.exactInteger, true);
    assert.equal(res.classification.u16Valid, true);
    assert.deepEqual(res.classification.exactBigInt, {lhs: 4n, rhs: 4n, margin: 0n});
  }
  const dHuge = M.dropTest([100000, 30000, 10000, 0]);
  assert.equal(dHuge.classification.exactInteger, true);
  assert.equal(dHuge.classification.u16Valid, false);
  assert.deepEqual(dHuge.classification.exactBigInt, {lhs: 400000000n, rhs: 700000000n, margin: 300000000n});
  const dNonInt = M.dropTest([8, 6, 5, 4.5]);
  assert.equal(dNonInt.classification.exactInteger, false);
  assert.equal(dNonInt.classification.u16Valid, false);
  assert.equal(dNonInt.classification.exactBigInt, null);

  // Algebraic 4th-point prediction & gap are translation-invariant, separated from s* >= 0
  const predPos = M.dropTest([17, 9, 5, 2.5]);
  const predNeg = M.dropTest([15, 7, 3, 0.5]);
  assert.equal(predPos.initialFitExists, true);
  assert.equal(predPos.predictedD3, 3);
  assert.equal(predPos.predictedD3Rat.text, "3");
  assert.equal(predPos.gapD3, 0.5);
  assert.equal(predPos.gapD3Rat.text, "1/2");
  assert.equal(predPos.fittedOffsetNonnegative, true);
  assert.equal(predNeg.initialFitExists, true);
  assert.equal(predNeg.predictedD3, 1);
  assert.equal(predNeg.predictedD3Rat.text, "1");
  assert.equal(predNeg.gapD3, 0.5);
  assert.equal(predNeg.gapD3Rat.text, "1/2");
  assert.equal(predNeg.fittedOffsetNonnegative, false);

  // 3-point fit availability depends strictly on first 3 samples (u0 > u1 > 0), independent of u2/d3
  const fitWithNonDecU2 = M.dropTest([5, 3, 2, 1]);
  assert.equal(fitWithNonDecU2.initialFitExists, true);
  assert.equal(fitWithNonDecU2.sStar, 1);
  assert.equal(fitWithNonDecU2.rStar, 0.5);
  assert.equal(fitWithNonDecU2.sStarRat.text, "1");
  assert.equal(fitWithNonDecU2.rStarRat.text, "1/2");
  assert.equal(fitWithNonDecU2.fittedOffsetNonnegative, true);
  assert.equal(fitWithNonDecU2.predictedD3, 1.5);
  assert.equal(fitWithNonDecU2.predictedD3Rat.text, "3/2");
  assert.equal(fitWithNonDecU2.gapD3, 0.5);
  assert.equal(fitWithNonDecU2.gapD3Rat.text, "1/2");
  assert.equal(fitWithNonDecU2.verdict, "Invalid");
  assert.equal(fitWithNonDecU2.exactVerdict, "Invalid");
  assert.equal(fitWithNonDecU2.refutesShiftedExponential, true);

  const fitWithRisingD3 = M.dropTest([5, 3, 2, 4]);
  assert.equal(fitWithRisingD3.initialFitExists, true);
  assert.equal(fitWithRisingD3.fittedOffsetNonnegative, true);
  assert.equal(fitWithRisingD3.predictedD3, 1.5);
  assert.equal(fitWithRisingD3.gapD3, -2.5);
  assert.equal(fitWithRisingD3.verdict, "Invalid");
  assert.equal(fitWithRisingD3.refutesShiftedExponential, true);

  const noInitialFit = M.dropTest([6, 4, 2, 1]); // collinear first 3 (u0 === u1 === 2)
  assert.equal(noInitialFit.initialFitExists, false);
  assert.equal(noInitialFit.sStar, null);
  assert.equal(noInitialFit.rStar, null);
  assert.equal(noInitialFit.predictedD3, null);
  assert.equal(noInitialFit.gapD3, null);
  assert.equal(noInitialFit.fittedOffsetNonnegative, false);

  // Mutation killer #1: zero fitted offset s* === 0 accepted as nonnegative (kills strict > 0)
  const zeroOffsetInt = M.inverseFakeAmbient(4, 2, 1);
  assert.equal(zeroOffsetInt.exists, true);
  assert.equal(zeroOffsetInt.sStar, 0);
  assert.equal(zeroOffsetInt.sStarRat.text, "0");
  assert.equal(zeroOffsetInt.inPositiveDomain, true);
  assert.deepEqual(zeroOffsetInt.rescaledTriple, [4n, 2n, 1n]);
  assert.equal(zeroOffsetInt.fitsU16, true);

  const zeroOffsetFloat = M.inverseFakeAmbient(4.5, 2.25, 1.125);
  assert.equal(zeroOffsetFloat.exists, true);
  assert.equal(zeroOffsetFloat.sStar, 0);
  assert.equal(zeroOffsetFloat.inPositiveDomain, true);

  const zeroOffsetDrop = M.dropTest([4, 2, 1, 0.5]);
  assert.equal(zeroOffsetDrop.initialFitExists, true);
  assert.equal(zeroOffsetDrop.sStar, 0);
  assert.equal(zeroOffsetDrop.rStar, 0.5);
  assert.equal(zeroOffsetDrop.fittedOffsetNonnegative, true);
  assert.equal(zeroOffsetDrop.predictedD3, 0.5);
  assert.equal(zeroOffsetDrop.gapD3, 0);
  assert.equal(zeroOffsetDrop.verdict, "Geometric");
  assert.equal(zeroOffsetDrop.refutesShiftedExponential, false);
});

test("scale-invariant relative classification, strict ordering, rational shift guards, and exact q01", () => {
  // Scale-invariant approximate classification across extreme binary64 scales (2**600, 2**-600)
  // AND tolerance sensitivity on [5, 3, 2] whose exact relative gap is |9 - 10| / 10 = 0.10
  for (const scale of [1, 2 ** 600, 2 ** -600]) {
    const tDef = M.classifyTriple(5 * scale, 3 * scale, 2 * scale);
    assert.equal(tDef.exactVerdict, "Radiative", `scale=${scale}`);
    assert.equal(tDef.approxVerdict, "Radiative", `scale=${scale}`);
    assert.equal(tDef.verdict, "Radiative", `scale=${scale}`);
    near(tDef.relGap, 0.1, 1e-15);
    assert.equal(M.classifyTriple(5 * scale, 3 * scale, 2 * scale, {tol: 0.05}).verdict, "Radiative", `tol=0.05 scale=${scale}`);
    assert.equal(M.classifyTriple(5 * scale, 3 * scale, 2 * scale, {tol: 0.2}).verdict, "Geometric", `tol=0.2 scale=${scale}`);

    // Dyadic shifted triple: (6, 4, 3) - 1 = (5, 3, 2)
    const sDef = M.classifyShiftedTriple(6 * scale, 4 * scale, 3 * scale, 1 * scale);
    assert.equal(sDef.exactVerdict, "Radiative", `shifted scale=${scale}`);
    assert.equal(sDef.approxVerdict, "Radiative", `shifted scale=${scale}`);
    assert.equal(M.classifyShiftedTriple(6 * scale, 4 * scale, 3 * scale, 1 * scale, {tol: 0.05}).verdict, "Radiative");
    assert.equal(M.classifyShiftedTriple(6 * scale, 4 * scale, 3 * scale, 1 * scale, {tol: 0.2}).verdict, "Geometric");

    // Exact-rational shifted triple branch at extreme scales
    const shiftRat = M.float64ToRat(1 * scale);
    const rDef = M.classifyShiftedTriple(6 * scale, 4 * scale, 3 * scale, 1 * scale, {exactShiftRat: shiftRat});
    assert.equal(rDef.exactVerdict, "Radiative", `rat shifted scale=${scale}`);
    assert.equal(rDef.approxVerdict, "Radiative", `rat shifted scale=${scale}`);
    assert.equal(M.classifyShiftedTriple(6 * scale, 4 * scale, 3 * scale, 1 * scale, {exactShiftRat: shiftRat, tol: 0.05}).verdict, "Radiative");
    assert.equal(M.classifyShiftedTriple(6 * scale, 4 * scale, 3 * scale, 1 * scale, {exactShiftRat: shiftRat, tol: 0.2}).verdict, "Geometric");

    // Drop test with drops (5, 3, 2) * scale from [10, 5, 2, 0] * scale
    const dDef = M.dropTest([10 * scale, 5 * scale, 2 * scale, 0]);
    assert.equal(dDef.exactVerdict, "Radiative", `drop scale=${scale}`);
    assert.equal(dDef.approxVerdict, "Radiative", `drop scale=${scale}`);
    assert.equal(M.dropTest([10 * scale, 5 * scale, 2 * scale, 0], {tol: 0.05}).verdict, "Radiative");
    assert.equal(M.dropTest([10 * scale, 5 * scale, 2 * scale, 0], {tol: 0.2}).verdict, "Geometric");
  }

  // Non-strict triple rejection (d2 === d1 must be Invalid across all classifiers)
  const eqTriple = M.classifyTriple(5, 3, 3);
  assert.equal(eqTriple.ordered, false);
  assert.equal(eqTriple.orderedPositive, false);
  assert.equal(eqTriple.verdict, "Invalid");
  assert.equal(M.classifyShiftedTriple(6, 4, 4, 1).verdict, "Invalid");
  assert.equal(M.classifyShiftedTriple(6, 4, 4, 1, {exactShiftRat: M.makeRat(1n, 1n)}).verdict, "Invalid");
  assert.equal(M.dropTest([11, 6, 3, 0]).verdict, "Invalid");

  // Rational-shift positivity guard (shifting to or beyond d2 rejected) & rational-shift linear classification
  const ratAtD2 = M.classifyShiftedTriple(5, 3, 2, 2, {exactShiftRat: M.makeRat(2n, 1n)});
  assert.equal(ratAtD2.ordered, true);
  assert.equal(ratAtD2.orderedPositive, false);
  assert.equal(ratAtD2.verdict, "Invalid");
  assert.equal(ratAtD2.exactVerdict, "Invalid");
  assert.equal(ratAtD2.approxVerdict, "Invalid");

  const ratPastD2 = M.classifyShiftedTriple(5, 3, 2, 3, {exactShiftRat: M.makeRat(3n, 1n)});
  assert.equal(ratPastD2.orderedPositive, false);
  assert.equal(ratPastD2.verdict, "Invalid");

  const ratLinZero = M.classifyShiftedTriple(5, 3, 1, 1, {exactShiftRat: M.makeRat(1n, 1n)});
  assert.equal(ratLinZero.isLinear, true);
  assert.equal(ratLinZero.verdict, "Invalid");

  const ratLinPos = M.classifyShiftedTriple(6, 4, 2, 1, {exactShiftRat: M.makeRat(1n, 1n)});
  assert.equal(ratLinPos.isLinear, true);
  assert.equal(ratLinPos.verdict, "SubGeometric");

  const ratNonLin = M.classifyShiftedTriple(5, 3, 2, 1, {exactShiftRat: M.makeRat(1n, 1n)});
  assert.equal(ratNonLin.isLinear, false);
  assert.equal(ratNonLin.verdict, "Geometric");

  // Unnormalized negative-denominator exactShiftRat must normalize through makeRat()
  const negDenExact = M.classifyShiftedTriple(5, 3, 2, 1, {exactShiftRat: {num: -1n, den: -1n}});
  assert.equal(negDenExact.verdict, "Geometric");
  assert.equal(negDenExact.exactVerdict, "Geometric");
  assert.equal(negDenExact.marginRat.text, "0");
  assert.deepEqual(negDenExact.shiftedRat.map(r => r.text), ["4", "2", "1"]);
  assert.deepEqual(negDenExact.rescaledIntTriple, [4n, 2n, 1n]);

  const unreducedNegDen = M.classifyShiftedTriple(5, 3, 2, 1, {exactShiftRat: {num: -2n, den: -2n}});
  assert.equal(unreducedNegDen.verdict, "Geometric");
  assert.equal(unreducedNegDen.marginRat.text, "0");

  assert.throws(() => M.classifyShiftedTriple(5, 3, 2, 1, {exactShiftRat: {num: 1n, den: 0n}}), RangeError);
  assert.throws(() => M.classifyShiftedTriple(5, 3, 2, 1, {exactShiftRat: {num: 1, den: 1}}), TypeError);

  // Integer and non-integer nonnegative-offset guards in inverseFakeAmbient (SubGeometric -> s* < 0)
  const subIntInv = M.inverseFakeAmbient(10, 6, 3);
  assert.equal(subIntInv.valid, true);
  assert.equal(subIntInv.exists, true);
  assert.equal(subIntInv.baseVerdict, "SubGeometric");
  assert.equal(subIntInv.sStar, -6);
  assert.equal(subIntInv.sStarRat.text, "-6");
  assert.equal(subIntInv.inPositiveDomain, false);
  assert.equal(subIntInv.rescaledTriple, null);
  assert.equal(subIntInv.fitsU16, false);

  const subFloatInv = M.inverseFakeAmbient(10.5, 6.5, 3.5);
  assert.equal(subFloatInv.exists, true);
  assert.equal(subFloatInv.sStar, -5.5);
  assert.equal(subFloatInv.inPositiveDomain, false);

  // Exact q01 & q12 checks (kills reversing q01 = d1/d0 to d0/d1)
  const qBase = M.classifyTriple(5, 3, 2);
  near(qBase.q01, 3 / 5, 1e-15);
  near(qBase.q12, 2 / 3, 1e-15);
  const qShift = M.classifyShiftedTriple(9, 4, 2, 1);
  near(qShift.q01, 3 / 8, 1e-15);
  near(qShift.q12, 1 / 3, 1e-15);
  const qRat = M.classifyShiftedTriple(9, 4, 2, 1, {exactShiftRat: M.makeRat(1n, 1n)});
  near(qRat.q01, 3 / 8, 1e-15);
  near(qRat.q12, 1 / 3, 1e-15);
  const qDrop = M.dropTest([10, 5, 2, 0]);
  near(qDrop.classification.q01, 3 / 5, 1e-15);
  near(qDrop.classification.q12, 2 / 3, 1e-15);

  // Plane-wall eigenfunction coefficient 4, convective surface BC sign, and independent 30-term Bi = 2 check
  assert.ok(M.PLANE_WALL_MODEL.seriesFormula.includes("4*sin(lambda_n) / (2*lambda_n + sin(2*lambda_n))"));
  assert.equal(M.PLANE_WALL_MODEL.eigencondition, "lambda_n * tan(lambda_n) = Bi = 2");
  assert.ok(M.PLANE_WALL_MODEL.boundaryConditions.surface.startsWith("-d(theta)/d(x*)|_{x*=1} = Bi * theta(1, Fo)"));

  const bi = 2;
  const lambdas = [];
  for (let n = 0; n < 30; n++) {
    let lo = n * Math.PI + 1e-12;
    let hi = (n + 0.5) * Math.PI - 1e-12;
    for (let iter = 0; iter < 80; iter++) {
      const mid = 0.5 * (lo + hi);
      if (mid * Math.tan(mid) < bi) lo = mid; else hi = mid;
    }
    lambdas.push(0.5 * (lo + hi));
  }
  near(lambdas[0], 1.0768739863, 1e-6);
  const evalPlaneWall = (xStar, fo) => {
    let sum = 0;
    for (const l of lambdas) {
      const c = (4 * Math.sin(l)) / (2 * l + Math.sin(2 * l));
      sum += c * Math.exp(-l * l * fo) * Math.cos(l * xStar);
    }
    return Math.round(sum * 10000);
  };
  const slabPreset = M.getPreset("slab-surface");
  assert.deepEqual(slabPreset.times.map(fo => evalPlaneWall(1, fo)), [...slabPreset.samples]);
  assert.deepEqual(slabPreset.times.map(fo => evalPlaneWall(0, fo)), [...slabPreset.companion.samples]);
});

test("shiftedCurveValue, real irrational inverse, u16 boundary, and non-radiative mimics", () => {
  // Shifted curve predictions (direct + via analyzePreset, including step >= 4)
  near(M.shiftedCurveValue(5, 3, 0, 0), 5, 1e-12);
  near(M.shiftedCurveValue(5, 3, 0, 1), 3, 1e-12);
  near(M.shiftedCurveValue(5, 3, 0, 2), 1.8, 1e-12);
  near(M.shiftedCurveValue(5, 3, 1, 2), 2, 1e-12);
  near(M.shiftedCurveValue(5, 3, 1, 3), 1.5, 1e-12);
  assert.equal(M.shiftedCurveValue(5, 3, 1, 4), 1.25);
  assert.equal(M.shiftedCurveValue(5, 3, 1, 5), 1.125);
  near(M.shiftedCurveValue(5, 3, 0, 4), 5 * (0.6 ** 4), 1e-12);
  near(M.shiftedCurveValue(5, 3, 0, 5), 5 * (0.6 ** 5), 1e-12);
  assert.equal(M.shiftedCurveValue(5, 3, 3, 2), null);

  // Large decay exponent (no expm1 cancellation) & intermediate amplitude overflow
  const decay100 = M.shiftedCurveValue(5, 3, 0, 100);
  const expectedDecay100 = 5 * ((3 / 5) ** 100);
  assert.ok(Number.isFinite(decay100) && decay100 > 0, `expected positive finite ~3.267e-22, got ${decay100}`);
  assert.ok(
    Math.abs(decay100 - expectedDecay100) / expectedDecay100 < 1e-12,
    `expected ~${expectedDecay100}, got ${decay100}`
  );
  assert.equal(M.shiftedCurveValue(2 ** 1023, 2 ** 1022, -(2 ** 1023), 2), 2 ** 1020);

  // Log-space shiftedCurveValue avoids intermediate r^k underflow (2**900 * (2**-600)^2 = 2**-300)
  const extremeCurve = M.shiftedCurveValue(2 ** 900, 2 ** 300, 0, 2);
  assert.ok(Number.isFinite(extremeCurve) && extremeCurve > 0, `expected positive finite 2**-300, got ${extremeCurve}`);
  assert.ok(
    Math.abs(extremeCurve - (2 ** -300)) / (2 ** -300) < 1e-12,
    `expected ~4.909093465297727e-91 (2**-300), got ${extremeCurve}`
  );

  // Subnormal ratio next/amp underflow & large negative shift cancellation
  const subnormalRatioCurve = M.shiftedCurveValue(2 ** 1023, 3 * (2 ** -53), 0, 0.5);
  const expectedGeomMean = Math.sqrt(3) * (2 ** 485);
  assert.ok(Number.isFinite(subnormalRatioCurve) && subnormalRatioCurve > 0);
  assert.ok(
    Math.abs(subnormalRatioCurve - expectedGeomMean) / expectedGeomMean < 1e-12,
    `expected ~${expectedGeomMean}, got ${subnormalRatioCurve}`
  );

  const largeNegShiftCurve = M.shiftedCurveValue(5, 3, -1e15, 2);
  assert.ok(Number.isFinite(largeNegShiftCurve));
  assert.ok(
    Math.abs(largeNegShiftCurve - 1.000000000000004) < 1e-12,
    `expected 1.000000000000004, got ${largeNegShiftCurve}`
  );

  const ironAtZero = M.analyzePreset("iron", 0);
  near(ironAtZero.predictionsAtShift[2], 990 * (472 / 990) ** 2, 1e-9);
  near(ironAtZero.predictionsAtShift[3], 990 * (472 / 990) ** 3, 1e-9);
  near(ironAtZero.gapAtShiftD3, ironAtZero.predictionsAtShift[3] - 244, 1e-9);

  // Irrational real triple (5, 3, sqrt(5)) gives real s* = 4 - sqrt(5), NOT rational sStarRat
  const irrat = M.inverseFakeAmbient(5, 3, Math.sqrt(5));
  assert.equal(irrat.exists, true);
  assert.equal(irrat.inPositiveDomain, true);
  near(irrat.sStar, 4 - Math.sqrt(5), 1e-12);
  assert.equal(irrat.sStarRat, null);

  // u16 upper boundary: 65535 valid, 65536 invalid
  assert.equal(M.U16_MAX, 65535);
  const atMax = M.classifyTriple(65535, 300, 1);
  assert.equal(atMax.u16Valid, true);
  assert.equal(atMax.exactBigInt.lhs, 90000n);
  assert.equal(atMax.exactBigInt.rhs, 65535n);
  assert.equal(atMax.verdict, "SubGeometric");
  assert.equal(M.classifyTriple(65536, 300, 1).u16Valid, false);

  // Linear separation & domain guards
  const posLin = M.classifyTriple(5, 3, 1);
  assert.equal(posLin.verdict, "SubGeometric");
  assert.equal(posLin.isLinear, true);
  assert.equal(M.inverseFakeAmbient(5, 3, 1).exists, false);
  const zeroLin = M.classifyTriple(4, 2, 0);
  assert.equal(zeroLin.verdict, "Invalid");
  assert.equal(zeroLin.isLinear, true);
  for (const bad of [[1, 1, 1], [1, 2, 4], [10, 5, -1], [5, 5, 2]]) {
    assert.equal(M.classifyTriple(...bad).verdict, "Invalid");
  }

  // Bi = 2 slab center vs surface & aliasing
  const slab = M.analyzePreset("slab-surface", 0);
  assert.deepEqual([...slab.preset.companion.samples], [10000, 9777, 9003, 8097]);
  assert.equal(slab.rawTriple.verdict, "Radiative");
  assert.equal(slab.companionTriple.verdict, "SubGeometric");
  assert.equal(slab.companionTriple.exactBigInt.lhs, 9777n * 9777n);
  assert.equal(slab.companionTriple.exactBigInt.rhs, 10000n * 9003n);

  const alias = M.analyzePreset("aliasing", 0);
  assert.deepEqual([...alias.preset.fullTrajectory], [16, -8, 4, -2, 1]);
  assert.deepEqual([...alias.preset.fullTimes], [0, 1, 2, 3, 4]);
  assert.equal(M.classifyTriple(16, -8, 4).verdict, "Invalid");
  assert.equal(alias.rawTriple.verdict, "Geometric");
});

test("input validation rejects sparse holes, prototype-inherited sparse elements, non-BigInt gcd, and bad args", () => {
  // gcdBigInt must reject non-BigInt arguments immediately instead of hanging
  assert.throws(() => M.gcdBigInt(6, 4), TypeError);
  assert.throws(() => M.gcdBigInt(6n, 4), TypeError);
  assert.throws(() => M.gcdBigInt(6, 4n), TypeError);
  assert.throws(() => M.gcdBigInt("6", "4"), TypeError);
  assert.equal(M.gcdBigInt(6n, 4n), 2n);
  assert.equal(M.gcdBigInt(-6n, 4n), 2n);
  assert.equal(M.gcdBigInt(0n, 5n), 5n);

  const sparse = [990, 472, 324, 244];
  delete sparse[1];
  assert.throws(() => M.dropTest(sparse), RangeError);

  // Prototype-inherited sparse element: index 1 reads as 472, yet is NOT an own property!
  const inheritedSamples = Object.setPrototypeOf([990, , 324, 244], {1: 472});
  assert.equal(inheritedSamples[1], 472);
  assert.throws(() => M.dropTest(inheritedSamples), RangeError);

  const inheritedTimes = Object.setPrototypeOf([0, , 400], {1: 200});
  assert.equal(inheritedTimes[1], 200);
  assert.throws(() => M.solveIronSlabRK4(inheritedTimes), RangeError);

  assert.throws(() => M.dropTest(new Array(4)), RangeError);
  assert.throws(() => M.dropTest([990, 472, 324]), RangeError);
  assert.throws(() => M.dropTest([8, 6, 5, 4.5, 0]), RangeError);
  assert.throws(() => M.dropTest([990, NaN, 324, 244]), RangeError);
  assert.throws(() => M.dropTest([990, Infinity, 324, 244]), RangeError);
  assert.throws(() => M.dropTest("990,472,324,244"), RangeError);
  assert.throws(() => M.solveIronSlabRK4([0, 200], 0), RangeError);
  assert.throws(() => M.solveIronSlabRK4([200, 100], 0.01), RangeError);

  for (const bad of [NaN, Infinity, -Infinity, "5", null, undefined, {}]) {
    assert.throws(() => M.classifyTriple(bad, 3, 2), RangeError);
    assert.throws(() => M.inverseFakeAmbient(5, bad, 2), RangeError);
    assert.throws(() => M.analyzePreset("minimal", bad), RangeError);
  }
  for (const badPreset of ["", "MINIMAL", "constructor", "__proto__", "toString", null, undefined, 42]) {
    assert.throws(() => M.getPreset(badPreset), RangeError);
    assert.throws(() => M.analyzePreset(badPreset, 0), RangeError);
  }
  assert.throws(() => M.analyzePreset("minimal", -0.01), RangeError);
  assert.throws(() => M.analyzePreset("minimal", 1.01), RangeError);
  assert.throws(() => M.analyzePreset("iron", 324), RangeError);
  assert.throws(() => M.analyzePreset("aliasing", 1), RangeError);
});

test("URL hash formatting/parsing round-trips scientific notation and canonical snap hashes", () => {
  // Canonical snap hashes for every preset
  for (const id of M.PRESET_ORDER) {
    const inv = M.analyzePreset(id, 0).inverse;
    const snapHash = M.formatHash(id, inv.sStar, {snapped: true});
    assert.equal(snapHash, "#c1/" + id + "/snap");
    const parsedSnap = M.parseHash(snapHash);
    assert.ok(parsedSnap, snapHash);
    assert.equal(parsedSnap.presetId, id);
    assert.equal(parsedSnap.snapped, true);
    assert.equal(parsedSnap.shift, inv.sStar);
    const reloaded = M.analyzePreset(parsedSnap.presetId, parsedSnap.shift, {snapped: parsedSnap.snapped});
    assert.equal(reloaded.isExactSnap, true, id);
    assert.equal(reloaded.shiftedTriple.verdict, "Geometric", id);
  }

  // Full-precision IEEE-754 hash round-trip preserving BOTH shift AND exact verdict on boundary reproducers
  for (const [id, s, expectedVerdict] of [
    ["minimal", 0.9999999999999998, "Radiative"],
    ["iron", 264.80000000000007, "SubGeometric"],
    ["convection", 12.326086956521738, "Radiative"],
    ["slab-surface", 3904.078769692423, "Radiative"]
  ]) {
    const before = M.analyzePreset(id, s);
    assert.equal(before.shiftedTriple.verdict, expectedVerdict, `${id}/${s} before`);
    const hash = M.formatHash(id, s);
    const parsed = M.parseHash(hash);
    assert.ok(parsed, hash);
    assert.equal(parsed.presetId, id);
    assert.equal(parsed.snapped, false);
    assert.equal(parsed.shift, s, `lossless shift round-trip failed for ${hash}`);
    const after = M.analyzePreset(parsed.presetId, parsed.shift, {snapped: parsed.snapped});
    assert.equal(after.shiftedTriple.verdict, before.shiftedTriple.verdict, `verdict flipped on reload for ${hash}`);
  }

  // Scientific notation round-trip across the numeric domain
  for (const [id, s] of [["iron", 1e-7], ["iron", 2.5e-4], ["iron", 1e2], ["minimal", 1e-9], ["slab-surface", 5e-8]]) {
    const hash = M.formatHash(id, s);
    const parsed = M.parseHash(hash);
    assert.ok(parsed, hash);
    assert.equal(parsed.presetId, id);
    assert.equal(parsed.snapped, false);
    near(parsed.shift, s, 1e-15);
  }
  assert.equal(M.formatHash("iron", 1e-7), "#c1/iron/1e-7");
  assert.deepEqual(M.parseHash("#c1/iron/1e-7"), {presetId: "iron", shift: 1e-7, snapped: false});

  const invalidHashes = [
    "", "#", "#c2/minimal/0", "#c1/unknown/0", "#c1/unknown/snap",
    "#c1/__proto__/0", "#c1/constructor/0", "#c1/minimal/-1", "#c1/minimal/2",
    "#c1/iron/324", "#c1/minimal/NaN", "#c1/minimal/0/extra", "#c1/minimal/1e2",
    null, undefined, 123
  ];
  for (const h of invalidHashes) {
    assert.equal(M.parseHash(h), null, String(h));
  }
});

test("JSON snapshot canonicalizes snapped rationals and uses exact rational margin on unsnapped boundary inputs", () => {
  // Unsnapped near-boundary shift where display floats remain distinct from (4, 2, 1)
  const nearSnap = M.buildSnapshot("minimal", 0.999999999999);
  assert.equal(nearSnap.snapped_to_exact_s_star, false);
  assert.equal(nearSnap.assumed_ambient_shift, 0.999999999999);
  assert.equal(nearSnap.shifted_three_sample_verdict, "Radiative");
  assert.equal(
    nearSnap.shifted_three_sample_verdict,
    M.classifyTriple(...nearSnap.shifted_triple).verdict
  );

  // Boundary hash #c1/minimal/0.9999999999999999 (1 - 2^-53): exact rational margin 1/9007199254740992
  // is authoritative even when binary64-rounded display floats equal [4, 2, 1]
  const parsedBoundary = M.parseHash("#c1/minimal/0.9999999999999999");
  assert.ok(parsedBoundary);
  assert.equal(parsedBoundary.presetId, "minimal");
  assert.equal(parsedBoundary.snapped, false);
  assert.equal(parsedBoundary.shift, 0.9999999999999999);
  const boundaryAnalysis = M.analyzePreset(parsedBoundary.presetId, parsedBoundary.shift, {
    snapped: parsedBoundary.snapped
  });
  assert.deepEqual([...boundaryAnalysis.shiftedTriple.shifted], [4, 2, 1]);
  assert.equal(boundaryAnalysis.shiftedTriple.verdict, "Radiative");
  assert.equal(boundaryAnalysis.shiftedTriple.marginRat.text, "1/9007199254740992");

  const boundarySnap = M.buildSnapshot("minimal", 0.9999999999999999);
  assert.equal(boundarySnap.snapped_to_exact_s_star, false);
  assert.deepEqual(boundarySnap.shifted_triple, [4, 2, 1]);
  assert.equal(boundarySnap.shifted_three_sample_verdict, "Radiative");
  assert.equal(boundarySnap.shifted_three_sample_margin_rational.text, "1/9007199254740992");

  // Snapped iron snapshot exports exact rationals including 264/7 gap and times array
  const snap = M.buildSnapshot("iron", 264.8, {snapped: true});
  const decoded = JSON.parse(JSON.stringify(snap));
  assert.equal(decoded.schema, "openscilang.cooling-identifiability.v1");
  assert.ok(decoded.experiment.endsWith("#c1/iron/snap"));
  assert.equal(decoded.preset, "iron");
  assert.equal(decoded.snapped_to_exact_s_star, true);
  assert.deepEqual(decoded.units, {value: "K", time: "s"});
  assert.deepEqual(decoded.times, [0, 200, 400, 600]);
  assert.deepEqual(decoded.samples, [990, 472, 324, 244]);
  assert.equal(decoded.iron_model_parameters.T0_C, 1000);
  assert.equal(decoded.iron_model_parameters.emissivity, 0.8);
  assert.equal(decoded.current_shift_series.predictions.length, 4);
  assert.equal(decoded.current_shift_series.residuals.length, 4);
  assert.ok(decoded.current_shift_series.curve_step_ratio < 1 && decoded.current_shift_series.curve_step_ratio !== 1);
  near(decoded.current_shift_series.curve_step_ratio, 2 / 7, 1e-12);
  near(decoded.current_shift_series.residuals[3], 264 / 7, 1e-12);
  assert.equal(decoded.assumed_ambient_shift_rational.text, "1324/5");
  assert.deepEqual(decoded.shifted_triple_rational.map(r => r.text), ["3626/5", "1036/5", "296/5"]);
  assert.equal(decoded.shifted_three_sample_margin_rational.text, "0");
  assert.equal(decoded.raw_three_sample_verdict, "Radiative");
  assert.equal(decoded.shifted_three_sample_verdict, "Geometric");
  assert.equal(decoded.inverse_fake_ambient.s_star_rational.text, "1324/5");
  assert.equal(decoded.inverse_fake_ambient.nat_rescale_factor_k, "5");
  assert.deepEqual(decoded.inverse_fake_ambient.rescaled_nat_triple, ["3626", "1036", "296"]);
  assert.equal(decoded.four_sample_drop_test.verdict, "Radiative");
  assert.equal(decoded.four_sample_drop_test.exact_verdict, "Radiative");
  assert.equal(decoded.four_sample_drop_test.margin_rational.text, "19536");
  assert.equal(decoded.four_sample_drop_test.refutes_shifted_exponential, true);
  assert.equal(decoded.four_sample_drop_test.predicted_d3_at_s_star_rational.text, "1972/7");
  assert.equal(decoded.four_sample_drop_test.gap_d3_rational.text, "264/7");
  near(decoded.unrounded_ode.s_star, 265.259444, 1e-3);
  near(decoded.unrounded_ode.gap_d3, 38.523352, 1e-2);
  assert.ok(decoded.precision_disclosure.includes("BigInt"));
  assert.ok(decoded.precision_disclosure.includes("IEEE-754"));

  // Slab-surface snapshot includes plane-wall eigenfunction metadata, companion sensor, and units
  const slabSnap = M.buildSnapshot("slab-surface", 0);
  assert.deepEqual(slabSnap.units, {value: "10⁻⁴ θ", time: "Fo"});
  assert.equal(slabSnap.iron_model_parameters, null);
  assert.equal(slabSnap.plane_wall_model.biotNumber, 2);
  assert.equal(slabSnap.plane_wall_model.seriesTerms, 30);
  assert.equal(slabSnap.plane_wall_model.scaleFactor, 10000);
  assert.ok(slabSnap.plane_wall_model.eigencondition.includes("tan"));
  assert.deepEqual(slabSnap.companion_sensor, {
    samples: [10000, 9777, 9003, 8097],
    three_sample_verdict: "SubGeometric",
    four_sample_drop_verdict: "Invalid"
  });

  // Mutation killers #2 & #3: aliasing snapshot exports non-empty full_aliasing_trajectory, times [0..4], and step_ratio < 1
  const aliasSnap = M.buildSnapshot("aliasing", 0);
  assert.deepEqual(aliasSnap.full_aliasing_trajectory, [16, -8, 4, -2, 1]);
  assert.deepEqual(aliasSnap.full_aliasing_times, [0, 1, 2, 3, 4]);
  assert.ok(aliasSnap.current_shift_series.curve_step_ratio < 1 && aliasSnap.current_shift_series.curve_step_ratio !== 1);
  near(aliasSnap.current_shift_series.curve_step_ratio, 0.25, 1e-12);
  const ironZeroSnap = M.buildSnapshot("iron", 0);
  assert.equal(ironZeroSnap.full_aliasing_trajectory, null);
  assert.equal(ironZeroSnap.full_aliasing_times, null);
  assert.ok(ironZeroSnap.current_shift_series.curve_step_ratio < 1 && ironZeroSnap.current_shift_series.curve_step_ratio !== 1);
  near(ironZeroSnap.current_shift_series.curve_step_ratio, 472 / 990, 1e-12);

  // Reservoir drop test does NOT refute shifted exponential, while unsnapped shifts have nonzero gap_d3
  const resZeroSnap = M.buildSnapshot("reservoir", 0);
  const resSnappedSnap = M.buildSnapshot("reservoir", 4, {snapped: true});
  for (const resSnap of [resZeroSnap, resSnappedSnap]) {
    assert.equal(resSnap.four_sample_drop_test.verdict, "Geometric");
    assert.equal(resSnap.four_sample_drop_test.refutes_shifted_exponential, false);
    assert.equal(resSnap.four_sample_drop_test.gap_d3_rational.text, "0");
  }
  assert.equal(resSnappedSnap.current_shift_series.gap_d3, 0);
  assert.equal(resSnappedSnap.current_shift_series.gap_d3_rational.text, "0");
  assert.equal(resZeroSnap.current_shift_series.gap_d3_rational.text, "-9/8");
  assert.equal(resZeroSnap.current_shift_series.gap_d3, -1.125);
  assert.equal(resZeroSnap.current_shift_series.residuals[3], -1.125);
  assert.equal(decoded.current_shift_series.gap_d3_rational.text, "264/7");

  // Exact rational 4th-sample residual gap_d3 preserves sign & value near agreement
  for (const [id, s, expectedVal, expectedRatText] of [
    ["reservoir", 3.9999999999999996, -2.2204460492503128e-16, "-36028797018963973/162259276829213399420375029252098"],
    ["iron", 215.9930734003707, 1.6630494264418445e-14, "770858167609291288/46352090043323046924265944988281"],
    ["slab-surface", 3536.6968114510564, -2.924371638535108e-14, "-34114838141580331/1166569860411767619877535124961"]
  ]) {
    const an = M.analyzePreset(id, s);
    assert.equal(an.gapD3AtShiftRat.text, expectedRatText, `${id}/${s} gapD3AtShiftRat`);
    assert.equal(Math.sign(an.gapAtShiftD3), Math.sign(expectedVal), `${id}/${s} sign`);
    assert.ok(
      Math.abs(an.gapAtShiftD3 - expectedVal) <= 1e-12 * Math.abs(expectedVal),
      `${id}/${s} expected ${expectedVal}, got ${an.gapAtShiftD3}`
    );
    assert.equal(an.residualsAtShift[3], an.gapAtShiftD3, `${id}/${s} residualsAtShift[3]`);
    const snapExact = M.buildSnapshot(id, s);
    assert.equal(snapExact.current_shift_series.gap_d3, an.gapAtShiftD3, `${id}/${s} snapshot gap_d3`);
    assert.equal(snapExact.current_shift_series.residuals[3], an.gapAtShiftD3, `${id}/${s} snapshot residuals[3]`);
    assert.equal(snapExact.current_shift_series.gap_d3_rational.text, expectedRatText, `${id}/${s} snapshot gap_d3_rational`);
  }

  // Third-point residual derived directly from exact -marginRat / shiftedRat[0]
  const convBoundary = M.analyzePreset("convection", 12.326086956521738);
  assert.equal(convBoundary.shiftedTriple.verdict, "Radiative");
  assert.equal(convBoundary.shiftedTriple.marginRat.text, "125/140737488355328");
  assert.equal(convBoundary.residualsAtShift[0], 0);
  assert.equal(convBoundary.residualsAtShift[1], 0);
  assert.ok(convBoundary.residual2Rat.num < 0n, "residual2Rat must oppose positive marginRat");
  assert.ok(convBoundary.residualsAtShift[2] < 0, `expected negative residual[2], got ${convBoundary.residualsAtShift[2]}`);
  const expectedConvRes2 = -(125 / 140737488355328) / (1296 - 12.326086956521738);
  assert.ok(
    Math.abs(convBoundary.residualsAtShift[2] - expectedConvRes2) / Math.abs(expectedConvRes2) < 1e-12,
    `expected ${expectedConvRes2}, got ${convBoundary.residualsAtShift[2]}`
  );
  const convBoundarySnap = M.buildSnapshot("convection", 12.326086956521738);
  assert.equal(convBoundarySnap.current_shift_series.residuals[0], 0);
  assert.equal(convBoundarySnap.current_shift_series.residuals[1], 0);
  assert.equal(convBoundarySnap.current_shift_series.residuals[2], convBoundary.residualsAtShift[2]);
  assert.equal(convBoundarySnap.current_shift_series.residual_d2_rational.text, convBoundary.residual2Rat.text);

  // Unsnapped iron & slab boundary residuals must be nonzero and strictly opposite-signed to marginRat
  for (const [id, s, expectedVerdict] of [
    ["iron", 264.8, "SubGeometric"],
    ["iron", 264.80000000000007, "SubGeometric"],
    ["slab-surface", 3904.078769692423, "Radiative"]
  ]) {
    const an = M.analyzePreset(id, s);
    assert.equal(an.shiftedTriple.verdict, expectedVerdict, `${id}/${s}`);
    assert.equal(an.residualsAtShift[0], 0, `${id}/${s} res[0]`);
    assert.equal(an.residualsAtShift[1], 0, `${id}/${s} res[1]`);
    assert.ok(an.shiftedTriple.marginRat.num !== 0n, `${id}/${s} marginRat`);
    assert.ok(an.residual2Rat.num !== 0n, `${id}/${s} residual2Rat`);
    assert.equal(
      an.residual2Rat.num > 0n,
      an.shiftedTriple.marginRat.num < 0n,
      `${id}/${s} residual2Rat sign must oppose marginRat`
    );
    assert.ok(an.residualsAtShift[2] !== 0, `${id}/${s} nonzero residual[2]`);
    assert.equal(
      an.residualsAtShift[2] > 0,
      an.shiftedTriple.marginRat.num < 0n,
      `${id}/${s} float residual[2] sign must oppose marginRat`
    );
    const snapB = M.buildSnapshot(id, s);
    assert.equal(snapB.current_shift_series.residuals[2], an.residualsAtShift[2]);
  }
});

test("real controller boots, handles presets, snap, keyboard stepping, hashes, SVG, and JSON export", async () => {
  function makeClassList() {
    const set = new Set();
    return {
      add: (...c) => c.forEach(x => set.add(x)),
      remove: (...c) => c.forEach(x => set.delete(x)),
      toggle: (c, force) => {
        const next = force === undefined ? !set.has(c) : Boolean(force);
        if (next) set.add(c); else set.delete(c);
        return next;
      },
      contains: c => set.has(c)
    };
  }

  function makeElement(id, extra = {}) {
    const listeners = new Map();
    const attrs = new Map();
    const styles = new Map();
    const rows = [];
    const el = {
      id,
      hidden: id === "lab" || id === "lab-actions" || id === "data-details",
      disabled: false,
      value: "0",
      min: "0",
      max: "1",
      step: "0.05",
      href: "",
      textContent: "",
      innerHTML: "",
      className: "",
      dataset: {},
      classList: makeClassList(),
      style: {setProperty: (k, v) => styles.set(k, v), getPropertyValue: k => styles.get(k) || ""},
      setAttribute: (k, v) => attrs.set(k, String(v)),
      getAttribute: k => attrs.get(k) ?? null,
      getBoundingClientRect: () => ({width: 560, height: 302}),
      addEventListener: (type, fn, capture = false) => {
        if (!listeners.has(type)) listeners.set(type, []);
        listeners.get(type).push({fn, capture: Boolean(capture)});
      },
      dispatch: (type, event = {}) => {
        const evt = {preventDefault() { this.defaultPrevented = true; }, ...event};
        const entries = listeners.get(type) || [];
        for (const entry of entries) if (entry.capture) entry.fn(evt);
        for (const entry of entries) if (!entry.capture) entry.fn(evt);
        return evt;
      },
      replaceChildren: () => { rows.length = 0; },
      insertRow: () => {
        const cells = [];
        const row = {cells, insertCell: () => { const c = {textContent: ""}; cells.push(c); return c; }};
        rows.push(row);
        return row;
      },
      _rows: rows,
      _clicked: 0,
      focus: () => {},
      select: () => {},
      click() { this._clicked++; },
      ...extra
    };
    return el;
  }

  const ids = [
    "plot", "shift-slider", "snap-btn", "reset-shift-btn", "language", "feedback",
    "manual-link", "shift-readout", "verdict-3", "verdict-3-detail", "verdict-4",
    "verdict-4-detail", "trajectory-diagnostic", "s-star-val", "r-star-val", "k-scale-val", "rescaled-triple-val",
    "preset-summary", "key-aux", "key-gap", "plot-caption", "profile-rows",
    "iron-unrounded-note", "drop-table-note", "reset-all", "copy-link", "export-json",
    "lab", "lab-actions", "data-details"
  ];
  const byId = new Map(ids.map(id => [id, makeElement(id)]));
  const presetBtns = M.PRESET_ORDER.map(p => makeElement("btn-" + p, {dataset: {preset: p}}));
  const createdAnchors = [];
  const createdBlobs = [];
  const copiedTexts = [];
  const winListeners = new Map();
  const resizeObservers = [];
  let plotRect = {width: 560, height: 302};
  byId.get("plot").getBoundingClientRect = () => plotRect;
  let currentHash = "";

  const sandbox = {
    window: null,
    location: {
      get hash() { return currentHash; },
      set hash(v) { currentHash = v; }
    },
    history: {replaceState: (_, __, h) => { currentHash = h; }},
    navigator: {clipboard: {writeText: async text => { copiedTexts.push(text); }}},
    URL: {
      createObjectURL: blob => { createdBlobs.push(blob); return "blob:mock"; },
      revokeObjectURL: () => {}
    },
    Blob: class MockBlob {
      constructor(parts, opts) { this.text = parts.join(""); this.type = opts?.type; }
    },
    ResizeObserver: class {
      constructor(cb) { this.cb = cb; this.targets = []; resizeObservers.push(this); }
      observe(target) { this.targets.push(target); }
    },
    setTimeout: () => 0,
    document: {
      getElementById: id => byId.get(id) || null,
      querySelectorAll: sel => sel === "#preset-grid button[data-preset]" ? presetBtns : [],
      createElement: tag => {
        const el = makeElement(tag);
        if (tag === "a") createdAnchors.push(el);
        return el;
      }
    }
  };
  sandbox.window = {
    OSL: {
      lang: "en",
      t: (en, zh) => en,
      pageURL: (p, l = "en") => new URL("https://ephemeral6.github.io/OpenSciLang/" + (l === "zh" ? "zh/" : "") + p)
    },
    addEventListener: (type, fn) => {
      if (!winListeners.has(type)) winListeners.set(type, []);
      winListeners.get(type).push(fn);
    }
  };

  vm.runInNewContext(read("web/experiments/cooling-identifiability-model.js"), sandbox);
  vm.runInNewContext(read("web/experiments/cooling-identifiability.js"), sandbox);

  // Startup unhides sections, uses native preset step (NOT "any"), and renders SVG plot
  assert.equal(byId.get("lab").hidden, false);
  assert.equal(byId.get("lab-actions").hidden, false);
  assert.equal(byId.get("data-details").hidden, false);
  assert.equal(byId.get("shift-slider").step, "0.05");
  assert.equal(byId.get("verdict-3").textContent, "Radiative");
  assert.equal(byId.get("s-star-val").textContent, "1 units");
  assert.equal(byId.get("r-star-val").textContent, "1/2 = 0.5");
  assert.ok(byId.get("plot").innerHTML.includes('<polyline class="fit-curve"'));

  function extractFitCurvePoints(svgMarkup) {
    const m = /<polyline class="fit-curve" points="([^"]+)"/.exec(svgMarkup);
    assert.ok(m, "missing fit-curve polyline in SVG");
    return m[1].trim().split(/\s+/).map(pair => pair.split(",").map(Number));
  }

  function extractObsDotY(svgMarkup) {
    return [...svgMarkup.matchAll(/<circle class="obs-dot" cx="([^"]+)" cy="([^"]+)"/g)].map(m => Number(m[2]));
  }

  function extractObsDotX(svgMarkup) {
    return [...svgMarkup.matchAll(/<circle class="obs-dot" cx="([^"]+)" cy="([^"]+)"/g)].map(m => Number(m[1]));
  }

  // Mutation killer #5a: ResizeObserver registers #plot and re-renders SVG on resize callback
  assert.equal(resizeObservers.length, 1);
  assert.deepEqual(resizeObservers[0].targets, [byId.get("plot")]);

  // Verify SVG vertical y-coordinates respect temperature ordering y(d0) < y(d1) < y(d2) and full vertical scale
  const minimalObsY = extractObsDotY(byId.get("plot").innerHTML);
  assert.equal(minimalObsY.length, 3);
  assert.ok(minimalObsY[0] < minimalObsY[1] && minimalObsY[1] < minimalObsY[2], `bad minimal y ordering: ${minimalObsY}`);
  assert.ok(minimalObsY[2] - minimalObsY[0] > 100, `compressed minimal SVG y-span: ${minimalObsY}`);
  near((minimalObsY[1] - minimalObsY[0]) / (minimalObsY[2] - minimalObsY[0]), (5 - 3) / (5 - 2), 1e-2);

  // Preset switch to iron + capture SVG curve, positive drop column, 4-sample wording, and negative residual sign at s = 0
  presetBtns.find(b => b.dataset.preset === "iron").dispatch("click");
  assert.equal(currentHash, "#c1/iron/0");
  assert.equal(byId.get("shift-slider").disabled, false);
  const ironObsY = extractObsDotY(byId.get("plot").innerHTML);
  assert.equal(ironObsY.length, 4);
  assert.ok(
    ironObsY[0] < ironObsY[1] && ironObsY[1] < ironObsY[2] && ironObsY[2] < ironObsY[3],
    `bad iron y ordering: ${ironObsY}`
  );
  assert.ok(ironObsY[3] - ironObsY[0] > 140, `compressed iron SVG y-span: ${ironObsY}`);
  near((ironObsY[1] - ironObsY[0]) / (ironObsY[3] - ironObsY[0]), (990 - 472) / (990 - 244), 1e-2);
  assert.equal(byId.get("shift-slider").step, "1");
  assert.equal(byId.get("profile-rows")._rows.length, 4);
  assert.deepEqual(
    byId.get("profile-rows")._rows.map(r => r.cells[6].textContent),
    ["518", "148", "80", "—"]
  );
  assert.ok(byId.get("iron-unrounded-note").textContent.includes("4-sample sequence"));
  assert.ok(!byId.get("iron-unrounded-note").textContent.includes("u16 triple"));
  const ironCurveAtZero = extractFitCurvePoints(byId.get("plot").innerHTML);
  const ironZeroResidual3 = byId.get("profile-rows")._rows[3].cells[5].textContent;
  assert.ok(ironZeroResidual3.startsWith("−"), `expected negative residual at s=0, got ${ironZeroResidual3}`);
  near(Number(ironZeroResidual3.replace("−", "-")), 990 * (472 / 990) ** 3 - 244, 1e-3);
  // Mutation killer (curve steps >= 4): verify SVG fit-curve y-coordinates at step indices >= 4 match shiftedCurveValue()
  const ironYScale = v => ironObsY[0] + ((990 - v) / (990 - 244)) * (ironObsY[3] - ironObsY[0]);
  for (const idx of [0, 4, 5, 40, 80, 120, 160]) {
    const u = (3 * idx) / 160;
    const expectedY = ironYScale(M.shiftedCurveValue(990, 472, 0, u));
    near(ironCurveAtZero[idx][1], expectedY, 0.2);
    if (idx > 0) assert.ok(ironCurveAtZero[idx][0] > ironCurveAtZero[idx - 1][0], "fit-curve x must strictly increase");
  }

  // Snap button sets #c1/iron/snap, Geometric verdict, honest exact-rational label,
  // distinct s* vs r* readouts, positive residual (+37.7143), ambient-line at y(s) (NOT y(0)),
  // gap-bar/pred-dot/obs-ring markers, and moves SVG curve coordinates
  byId.get("snap-btn").dispatch("click");
  assert.equal(currentHash, "#c1/iron/snap");
  assert.equal(byId.get("verdict-3").textContent, "Geometric");
  assert.equal(byId.get("shift-readout").textContent, "s* = 1324/5 = 264.8 K (exact rational)");
  assert.equal(byId.get("s-star-val").textContent, "1324/5 = 264.8 K");
  assert.equal(byId.get("r-star-val").textContent, "2/7 ≈ 0.2857");
  assert.notEqual(byId.get("r-star-val").textContent, byId.get("s-star-val").textContent);
  assert.equal(byId.get("k-scale-val").textContent, "k = 5 · fits u16");
  assert.equal(byId.get("rescaled-triple-val").textContent, "(3626, 1036, 296)");
  const ironSnapResidual3 = byId.get("profile-rows")._rows[3].cells[5].textContent;
  assert.ok(ironSnapResidual3.startsWith("+"), `expected positive residual at s*, got ${ironSnapResidual3}`);
  near(Number(ironSnapResidual3), 264 / 7, 1e-3);
  assert.deepEqual(
    byId.get("profile-rows")._rows.map(r => r.cells[3].textContent),
    ["725.2", "207.2", "59.2", "−20.8"]
  );
  const ironSnapSvg = byId.get("plot").innerHTML;
  const ambientMatch = /<line x1="[^"]+" y1="([^"]+)" x2="[^"]+" y2="([^"]+)" class="ambient-line"/.exec(ironSnapSvg);
  const zeroMatch = /<line x1="[^"]+" y1="([^"]+)" x2="[^"]+" y2="([^"]+)" class="zero"/.exec(ironSnapSvg);
  assert.ok(ambientMatch, "missing ambient-line in snapped iron SVG");
  assert.ok(zeroMatch, "missing zero line in snapped iron SVG");
  const ambientY = Number(ambientMatch[1]);
  const zeroY = Number(zeroMatch[1]);
  assert.equal(ambientY, Number(ambientMatch[2]));
  assert.ok(ambientY < zeroY - 30, `ambient-line drawn too close to y(0): ambientY=${ambientY}, zeroY=${zeroY}`);
  assert.ok(ironObsY[2] < ambientY && ambientY < ironObsY[3], `ambientY=${ambientY} not between d2 and d3`);
  near((zeroY - ambientY) / (zeroY - ironObsY[0]), 264.8 / 990, 1e-2);
  assert.ok(ironSnapSvg.includes('class="gap-bar"'), "missing 4th-sample gap-bar line in iron SVG");
  assert.ok(ironSnapSvg.includes('class="pred-dot"'), "missing 4th-sample pred-dot in iron SVG");
  assert.ok(ironSnapSvg.includes('class="obs-ring"'), "missing 4th-sample obs-ring in iron SVG");
  const ironCurveAtSnap = extractFitCurvePoints(ironSnapSvg);
  assert.equal(ironCurveAtSnap.length, ironCurveAtZero.length);
  const maxCurveDeltaY = Math.max(...ironCurveAtSnap.map((pt, i) => Math.abs(pt[1] - ironCurveAtZero[i][1])));
  assert.ok(maxCurveDeltaY > 15, `expected SVG fit-curve y-coordinates to move when s changes, delta=${maxCurveDeltaY}`);
  // Verify SVG curve coordinates respect actual sampling interval dt = 200 s (midpoint u = 1.5, not u = 300)
  const ironMidPt = ironCurveAtSnap[Math.floor(ironCurveAtSnap.length / 2)];
  const ironStartY = ironCurveAtSnap[0][1];
  const ironEndY = ironCurveAtSnap[ironCurveAtSnap.length - 1][1];
  const expectedIronMidVal = 1324 / 5 + (990 - 1324 / 5) * ((2 / 7) ** 1.5);
  const expectedIronEndVal = 1972 / 7;
  const expectedIronMidFrac = (990 - expectedIronMidVal) / (990 - expectedIronEndVal);
  const actualIronMidFrac = (ironMidPt[1] - ironStartY) / (ironEndY - ironStartY);
  near(actualIronMidFrac, expectedIronMidFrac, 0.02);

  // Copy URL button writes the non-empty experiment URL to clipboard
  byId.get("copy-link").dispatch("click");
  await new Promise(resolve => setImmediate(resolve));
  assert.equal(copiedTexts.length, 1);
  assert.equal(copiedTexts[0], "https://ephemeral6.github.io/OpenSciLang/cooling-identifiability.html#c1/iron/snap");
  assert.equal(byId.get("feedback").textContent, "Experiment link copied.");

  // JSON export from snapped iron clicks anchor download and includes exact 264/7 gap, units, model params & current shift series
  byId.get("export-json").dispatch("click");
  assert.equal(createdAnchors.length, 1);
  assert.equal(createdAnchors[0]._clicked, 1);
  assert.equal(createdAnchors[0].download, "openscilang-cooling-iron.json");
  assert.equal(createdAnchors[0].href, "blob:mock");
  assert.equal(createdBlobs.length, 1);
  const exported = JSON.parse(createdBlobs[0].text);
  assert.equal(exported.preset, "iron");
  assert.equal(exported.snapped_to_exact_s_star, true);
  assert.deepEqual(exported.units, {value: "K", time: "s"});
  assert.deepEqual(exported.times, [0, 200, 400, 600]);
  assert.equal(exported.iron_model_parameters.h, 10);
  assert.equal(exported.current_shift_series.predictions.length, 4);
  assert.ok(exported.current_shift_series.curve_step_ratio < 1 && exported.current_shift_series.curve_step_ratio !== 1);
  near(exported.current_shift_series.curve_step_ratio, 2 / 7, 1e-12);
  assert.equal(exported.four_sample_drop_test.gap_d3_rational.text, "264/7");
  assert.equal(exported.four_sample_drop_test.actual_d3, 244);
  assert.notEqual(exported.four_sample_drop_test.actual_d3, exported.four_sample_drop_test.predicted_d3_at_s_star);
  near(exported.unrounded_ode.actual_d3, M.IRON_RK4_UNROUNDED[3], 1e-12);
  assert.notEqual(exported.unrounded_ode.actual_d3, exported.unrounded_ode.predicted_d3);

  // Mutation killer #4 & #5b: Desktop 680 px vs compact 280 px SVG layout + linear x-mapping via ResizeObserver
  plotRect = {width: 680, height: 302};
  resizeObservers[0].cb();
  assert.equal(byId.get("plot").getAttribute("viewBox"), "0 0 680 302");
  const desktopIronX = extractObsDotX(byId.get("plot").innerHTML);
  assert.equal(desktopIronX.length, 4);
  near(desktopIronX[0], 56, 0.1);
  near(desktopIronX[1], 56 + (662 - 56) / 3, 0.1);
  near(desktopIronX[2], 56 + (2 * (662 - 56)) / 3, 0.1);
  near(desktopIronX[3], 662, 0.1);

  plotRect = {width: 280, height: 236};
  resizeObservers[0].cb();
  assert.equal(byId.get("plot").getAttribute("viewBox"), "0 0 280 236");
  const compactIronX = extractObsDotX(byId.get("plot").innerHTML);
  assert.equal(compactIronX.length, 4);
  near(compactIronX[0], 48, 0.1);
  near(compactIronX[1], 48 + (262 - 48) / 3, 0.1);
  near(compactIronX[2], 48 + (2 * (262 - 48)) / 3, 0.1);
  near(compactIronX[3], 262, 0.1);
  assert.notEqual(compactIronX[0], desktopIronX[0]);

  plotRect = {width: 560, height: 302};
  resizeObservers[0].cb();

  // Pressing ArrowRight then ArrowLeft on snapped iron explains why float64 264.8 differs from exact 1324/5
  byId.get("shift-slider").dispatch("keydown", {key: "ArrowRight"});
  assert.equal(currentHash, "#c1/iron/265.8");
  byId.get("shift-slider").dispatch("keydown", {key: "ArrowLeft"});
  assert.equal(currentHash, "#c1/iron/264.8");
  assert.equal(byId.get("verdict-3").textContent, "SubGeometric");
  assert.ok(byId.get("shift-readout").textContent.includes("float64 slider"), byId.get("shift-readout").textContent);
  assert.ok(byId.get("shift-readout").textContent.includes("1324/5"), byId.get("shift-readout").textContent);
  assert.ok(byId.get("verdict-3-detail").textContent.includes("exact sign > 0 (≈"), byId.get("verdict-3-detail").textContent);
  assert.ok(!byId.get("verdict-3-detail").textContent.includes("exact d1² − d0·d2 ="), byId.get("verdict-3-detail").textContent);

  // Convection snapped: exact fraction first with ≈ (never false equality "= 567/46" on rounded 12.326),
  // displays exact terminating convection drop 10.9375, AND renders subpixel 4th-point SVG callout
  presetBtns.find(b => b.dataset.preset === "convection").dispatch("click");
  assert.ok(byId.get("verdict-4-detail").textContent.includes("Δ = (1215, 65, 10.9375)"), byId.get("verdict-4-detail").textContent);
  byId.get("snap-btn").dispatch("click");
  assert.equal(byId.get("shift-readout").textContent, "s* = 567/46 ≈ 12.326 units");
  assert.ok(!byId.get("shift-readout").textContent.includes("= 567/46)"));
  const convSnapSvg = byId.get("plot").innerHTML;
  assert.ok(convSnapSvg.includes('class="gap-callout"'), "snapped convection must render subpixel 4th-point SVG callout");
  assert.ok(convSnapSvg.includes('class="gap-callout-leader"'), "missing callout leader line");
  assert.ok(convSnapSvg.includes('class="gap-callout-diamond"'), "missing callout hollow diamond marker");
  assert.ok(convSnapSvg.includes("Δd₃ = +7.460 (+29005/3888)"), convSnapSvg);
  assert.ok(byId.get("plot-caption").textContent.includes("< 8 px"), byId.get("plot-caption").textContent);

  // Reservoir snapped (exact 4th-point agreement gapD3 === 0) must NOT render the nonzero discrepancy callout,
  // and exported JSON explicitly marks refutes_shifted_exponential === false
  presetBtns.find(b => b.dataset.preset === "reservoir").dispatch("click");
  byId.get("snap-btn").dispatch("click");
  assert.ok(!byId.get("plot").innerHTML.includes('class="gap-callout"'), "exact agreement must not render subpixel gap callout");
  byId.get("export-json").dispatch("click");
  const reservoirExported = JSON.parse(createdBlobs[createdBlobs.length - 1].text);
  assert.equal(reservoirExported.preset, "reservoir");
  assert.equal(reservoirExported.four_sample_drop_test.verdict, "Geometric");
  assert.equal(reservoirExported.four_sample_drop_test.refutes_shifted_exponential, false);

  // Slab-surface snapped: exact fraction 5204137/1333 with ≈, JSON export includes plane_wall_model & companion_sensor,
  // displayed slab-center arithmetic matches 9777² > 10000 × 9003, SVG renders companion center-sensor overlay markers,
  // and SVG curve respects t0 = 0.02 and dt = 0.10
  presetBtns.find(b => b.dataset.preset === "slab-surface").dispatch("click");
  assert.equal(byId.get("iron-unrounded-note").hidden, false);
  assert.ok(byId.get("iron-unrounded-note").textContent.includes("(10000, 9777, 9003, 8097)"));
  assert.ok(byId.get("iron-unrounded-note").textContent.includes("9777² = 95,589,729 > 90,030,000 = 10000 × 9003"));
  assert.ok(byId.get("iron-unrounded-note").textContent.includes("SubGeometric"));
  byId.get("snap-btn").dispatch("click");
  assert.equal(byId.get("shift-readout").textContent, "s* = 5204137/1333 ≈ 3904.079 10⁻⁴ θ");
  assert.ok(!byId.get("shift-readout").textContent.includes("= 5204137/1333)"));
  const slabSvg = byId.get("plot").innerHTML;
  assert.ok(slabSvg.includes('<polyline class="aux-curve"'), "missing slab-center aux-curve in SVG");
  const slabAuxDots = [...slabSvg.matchAll(/<rect class="aux-dot"/g)];
  assert.equal(slabAuxDots.length, 4, `expected 4 slab-center aux-dot markers, got ${slabAuxDots.length}`);
  assert.ok(slabSvg.includes("Slab center (x* = 0): 10000"), "missing slab center d0 title in SVG");
  assert.ok(slabSvg.includes("Slab center (x* = 0): 8097"), "missing slab center d3 title in SVG");
  const slabCurve = extractFitCurvePoints(slabSvg);
  const slabMidPt = slabCurve[Math.floor(slabCurve.length / 2)];
  const slabInv = M.analyzePreset("slab-surface", 0).inverse;
  const slabEndVal = slabInv.sStar + (7466 - slabInv.sStar) * (slabInv.rStar ** 3);
  const slabMidVal = slabInv.sStar + (7466 - slabInv.sStar) * (slabInv.rStar ** 1.5);
  near((slabMidPt[1] - slabCurve[0][1]) / (slabCurve[slabCurve.length - 1][1] - slabCurve[0][1]), (7466 - slabMidVal) / (7466 - slabEndVal), 0.02);
  byId.get("export-json").dispatch("click");
  const slabExported = JSON.parse(createdBlobs[createdBlobs.length - 1].text);
  assert.equal(slabExported.plane_wall_model.biotNumber, 2);
  assert.equal(slabExported.plane_wall_model.seriesTerms, 30);
  assert.equal(slabExported.plane_wall_model.scaleFactor, 10000);
  assert.deepEqual(slabExported.companion_sensor.samples, [10000, 9777, 9003, 8097]);
  assert.equal(slabExported.companion_sensor.three_sample_verdict, "SubGeometric");
  assert.equal(slabExported.four_sample_drop_test.actual_d3, 3884);
  assert.notEqual(slabExported.four_sample_drop_test.actual_d3, slabExported.four_sample_drop_test.predicted_d3_at_s_star);

  // Aliasing preset toggles .is-aliasing legend class, disables slider (max === min === 0), uses "4-step (5-state)" wording,
  // separates the missing 4th observation (N/A) from the full-trajectory odd-step diagnostic,
  // exports non-empty full_aliasing_trajectory & full_aliasing_times [0..4], and distinguishes integration step m from obs index k
  presetBtns.find(b => b.dataset.preset === "aliasing").dispatch("click");
  assert.equal(byId.get("shift-slider").disabled, true);
  assert.equal(byId.get("key-aux").hidden, false);
  assert.equal(byId.get("key-aux").classList.contains("is-aliasing"), true);
  assert.equal(byId.get("verdict-4").textContent, "No 4th observed sample (N/A)");
  assert.ok(!byId.get("verdict-4").textContent.includes("Odd steps"), byId.get("verdict-4").textContent);
  assert.ok(!byId.get("verdict-4-detail").textContent.includes("Odd steps"), byId.get("verdict-4-detail").textContent);
  assert.equal(byId.get("trajectory-diagnostic").hidden, false);
  assert.ok(
    byId.get("trajectory-diagnostic").textContent.includes("Full-trajectory check: odd steps < 0"),
    byId.get("trajectory-diagnostic").textContent
  );
  assert.ok(byId.get("iron-unrounded-note").textContent.includes("4-step (5-state)"));
  assert.ok(byId.get("iron-unrounded-note").textContent.includes("CN z = 6"));
  assert.ok(byId.get("iron-unrounded-note").textContent.includes("EE z = 3/2"));
  assert.ok(!byId.get("iron-unrounded-note").textContent.includes("CN z = 7"));
  const aliasSvg = byId.get("plot").innerHTML;
  assert.ok(aliasSvg.includes("Integration step m"), "aliasing axis must distinguish integration step m");
  assert.ok(aliasSvg.includes("<title>m=1 · −8</title>"), "missing m=1 negative aliasing dot");
  assert.ok(aliasSvg.includes("<title>m=3 · −2</title>"), "missing m=3 negative aliasing dot");
  const aliasAuxMatch = /<polyline class="aux-curve" points="([^"]+)"/.exec(aliasSvg);
  assert.ok(aliasAuxMatch, "missing aliasing aux-curve");
  const aliasAuxPts = aliasAuxMatch[1].trim().split(/\s+/).map(p => p.split(",").map(Number));
  assert.equal(aliasAuxPts.length, 5);
  // Mutation killer (aliasing polyline coordinate order): strictly increasing x and exact y match to [16, -8, 4, -2, 1]
  const aliasObsX = extractObsDotX(aliasSvg);
  const aliasObsY = extractObsDotY(aliasSvg);
  for (let k = 1; k < aliasAuxPts.length; k++) {
    assert.ok(aliasAuxPts[k][0] > aliasAuxPts[k - 1][0], `aliasing aux-curve x not strictly increasing: ${aliasAuxPts}`);
  }
  near(aliasAuxPts[0][0], aliasObsX[0], 0.1);
  near(aliasAuxPts[2][0], aliasObsX[1], 0.1);
  near(aliasAuxPts[4][0], aliasObsX[2], 0.1);
  near(aliasAuxPts[0][1], aliasObsY[0], 0.1);
  near(aliasAuxPts[2][1], aliasObsY[1], 0.1);
  near(aliasAuxPts[4][1], aliasObsY[2], 0.1);
  const aliasFull = [16, -8, 4, -2, 1];
  const aliasYScale = v => aliasAuxPts[0][1] + ((16 - v) / (16 - -8)) * (aliasAuxPts[1][1] - aliasAuxPts[0][1]);
  aliasFull.forEach((v, k) => near(aliasAuxPts[k][1], aliasYScale(v), 0.15));
  const aliasFitPts = extractFitCurvePoints(aliasSvg);
  assert.ok(aliasFitPts[0][0] < aliasFitPts[aliasFitPts.length - 1][0], "aliasing fit-curve x must increase");
  assert.ok(byId.get("plot-caption").textContent.includes("m = 2k"), byId.get("plot-caption").textContent);
  byId.get("export-json").dispatch("click");
  const aliasExported = JSON.parse(createdBlobs[createdBlobs.length - 1].text);
  assert.deepEqual(aliasExported.full_aliasing_trajectory, [16, -8, 4, -2, 1]);
  assert.deepEqual(aliasExported.full_aliasing_times, [0, 1, 2, 3, 4]);
  assert.ok(aliasExported.current_shift_series.curve_step_ratio < 1 && aliasExported.current_shift_series.curve_step_ratio !== 1);

  // Unsnapped nonzero shift (#c1/iron/100): displayed and exported r(s) MUST equal (d1 - s) / (d0 - s), NOT d1 / d0
  currentHash = "#c1/iron/100";
  for (const fn of winListeners.get("hashchange")) fn();
  assert.equal(byId.get("trajectory-diagnostic").hidden, true);
  const expectedIron100Ratio = (472 - 100) / (990 - 100);
  const wrongUnshiftedRatio = 472 / 990;
  assert.notEqual(expectedIron100Ratio, wrongUnshiftedRatio);
  assert.ok(
    byId.get("plot-caption").textContent.includes("r(s) = " + expectedIron100Ratio.toFixed(4)),
    `expected r(s) = ${expectedIron100Ratio.toFixed(4)}, got: ${byId.get("plot-caption").textContent}`
  );
  assert.ok(
    !byId.get("plot-caption").textContent.includes("r(s) = " + wrongUnshiftedRatio.toFixed(4)),
    `caption leaked unshifted d1/d0: ${byId.get("plot-caption").textContent}`
  );
  byId.get("export-json").dispatch("click");
  const iron100Snap = JSON.parse(createdBlobs[createdBlobs.length - 1].text);
  assert.equal(iron100Snap.current_shift_series.curve_step_ratio, expectedIron100Ratio);
  assert.notEqual(iron100Snap.current_shift_series.curve_step_ratio, wrongUnshiftedRatio);
  // Independent endpoint for the unsnapped curve at s = 100.
  const iron100End = extractFitCurvePoints(byId.get("plot").innerHTML).at(-1);
  near(iron100End[1], ironYScale(100 + 372 ** 3 / 890 ** 2), 0.05);

  // Hash restore for small nonzero shift (#c1/iron/1e-7 and #c1/iron/1e-10) must keep step="any" and NOT display "s = 0 K"
  currentHash = "#c1/iron/1e-7";
  for (const fn of winListeners.get("hashchange")) fn();
  assert.equal(byId.get("verdict-3").textContent, "Radiative");
  assert.equal(byId.get("shift-slider").step, "any");
  assert.equal(byId.get("shift-slider").value, "1e-7");
  assert.equal(byId.get("shift-readout").textContent, "s = 1e−7 K");
  assert.ok(byId.get("plot-caption").textContent.includes("s = 1e−7 K"));
  assert.ok(!byId.get("shift-readout").textContent.includes("s = 0 K"));

  currentHash = "#c1/iron/1e-10";
  for (const fn of winListeners.get("hashchange")) fn();
  assert.equal(byId.get("verdict-3").textContent, "Radiative");
  assert.equal(byId.get("shift-slider").step, "any");
  assert.equal(byId.get("shift-slider").value, "1e-10");
  assert.equal(byId.get("shift-readout").textContent, "s = 1e−10 K");

  // Minimal at s = 0.05 renders analytically zero interpolation residuals cleanly (no spurious "+0.0000")
  currentHash = "#c1/minimal/0.05";
  for (const fn of winListeners.get("hashchange")) fn();
  assert.equal(byId.get("shift-slider").step, "0.05");
  assert.equal(byId.get("profile-rows")._rows[0].cells[5].textContent, "0.0000");
  assert.equal(byId.get("profile-rows")._rows[1].cells[5].textContent, "0.0000");
  assert.ok(!byId.get("profile-rows")._rows[1].cells[5].textContent.startsWith("+"));

  // Near-boundary unsnapped shift (#c1/minimal/0.9999999999999998) must NOT show contradictory "(4, 2, 1) · d1² < d0·d2"
  // or false "exact = -2.22e-16"
  currentHash = "#c1/minimal/0.9999999999999998";
  for (const fn of winListeners.get("hashchange")) fn();
  assert.equal(byId.get("verdict-3").textContent, "Radiative");
  assert.ok(byId.get("shift-readout").textContent.includes("0.9999999999999998"));
  assert.ok(byId.get("verdict-3-detail").textContent.startsWith("≈ (4, 2, 1)"), byId.get("verdict-3-detail").textContent);
  assert.ok(byId.get("verdict-3-detail").textContent.includes("exact sign < 0 (≈"), byId.get("verdict-3-detail").textContent);
  assert.ok(!byId.get("verdict-3-detail").textContent.includes("exact d1² − d0·d2 ="), byId.get("verdict-3-detail").textContent);
  assert.ok(!byId.get("verdict-3-detail").textContent.includes("(4, 2, 1) · d1² < d0·d2"));

  // #c1/convection/12.326086956521738 displays negative scientific residual matching exact marginRat > 0
  currentHash = "#c1/convection/12.326086956521738";
  for (const fn of winListeners.get("hashchange")) fn();
  assert.equal(byId.get("verdict-3").textContent, "Radiative");
  assert.equal(byId.get("profile-rows")._rows[0].cells[5].textContent, "0.0000");
  assert.equal(byId.get("profile-rows")._rows[1].cells[5].textContent, "0.0000");
  assert.equal(byId.get("profile-rows")._rows[2].cells[5].textContent, "−6.92e−16");

  // Unsnapped iron (SubGeometric) & slab-surface (Radiative) boundary hashes display scientific nonzero residuals with matching sign
  currentHash = "#c1/iron/264.8";
  for (const fn of winListeners.get("hashchange")) fn();
  assert.equal(byId.get("verdict-3").textContent, "SubGeometric");
  assert.ok(
    byId.get("profile-rows")._rows[2].cells[5].textContent.startsWith("+") &&
    byId.get("profile-rows")._rows[2].cells[5].textContent.includes("e−"),
    byId.get("profile-rows")._rows[2].cells[5].textContent
  );

  currentHash = "#c1/slab-surface/3904.078769692423";
  for (const fn of winListeners.get("hashchange")) fn();
  assert.equal(byId.get("verdict-3").textContent, "Radiative");
  assert.ok(
    byId.get("profile-rows")._rows[2].cells[5].textContent.startsWith("−") &&
    byId.get("profile-rows")._rows[2].cells[5].textContent.includes("e−"),
    byId.get("profile-rows")._rows[2].cells[5].textContent
  );

  // Consistent magnitude-aware residual formatting in EN caption & SVG callout + unsnapped reservoir gap
  for (const [hash, expectedRes, expectedPreset] of [
    ["#c1/reservoir/3.99", "−0.005", "reservoir"],
    ["#c1/convection/4.8", "+0.003", "convection"],
    ["#c1/reservoir/3.9999999999999996", "−2.22e−16", "reservoir"]
  ]) {
    currentHash = hash;
    for (const fn of winListeners.get("hashchange")) fn();
    const cap = byId.get("plot-caption").textContent;
    const svg = byId.get("plot").innerHTML;
    assert.ok(cap.includes("d3 residual at current s = " + expectedRes + " units"), `${hash} caption: ${cap}`);
    assert.ok(!/[+−-]0\.00\b/.test(cap), `${hash} misleading ±0.00 in caption: ${cap}`);
    assert.ok(svg.includes("Δd₃ = " + expectedRes), `${hash} SVG callout missing ${expectedRes}`);
    byId.get("export-json").dispatch("click");
    const expSnap = JSON.parse(createdBlobs[createdBlobs.length - 1].text);
    assert.equal(expSnap.preset, expectedPreset);
    assert.ok(expSnap.current_shift_series.gap_d3 !== 0, `${hash} exported gap_d3 must be nonzero`);
    assert.notEqual(expSnap.current_shift_series.gap_d3_rational.text, "0", `${hash} exported gap_d3_rational must be nonzero`);
  }

  currentHash = "#c1/minimal/snap";
  for (const fn of winListeners.get("hashchange")) fn();
  assert.equal(byId.get("shift-slider").disabled, false);
  assert.equal(byId.get("verdict-3").textContent, "Geometric");
  assert.equal(byId.get("verdict-3-detail").textContent, "(4, 2, 1) · d1² = d0·d2");
  assert.deepEqual(
    byId.get("profile-rows")._rows.map(r => r.cells[3].textContent),
    ["4", "2", "1"]
  );
  assert.equal(byId.get("shift-slider").step, "any");
  // ArrowLeft from snapped minimal steps cleanly by preset step (1 -> 0.95)
  byId.get("shift-slider").dispatch("keydown", {key: "ArrowLeft"});
  assert.equal(currentHash, "#c1/minimal/0.95");
  assert.equal(byId.get("shift-slider").step, "0.05");

  // Off-grid replay must survive a reversible keyboard excursion, even near sign changes.
  const replayed = [];
  const slider = byId.get("shift-slider");
  for (const s of [264.79999999999995, 215.9930734003707, 1e-10, 1e-20]) {
    currentHash = "#c1/iron/" + s;
    for (const fn of winListeners.get("hashchange")) fn();
    assert.equal(slider.step, "any");
    slider.dispatch("keydown", {key: "ArrowRight"});
    assert.equal(Number(slider.value), s + 1);
    slider.dispatch("keydown", {key: "ArrowLeft"});
    byId.get("export-json").dispatch("click");
    const saved = JSON.parse(createdBlobs.at(-1).text);
    replayed.push([currentHash, saved.assumed_ambient_shift, byId.get("verdict-3").textContent,
      Math.sign(saved.current_shift_series.gap_d3)]);
  }
  assert.deepEqual(replayed, [
    ["#c1/iron/264.79999999999995", 264.79999999999995, "Radiative", 1],
    ["#c1/iron/215.9930734003707", 215.9930734003707, "Radiative", 1],
    ["#c1/iron/1e-10", 1e-10, "Radiative", -1],
    ["#c1/iron/1e-20", 1e-20, "Radiative", -1]
  ]);
  // A new input replaces the previous keyboard origin. Clamping restores native stepping.
  slider.dispatch("keydown", {key: "ArrowRight"});
  slider.value = "322.99999999999994";
  slider.dispatch("input");
  slider.dispatch("change");
  assert.equal(currentHash, "#c1/iron/322.99999999999994");
  slider.dispatch("keydown", {key: "ArrowRight"});
  assert.equal(currentHash, "#c1/iron/323");
  assert.equal(slider.step, "1");
});

test("bilingual controller integrates real web/shared/lang.js, preserves hash on switch, and renders Chinese summaries", () => {
  function makeClassList() {
    const set = new Set();
    return {
      add: (...c) => c.forEach(x => set.add(x)),
      remove: (...c) => c.forEach(x => set.delete(x)),
      toggle: (c, force) => {
        const next = force === undefined ? !set.has(c) : Boolean(force);
        if (next) set.add(c); else set.delete(c);
        return next;
      },
      contains: c => set.has(c)
    };
  }

  function makeElement(id, extra = {}) {
    const listeners = new Map();
    const attrs = new Map();
    const styles = new Map();
    const rows = [];
    return {
      id,
      hidden: id === "lab" || id === "lab-actions" || id === "data-details",
      disabled: false,
      value: "0",
      min: "0",
      max: "1",
      step: "0.05",
      href: "",
      lang: "",
      type: "",
      checked: false,
      textContent: "",
      innerHTML: "",
      className: "",
      dataset: {},
      classList: makeClassList(),
      style: {setProperty: (k, v) => styles.set(k, v), getPropertyValue: k => styles.get(k) || ""},
      setAttribute: (k, v) => attrs.set(k, String(v)),
      getAttribute: k => attrs.get(k) ?? null,
      hasAttribute: k => attrs.has(k),
      closest: () => null,
      getBoundingClientRect: () => ({width: 560, height: 302}),
      addEventListener: (type, fn, capture = false) => {
        if (!listeners.has(type)) listeners.set(type, []);
        listeners.get(type).push({fn, capture: Boolean(capture)});
      },
      dispatch: (type, event = {}) => {
        const evt = {preventDefault() { this.defaultPrevented = true; }, ...event};
        const entries = listeners.get(type) || [];
        for (const entry of entries) if (entry.capture) entry.fn(evt);
        for (const entry of entries) if (!entry.capture) entry.fn(evt);
        return evt;
      },
      replaceChildren: () => { rows.length = 0; },
      insertRow: () => {
        const cells = [];
        const row = {cells, insertCell: () => { const c = {textContent: ""}; cells.push(c); return c; }};
        rows.push(row);
        return row;
      },
      _rows: rows,
      _clicked: 0,
      focus: () => {},
      select: () => {},
      click() { this._clicked++; },
      ...extra
    };
  }

  const ids = [
    "plot", "shift-slider", "snap-btn", "reset-shift-btn", "language", "feedback",
    "manual-link", "shift-readout", "verdict-3", "verdict-3-detail", "verdict-4",
    "verdict-4-detail", "trajectory-diagnostic", "s-star-val", "r-star-val", "k-scale-val", "rescaled-triple-val",
    "preset-summary", "key-aux", "key-gap", "plot-caption", "profile-rows",
    "iron-unrounded-note", "drop-table-note", "reset-all", "copy-link", "export-json",
    "lab", "lab-actions", "data-details"
  ];
  const byId = new Map(ids.map(id => [id, makeElement(id)]));
  const presetBtns = M.PRESET_ORDER.map(p => makeElement("btn-" + p, {dataset: {preset: p}}));
  const storage = new Map();
  const session = new Map();
  let replacedHref = null;
  const pageUrlObj = new URL("https://ephemeral6.github.io/OpenSciLang/zh/cooling-identifiability.html#c1/iron/snap");

  const sandbox = {
    URL,
    scrollY: 0,
    scrollTo: () => {},
    localStorage: {
      getItem: k => storage.get(k) ?? null,
      setItem: (k, v) => storage.set(k, String(v))
    },
    sessionStorage: {
      getItem: k => session.get(k) ?? null,
      setItem: (k, v) => session.set(k, String(v)),
      removeItem: k => session.delete(k)
    },
    location: {
      get href() { return pageUrlObj.href; },
      get hash() { return pageUrlObj.hash; },
      set hash(v) { pageUrlObj.hash = v; },
      replace: nextHref => { replacedHref = nextHref; }
    },
    history: {
      replaceState: (_, __, h) => {
        pageUrlObj.hash = h;
      }
    },
    navigator: {language: "zh-CN", clipboard: {writeText: async () => {}}},
    ResizeObserver: class { observe() {} },
    setTimeout: () => 0,
    document: {
      documentElement: {lang: "zh-CN"},
      getElementById: id => byId.get(id) || null,
      querySelector: () => null,
      querySelectorAll: sel => sel === "#preset-grid button[data-preset]" ? presetBtns : [],
      createElement: tag => makeElement(tag)
    }
  };
  sandbox.window = sandbox;
  const zhWinListeners = new Map();
  sandbox.addEventListener = (type, fn) => {
    if (!zhWinListeners.has(type)) zhWinListeners.set(type, []);
    zhWinListeners.get(type).push(fn);
  };

  // Execute the REAL shared web/shared/lang.js followed by model + controller
  vm.runInNewContext(read("web/shared/lang.js"), sandbox);
  vm.runInNewContext(read("web/experiments/cooling-identifiability-model.js"), sandbox);
  vm.runInNewContext(read("web/experiments/cooling-identifiability.js"), sandbox);

  // Verify Chinese locale booted cleanly from web/shared/lang.js
  assert.equal(sandbox.window.OSL.lang, "zh");
  assert.equal(byId.get("verdict-3").textContent, "精确等比");
  assert.equal(byId.get("verdict-4").textContent, "辐射超线性");

  // Chinese preset summary & residual interpretation text MUST render in Chinese and match positive overprediction
  const zhIronSummary = byId.get("preset-summary").textContent;
  assert.ok(/[\u4e00-\u9fff]/.test(zhIronSummary), `expected Chinese preset summary, got: ${zhIronSummary}`);
  assert.ok(zhIronSummary.includes("铁板"), zhIronSummary);
  assert.ok(zhIronSummary.includes("高估 +37.71 K"), zhIronSummary);
  assert.ok(!zhIronSummary.includes("低估"), zhIronSummary);
  assert.ok(!zhIronSummary.includes("1 cm iron slab"), zhIronSummary);
  const zhIronNote = byId.get("iron-unrounded-note").textContent;
  assert.ok(zhIronNote.includes("高估 +38.52 K"), zhIronNote);
  assert.ok(!zhIronNote.includes("低估"), zhIronNote);
  assert.ok(byId.get("plot-caption").textContent.includes("当前 s 下第 4 点残差 = +37.714 K"), byId.get("plot-caption").textContent);
  assert.equal(byId.get("profile-rows")._rows[3].cells[5].textContent, "+37.7143");

  // Language switch href AND click navigation via real lang.js MUST preserve #c1/iron/snap
  const langAnchor = byId.get("language");
  assert.equal(langAnchor.textContent, "English");
  assert.equal(String(langAnchor.href), "https://ephemeral6.github.io/OpenSciLang/cooling-identifiability.html?lang=en#c1/iron/snap");
  langAnchor.dispatch("click", {metaKey: false, ctrlKey: false, shiftKey: false, altKey: false});
  assert.equal(replacedHref, "https://ephemeral6.github.io/OpenSciLang/cooling-identifiability.html?lang=en#c1/iron/snap");

  // Switching preset updates hash, language-switch href, and Chinese summary
  presetBtns.find(b => b.dataset.preset === "convection").dispatch("click");
  assert.equal(pageUrlObj.hash, "#c1/convection/0");
  assert.equal(String(langAnchor.href), "https://ephemeral6.github.io/OpenSciLang/cooling-identifiability.html?lang=en#c1/convection/0");
  assert.ok(byId.get("preset-summary").textContent.includes("自然对流"));
  assert.ok(!byId.get("preset-summary").textContent.includes("差商"));

  // Chinese minimal-case summary & 4-sample detail wording verified
  presetBtns.find(b => b.dataset.preset === "minimal").dispatch("click");
  assert.equal(pageUrlObj.hash, "#c1/minimal/0");
  const zhMinSummary = byId.get("preset-summary").textContent;
  assert.ok(zhMinSummary.includes("最小整数偏移辐射超线性见证"), zhMinSummary);
  assert.ok(zhMinSummary.includes("s* = 1"), zhMinSummary);
  assert.ok(zhMinSummary.includes("(4, 2, 1)"), zhMinSummary);
  assert.equal(byId.get("verdict-4-detail").textContent, "仅三点无法区分假想环境 s* 与辐射");

  // Chinese aliasing preset separates missing 4th observation (N/A) from full-trajectory diagnostic
  presetBtns.find(b => b.dataset.preset === "aliasing").dispatch("click");
  assert.equal(pageUrlObj.hash, "#c1/aliasing/0");
  assert.equal(byId.get("verdict-4").textContent, "无第 4 个观测样本（不适用）");
  assert.ok(!byId.get("verdict-4").textContent.includes("奇数步"), byId.get("verdict-4").textContent);
  assert.ok(!byId.get("verdict-4-detail").textContent.includes("奇数步"), byId.get("verdict-4-detail").textContent);
  assert.equal(byId.get("trajectory-diagnostic").hidden, false);
  assert.ok(
    byId.get("trajectory-diagnostic").textContent.includes("完整轨迹诊断：奇数步 < 0"),
    byId.get("trajectory-diagnostic").textContent
  );

  // Chinese unsnapped nonzero shift (#c1/iron/100) displays r(s) = (d1 - s) / (d0 - s), not d1 / d0
  pageUrlObj.hash = "#c1/iron/100";
  for (const fn of zhWinListeners.get("hashchange")) fn();
  assert.equal(byId.get("trajectory-diagnostic").hidden, true);
  assert.ok(byId.get("plot-caption").textContent.includes("r(s) = 0.4180"), byId.get("plot-caption").textContent);
  assert.ok(!byId.get("plot-caption").textContent.includes("r(s) = 0.4768"), byId.get("plot-caption").textContent);

  // Consistent magnitude-aware residual formatting in ZH caption & SVG callout without ±0.00
  for (const [hash, expectedRes] of [
    ["#c1/reservoir/3.99", "−0.005"],
    ["#c1/convection/4.8", "+0.003"]
  ]) {
    pageUrlObj.hash = hash;
    for (const fn of zhWinListeners.get("hashchange")) fn();
    const cap = byId.get("plot-caption").textContent;
    const svg = byId.get("plot").innerHTML;
    assert.ok(cap.includes("当前 s 下第 4 点残差 = " + expectedRes + " 份"), `${hash} ZH caption: ${cap}`);
    assert.ok(!/[+−-]0\.00\b/.test(cap), `${hash} misleading ±0.00 in ZH caption: ${cap}`);
    assert.ok(svg.includes("Δd₃ = " + expectedRes), `${hash} ZH SVG callout missing ${expectedRes}`);
  }
});

test("throttled history.replaceState and throwing 100-call quota never interrupt rendering or desync export", () => {
  function runSliderQuotaScenario({
    advanceMsPerStep,
    flushViaChangeOnly = false,
    recoverQuota = false,
    navigateBeforeRetry = false,
    switchPresetAfterQuota = false
  }) {
    function makeClassList() {
      const set = new Set();
      return {
        add: (...c) => c.forEach(x => set.add(x)),
        remove: (...c) => c.forEach(x => set.delete(x)),
        toggle: (c, force) => {
          const next = force === undefined ? !set.has(c) : Boolean(force);
          if (next) set.add(c); else set.delete(c);
          return next;
        },
        contains: c => set.has(c)
      };
    }

    function makeElement(id, extra = {}) {
      const listeners = new Map();
      const attrs = new Map();
      const styles = new Map();
      const rows = [];
      return {
        id,
        hidden: id === "lab" || id === "lab-actions" || id === "data-details",
        disabled: false,
        value: "0",
        min: "0",
        max: "1",
        step: "0.05",
        href: "",
        lang: "",
        type: "",
        checked: false,
        textContent: "",
        innerHTML: "",
        className: "",
        dataset: {},
        classList: makeClassList(),
        style: {setProperty: (k, v) => styles.set(k, v), getPropertyValue: k => styles.get(k) || ""},
        setAttribute: (k, v) => attrs.set(k, String(v)),
        getAttribute: k => attrs.get(k) ?? null,
        hasAttribute: k => attrs.has(k),
        closest: () => null,
        getBoundingClientRect: () => ({width: 560, height: 302}),
        addEventListener: (type, fn, capture = false) => {
          if (!listeners.has(type)) listeners.set(type, []);
          listeners.get(type).push({fn, capture: Boolean(capture)});
        },
        dispatch: (type, event = {}) => {
          const evt = {
            defaultPrevented: false,
            _immediateStopped: false,
            preventDefault() { this.defaultPrevented = true; },
            stopPropagation() {},
            stopImmediatePropagation() { this._immediateStopped = true; },
            ...event
          };
          const entries = listeners.get(type) || [];
          for (const entry of entries) {
            if (entry.capture) {
              entry.fn(evt);
              if (evt._immediateStopped) return evt;
            }
          }
          for (const entry of entries) {
            if (!entry.capture) {
              entry.fn(evt);
              if (evt._immediateStopped) return evt;
            }
          }
          return evt;
        },
        replaceChildren: () => { rows.length = 0; },
        insertRow: () => {
          const cells = [];
          const row = {cells, insertCell: () => { const c = {textContent: ""}; cells.push(c); return c; }};
          rows.push(row);
          return row;
        },
        _rows: rows,
        _clicked: 0,
        focus: () => {},
        select: () => {},
        click() { this._clicked++; },
        ...extra
      };
    }

    const ids = [
      "plot", "shift-slider", "snap-btn", "reset-shift-btn", "language", "feedback",
      "manual-link", "shift-readout", "verdict-3", "verdict-3-detail", "verdict-4",
      "verdict-4-detail", "trajectory-diagnostic", "s-star-val", "r-star-val", "k-scale-val", "rescaled-triple-val",
      "preset-summary", "key-aux", "key-gap", "plot-caption", "profile-rows",
      "iron-unrounded-note", "drop-table-note", "reset-all", "copy-link", "export-json",
      "lab", "lab-actions", "data-details"
    ];
    const byId = new Map(ids.map(id => [id, makeElement(id)]));
    const presetBtns = M.PRESET_ORDER.map(p => makeElement("btn-" + p, {dataset: {preset: p}}));
    const createdBlobs = [];
    const storage = new Map();
    const session = new Map();
    let replacedHref = null;
    let assignedHref = null;
    let nowMs = 1_000_000;
    let replaceCalls = 0;
    let quotaThrows = 0;
    let nextTimerId = 1;
    const timers = new Map();
    const pageUrlObj = new URL("https://ephemeral6.github.io/OpenSciLang/cooling-identifiability.html#c1/iron/0");

    const MockDate = class extends Date {
      static now() { return nowMs; }
    };

    class MockURL extends URL {}
    MockURL.createObjectURL = blob => { createdBlobs.push(blob); return "blob:mock"; };
    MockURL.revokeObjectURL = () => {};

    const sandbox = {
      URL: MockURL,
      Date: MockDate,
      scrollY: 0,
      scrollTo: () => {},
      localStorage: {
        getItem: k => storage.get(k) ?? null,
        setItem: (k, v) => storage.set(k, String(v))
      },
      sessionStorage: {
        getItem: k => session.get(k) ?? null,
        setItem: (k, v) => session.set(k, String(v)),
        removeItem: k => session.delete(k)
      },
      location: {
        get href() { return pageUrlObj.href; },
        get hash() { return pageUrlObj.hash; },
        set hash(v) { pageUrlObj.hash = v; },
        replace: nextHref => { replacedHref = nextHref; },
        assign: nextHref => { assignedHref = nextHref; }
      },
      history: {
        replaceState: (_, __, h) => {
          replaceCalls++;
          if (replaceCalls > 99) {
            quotaThrows++;
            throw new Error("SecurityError: history.replaceState() quota exceeded (100 calls / 10s)");
          }
          pageUrlObj.hash = h;
        }
      },
      navigator: {language: "en-US", clipboard: {writeText: async () => {}}},
      Blob: class MockBlob {
        constructor(parts, opts) { this.text = parts.join(""); this.type = opts?.type; }
      },
      ResizeObserver: class { observe() {} },
      setTimeout: fn => {
        const id = nextTimerId++;
        timers.set(id, fn);
        return id;
      },
      clearTimeout: id => { timers.delete(id); },
      document: {
        documentElement: {lang: "en"},
        getElementById: id => byId.get(id) || null,
        querySelector: () => null,
        querySelectorAll: sel => sel === "#preset-grid button[data-preset]" ? presetBtns : [],
        createElement: tag => makeElement(tag)
      }
    };
    sandbox.window = sandbox;
    sandbox.addEventListener = () => {};

    vm.runInNewContext(read("web/shared/lang.js"), sandbox);
    vm.runInNewContext(read("web/experiments/cooling-identifiability-model.js"), sandbox);
    vm.runInNewContext(read("web/experiments/cooling-identifiability.js"), sandbox);

    const slider = byId.get("shift-slider");
    for (let s = 1; s <= 120; s++) {
      nowMs += advanceMsPerStep;
      slider.value = String(s);
      slider.dispatch("input");
    }

    const callsDuringDrag = replaceCalls;
    const hashBeforeFlush = pageUrlObj.hash;
    const readout = byId.get("shift-readout").textContent;

    if (recoverQuota) {
      // A new quota window opens after the last failed write, with no further gestures.
      nowMs += 10000;
      replaceCalls = 0;
      if (navigateBeforeRetry) pageUrlObj.hash = "#c1/minimal/snap";
      for (const fn of [...timers.values()]) fn();
      return {hashBeforeFlush, hash: pageUrlObj.hash, replaceCalls};
    }

    if (flushViaChangeOnly) {
      slider.dispatch("change");
      return {
        hashBeforeFlush,
        hashAfterChange: pageUrlObj.hash,
        callsDuringDrag
      };
    }

    if (switchPresetAfterQuota) {
      // Quota is now exhausted (history.replaceState throws on every call).
      // Switch preset to convection + snap, then click #language!
      presetBtns.find(b => b.dataset.preset === "convection").dispatch("click");
      byId.get("snap-btn").dispatch("click");
      const staleHash = pageUrlObj.hash;
      const langHrefAttr = byId.get("language").getAttribute("href");
      byId.get("language").dispatch("click", {metaKey: false, ctrlKey: false, shiftKey: false, altKey: false});
      return {
        staleHash,
        langHrefAttr,
        assignedHref,
        replacedHref,
        quotaThrows,
        savedLang: storage.get("osl-language")
      };
    }

    // Clicking #language BEFORE export/change must flush any pending throttled hash in capture phase
    // so lang.js's bubble click handler sees #c1/iron/120!
    byId.get("language").dispatch("click", {metaKey: false, ctrlKey: false, shiftKey: false, altKey: false});

    byId.get("export-json").dispatch("click");
    const exported = JSON.parse(createdBlobs[createdBlobs.length - 1].text);

    return {
      readout,
      exportedShift: exported.assumed_ambient_shift,
      callsDuringDrag,
      hashBeforeFlush,
      replaceCalls,
      quotaThrows,
      hash: pageUrlObj.hash,
      replacedHref,
      assignedHref
    };
  }

  // Case A: 120 rapid synchronous slider inputs (0 ms spacing) stay throttled, keep readout/JSON synced,
  // and capture-phase #language click flushes pending #c1/iron/120 BEFORE lang.js navigates
  const rapid = runSliderQuotaScenario({advanceMsPerStep: 0});
  assert.ok(rapid.callsDuringDrag <= 2, `expected throttled replaceState calls, got ${rapid.callsDuringDrag}`);
  assert.equal(rapid.hashBeforeFlush, "#c1/iron/1");
  assert.equal(rapid.quotaThrows, 0);
  assert.equal(rapid.readout, "s = 120 K");
  assert.equal(rapid.exportedShift, 120);
  assert.equal(rapid.hash, "#c1/iron/120");
  assert.equal(
    rapid.replacedHref,
    "https://ephemeral6.github.io/OpenSciLang/zh/cooling-identifiability.html#c1/iron/120"
  );
  assert.equal(rapid.assignedHref, null);

  // Case B: 120 inputs spaced past the throttle window trip the 99-call quota 21+ times,
  // yet zero exceptions escape and visible readout & exported JSON remain synchronized at 120 K
  const quotaHit = runSliderQuotaScenario({advanceMsPerStep: 150});
  assert.ok(quotaHit.quotaThrows >= 21, `expected quota throws to be exercised, got ${quotaHit.quotaThrows}`);
  assert.equal(quotaHit.readout, "s = 120 K");
  assert.equal(quotaHit.exportedShift, 120);
  assert.equal(
    quotaHit.assignedHref,
    "https://ephemeral6.github.io/OpenSciLang/zh/cooling-identifiability.html#c1/iron/120"
  );
  assert.equal(quotaHit.replacedHref, null);

  // Case C (Mutation killer #5c): slider change event flushes pending throttled hash immediately
  const changeFlush = runSliderQuotaScenario({advanceMsPerStep: 0, flushViaChangeOnly: true});
  assert.equal(changeFlush.hashBeforeFlush, "#c1/iron/1");
  assert.equal(changeFlush.hashAfterChange, "#c1/iron/120");

  // Case D: throwing history.replaceState + preset change to convection + snap + #language click
  // preserves canonical #c1/convection/snap via location.assign() instead of lang.js reading stale #c1/iron/99
  const quotaPresetLang = runSliderQuotaScenario({advanceMsPerStep: 150, switchPresetAfterQuota: true});
  assert.ok(quotaPresetLang.quotaThrows >= 23);
  assert.equal(quotaPresetLang.staleHash, "#c1/iron/99");
  assert.equal(
    quotaPresetLang.langHrefAttr,
    "https://ephemeral6.github.io/OpenSciLang/zh/cooling-identifiability.html#c1/convection/snap"
  );
  assert.equal(
    quotaPresetLang.assignedHref,
    "https://ephemeral6.github.io/OpenSciLang/zh/cooling-identifiability.html#c1/convection/snap"
  );
  assert.equal(quotaPresetLang.replacedHref, null);
  assert.equal(quotaPresetLang.savedLang, "zh");
  assert.deepEqual(runSliderQuotaScenario({advanceMsPerStep: 150, recoverQuota: true}), {
    hashBeforeFlush: "#c1/iron/99", hash: "#c1/iron/120", replaceCalls: 1
  });
  assert.deepEqual(runSliderQuotaScenario({advanceMsPerStep: 150, recoverQuota: true, navigateBeforeRetry: true}), {
    hashBeforeFlush: "#c1/iron/99", hash: "#c1/minimal/snap", replaceCalls: 0
  });
});

test("EN/ZH HTML pages wire every control ID, accessible output placement, and 1280x640 social cards", () => {
  const controller = read("web/experiments/cooling-identifiability.js");
  const referencedIds = [...controller.matchAll(/\$\("([^"]+)"\)/g)].map(m => m[1]);
  assert.ok(referencedIds.length >= 15);

  for (const [file, isZh] of [["cooling-identifiability.html", false], ["zh/cooling-identifiability.html", true]]) {
    const html = read(file);
    const ids = [...html.matchAll(/\bid="([^"]+)"/g)].map(m => m[1]);
    assert.equal(new Set(ids).size, ids.length, "Duplicate ID in " + file);
    for (const id of referencedIds) {
      assert.ok(ids.includes(id), `Missing id="${id}" in ${file}`);
    }
    // <output> must not be nested inside <label>, and <label for="shift-slider"> must match <input id="shift-slider">
    assert.ok(!/<label\b[^>]*>(?:(?!<\/label>)[\s\S])*<output\b/.test(html), "Nested <output> inside <label> in " + file);
    assert.ok(/<label\s+for="shift-slider"/.test(html), "Missing <label for=\"shift-slider\"> in " + file);
    assert.ok(/<input\s+id="shift-slider"\s+type="range"/.test(html), "Missing <input id=\"shift-slider\" type=\"range\"> in " + file);
    assert.ok(html.includes('<output id="shift-readout" for="shift-slider">'), file);
    // Avoid misleading wording, incorrect Chinese difference terminology, and off-by-one trajectory counts
    assert.ok(!/refutes constant ambient/i.test(html), file);
    assert.ok(!html.includes("证伪常数室温"), file);
    assert.ok(!html.includes("差商"), file);
    assert.ok(!html.includes("5-step trajectory"), file);
    assert.ok(!html.includes("5 步轨迹"), file);
    // Verdict container retains aria-live="polite" for assistive technology updates
    assert.ok(/<div class="verdict-grid"[^>]*aria-live="polite"/.test(html), "Missing aria-live=\"polite\" on .verdict-grid in " + file);
    assert.ok(html.includes('id="trajectory-diagnostic"'), "Missing #trajectory-diagnostic in " + file);
    // Plane-wall eigenfunction formula (coefficient 4), BC sign, slab offset denominator 1333,
    // skip link + #main landmark, inverse formula s* and r* (non-reversed), CN/EE aliasing parameters, and scientific scope notes present
    assert.ok(/<a\s+class="skip"\s+href="#main"/.test(html), "Missing .skip link to #main in " + file);
    assert.ok(/<main\s+id="main"/.test(html), "Missing #main landmark in " + file);
    assert.ok(html.includes("4 sin λₙ / (2λₙ + sin 2λₙ)"), file);
    assert.ok(html.includes("−∂θ/∂x*|_{x*=1} = Bi·θ(1, Fo)"), file);
    assert.ok(html.includes("567/46"), file);
    assert.ok(!html.includes("567/47"), file);
    assert.ok(html.includes("5204137/1333"), file);
    assert.ok(html.includes(isZh ? "精确且等间隔的读数" : "exact, equally spaced readings"), file);
    for (const value of ["(73/4)·2⁻ⁿ", "(18, 9, 5, 2)", "(9, 4, 3)"]) assert.ok(html.includes(value), file);
    assert.ok(html.includes('href="https://github.com/Ephemeral6/OpenSciLang/pull/522">@GavinNull · #522</a>'), file);
    assert.ok(html.includes("s* = (d₀·d₂ − d₁²) / (d₀ + d₂ − 2d₁)"), file);
    assert.ok(html.includes("r* = (d₁ − d₂) / (d₀ − d₁)"), "Missing or reversed r* formula in " + file);
    assert.ok(!html.includes("r* = (d₀ − d₁) / (d₁ − d₂)"), "Reversed r* formula in " + file);
    assert.ok(html.includes("CN z = 6"), "Missing Crank-Nicolson z = 6 in " + file);
    assert.ok(!html.includes("CN z = 7"), "Incorrect Crank-Nicolson z = 7 in " + file);
    assert.ok(html.includes("EE z = 3/2"), "Missing explicit Euler z = 3/2 in " + file);
    assert.ok(html.includes("N = d₀·d₂ − d₁²"), file);
    assert.ok(html.includes("(5, 2, 1)"), file);
    assert.ok(html.includes("tan"), file);
    assert.ok(html.includes("30"), file);
    assert.ok(!html.includes("零辐射辐射"), file);
    assert.ok(html.includes("(10, 6, 3)"), file);
    assert.ok(html.includes("s = −6"), file);
    assert.ok(html.includes("s ≥ 0"), file);
    assert.ok(html.includes("d₀ − d₁ &gt; d₁ − d₂ &gt; 0"), file);
    if (isZh) {
      assert.ok(html.includes("常物性集总热容"), file);
      assert.ok(html.includes("最小整数偏移"), file);
      assert.ok(html.includes("最小整数偏移辐射超线性见证：扣偏移 s* = 1 得 (4, 2, 1) 精确等比"), file);
      assert.ok(/<td\b[^>]*>无第 4 个观测样本（不适用）<\/td>/.test(html), "Aliasing table drop cell must show N/A in " + file);
      assert.ok(!/<td\b[^>]*>奇数步 &lt; 0<\/td>/.test(html), "Aliasing table drop cell must not conflate odd steps < 0 in " + file);
      assert.ok(html.includes("完整轨迹诊断：奇数步 &lt; 0"), "Aliasing takeaway must carry full-trajectory diagnostic in " + file);
    } else {
      assert.ok(/constant-property,\s*lumped-capacitance/i.test(html), file);
      assert.ok(/minimal integer-offset/i.test(html), file);
      assert.ok(/<td\b[^>]*>No 4th observed sample \(N\/A\)<\/td>/.test(html), "Aliasing table drop cell must show N/A in " + file);
      assert.ok(!/<td\b[^>]*>Odd steps &lt; 0<\/td>/.test(html), "Aliasing table drop cell must not conflate odd steps < 0 in " + file);
      assert.ok(html.includes("Full-trajectory check: odd steps &lt; 0"), "Aliasing takeaway must carry full-trajectory diagnostic in " + file);
    }

    const scripts = [...html.matchAll(/<script defer src="\.{1,2}\/([^"]+)"/g)].map(m => m[1]);
    assert.deepEqual(scripts, [
      "web/shared/lang.js",
      "web/experiments/cooling-identifiability-model.js",
      "web/experiments/cooling-identifiability.js"
    ], file);
    for (const id of M.PRESET_ORDER) {
      assert.ok(html.includes(`data-preset="${id}"`), `${file} missing preset ${id}`);
    }
    const tableCount = (html.match(/<table\b/g) || []).length;
    const scrollWrapperCount = (html.match(/<div class="table-scroll" tabindex="0" role="region"[^>]*>\s*<table\b/g) || []).length;
    assert.ok(tableCount >= 2 && scrollWrapperCount === tableCount, `${file} every table must sit inside .table-scroll`);
    if (isZh) {
      assert.ok(!html.includes("data-zh"), "Untranslated data-zh attribute in " + file);
      assert.ok(/[\u4e00-\u9fff]/.test(html), "Missing Chinese copy in " + file);
    }
  }

  // Responsive CSS mobile media-query grid breakpoints and horizontal table scrolling
  const css = read("web/experiments/cooling-identifiability.css");
  assert.match(css, /\.table-scroll\s*\{[^}]*overflow-x\s*:\s*auto[^}]*max-width\s*:\s*100%/);
  assert.match(css, /@media\(max-width:960px\)\s*\{[\s\S]*?\.cooling-lab\s*\{grid-template-columns:minmax\(0,1fr\)\}/);
  assert.match(css, /@media\(max-width:640px\)\s*\{[\s\S]*?\.verdict-grid,\.theorem-stats\s*\{grid-template-columns:minmax\(0,1fr\)\}/);
  assert.match(css, /@media\(max-width:380px\)\s*\{[\s\S]*?\.preset-grid\s*\{grid-template-columns:minmax\(0,1fr\)\}/);

  for (const card of ["art/social/cooling-identifiability-en.png", "art/social/cooling-identifiability-zh.png"]) {
    const buf = fs.readFileSync(path.join(__dirname, "..", card));
    assert.ok(buf.subarray(0, 8).equals(Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a])), card);
    assert.equal(buf.readUInt32BE(16), 1280, card);
    assert.equal(buf.readUInt32BE(20), 640, card);
  }
});

test("exact rational shiftedAmplitude, integer-step shiftedCurveValue cancellation, and signed ratio normalization", () => {
  // 1. inverseFakeAmbient exact rational shiftedAmplitude (integer branch at 2^52 and near MAX_SAFE_INTEGER)
  const inv2p52 = M.inverseFakeAmbient(4503599627370506, 4503599627370503, 4503599627370502);
  assert.equal(inv2p52.sStarRat.text, "9007199254741003/2");
  assert.equal(inv2p52.rStarRat.text, "1/3");
  assert.equal(inv2p52.shiftedAmplitude, 4.5);

  const invMaxSafe = M.inverseFakeAmbient(9007199254740991, 9007199254740988, 9007199254740987);
  assert.equal(invMaxSafe.rStarRat.text, "1/3");
  assert.equal(invMaxSafe.shiftedAmplitude, 4.5);

  // Dyadic branch exact rational shiftedAmplitude (where s* = d2 - 0.25 rounds at ULP 0.5)
  const invDyadic = M.inverseFakeAmbient(2251799813685258.5, 2251799813685257, 2251799813685256.5);
  assert.equal(invDyadic.exists, true);
  assert.equal(invDyadic.inPositiveDomain, true);
  assert.equal(invDyadic.shiftedAmplitude, 2.25);

  // 2. shiftedCurveValue exact rational fallback for integer-step catastrophic cancellation
  const cancelledStep2 = M.shiftedCurveValue(201326596, 67108865, -67108864, 2);
  assert.ok(cancelledStep2 > 0, `expected positive 1/268435460, got ${cancelledStep2}`);
  assert.equal(cancelledStep2, 1 / 268435460);
  // Step 3 catastrophic cancellation: a0 = 2^28, a1 = 2^27 + 1, s = -(2^25 + 0.75) => exact (3*2^27 + 1) / 2^56
  const cancelledStep3 = M.shiftedCurveValue(234881023.25, 100663296.25, -33554432.75, 3);
  assert.ok(cancelledStep3 > 0, `expected positive (3*2^27 + 1)/2^56, got ${cancelledStep3}`);
  assert.equal(cancelledStep3, 402653185 / (2 ** 56));
  // Extreme cancellation where delta / a0 underflows to 0
  const extremeVal = M.shiftedCurveValue(1e-20, 7.5e-21, -1e308, 2);
  assert.equal(extremeVal, 2 * 7.5e-21 - 1e-20);
  near(extremeVal, 5e-21, 1e-35);
  assert.equal(M.shiftedCurveValue(2 ** -64, 0.75 * (2 ** -64), -1e308, 2), 0.5 * (2 ** -64));
  near(M.shiftedCurveValue(1e-20, 7.5e-21, -1e308, 3), 2.5e-21, 1e-35);
  assert.equal(M.shiftedCurveValue(1e-20, 1e-20, -1e308, 5), 1e-20);
  // Small step with moderate u must retain full binary64 accuracy (not prematurely truncate binomial series)
  near(M.shiftedCurveValue(10, 9, 0, 1e-10), 10 * (0.9 ** 1e-10), 1e-14);
  // Existing extreme scale & decay cases remain accurate
  near(M.shiftedCurveValue(5, 3, 0, 100), 5 * (0.6 ** 100), 1e-34);
  near(M.shiftedCurveValue(2 ** 1023, 2 ** 1022, -(2 ** 1023), 2), 2 ** 1020, 1e295);

  // Large-step slow-decay cases must retain accurate logR = log1p(-delta/a0) via Math.exp(step * logR)
  const slowDecay = M.shiftedCurveValue(1, 1 - 2 ** -53, 0.25, 2 ** 52);
  const slowDecayRef = 0.635062839274444;
  assert.ok(
    Math.abs(slowDecay - slowDecayRef) / Math.abs(slowDecayRef) < 1e-12,
    `slow-decay accuracy lost: got ${slowDecay}, expected ${slowDecayRef}`
  );
  const hugeNegDecay = M.shiftedCurveValue(2, 1, -1e18, 1e18);
  const hugeNegRef = -6.321205588285577e17;
  assert.ok(
    Math.abs(hugeNegDecay - hugeNegRef) / Math.abs(hugeNegRef) < 1e-12,
    `large negative-shift slow decay lost: got ${hugeNegDecay}, expected ${hugeNegRef}`
  );

  // 3. bigIntRatioToNumber normalizes negative denominators across classifyTriple, classifyShiftedTriple, and dropTest
  assert.equal(M.classifyTriple(-Number.MIN_VALUE, 1, 0).q01, -Infinity);
  assert.equal(M.classifyShiftedTriple(0, 1, 2, Number.MIN_VALUE).q01, -Infinity);
  assert.equal(M.dropTest([0, Number.MIN_VALUE, -1, -2]).classification.q01, -Infinity);

  // 4. Unsnapped retention ratio r(s) equals (d1 - s) / (d0 - s) and differs from d1 / d0;
  //    aliasing metadata states CN z = 6 and EE z = 3/2
  const iron100 = M.analyzePreset("iron", 100);
  assert.equal(iron100.curveStepRatio, (472 - 100) / (990 - 100));
  assert.notEqual(iron100.curveStepRatio, 472 / 990);
  const iron100Snap = M.buildSnapshot("iron", 100);
  assert.equal(iron100Snap.current_shift_series.curve_step_ratio, (472 - 100) / (990 - 100));
  const aliasingPreset = M.getPreset("aliasing");
  assert.ok(aliasingPreset.title.en.includes("CN (z = 6)"));
  assert.ok(!aliasingPreset.title.en.includes("z = 7"));
  assert.ok(aliasingPreset.title.en.includes("EE (z = 3/2)"));
  assert.ok(aliasingPreset.summary.en.includes("z = 6"));
  assert.ok(aliasingPreset.summary.en.includes("z = 3/2"));
});

test("SVG callout geometry: zero marker overlap and exact residual sign direction across responsive widths in EN and ZH", () => {
  function rectCircleDistance(rx1, rx2, ry1, ry2, cx, cy) {
    const nx = Math.max(rx1, Math.min(cx, rx2));
    const ny = Math.max(ry1, Math.min(cy, ry2));
    return Math.hypot(cx - nx, cy - ny);
  }

  function runLocaleWidthSweep(isZh) {
    function makeElement(id, extra = {}) {
      const listeners = new Map();
      const attrs = new Map();
      const styles = new Map();
      const rows = [];
      return {
        id,
        hidden: id === "lab" || id === "lab-actions" || id === "data-details",
        disabled: false,
        value: "0",
        min: "0",
        max: "1",
        step: "0.05",
        href: "",
        lang: "",
        textContent: "",
        innerHTML: "",
        className: "",
        dataset: {},
        classList: {add() {}, remove() {}, toggle() {}, contains: () => false},
        style: {setProperty: (k, v) => styles.set(k, v), getPropertyValue: k => styles.get(k) || ""},
        setAttribute: (k, v) => attrs.set(k, String(v)),
        getAttribute: k => attrs.get(k) ?? null,
        hasAttribute: k => attrs.has(k),
        closest: () => null,
        getBoundingClientRect: () => plotRect,
        addEventListener: (type, fn) => {
          if (!listeners.has(type)) listeners.set(type, []);
          listeners.get(type).push(fn);
        },
        dispatch: (type, event = {}) => {
          const evt = {preventDefault() {}, ...event};
          for (const fn of listeners.get(type) || []) fn(evt);
        },
        replaceChildren: () => { rows.length = 0; },
        insertRow: () => {
          const cells = [];
          const row = {cells, insertCell: () => { const c = {textContent: ""}; cells.push(c); return c; }};
          rows.push(row);
          return row;
        },
        focus() {},
        select() {},
        click() {},
        ...extra
      };
    }

    let plotRect = {width: 400, height: 302};
    const resizeCallbacks = [];
    const winListeners = new Map();
    const ids = [
      "plot", "shift-slider", "snap-btn", "reset-shift-btn", "language", "feedback",
      "manual-link", "shift-readout", "verdict-3", "verdict-3-detail", "verdict-4",
      "verdict-4-detail", "trajectory-diagnostic", "s-star-val", "r-star-val", "k-scale-val", "rescaled-triple-val",
      "preset-summary", "key-aux", "key-gap", "plot-caption", "profile-rows",
      "iron-unrounded-note", "drop-table-note", "reset-all", "copy-link", "export-json",
      "lab", "lab-actions", "data-details"
    ];
    const byId = new Map(ids.map(id => [id, makeElement(id)]));
    const presetBtns = M.PRESET_ORDER.map(p => makeElement("btn-" + p, {dataset: {preset: p}}));
    const pageUrlObj = new URL(
      isZh
        ? "https://ephemeral6.github.io/OpenSciLang/zh/cooling-identifiability.html#c1/slab-surface/snap"
        : "https://ephemeral6.github.io/OpenSciLang/cooling-identifiability.html#c1/slab-surface/snap"
    );

    const sandbox = {
      URL,
      scrollY: 0,
      scrollTo: () => {},
      localStorage: {getItem: () => null, setItem: () => {}},
      sessionStorage: {getItem: () => null, setItem: () => {}, removeItem: () => {}},
      location: {
        get href() { return pageUrlObj.href; },
        get hash() { return pageUrlObj.hash; },
        set hash(v) { pageUrlObj.hash = v; },
        replace: () => {}
      },
      history: {replaceState: (_, __, h) => { pageUrlObj.hash = h; }},
      navigator: {language: isZh ? "zh-CN" : "en-US", clipboard: {writeText: async () => {}}},
      ResizeObserver: class {
        constructor(cb) { resizeCallbacks.push(cb); }
        observe() {}
      },
      setTimeout: () => 0,
      document: {
        documentElement: {lang: isZh ? "zh-CN" : "en"},
        getElementById: id => byId.get(id) || null,
        querySelector: () => null,
        querySelectorAll: sel => sel === "#preset-grid button[data-preset]" ? presetBtns : [],
        createElement: tag => makeElement(tag)
      }
    };
    sandbox.window = sandbox;
    sandbox.addEventListener = (type, fn) => {
      if (!winListeners.has(type)) winListeners.set(type, []);
      winListeners.get(type).push(fn);
    };

    vm.runInNewContext(read("web/shared/lang.js"), sandbox);
    vm.runInNewContext(read("web/experiments/cooling-identifiability-model.js"), sandbox);
    vm.runInNewContext(read("web/experiments/cooling-identifiability.js"), sandbox);

    const widths = [245, 262, 268, 320, 390, 400, 407, 410, 440, 560];
    const scenarios = [
      {hash: "#c1/slab-surface/snap", requireCallout: true, sign: +1},
      {hash: "#c1/convection/snap", requireCallout: true, sign: +1},
      {hash: "#c1/iron/snap", requireCallout: false, sign: +1},
      {hash: "#c1/convection/0", requireCallout: true, sign: -1, expectDetachedAtNarrow: true},
      {hash: "#c1/reservoir/3.99", requireCallout: true, sign: -1}
    ];

    for (const sc of scenarios) {
      pageUrlObj.hash = sc.hash;
      for (const fn of winListeners.get("hashchange")) fn();
      for (const w of widths) {
        plotRect = {width: w, height: w < 400 ? 236 : 302};
        for (const cb of resizeCallbacks) cb();
        const svg = byId.get("plot").innerHTML;
        const vbMatch = /^0 0 (\d+) (\d+)$/.exec(byId.get("plot").getAttribute("viewBox"));
        assert.ok(vbMatch, `missing viewBox for ${sc.hash} at width=${w}`);
        const vbW = Number(vbMatch[1]);
        const vbH = Number(vbMatch[2]);

        const obsDots = [...svg.matchAll(/<circle class="obs-dot" cx="([^"]+)" cy="([^"]+)" r="([^"]+)"/g)]
          .map(m => ({cx: Number(m[1]), cy: Number(m[2]), r: Number(m[3])}));
        assert.ok(obsDots.length >= 4);
        const obs4Y = obsDots[3].cy;
        const predMatch = /<circle class="pred-dot" cx="([^"]+)" cy="([^"]+)"/.exec(svg);
        assert.ok(predMatch, `missing pred-dot for ${sc.hash} at width=${w}`);
        const predY = Number(predMatch[2]);
        if (sc.sign > 0) {
          assert.ok(predY <= obs4Y, `${sc.hash} w=${w}: positive residual must have predY (${predY}) <= obsY (${obs4Y})`);
        } else {
          assert.ok(predY >= obs4Y, `${sc.hash} w=${w}: negative residual must have predY (${predY}) >= obsY (${obs4Y})`);
        }

        const bgMatch = /<rect class="gap-callout-bg" x="([^"]+)" y="([^"]+)" width="([^"]+)" height="([^"]+)"/.exec(svg);
        if (sc.requireCallout) {
          assert.ok(bgMatch, `expected gap callout for ${sc.hash} (${isZh ? "ZH" : "EN"}) at width=${w}`);
        }
        if (!bgMatch) continue;
        const bx = Number(bgMatch[1]);
        const by = Number(bgMatch[2]);
        const bw = Number(bgMatch[3]);
        const bh = Number(bgMatch[4]);
        assert.ok(bx >= 0 && bx + bw <= vbW, `callout X out of bounds at w=${w}: [${bx}, ${bx + bw}]`);
        assert.ok(by >= 0 && by + bh <= vbH, `callout Y out of bounds at w=${w}: [${by}, ${by + bh}]`);

        // Diamond marker MUST strictly preserve the true sign direction relative to obsY (never flip to opposite side)
        const diaMatch = /<polygon class="gap-callout-diamond" points="([^"]+)"/.exec(svg);
        assert.ok(diaMatch, `missing gap-callout-diamond for ${sc.hash} at width=${w}`);
        const diaYs = diaMatch[1].trim().split(/\s+/).map(p => Number(p.split(",")[1]));
        const diamondY = (Math.min(...diaYs) + Math.max(...diaYs)) / 2;
        if (sc.sign > 0) {
          assert.ok(
            diamondY <= obs4Y + 1e-6,
            `${sc.hash} (${isZh ? "ZH" : "EN"}) w=${w}: positive residual diamondY (${diamondY}) flipped below obsY (${obs4Y})`
          );
        } else {
          assert.ok(
            diamondY >= obs4Y - 1e-6,
            `${sc.hash} (${isZh ? "ZH" : "EN"}) w=${w}: negative residual diamondY (${diamondY}) flipped above obsY (${obs4Y})`
          );
        }
        if (sc.expectDetachedAtNarrow && w === 262) {
          assert.ok(svg.includes('data-detached="true"'), `${sc.hash} at w=262 must detach pill rather than flip diamond`);
          assert.ok(svg.includes("↓ Δd₃ = −4.746"), `${sc.hash} at w=262 must include downward directional arrow`);
        }

        for (const dot of obsDots) {
          const dist = rectCircleDistance(bx, bx + bw, by, by + bh, dot.cx, dot.cy);
          assert.ok(
            dist > dot.r + 2,
            `${sc.hash} (${isZh ? "ZH" : "EN"}) w=${w}: callout [${bx},${bx + bw}]x[${by},${by + bh}] hits obs-dot (${dot.cx},${dot.cy},r=${dot.r}), dist=${dist.toFixed(2)}`
          );
        }

        const auxDots = [...svg.matchAll(/<rect class="aux-dot" x="([^"]+)" y="([^"]+)" width="([^"]+)" height="([^"]+)"/g)]
          .map(m => ({cx: Number(m[1]) + Number(m[3]) / 2, cy: Number(m[2]) + Number(m[4]) / 2, r: 6}));
        for (const dot of auxDots) {
          const dist = rectCircleDistance(bx, bx + bw, by, by + bh, dot.cx, dot.cy);
          assert.ok(
            dist > dot.r + 2,
            `${sc.hash} (${isZh ? "ZH" : "EN"}) w=${w}: callout hits aux-dot (${dot.cx},${dot.cy}), dist=${dist.toFixed(2)}`
          );
        }
      }
    }
  }

  runLocaleWidthSweep(false);
  runLocaleWidthSweep(true);
});

test("bilingual footer navigation preserves replay, shift precision, WCAG slider contrast, and R11 mutation killers", () => {
  // 1. Bilingual controller regression: distinct shift readouts across fourth-residual zero crossings
  function runCrossingCheck(isZh) {
    function makeEl(id, extra = {}) {
      const listeners = new Map();
      const attrs = new Map();
      const styles = new Map();
      const rows = [];
      return {
        id,
        hidden: id === "lab" || id === "lab-actions" || id === "data-details",
        disabled: false,
        value: "0",
        min: "0",
        max: "1",
        step: "0.05",
        href: "",
        lang: "",
        textContent: "",
        innerHTML: "",
        className: "",
        dataset: {},
        classList: {add() {}, remove() {}, toggle() {}, contains: () => false},
        style: {setProperty: (k, v) => styles.set(k, v), getPropertyValue: k => styles.get(k) || ""},
        setAttribute: (k, v) => attrs.set(k, String(v)),
        getAttribute: k => attrs.get(k) ?? null,
        hasAttribute: k => attrs.has(k),
        closest: () => null,
        getBoundingClientRect: () => ({width: 520, height: 302}),
        children: [],
        append(child) { this.children.push(child); },
        addEventListener: (type, fn) => {
          if (!listeners.has(type)) listeners.set(type, []);
          listeners.get(type).push(fn);
        },
        dispatch: (type, event = {}) => {
          const evt = {defaultPrevented: false, preventDefault() { this.defaultPrevented = true; }, ...event};
          for (const fn of listeners.get(type) || []) fn(evt);
          return evt;
        },
        replaceChildren: () => { rows.length = 0; },
        insertRow: () => {
          const cells = [];
          const row = {cells, insertCell: () => { const c = {textContent: ""}; cells.push(c); return c; }};
          rows.push(row);
          return row;
        },
        _rows: rows,
        focus() {},
        select() {},
        click() {},
        ...extra
      };
    }

    const ids = [
      "plot", "shift-slider", "snap-btn", "reset-shift-btn", "language", "feedback",
      "manual-link", "shift-readout", "verdict-3", "verdict-3-detail", "verdict-4",
      "verdict-4-detail", "trajectory-diagnostic", "s-star-val", "r-star-val", "k-scale-val", "rescaled-triple-val",
      "preset-summary", "key-aux", "key-gap", "plot-caption", "profile-rows",
      "iron-unrounded-note", "drop-table-note", "reset-all", "copy-link", "export-json",
      "lab", "lab-actions", "data-details"
    ];
    const byId = new Map(ids.map(id => [id, makeEl(id)]));
    const presetBtns = M.PRESET_ORDER.map(p => makeEl("btn-" + p, {dataset: {preset: p}}));
    const winListeners = new Map();
    const pageUrlObj = new URL(
      isZh
        ? "https://ephemeral6.github.io/OpenSciLang/zh/cooling-identifiability.html#c1/iron/215.993"
        : "https://ephemeral6.github.io/OpenSciLang/cooling-identifiability.html#c1/iron/215.993"
    );

    // Let the real lang.js build its footer, then exercise the generated anchor.
    const footer = makeEl("footer", {querySelectorAll: () => []});
    const topLinks = () => footer.children.flatMap(row => row.children).filter(a => a.href === "#top");
    let focused = null;
    const brand = makeEl("brand", {cloneNode: () => makeEl("copy"), focus() { focused = this; }});
    const sandbox = {
      URL,
      scrollY: 0,
      scrollTo: ({top}) => { sandbox.scrollY = top; },
      localStorage: {getItem: () => null, setItem: () => {}},
      sessionStorage: {getItem: () => null, setItem: () => {}, removeItem: () => {}},
      location: {
        get href() { return pageUrlObj.href; },
        get hash() { return pageUrlObj.hash; },
        set hash(v) { pageUrlObj.hash = v; },
        replace: () => {}
      },
      history: {replaceState: (_, __, h) => { pageUrlObj.hash = h; }},
      navigator: {language: isZh ? "zh-CN" : "en-US", clipboard: {writeText: async () => {}}},
      ResizeObserver: class { observe() {} },
      setTimeout: () => 0,
      document: {
        documentElement: {lang: isZh ? "zh-CN" : "en"},
        getElementById: id => byId.get(id) || null,
        querySelector: sel => sel === ".masthead .brand" ? brand : null,
        querySelectorAll: sel => {
          if (sel === "body:not(.home-page) footer") return [footer];
          if (sel === 'footer a[href="#top"]') return topLinks();
          return sel === "#preset-grid button[data-preset]" ? presetBtns : [];
        },
        createElement: tag => makeEl(tag)
      }
    };
    sandbox.window = sandbox;
    sandbox.addEventListener = (type, fn) => {
      if (!winListeners.has(type)) winListeners.set(type, []);
      winListeners.get(type).push(fn);
    };

    vm.runInNewContext(read("web/shared/lang.js"), sandbox);
    vm.runInNewContext(read("web/experiments/cooling-identifiability-model.js"), sandbox);
    vm.runInNewContext(read("web/experiments/cooling-identifiability.js"), sandbox);

    function gotoHash(hash) {
      pageUrlObj.hash = hash;
      for (const fn of winListeners.get("hashchange")) fn();
      return readView();
    }

    function readView() {
      return {
        readout: byId.get("shift-readout").textContent,
        caption: byId.get("plot-caption").textContent,
        aria: byId.get("plot").getAttribute("aria-label"),
        res3: byId.get("profile-rows")._rows[3]?.cells[5]?.textContent || ""
      };
    }

    const [top] = topLinks();
    assert.ok(top, "missing shared Back to top link");
    for (const [hash, detail] of [["#c1/iron/snap", 0], ["#c1/iron/215.9930734003707", 1]]) {
      const before = gotoHash(hash);
      sandbox.scrollY = 900;
      focused = top;
      const click = top.dispatch("click", {button: 0, detail}); // Enter or primary click
      if (!click.defaultPrevented) gotoHash(top.href);
      assert.deepEqual(readView(), before);
      assert.equal(pageUrlObj.hash, hash);
      assert.equal(sandbox.scrollY, 0);
      assert.equal(focused, brand);
    }
    for (const options of [{ctrlKey: true}, {metaKey: true}, {altKey: true}, {shiftKey: true}, {button: 1}]) {
      sandbox.scrollY = 900;
      focused = top;
      assert.equal(top.dispatch("click", {button: 0, ...options}).defaultPrevented, false);
      assert.equal(sandbox.scrollY, 900);
      assert.equal(focused, top);
    }

    const ironNeg = gotoHash("#c1/iron/215.993");
    const ironPos = gotoHash("#c1/iron/215.9931");
    assert.equal(ironNeg.readout, "s = 215.993 K");
    assert.equal(ironPos.readout, "s = 215.9931 K");
    assert.notEqual(ironNeg.readout, ironPos.readout);
    assert.ok(ironNeg.caption.includes("s = 215.993 K") && !ironNeg.caption.includes("215.9931"));
    assert.ok(ironPos.caption.includes("s = 215.9931 K"));
    assert.ok(ironPos.aria.includes("s = 215.9931 K"));
    assert.ok(ironNeg.res3.startsWith("−"), `expected negative d3 residual at 215.993, got ${ironNeg.res3}`);
    assert.ok(ironPos.res3.startsWith("+"), `expected positive d3 residual at 215.9931, got ${ironPos.res3}`);
    const nearZero = gotoHash("#c1/iron/215.9930734003707");
    assert.equal(nearZero.readout, "s = 215.9930734003707 K");
    assert.ok(nearZero.caption.includes("s = 215.9930734003707 K"));
    assert.equal(nearZero.res3, "+1.66e−14");

    const convUnit = isZh ? "份" : "units";
    const convNeg = gotoHash("#c1/convection/4.797");
    const convPos = gotoHash("#c1/convection/4.7971");
    assert.equal(convNeg.readout, "s = 4.797 " + convUnit);
    assert.equal(convPos.readout, "s = 4.7971 " + convUnit);
    assert.notEqual(convNeg.readout, convPos.readout);
    assert.ok(convPos.caption.includes("s = 4.7971 " + convUnit));
    assert.ok(convPos.aria.includes("s = 4.7971 " + convUnit));
    assert.ok(convNeg.res3.startsWith("−"), `expected negative d3 residual at 4.797, got ${convNeg.res3}`);
    assert.ok(convPos.res3.startsWith("+"), `expected positive d3 residual at 4.7971, got ${convPos.res3}`);

    // Chinese aliasing controller note preserves r = −1/2 amplification factor
    if (isZh) {
      gotoHash("#c1/aliasing/0");
      assert.ok(byId.get("iron-unrounded-note").textContent.includes("r = −1/2"));
    }
  }
  runCrossingCheck(false);
  runCrossingCheck(true);

  // 2. WCAG 2.2 >= 3.0:1 non-text contrast on slider track against .cooling-lab surface
  function relLuminance(hex) {
    const clean = hex.replace("#", "");
    const rgb = [0, 2, 4].map(i => {
      const c = parseInt(clean.slice(i, i + 2), 16) / 255;
      return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
    });
    return 0.2126 * rgb[0] + 0.7152 * rgb[1] + 0.0722 * rgb[2];
  }
  function contrastRatio(hexA, hexB) {
    const l1 = relLuminance(hexA);
    const l2 = relLuminance(hexB);
    return (Math.max(l1, l2) + 0.05) / (Math.min(l1, l2) + 0.05);
  }
  const css = read("web/experiments/cooling-identifiability.css");
  const labBgMatch = /\.cooling-lab\s*\{[^}]*background\s*:\s*(#[0-9a-fA-F]{6})/.exec(css);
  const trackMatch = /#shift-slider\s*\{[^}]*linear-gradient\([^;]*,\s*(#[0-9a-fA-F]{6})\s+var\(--pos/.exec(css);
  assert.ok(labBgMatch, "Missing .cooling-lab hex background");
  assert.ok(trackMatch, "Missing #shift-slider unfilled track hex color");
  const trackContrast = contrastRatio(trackMatch[1], labBgMatch[1]);
  assert.ok(
    trackContrast >= 3.0,
    `Slider track ${trackMatch[1]} vs ${labBgMatch[1]} contrast ${trackContrast.toFixed(2)}:1 is below WCAG 2.2 3.0:1`
  );

  // 3. CSS visibility and mobile-layout mutation killers (chart SVG never hidden, no fixed 900px mobile width)
  assert.match(css, /#plot\s*\{[^}]*display\s*:\s*block/);
  assert.ok(!/#plot\s*\{[^}]*display\s*:\s*none/i.test(css), "#plot must never be hidden by CSS");
  assert.ok(!/\.chart-panel\s*\{[^}]*display\s*:\s*none/i.test(css), ".chart-panel must never be hidden by CSS");
  assert.ok(!/min-width\s*:\s*(?:[5-9]\d{2}|\d{4,})px/i.test(css), "CSS must not force a wide fixed mobile min-width");

  // 4. Preset mechanism metadata, convection closed-form solution, reservoir conclusion, and Chinese aliasing factor
  assert.equal(M.getPreset("minimal").mechanism, "dual-witness");
  assert.equal(M.getPreset("iron").mechanism, "radiative-convective-ode");
  assert.equal(M.getPreset("convection").mechanism, "natural-convection-power-law");
  assert.equal(M.getPreset("reservoir").mechanism, "finite-capacity-reservoir");
  assert.equal(M.getPreset("slab-surface").mechanism, "plane-wall-conduction-bi2");
  assert.equal(M.getPreset("aliasing").mechanism, "oscillatory-aliasing");

  const conv = M.getPreset("convection");
  assert.ok(conv.summary.en.includes("d(t) = (1/6 + t/6)^(−4)"), "missing EN convection closed-form solution");
  assert.ok(conv.summary.en.includes("d^(5/4)"), "missing EN convection d^(5/4) law");
  assert.ok(conv.summary.zh.includes("d(t) = (1/6 + t/6)^(−4)"), "missing ZH convection closed-form solution");
  assert.ok(conv.summary.zh.includes("d^(5/4)"), "missing ZH convection d^(5/4) law");

  const res = M.getPreset("reservoir");
  assert.ok(res.summary.en.includes("exact Geometric decay toward equilibrium offset s* = 4"));
  assert.ok(res.summary.zh.includes("严格等比") && res.summary.zh.includes("s* = 4"));

  const alias = M.getPreset("aliasing");
  assert.ok(alias.summary.zh.includes("r = −1/2"), "missing ZH aliasing factor r = −1/2");
  assert.ok(alias.shortLabel.zh.includes("r=−1/2"), "missing ZH aliasing shortLabel r=−1/2");

  const htmlEn = read("cooling-identifiability.html");
  const htmlZh = read("zh/cooling-identifiability.html");
  assert.ok(htmlEn.includes("s* = 4 is the true new equilibrium offset; drops are Geometric"));
  assert.ok(htmlZh.includes("s* = 4 即真实新平衡偏移，四点相邻温降精确等比"));
  assert.ok(htmlEn.includes("d^(5/4)") && htmlZh.includes("d^(5/4)"));
  assert.ok(htmlZh.includes("r=−1/2"));
});
