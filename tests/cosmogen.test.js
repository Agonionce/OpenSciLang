"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

const CG = require("../web/experiments/cosmogen-model.js");
const read = file => fs.readFileSync(path.join(__dirname, "..", file), "utf8");
const approx = (actual, expected, tol, label) => {
  assert.ok(
    Math.abs(actual - expected) <= tol,
    `${label || "value"}: expected ${expected} ± ${tol}, got ${actual}`
  );
};

// Independent raw denominator f(a; D) for all 20 Table 2 models (shared across residual & off-fit checks).
function rawF(rank, a, D) {
  const x = Math.log(a);
  switch (rank) {
    case 1: return D ** 3 * a ** 3 - x;
    case 2: return D * a ** a - a;
    case 3: return D * a ** (a ** D) - a;
    case 4: return D ** 2 * a ** 2 - x;
    case 5: return D * a - Math.log(D * a);
    case 6: return D * a ** D - x;
    case 7: return D ** 3 * a ** (a + 2) - x;
    case 8: return D * x - a;
    case 9: return D * Math.log(D * a) - a;
    case 10: return D ** 3 * a - x;
    case 11: return a ** D - Math.log(a ** D);
    case 12: return (D ** 2) ** a;
    case 13: return D ** a * Math.log(D * a) - a;
    case 14: return D * a ** D - Math.log(D * a);
    case 15: return D * a ** (D * D) - x;
    case 16: return D ** 2 * a - x;
    case 17: return (D ** 3) ** a;
    case 18: return D ** 2 * a ** a - x;
    case 19: return D ** 3 * a - Math.log(D * a);
    case 20: return D * (a ** a - D ** 2 * a);
    default: throw new Error("Unexpected rank " + rank);
  }
}

// Independently verified 50-digit-Decimal Table 2 fitted reference values: [rank, w0, q0, R(0.5), wInf, minimaxGap]
const REF_ALL_20 = [
  [1,  -0.818236305228343, -0.424197906755414,  0.547502833988913,  0,                   0.360325658894491],
  [2,  -2 / 3,             -0.244000000000000,  0.613815448052666,  Infinity,            1 / 3],
  [3,  -2 / 3,             -0.246000000000000,  0.582365952670823,  Infinity,            1 / 3],
  [4,  -0.904652435836142, -0.502807225124363,  0.695398359413876, -1 / 3,               0.240217105929660],
  [5,  -1.147369497105261, -0.778743304523814,  0.727222025896691, -2 / 3,               0],
  [6,  -1.290976628056933, -0.971713355984903,  0.590296549139611, -0.781787941977575,   0.150150317187],
  [7,  -0.674339726226091, -0.249528605700300,  0.633301500030077,  Infinity,            0.354210231258],
  [8,  -0.711117381072111, -0.274406827987529,  1.687955550034584, -2 / 3,               0.120108552964830],
  [9,  -0.869101141990420, -0.476435133026236,  1.149023255365599, -2 / 3,               0.097022717271],
  [10, -0.768263166320933, -0.350467325117273,  1.405947757076630, -2 / 3,               0.120108552964830],
  [11, -1.000000000000000, -0.572500000000000,  0.896138806822205, -0.748302590778189,   0],
  [12, -1.015350567286627, -0.613331897029787,  0.977237220955811, -Infinity,            0],
  [13, -0.935649328497931, -0.565236760494895,  0.909338929006168, -2 / 3,               0.146705676143],
  [14, -0.372211671441721,  0.074562059542113,  1.990213561148945, -0.394828112408955,   0],
  [15, -1.160185481017627, -0.791286440372619,  0.696379717733070, -0.764018071871954,   0.155279304035],
  [16, -0.815561197383654, -0.371019358805743,  1.235151209014627, -2 / 3,               0.120108552964830],
  [17, -1.013815510557964, -0.581234242010069,  0.979489985408699, -Infinity,            0],
  [18, -0.910379694494473, -0.464092096469646,  0.823795310745281,  Infinity,            0.148341351187],
  [19, -0.754901403866137, -0.309631755646432,  1.407549404089272, -2 / 3,               0],
  [20, -2 / 3,             -0.210000000000000, -4.012909501412286,  Infinity,            1 / 3]
];

// Independent verbatim Table 2 metadata (arXiv:2509.15453v2, p. 7):
// [rank, expr, score, chi2, complexity, log10D, h, omegaM, s8]
const REF_TABLE2_META = [
  [1,  "A / (D³a³ − ln a)",      637.17, 627.17, 10, -0.130, 0.754, 0.247, 0.767],
  [2,  "A / (D·a^a − a)",        638.99, 629.99,  9,  0.088, 0.741, 0.256, 0.772],
  [3,  "A / (D·a^(a^D) − a)",    640.87, 629.87, 11,  0.099, 0.744, 0.254, 0.771],
  [4,  "A / (D²a² − ln a)",      642.03, 632.03, 10, -0.117, 0.730, 0.261, 0.770],
  [5,  "A / (Da − ln(Da))",      644.25, 634.25, 10, -0.351, 0.737, 0.257, 0.769],
  [6,  "A / (D·a^D − ln a)",     645.09, 635.09, 10, -0.184, 0.765, 0.240, 0.768],
  [7,  "A / (D³·a^(a+2) − ln a)",645.50, 633.50, 12, -0.102, 0.734, 0.259, 0.769],
  [8,  "−A / (a − ln(a^D))",     645.65, 636.65,  9, -0.875, 0.711, 0.274, 0.770],
  [9,  "A / (D·ln(Da) − a)",     646.91, 636.91, 10, -0.330, 0.746, 0.251, 0.769],
  [10, "A / (D³a − ln a)",       647.15, 638.16,  9,  0.172, 0.730, 0.262, 0.774],
  [11, "A / (a^D − ln(a^D))",    647.38, 637.38, 10, -0.122, 0.696, 0.285, 0.775],
  [12, "A / (D²)^a",             647.46, 641.46,  6, -0.010, 0.720, 0.269, 0.775],
  [13, "A / (D^a·ln(Da) − a)",   647.84, 635.84, 12, -0.306, 0.763, 0.241, 0.768],
  [14, "A / (D·a^D − ln(Da))",   648.88, 636.88, 12,  0.259, 0.769, 0.238, 0.767],
  [15, "A / (D·(a^D)^D − ln a)", 649.14, 637.14, 12, -0.075, 0.736, 0.258, 0.772],
  [16, "A / (D²a − ln a)",       649.77, 640.78,  9,  0.175, 0.692, 0.288, 0.773],
  [17, "A / (D³)^a",             649.97, 643.97,  6, -0.006, 0.693, 0.289, 0.781],
  [18, "A / (D²·a^a − ln a)",    650.19, 639.19, 11,  0.068, 0.683, 0.294, 0.774],
  [19, "A / (D³a − ln(Da))",     650.75, 639.75, 11,  0.150, 0.696, 0.285, 0.772],
  [20, "−A / (D·(D²a − a^a))",   657.09, 644.09, 13,  0.053, 0.690, 0.290, 0.776]
];

test("all 20 Table 2 models match fitted metadata, w0, q0, R(0.5), w_inf, minimax gaps, and past/future derivatives", () => {
  assert.equal(CG.MODELS.length, 20);
  for (const [rank, expr, score, chi2, complexity, log10D, h, omegaM, s8] of REF_TABLE2_META) {
    const m = CG.getModel(rank);
    assert.equal(m.expr, expr, `rank-${rank} expression`);
    assert.equal(m.score, score, `rank-${rank} score`);
    assert.equal(m.chi2, chi2, `rank-${rank} chi2`);
    assert.equal(m.complexity, complexity, `rank-${rank} complexity`);
    assert.equal(m.log10D, log10D, `rank-${rank} log10D`);
    assert.equal(m.h, h, `rank-${rank} h`);
    assert.equal(m.omegaM, omegaM, `rank-${rank} omegaM`);
    assert.equal(m.s8, s8, `rank-${rank} S_8`);
  }

  for (const [rank, w0Ref, q0Ref, r05Ref, wInfRef, gapRef] of REF_ALL_20) {
    const s = CG.summarize(rank);
    assert.equal(s.id, "rank-" + rank);
    approx(s.w0, w0Ref, 1e-9, `rank-${rank} w0`);
    approx(s.q0, q0Ref, 1e-9, `rank-${rank} q0`);
    approx(s.r05, r05Ref, 1e-9, `rank-${rank} R(0.5)`);
    if (Number.isFinite(wInfRef)) {
      approx(s.wInf, wInfRef, 1e-9, `rank-${rank} w_inf`);
    } else {
      assert.equal(s.wInf, wInfRef, `rank-${rank} signed infinite w_inf`);
    }
    approx(s.minimaxGap, gapRef, 1e-9, `rank-${rank} minimax gap`);
    // Table 2 printed score discrepancy: only Ranks 10 and 16 differ by -0.01.
    const expectedDiff = (rank === 10 || rank === 16) ? -0.01 : 0;
    assert.equal(s.scoreDiff, expectedDiff, `rank-${rank} score arithmetic`);
    // Finite-difference checks on continuity equation w(a) = -1 - (a/3) d ln R / da
    // at BOTH past (a = 0.75) and future (a = 1.80, safely away from Rank 20's pole at 1.5538).
    for (const a of [0.75, 1.80]) {
      const eps = 1e-6;
      const rP = CG.rOfA(rank, a + eps);
      const rM = CG.rOfA(rank, a - eps);
      const r0 = CG.rOfA(rank, a);
      const wFD = -1 - (a / (3 * r0)) * ((rP - rM) / (2 * eps));
      approx(CG.wOfA(rank, a), wFD, 1e-8, `rank-${rank} analytic vs FD w(${a})`);
    }
  }
});

test("Rank 1 flagship: f_min, D_crit double pole, tiny-D regression, and sampleCurve a=1 protection", () => {
  const r1 = CG.summarize("rank-1");
  approx(r1.aMin, 0.9353186233, 1e-7, "Rank 1 a_min");
  approx(r1.fMin, 0.4002013675, 1e-7, "Rank 1 f_min");
  assert.equal(r1.poles.all.length, 0);
  approx(r1.dCrit, Math.pow(3 * Math.E, -1 / 3), 1e-15, "Rank 1 D_crit");

  // Double future pole at exact critical preset D_crit = (3e)^(-1/3).
  const critPoles = CG.findPoles(1, r1.dCrit, {exactCritical: true});
  assert.equal(critPoles.past.length, 0);
  assert.equal(critPoles.future.length, 1);
  assert.equal(critPoles.future[0].multiplicity, 2);
  approx(critPoles.future[0].a, Math.exp(1 / 3), 1e-12, "Rank 1 double pole a = e^(1/3)");

  // Sub-critical tiny D = 9e-5 must NOT invent a past pole or reject normalization f(1) = 7.29e-13.
  const tiny = CG.findPoles(1, 9e-5);
  assert.equal(tiny.degenerate, false);
  assert.deepEqual(tiny.past, []);
  assert.deepEqual(tiny.present, []);
  assert.equal(tiny.future.length, 2);
  assert.ok(tiny.future[0].x > 0 && tiny.future[0].a > 1, "Smaller root must remain strictly future");
  approx(tiny.future[0].x, 7.29e-13, 1e-16, "Rank 1 D=9e-5 tiny positive x1");
  approx(tiny.future[1].a, 24006.65881892849, 1e-6, "Rank 1 D=9e-5 larger future pole");
  assert.equal(CG.rOfA(1, 1, 9e-5), 1);

  // Rank 1 at log10D = -1.5 has a pole at a ≈ 1.0000316 (< 1 + 1e-4); sampleCurve MUST NOT exclude a = 1.0!
  const sc = CG.sampleCurve(1, -1.5);
  assert.equal(sc.degenerate, false);
  const segWithOne = sc.segments.find(seg => seg[0].a <= 1 && seg[seg.length - 1].a >= 1);
  assert.ok(segWithOne, "a = 1.0 must remain inside a sampled segment for Rank 1 at log10D = -1.5");
  const ptOne = segWithOne.find(pt => pt.a === 1);
  assert.ok(ptOne, "Exact point a = 1.0 must be present in curve samples");
  assert.equal(ptOne.R, 1);
});

test("exact 16-digit critical presets (Ranks 7, 14 crit-lo/crit-hi, 18, and all models) & +-1e-6 sides", () => {
  assert.equal(CG.D_CRIT_RANK7, 0.47982916248426993);
  assert.equal(CG.D_CRIT_RANK14_LO, 0.5109144629637754);
  assert.equal(CG.D_CRIT_RANK14_HI, 2.93017792011624);
  assert.equal(CG.D_CRIT_RANK18, 0.4714001885846219);

  const m14 = CG.getModel("rank-14");
  assert.equal(m14.criticalPoints.length, 2);
  assert.deepEqual(m14.criticalPoints.map(cp => cp.token), ["crit-lo", "crit-hi"]);
  assert.equal(m14.criticalPoints[0].d, 0.5109144629637754);
  assert.equal(m14.criticalPoints[1].d, 2.93017792011624);

  for (const m of CG.MODELS) {
    for (const cp of m.criticalPoints) {
      // Lossless hash round-trip at every exposed critical preset (requires explicit exactCritical: true).
      const hash = CG.formatHash(m.id, "w", cp.log10D, undefined, {exactCritical: true, criticalToken: cp.token});
      assert.equal(hash, `#g1/${m.id}/w/${cp.token}`);
      // Ordinary numeric formatHash without exactCritical never silently promotes to /crit.
      const numHash = CG.formatHash(m.id, "w", cp.log10D);
      assert.equal(numHash, `#g1/${m.id}/w/${cp.log10D === 0 ? 0 : cp.log10D}`);
      const parsed = CG.parseHash(hash);
      assert.equal(parsed.valid, true);
      assert.equal(parsed.exactCritical, true);
      assert.equal(parsed.log10D, cp.log10D);
      const pAt = CG.findPoles(m.id, Math.pow(10, parsed.log10D), {
        exactCritical: parsed.exactCritical,
        criticalToken: parsed.criticalToken,
        log10D: parsed.log10D
      });
      const pMinus = CG.findPoles(m.id, cp.d - 1e-6);
      const pPlus = CG.findPoles(m.id, cp.d + 1e-6);
      if (m.rank === 13) {
        // Rank 13 transitions from 0 poles (D <= 1) to 1 simple future pole (D > 1).
        assert.equal(pAt.all.length, 0, "Rank 13 at D=1");
        assert.equal(pMinus.all.length, 0, "Rank 13 below D=1");
        assert.equal(pPlus.all.length, 1, "Rank 13 above D=1");
      } else {
        assert.equal(pAt.all.length, 1, `${m.id} ${cp.token} must produce single double pole`);
        assert.equal(pAt.all[0].multiplicity, 2, `${m.id} ${cp.token} multiplicity === 2`);
        assert.equal(pAt.all[0].side, cp.side, `${m.id} ${cp.token} pole side`);
        const counts = [pMinus.all.length, pPlus.all.length].sort((a, b) => a - b);
        assert.deepEqual(counts, [0, 2], `${m.id} ${cp.token} ±1e-6 must yield 0 vs 2 poles`);
      }
    }
  }
});

test("numerical stability: wOfA(3, 3, 10), findPoles(3, 1e-5), close-pole sampleCurve, and endpoint sweep", () => {
  // Rank 3 log-space ratio avoids Infinity / Infinity = NaN.
  const w3 = CG.wOfA(3, 3, 10);
  assert.ok(Number.isFinite(w3), "wOfA(3, 3, 10) must be finite");
  approx(w3, 235921.856779, 1e-5, "wOfA(3, 3, 10)");
  assert.equal(CG.rOfA(3, 3, 10), 0);

  // Rank 3 dynamic bracket at tiny D = 1e-5 succeeds without bisection error.
  const p3 = CG.findPoles(3, 1e-5);
  assert.equal(p3.degenerate, false);
  assert.equal(p3.past.length, 1);
  assert.equal(p3.future.length, 1);
  assert.ok(p3.past[0].x < -1000 && Number.isFinite(p3.past[0].x));
  assert.ok(p3.future[0].x > 1000 && Number.isFinite(p3.future[0].x));
  // Verify g(x) = (exp(D*x) - 1)*x + ln(D) vanishes at both roots.
  const lnD = Math.log(1e-5);
  approx(Math.expm1(1e-5 * p3.past[0].x) * p3.past[0].x + lnD, 0, 1e-11, "Rank 3 D=1e-5 past root residual");
  approx(Math.expm1(1e-5 * p3.future[0].x) * p3.future[0].x + lnD, 0, 1e-11, "Rank 3 D=1e-5 future root residual");

  // Closely spaced poles (gap ≈ 1.59e-5 < 2e-4) preserve the middle segment in sampleCurve.
  const sc7 = CG.sampleCurve(7, Math.log10(0.479829162436287));
  assert.equal(sc7.inWindowPoles.length, 2);
  assert.equal(sc7.segments.length, 3, "Middle segment between close roots must not collapse");

  // Full codec endpoint sweep across all 20 models produces zero NaNs.
  for (const l10 of [CG.LOG10_D_MIN, -1.5, 1.0, CG.LOG10_D_MAX]) {
    for (let r = 1; r <= 20; r++) {
      const sc = CG.sampleCurve(r, l10);
      for (const seg of sc.segments) {
        for (const pt of seg) {
          assert.ok(!Number.isNaN(pt.w) && !Number.isNaN(pt.R), `No NaN at rank-${r}, log10D=${l10}, a=${pt.a}`);
        }
      }
    }
  }
});

test("Rank 14 decelerates today & pastIntervals at log10D=0.5; Rank 20 has past pole and negative density", () => {
  const r14 = CG.summarize("rank-14");
  approx(r14.w0, -0.3722116714, 1e-7, "Rank 14 w0");
  approx(r14.q0, 0.0745620595, 1e-7, "Rank 14 q0 > 0");
  assert.ok(r14.q0 > 0 && r14.w0 < -1 / 3);
  assert.equal(r14.checks.F1, true);
  assert.equal(r14.checks.F2, false);

  // Rank 14 at log10D = 0.5 has two past poles and negative density ONLY between them!
  const r14Custom = CG.summarize("rank-14", 0.5);
  assert.equal(r14Custom.poles.past.length, 2);
  approx(r14Custom.poles.past[0].a, 0.357268, 1e-5, "Rank 14 log10D=0.5 pole 1");
  approx(r14Custom.poles.past[1].a, 0.606922, 1e-5, "Rank 14 log10D=0.5 pole 2");
  assert.equal(r14Custom.pastIntervals.length, 3);
  assert.equal(r14Custom.pastIntervals[0].negative, false);
  approx(r14Custom.pastIntervals[0].R, 1.743424, 1e-4, "Rank 14 R(0.1) > 0");
  assert.equal(r14Custom.pastIntervals[1].negative, true);
  approx(r14Custom.pastIntervals[1].R, -19.167985, 1e-4, "Rank 14 R(0.5) < 0");
  assert.equal(r14Custom.pastIntervals[2].negative, false);

  const r20 = CG.summarize("rank-20");
  assert.equal(r20.poles.past.length, 1);
  assert.equal(r20.poles.future.length, 1);
  approx(r20.poles.past[0].a, 0.5682110667, 1e-7, "Rank 20 past pole a_-");
  approx(1 / r20.poles.past[0].a - 1, 0.7599094, 1e-5, "Rank 20 past pole z");
  approx(r20.poles.future[0].a, 1.5538155526, 1e-7, "Rank 20 future pole a_+");
  approx(r20.r05, -4.0129095014, 1e-6, "Rank 20 negative density R(0.5)");
  assert.equal(r20.checks.F1, false);

  const sampled = CG.sampleCurve("rank-20");
  assert.equal(sampled.degenerate, false);
  assert.equal(sampled.inWindowPoles.length, 2);
  assert.equal(sampled.segments.length, 3);
});

test("Ranks 12 & 17 Big Rip quadrature and closely spaced / large-scale pole resolution", () => {
  approx(CG.bigRipTimeGyr("rank-12"), 51.452702847, 1e-4, "Rank 12 Big Rip Gyr");
  approx(CG.bigRipTimeGyr("rank-17"), 55.754415520, 1e-4, "Rank 17 Big Rip Gyr");
  assert.equal(CG.bigRipTimeGyr("rank-12", 1.0), null);
  assert.equal(CG.bigRipTimeGyr("rank-12", 1.05), null);
  assert.equal(CG.bigRipTimeGyr("rank-1"), null);

  const p7 = CG.findPoles(7, 0.479829162436287);
  assert.equal(p7.past.length, 0);
  assert.equal(p7.future.length, 2);
  approx(p7.future[0].a, 1.3131255983, 1e-7, "Rank 7 near-critical root 1");
  approx(p7.future[1].a, 1.3131414549, 1e-7, "Rank 7 near-critical root 2");

  const p18 = CG.findPoles(18, 0.471400188537482);
  assert.equal(p18.past.length, 0);
  assert.equal(p18.future.length, 2);
  approx(p18.future[0].a, 1.5591230526, 1e-7, "Rank 18 near-critical root 1");
  approx(p18.future[1].a, 1.5591439806, 1e-7, "Rank 18 near-critical root 2");

  const p15 = CG.findPoles(15, 0.05);
  assert.equal(p15.future.length, 2);
  approx(p15.future[1].log10a, 1984.345160, 1e-4, "Rank 15 large future root log10(a)");

  assert.equal(CG.findPoles(8, 2.5).all.length, 0);
  assert.equal(CG.findPoles(8, 3.0).future.length, 2);
  assert.equal(CG.findPoles(9, 2.0).past.length, 1);
  assert.equal(CG.findPoles(9, 2.0).future.length, 1);
  assert.equal(CG.findPoles(13, 1.5).future.length, 1);
  assert.equal(CG.findPoles(13, 2.0).past.length, 1);
  assert.equal(CG.findPoles(14, 0.4).future.length, 2);
  assert.equal(CG.findPoles(14, 3.2).past.length, 2);
  assert.equal(CG.findPoles(19, 0.5).future.length, 2);
});

test("exact equivalence classes {8,10,16}, {2,20}, {12,17} yield 16 distinct families", () => {
  const probeA = [0.2, 0.5, 0.85, 1.0, 1.4, 2.2];
  const k1 = 2.5;
  for (const a of probeA) {
    const r8 = CG.rOfA(8, a, 1 / k1);
    const r10 = CG.rOfA(10, a, Math.cbrt(k1));
    const r16 = CG.rOfA(16, a, Math.sqrt(k1));
    approx(r8, r10, 1e-12, `E1 R(${a}) 8 vs 10`);
    approx(r8, r16, 1e-12, `E1 R(${a}) 8 vs 16`);
    approx(CG.wOfA(8, a, 1 / k1), CG.wOfA(16, a, Math.sqrt(k1)), 1e-12, `E1 w(${a})`);
  }
  const k2 = 0.64;
  for (const a of probeA) {
    approx(CG.rOfA(2, a, 1 / k2), CG.rOfA(20, a, Math.sqrt(k2)), 1e-12, `E2 R(${a})`);
    approx(CG.wOfA(2, a, 1 / k2), CG.wOfA(20, a, Math.sqrt(k2)), 1e-12, `E2 w(${a})`);
  }
  const beta = -0.06;
  for (const a of probeA) {
    approx(CG.rOfA(12, a, Math.exp(beta / 2)), CG.rOfA(17, a, Math.exp(beta / 3)), 1e-12, `E3 R(${a})`);
    approx(CG.wOfA(12, a, Math.exp(beta / 2)), CG.wOfA(17, a, Math.exp(beta / 3)), 1e-12, `E3 w(${a})`);
  }
  assert.equal(CG.cascade().distinctFamilies, 16);

  // Direct assertions on E1/E2/E3 equivalence-class parameter-mapping metadata.
  assert.deepEqual(Object.keys(CG.EQUIVALENCE_CLASSES), ["E1", "E2", "E3"]);
  assert.deepEqual(CG.EQUIVALENCE_CLASSES.E1, {
    id: "E1",
    ranks: [8, 10, 16],
    canonical: "k·a − ln a",
    mapping: {8: "k = 1/D", 10: "k = D³", 16: "k = D²"}
  });
  assert.deepEqual(CG.EQUIVALENCE_CLASSES.E2, {
    id: "E2",
    ranks: [2, 20],
    canonical: "a^a − k·a",
    mapping: {2: "k = 1/D", 20: "k = D²"}
  });
  assert.deepEqual(CG.EQUIVALENCE_CLASSES.E3, {
    id: "E3",
    ranks: [12, 17],
    canonical: "exp(β·(a − 1))",
    mapping: {12: "β = 2 ln D", 17: "β = 3 ln D"}
  });
  for (const [cid, cls] of Object.entries(CG.EQUIVALENCE_CLASSES)) {
    for (const r of cls.ranks) {
      assert.equal(CG.getModel(r).equivClass, cid, `rank-${r} belongs to ${cid}`);
    }
  }
});

test("exact boundary semantics: Rank 11 F3 at log10(2), exponential family D===1 consistency, and lossless Rank 2 near-critical hashes", () => {
  // 1. Lossless Rank 2 near-critical hashes: -5e-13 (2 poles), 0 (degenerate), +5e-13 (0 poles).
  const r2NegHash = CG.formatHash("rank-2", "rho", -5e-13);
  const r2ZeroHash = CG.formatHash("rank-2", "rho", 0);
  const r2PosHash = CG.formatHash("rank-2", "rho", 5e-13);
  assert.equal(new Set([r2NegHash, r2ZeroHash, r2PosHash]).size, 3, "Three Rank 2 states must produce 3 distinct hashes");
  assert.equal(r2NegHash, "#g1/rank-2/rho/-5e-13");
  assert.equal(r2ZeroHash, "#g1/rank-2/rho/0");
  assert.equal(CG.formatHash("rank-2", "rho", 0, undefined, {exactCritical: true}), "#g1/rank-2/rho/crit");
  assert.equal(r2PosHash, "#g1/rank-2/rho/5e-13");

  for (const [hash, expectedLog10D, expectedPast, expectedPresent, expectedFuture, expectedDeg] of [
    [r2NegHash, -5e-13, 1, 0, 1, false],
    [r2ZeroHash, 0, 0, 1, 0, true],
    [r2PosHash, 5e-13, 0, 0, 0, false]
  ]) {
    const parsed = CG.parseHash(hash);
    assert.equal(parsed.valid, true);
    assert.equal(parsed.log10D, expectedLog10D, `Exact log10D round-trip for ${hash}`);
    const p = CG.findPoles("rank-2", Math.pow(10, parsed.log10D));
    assert.equal(p.degenerate, expectedDeg, `degenerate for ${hash}`);
    assert.equal(p.past.length, expectedPast, `past poles for ${hash}`);
    assert.equal(p.present.length, expectedPresent, `present poles for ${hash}`);
    assert.equal(p.future.length, expectedFuture, `future poles for ${hash}`);
  }
  // Exact equality only: -0.130 + 1e-13 must NOT snap to "fit".
  assert.notEqual(CG.formatHash("rank-1", "w", -0.130 + 1e-13), "#g1/rank-1/w/fit");
  assert.equal(CG.summarize("rank-1", -0.130 + 1e-13).atTable2Fit, false);

  // 2. Exact analytic Rank 11 F3 boundary at log10(2) (D === 2 => w_inf === -1/3, F3/F4/F5 === false).
  const r11At = CG.summarize(11, Math.log10(2));
  assert.equal(r11At.D, 2);
  assert.equal(r11At.wInf, -1 / 3);
  assert.equal(r11At.finiteAccelFuture, false);
  assert.equal(r11At.checks.F1, true);
  assert.equal(r11At.checks.F2, true);
  assert.equal(r11At.checks.F3, false);
  assert.equal(r11At.checks.F4, false);
  assert.equal(r11At.checks.F5, false);

  const r11Below = CG.summarize(11, Math.log10(2) - 1e-12);
  assert.ok(r11Below.D < 2);
  assert.equal(r11Below.finiteAccelFuture, true);
  assert.equal(r11Below.checks.F3, true);
  assert.equal(r11Below.checks.F4, true);
  assert.equal(r11Below.checks.F5, true);

  const r11Above = CG.summarize(11, Math.log10(2) + 1e-12);
  assert.ok(r11Above.D > 2);
  assert.equal(r11Above.finiteAccelFuture, false);
  assert.equal(r11Above.checks.F3, false);
  assert.equal(r11Above.checks.F4, false);
  assert.equal(r11Above.checks.F5, false);

  // 3. Exponential family (Ranks 12 & 17): exact D === 1 consistency for asymptote, Big Rip, and cascade.
  for (const rank of [12, 17]) {
    const sNeg = CG.summarize(rank, -1e-16);
    assert.ok(sNeg.D < 1);
    assert.equal(sNeg.wInf, -Infinity);
    assert.equal(sNeg.finiteAccelFuture, false);
    assert.equal(sNeg.checks.F3, false);
    assert.equal(sNeg.checks.F5, false);
    assert.ok(Number.isFinite(sNeg.bigRipGyr) && sNeg.bigRipGyr > 0, `Rank ${rank} at -1e-16 has finite Big Rip`);

    const sOne = CG.summarize(rank, 0);
    assert.equal(sOne.D, 1);
    assert.equal(sOne.wInf, -1);
    assert.equal(sOne.finiteAccelFuture, true);
    assert.equal(sOne.bigRipGyr, null);
    assert.equal(sOne.checks.F3, true);
    assert.equal(sOne.checks.F5, true);

    const sPos = CG.summarize(rank, 1e-16);
    assert.ok(sPos.D > 1);
    assert.equal(sPos.wInf, Infinity);
    assert.equal(sPos.finiteAccelFuture, false);
    assert.equal(sPos.bigRipGyr, null);
    assert.equal(sPos.checks.F3, false);
    assert.equal(sPos.checks.F5, false);
  }
});

test("exact 5-stage background cascade 20 -> 19 -> 18 -> 10 -> 3 -> 2 [Ranks 5 & 11]", () => {
  const c = CG.cascade();
  assert.deepEqual(c.stages.map(s => [s.id, s.count]), [
    ["F0", 20],
    ["F1", 19],
    ["F2", 18],
    ["F3", 10],
    ["F4", 3],
    ["F5", 2]
  ]);
  assert.deepEqual(c.stages[1].droppedRanks, [20]);
  assert.deepEqual(c.stages[2].droppedRanks, [14]);
  assert.deepEqual(c.stages[3].survivorRanks, [5, 6, 8, 9, 10, 11, 13, 15, 16, 19]);
  assert.deepEqual(c.stages[4].survivorRanks, [5, 11, 19]);
  assert.deepEqual(c.stages[5].survivorRanks, [5, 11]);
  assert.equal(CG.getModel(5).cs2PoleNote, "a = 1/D");
  assert.equal(CG.getModel(11).cs2PoleNote, "a = 1");
});

test("strict input guards, degenerate normalization guards, and browser UMD parity", () => {
  for (const bad of ["", "rank-0", "rank-21", "constructor", "__proto__", null, undefined, 0, 21, 1.5, NaN]) {
    assert.throws(() => CG.getModel(bad), RangeError);
  }
  for (const badA of [0, -1, NaN, Infinity, "1"]) {
    assert.throws(() => CG.evalModel("rank-1", badA), RangeError);
  }
  for (const badD of [0, -0.5, NaN, Infinity, "0.5"]) {
    assert.throws(() => CG.evalModel("rank-1", 1, badD), RangeError);
  }
  for (const rank of [2, 3, 20]) {
    assert.throws(() => CG.evalModel(rank, 0.5, 1), RangeError);
    assert.equal(CG.findPoles(rank, 1).degenerate, true);
    assert.equal(CG.sampleCurve(rank, 0).degenerate, true);
  }
  for (const rank of [9, 13]) {
    // Ordinary binary64 D_DEG_LOG is slightly above transcendental e^Omega, so it must NOT collapse to degenerate.
    assert.equal(CG.findPoles(rank, CG.D_DEG_LOG).degenerate, false);
    // Explicit degenerate preset option reserves degenerate_normalization: true for exact D*ln(D) = 1.
    assert.throws(() => CG.evalModel(rank, 0.5, CG.D_DEG_LOG, {exactDegenerate: true}), RangeError);
    assert.equal(CG.findPoles(rank, CG.D_DEG_LOG, {exactDegenerate: true}).degenerate, true);
  }
  assert.throws(() => CG.q0Of(NaN, 0.3), RangeError);
  assert.throws(() => CG.q0Of(-1, 1.2), RangeError);
  assert.throws(() => CG.formatHash("rank-1", "invalid", 0), RangeError);
  assert.throws(() => CG.formatHash("rank-1", "cascade", 0, "F9"), RangeError);
  assert.throws(() => CG.sampleCurve("rank-1", 0, {aMin: 2, aMax: 1}), RangeError);

  const win = {};
  vm.runInNewContext(read("web/experiments/cosmogen-model.js"), {window: win});
  for (const rank of [1, 5, 12, 14, 20]) {
    assert.deepEqual(
      JSON.parse(JSON.stringify(win.CosmoGen.summarize(rank))),
      JSON.parse(JSON.stringify(CG.summarize(rank)))
    );
  }
});

test("lossless hash codec, stage preservation, unrounded JSON snapshot, and EN/ZH site parity", () => {
  assert.equal(CG.formatHash("rank-1", "w", -0.130), "#g1/rank-1/w/fit");
  assert.equal(CG.formatHash("rank-20", "rho", 0.053), "#g1/rank-20/rho/fit");
  assert.equal(CG.formatHash("rank-1", "w", -0.1304), "#g1/rank-1/w/-0.1304");
  assert.equal(CG.formatHash("rank-14", "cascade", 0.259, "F2"), "#g1/rank-14/cascade/fit/F2");
  assert.equal(CG.formatHash("rank-1", "w", CG.getModel("rank-1").log10DCrit, undefined, {exactCritical: true}), "#g1/rank-1/w/crit");
  assert.equal(CG.formatHash("rank-14", "w", CG.getModel("rank-14").criticalPoints[0].log10D, undefined, {exactCritical: true, criticalToken: "crit-lo"}), "#g1/rank-14/w/crit-lo");
  assert.equal(CG.formatHash("rank-14", "w", CG.getModel("rank-14").criticalPoints[1].log10D, undefined, {exactCritical: true, criticalToken: "crit-hi"}), "#g1/rank-14/w/crit-hi");
  assert.equal(CG.formatHash("rank-1", "w", CG.getModel("rank-1").log10DCrit), `#g1/rank-1/w/${CG.getModel("rank-1").log10DCrit}`);
  assert.equal(CG.formatHash("rank-14", "w", CG.getModel("rank-14").log10DCrit), `#g1/rank-14/w/${CG.getModel("rank-14").log10DCrit}`);

  // Numeric backward compatibility & full-precision lossless round-trip.
  const parsedNumeric = CG.parseHash("#g1/rank-14/cascade/0.259/F3");
  assert.equal(parsedNumeric.valid, true);
  assert.equal(parsedNumeric.id, "rank-14");
  assert.equal(parsedNumeric.view, "cascade");
  assert.equal(parsedNumeric.log10D, 0.259);
  assert.equal(parsedNumeric.stageId, "F3");

  const fullPrec = -0.30380524554097144;
  const parsedFull = CG.parseHash(`#g1/rank-1/w/${fullPrec}`);
  assert.equal(parsedFull.valid, true);
  assert.equal(parsedFull.log10D, fullPrec);

  for (const invalid of ["", "#g1/rank-21/w/0", "#g1/rank-1/bad/0", "#g1/rank-1/w/99", "#g1/rank-5/w/crit", "#g1/rank-1/w/crit-lo", "#g1/rank-1/cascade/fit/F9", "#other"]) {
    const parsed = CG.parseHash(invalid);
    assert.equal(parsed.valid, false, `Should reject ${invalid}`);
    assert.equal(parsed.id, "rank-1");
    assert.equal(parsed.view, "w");
    assert.equal(parsed.stageId, "F5");
  }

  // Unrounded JSON snapshot preserves full double precision, EVERY metric field, poles.present, and nonfinite values.
  const cachedCasc = CG.cascade();
  const s14 = CG.summarize("rank-14");
  const snap = CG.snapshot("rank-14", "cascade", 0.259, "en", "F2", cachedCasc);
  const back = JSON.parse(JSON.stringify(snap));
  assert.deepEqual(back.selection, {
    id: "rank-14", rank: 14, view: "cascade", stageId: "F2", paramToken: "fit",
    log10D: 0.259, D: s14.D, dIsSymbolicApprox: false, atTable2Fit: true, atCriticalPoint: null
  });
  assert.equal(back.experiment, "https://ephemeral6.github.io/OpenSciLang/cosmogen.html?lang=en#g1/rank-14/cascade/fit/F2");
  for (const [k, v] of [
    ["expr", s14.expr], ["score", s14.score], ["chi2_min", s14.chi2], ["complexity", s14.complexity],
    ["score_minus_chi2_plus_complexity", s14.scoreDiff], ["h", s14.h], ["omega_m", s14.omegaM], ["s8", s14.s8],
    ["w0", s14.w0], ["q0", s14.q0], ["r_at_0_5", s14.r05], ["w_inf", s14.wInf],
    ["minimax_w_gap", s14.minimaxGap], ["minimax_exact", s14.minimaxExact],
    ["a_min", s14.aMin], ["f_min", s14.fMin], ["d_crit", s14.dCrit], ["log10_d_crit", s14.log10DCrit],
    ["d_crit_low", s14.dCritLow], ["log10_d_crit_low", s14.log10DCritLow],
    ["big_rip_gyr", null], ["equivalence_class", null], ["degenerate_normalization", false]
  ]) {
    assert.equal(back.metrics[k], v, `snapshot metrics.${k}`);
  }
  assert.notEqual(back.metrics.r_at_0_5, back.metrics.q0);
  assert.deepEqual(back.metrics.poles, {past: [], present: [], future: [], double_poles: []});
  assert.ok(String(back.metrics.q0).length > 10, "Snapshot q0 must remain unrounded IEEE-754 float");
  assert.equal(back.metrics.critical_points.length, 2);
  assert.deepEqual(back.table2_cascade.stages.map(s => s.count), [20, 19, 18, 10, 3, 2]);
  assert.equal("cascade_summary" in back, false);
  assert.equal(back.all_models.length, 20);
  assert.deepEqual(back.all_models.map(r => r.rank), Array.from({length: 20}, (_, i) => i + 1));

  // Rank 2 at D=1 exports poles.present & double_poles clearly.
  const r2CritSnap = JSON.parse(JSON.stringify(CG.snapshot("rank-2", "rho", 0, "en", "F5", cachedCasc)));
  assert.equal(r2CritSnap.metrics.degenerate_normalization, true);
  assert.equal(r2CritSnap.metrics.poles.present.length, 1);
  assert.equal(r2CritSnap.metrics.poles.present[0].a, 1);
  assert.equal(r2CritSnap.metrics.poles.present[0].multiplicity, 2);
  assert.equal(r2CritSnap.metrics.poles.double_poles.length, 1);
  assert.equal(r2CritSnap.metrics.present_poles.length, 1);

  // Rank 20 at binary64 log10(2)/4 lies slightly above exact (1/4)log10(2), so R(0.5) is finite
  // +1.81475382662082e17 (106-bit double-double), while w_inf serializes as non-null "+Infinity".
  const r20PoleHalf = JSON.parse(JSON.stringify(CG.snapshot("rank-20", "rho", Math.log10(2) / 4, "en", "F5", cachedCasc)));
  assert.equal(typeof r20PoleHalf.metrics.r_at_0_5, "number");
  approx(r20PoleHalf.metrics.r_at_0_5 / 1.8147538266208198e17, 1, 1e-12, "Rank 20 log10(2)/4 R(0.5)");
  assert.equal(r20PoleHalf.metrics.w_inf, "+Infinity");

  const zhSnap = CG.snapshot("rank-12", "rho", -0.010, "zh", "F5", cachedCasc);
  assert.equal(zhSnap.experiment, "https://ephemeral6.github.io/OpenSciLang/zh/cosmogen.html#g1/rank-12/rho/fit");
  assert.equal(zhSnap.metrics.w_inf, "-Infinity");
  approx(zhSnap.metrics.big_rip_gyr, 51.452703, 1e-4, "Snapshot Big Rip Gyr");

  // EN/ZH HTML parity, unique DOM IDs, JS target checks, research link fix, and ZH copy parity.
  const js = read("web/experiments/cosmogen.js");
  const jsIds = [...js.matchAll(/\$\("([^"]+)"\)/g)].map(m => m[1]);
  for (const [file, isZh] of [["cosmogen.html", false], ["zh/cosmogen.html", true]]) {
    const html = read(file);
    const ids = [...html.matchAll(/\bid="([^"]+)"/g)].map(m => m[1]);
    assert.equal(new Set(ids).size, ids.length, "Unique HTML ids in " + file);
    for (const id of jsIds) {
      assert.ok(ids.includes(id), `Missing DOM id #${id} in ${file}`);
    }
    assert.ok(
      html.includes("conjectures.html?collection=cosmogen&amp;view=records"),
      `Conjectures query link missing in ${file}`
    );
    assert.ok(!html.includes("conjectures.html#cosmogen"), `Old broken hash link remains in ${file}`);
    assert.ok(html.includes("51.5 Gyr") && html.includes("55.8 Gyr"), `Both Big Rip times must appear in ${file}`);
    const scripts = [...html.matchAll(/<script defer src="\.{1,2}\/([^"]+)"/g)].map(m => m[1]);
    assert.deepEqual(scripts, [
      "web/shared/lang.js",
      "web/experiments/cosmogen-model.js",
      "web/experiments/cosmogen.js"
    ]);
    if (isZh) {
      assert.ok(!html.includes("data-zh"), "No leftover data-zh in zh/cosmogen.html");
      assert.match(html, /[\u4e00-\u9fff]/);
      assert.ok(html.includes("第 10、15 名") && html.includes("第 6、16 名"), "ZH notes must include Rank 6 and Rank 15 thresholds");
    }
  }
  for (const file of ["index.html", "zh/index.html", "feed.xml", "zh/feed.xml", "sitemap.xml"]) {
    assert.ok(read(file).includes("cosmogen.html"), "Missing cosmogen.html in " + file);
  }
});

// Minimal realistic DOM harness to boot and interact with the real web/experiments/cosmogen.js controller.
function createSimulatedLab(initialHash = "", lang = "en", initialPlotWidth = 560) {
  let plotWidth = initialPlotWidth;
  const byId = new Map(), createdDownloads = [], windowListeners = new Map(), resizeObservers = [];
  let activeElement = null;

  function makeClassList(el) {
    const set = new Set();
    return {
      add(...cls) { cls.forEach(c => { if (c) set.add(c); }); el._className = [...set].join(" "); },
      remove(...cls) { cls.forEach(c => set.delete(c)); el._className = [...set].join(" "); },
      toggle(c, force) {
        const next = force === undefined ? !set.has(c) : Boolean(force);
        if (next) set.add(c); else set.delete(c);
        el._className = [...set].join(" ");
        return next;
      },
      contains(c) { return set.has(c); },
      _syncFromString(str) { set.clear(); String(str || "").split(/\s+/).filter(Boolean).forEach(c => set.add(c)); }
    };
  }

  function createEl(tag, opts = {}) {
    const attrs = new Map(), listeners = new Map(), styleProps = new Map();
    const el = {
      tagName: tag.toUpperCase(), id: opts.id || "", type: opts.type || "", value: opts.value || "",
      href: opts.href || "", min: opts.min || "", max: opts.max || "", step: opts.step || "",
      hidden: Boolean(opts.hidden), disabled: Boolean(opts.disabled), title: "", download: "",
      dataset: {...(opts.dataset || {})}, children: [], parentNode: null,
      _textContent: "", _innerHTML: "", _className: "",
      style: { setProperty(k, v) { styleProps.set(k, v); }, getPropertyValue(k) { return styleProps.get(k) || ""; } },
      get textContent() { return this._textContent; },
      set textContent(v) { this._textContent = String(v); },
      get className() { return this._className; },
      set className(v) { this._className = String(v); this.classList._syncFromString(v); },
      get innerHTML() { return this._innerHTML; },
      set innerHTML(v) {
        this._innerHTML = String(v);
        this.children = [];
        for (const m of this._innerHTML.matchAll(/data-stage="(F[0-5])"/g)) {
          const bar = createEl("rect", {dataset: {stage: m[1]}});
          bar.setAttribute("data-stage", m[1]);
          bar.parentNode = this;
          this.children.push(bar);
        }
      },
      setAttribute(k, v) {
        attrs.set(k, String(v));
        if (k.startsWith("data-")) this.dataset[k.slice(5).replace(/-([a-z])/g, (_, c) => c.toUpperCase())] = String(v);
      },
      getAttribute(k) { return attrs.has(k) ? attrs.get(k) : null; },
      removeAttribute(k) { attrs.delete(k); },
      addEventListener(ev, fn) { (listeners.get(ev) || listeners.set(ev, []).get(ev)).push(fn); },
      dispatchEvent(ev) {
        const type = typeof ev === "string" ? ev : ev.type;
        const evt = typeof ev === "string" ? {type, target: this, preventDefault() {}} : {target: this, preventDefault() {}, ...ev};
        for (const fn of listeners.get(type) || []) fn(evt);
      },
      focus() { activeElement = this; },
      select() {},
      click() {
        if (this.disabled) return;
        if (this.tagName === "A" && this.download) { createdDownloads.push({download: this.download, href: this.href}); return; }
        this.dispatchEvent("click");
      },
      append(...nodes) {
        for (const n of nodes) {
          if (n && typeof n === "object" && n.tagName) { n.parentNode = this; this.children.push(n); }
          else if (n && typeof n === "object" && "textContent" in n) this._textContent += n.textContent;
        }
      },
      replaceChildren(...nodes) {
        for (const old of this.children) { if (old === activeElement) activeElement = null; old.parentNode = null; }
        this.children = [];
        this.append(...nodes);
      },
      insertCell() { const td = createEl("td"); td.parentNode = this; this.children.push(td); return td; },
      getBoundingClientRect() { return {width: plotWidth, height: plotWidth < 380 ? 236 : 292}; },
      closest(sel) {
        for (let cur = this; cur; cur = cur.parentNode) if (sel === "button" && cur.tagName === "BUTTON") return cur;
        return null;
      },
      querySelector(sel) { return this.querySelectorAll(sel)[0] || null; },
      querySelectorAll(sel) {
        const out = [];
        const walk = node => {
          for (const ch of node.children || []) {
            if ((sel === "[data-stage]" && ch.getAttribute("data-stage") !== null) ||
                (sel === "[data-stage-chip]" && ch.dataset.stageChip !== undefined) ||
                (sel.startsWith(".") && ch.classList.contains(sel.slice(1))) ||
                (sel.startsWith("[data-stage-chip=") && ch.dataset.stageChip === sel.slice(18, -2)) ||
                (sel === "button" && ch.tagName === "BUTTON")) out.push(ch);
            walk(ch);
          }
        };
        walk(this);
        return out;
      }
    };
    el.classList = makeClassList(el);
    if (el.id) byId.set(el.id, el);
    return el;
  }

  const viewButtons = ["w", "rho", "cascade"].map(v => createEl("button", {dataset: {view: v}}));
  const presetButtons = ["rank-1", "rank-14", "rank-20", "rank-12", "rank-5"].map(p => createEl("button", {dataset: {preset: p}}));
  for (const id of [
    "lab", "plot", "model", "log10d", "d-readout", "scope-pill", "d-hint",
    "reset-fit", "snap-crit", "snap-crit-hi", "reset-all", "copy-state", "save-json",
    "m-w0", "m-q0", "m-winf", "m-extra", "m-extra-label", "diag-box",
    "summary-line", "cascade-detail", "chart-key", "model-rows", "feedback", "manual", "language"
  ]) {
    createEl(id === "plot" ? "svg" : id === "model" ? "select" : id === "log10d" ? "input" : "div", {id});
  }
  byId.get("lab").hidden = true;
  byId.get("snap-crit-hi").hidden = true;

  const blobStore = new Map(), clipboardWrites = [], locationObj = {hash: initialHash};
  let blobSeq = 0;
  const doc = {
    get activeElement() { return activeElement; },
    getElementById: id => byId.get(id) || null,
    querySelectorAll: sel => (sel === "[data-view]" ? viewButtons : sel === "[data-preset]" ? presetButtons : []),
    createElement: tag => createEl(tag),
    createTextNode: text => ({textContent: String(text)})
  };
  const sandbox = {
    window: null, document: doc, location: locationObj,
    history: {replaceState(_s, _t, url) { locationObj.hash = String(url); }},
    navigator: {clipboard: {async writeText(text) { clipboardWrites.push(String(text)); }}},
    Blob: class FakeBlob { constructor(parts) { this.text = parts.join(""); } },
    URL: {createObjectURL(b) { const u = "blob:mock/" + (++blobSeq); blobStore.set(u, b.text); return u; }, revokeObjectURL() {}},
    setTimeout: () => 1,
    ResizeObserver: class MockResizeObserver {
      constructor(cb) { this.cb = cb; this.observed = []; resizeObservers.push(this); }
      observe(target) { this.observed.push(target); }
      disconnect() {}
    },
    addEventListener(ev, fn) { (windowListeners.get(ev) || windowListeners.set(ev, []).get(ev)).push(fn); },
    console
  };
  sandbox.window = sandbox;
  sandbox.OSL = {lang, t: (en, zh) => (lang === "zh" ? zh : en), pageURL: (p, tgt) => (tgt === "zh" ? "./zh/" + p : "../" + p)};
  vm.runInNewContext(read("web/experiments/cosmogen-model.js"), sandbox);
  let cascadeCalls = 0;
  const origCascade = sandbox.CosmoGen.cascade;
  sandbox.CosmoGen = Object.freeze({...sandbox.CosmoGen, cascade(...a) { cascadeCalls++; return origCascade(...a); }});
  vm.runInNewContext(read("web/experiments/cosmogen.js"), sandbox);

  return {
    byId, doc, viewButtons, presetButtons, location: locationObj, createdDownloads, clipboardWrites, blobStore, resizeObservers,
    setPlotWidth(w) { plotWidth = w; },
    triggerResize(nextWidth) {
      if (nextWidth !== undefined) plotWidth = nextWidth;
      for (const ro of resizeObservers) ro.cb(ro.observed.map(target => ({target, contentRect: {width: plotWidth}})), ro);
    },
    getCascadeCalls: () => cascadeCalls,
    dispatchHash(nextHash) { locationObj.hash = nextHash; for (const fn of windowListeners.get("hashchange") || []) fn(); }
  };
}

test("simulated-DOM controller: boot, Snap to D_crit (incl. Rank 14 dual bounds), w vs R chart, focus retention, custom-D diagnostics, and JSON export", () => {
  const lab = createSimulatedLab("", "en");
  const $ = id => lab.byId.get(id);

  // 1. Controller booted cleanly and aligned slider bounds with codec.
  assert.equal($("lab").hidden, false);
  assert.equal($("model").value, "rank-1");
  assert.equal($("scope-pill").textContent, "Table 2 fit");
  assert.equal($("log10d").min, String(CG.LOG10_D_MIN));
  assert.equal($("log10d").max, String(CG.LOG10_D_MAX));
  assert.ok($("plot").innerHTML.includes("Equation of state w(a)"));
  assert.ok($("plot").innerHTML.includes('<polyline class="curve"'));

  // 2. Snap to D_crit on Rank 1 sets lossless #g1/rank-1/w/crit and reports double future pole.
  $("snap-crit").click();
  assert.equal(lab.location.hash, "#g1/rank-1/w/crit");
  assert.equal($("scope-pill").textContent, "Critical D_crit");
  assert.match($("diag-box").textContent, /Double future pole tangency/);

  // 3. Never label -0.1304 as "Table 2 fit" when atTable2Fit === false.
  lab.dispatchHash("#g1/rank-1/w/-0.1304");
  assert.equal($("scope-pill").textContent, "Custom D");
  assert.ok($("d-readout").textContent.includes("−0.1304"), "Readout should not round -0.1304 to -0.130");

  // 4. Custom-D explanations: Rank 1 at log10D = 0.5 (w0 = -0.0105 > -1/3, NEVER < -1/3!).
  lab.dispatchHash("#g1/rank-1/w/0.5");
  const r1Diag = $("diag-box").textContent;
  assert.match(r1Diag, /w₀ = −0\.0105 > −1\/3/);
  assert.ok(!r1Diag.includes("< −1/3"), "Must NEVER claim -0.0105 < -1/3");

  // 5. Custom-D explanations: Rank 14 at log10D = 0.5 (negative ONLY between 0.357268 and 0.606922, positive at R(0.1) = +1.743!).
  lab.dispatchHash("#g1/rank-14/w/0.5");
  const r14Diag = $("diag-box").textContent;
  assert.match(r14Diag, /0\.357268/);
  assert.match(r14Diag, /0\.606922/);
  assert.match(r14Diag, /between the two poles/);
  assert.match(r14Diag, /\+1\.743 > 0/);
  assert.ok(!r14Diag.includes("negative for a < a₋"), "Must NEVER claim negative below first pole");

  // 6. Both Rank 14 critical presets (crit-lo & crit-hi) are exposed and produce exact double poles.
  assert.equal($("snap-crit-hi").hidden, false);
  $("snap-crit").click();
  assert.equal(lab.location.hash, "#g1/rank-14/w/crit-lo");
  assert.match($("diag-box").textContent, /Double future pole tangency/);
  assert.match($("diag-box").textContent, /D_crit,lo/);

  $("snap-crit-hi").click();
  assert.equal(lab.location.hash, "#g1/rank-14/w/crit-hi");
  assert.match($("diag-box").textContent, /Double past pole tangency/);
  assert.match($("diag-box").textContent, /D_crit,hi/);

  // 7. Custom-D explanations: Rank 11 at log10D = 0.5 separates Table 2 fit F1-F5 from custom-D F3 failure.
  lab.dispatchHash("#g1/rank-11/w/0.5");
  const r11Diag = $("diag-box").textContent;
  assert.match(r11Diag, /Custom D fails F3/);
  assert.match(r11Diag, /\+0\.0541 > −1\/3/);
  assert.equal($("diag-box").classList.contains("safe"), false);

  // 8. w vs R chart switch on Rank 20 renders negative zone and 3 curve polylines in R(a) mode.
  lab.dispatchHash("#g1/rank-20/rho/fit");
  const rhoSvg = $("plot").innerHTML;
  assert.ok(rhoSvg.includes("Normalized density R(a)"));
  assert.ok(rhoSvg.includes('class="neg-zone"'));
  assert.equal([...rhoSvg.matchAll(/<polyline class="curve"/g)].length, 3);

  // 9. Cascade view updates buttons IN PLACE so keyboard focus is NEVER lost on stage click!
  const cascadeBtn = lab.viewButtons.find(b => b.dataset.view === "cascade");
  cascadeBtn.click();
  assert.equal($("cascade-detail").hidden, false);
  const f2Btn = $("cascade-detail").querySelector('[data-stage-chip="F2"]');
  assert.ok(f2Btn, "Stage button F2 must exist");
  f2Btn.focus();
  assert.equal(lab.doc.activeElement, f2Btn);
  f2Btn.click();
  assert.equal(lab.doc.activeElement, f2Btn, "Focus MUST remain on F2 button after click");
  assert.equal(f2Btn.getAttribute("aria-pressed"), "true");
  assert.equal(lab.location.hash, "#g1/rank-20/cascade/fit/F2");
  // Same DOM node identity after re-render.
  assert.equal($("cascade-detail").querySelector('[data-stage-chip="F2"]'), f2Btn);

  // 10. Table-to-plot view transition: clicking a rank row while in cascade view
  // MUST transition to plot view ("w"), hide cascade-detail, render the curve, and update hash.
  const tableBtns = $("model-rows").querySelectorAll(".row-load");
  assert.equal(tableBtns.length, 20);
  assert.equal($("cascade-detail").hidden, false, "Precondition: lab must be in cascade view before row click");
  tableBtns[4].click(); // Rank 5
  assert.equal($("model").value, "rank-5");
  assert.equal(tableBtns[4].getAttribute("aria-pressed"), "true");
  assert.equal(lab.location.hash, "#g1/rank-5/w/fit/F2", "Clicking table row button in cascade view must switch to w plot view");
  assert.equal($("cascade-detail").hidden, true, "Cascade detail must hide after transitioning to plot view");
  assert.equal(lab.viewButtons.find(b => b.dataset.view === "w").getAttribute("aria-pressed"), "true");
  assert.ok($("plot").innerHTML.includes('<polyline class="curve"'), "Plot must render curve polyline after row click");
  // Also verify clicking the <tr> element directly while in cascade view transitions to plot view.
  cascadeBtn.click();
  assert.equal($("cascade-detail").hidden, false);
  $("model-rows").children[4].dispatchEvent("click");
  assert.equal(lab.location.hash, "#g1/rank-5/w/fit/F2", "Clicking <tr> in cascade view must transition to w plot view");
  assert.equal($("cascade-detail").hidden, true);
  assert.ok($("plot").innerHTML.includes('<polyline class="curve"'));

  // 10b. ResizeObserver wiring: observes #plot and re-renders SVG on width change.
  assert.equal(lab.resizeObservers.length, 1, "Controller must instantiate ResizeObserver");
  assert.ok(lab.resizeObservers[0].observed.includes($("plot")), "ResizeObserver must observe #plot");
  assert.equal($("plot").getAttribute("viewBox"), "0 0 560 292");
  lab.triggerResize(320);
  assert.equal($("plot").getAttribute("viewBox"), "0 0 320 236", "ResizeObserver callback must re-render SVG to narrow 320px width");
  lab.triggerResize(560);
  assert.equal($("plot").getAttribute("viewBox"), "0 0 560 292", "ResizeObserver callback must re-render SVG back to 560px width");

  // 11. JSON export produces exact unrounded snapshot JSON.
  $("save-json").click();
  assert.equal(lab.createdDownloads.length, 1);
  const exported = JSON.parse(lab.blobStore.get(lab.createdDownloads[0].href));
  assert.equal(exported.schema, "openscilang.cosmogen.snapshot.v1");
  assert.equal(exported.selection.id, "rank-5");
  assert.equal(exported.selection.stageId, "F2");
  assert.equal(exported.metrics.w0, CG.summarize("rank-5").w0);

  // 12. Rank 11 at exact log10(2) boundary fails F3/F4/F5 and NEVER renders "−1/3 < −1/3".
  lab.dispatchHash("#g1/rank-11/w/" + String(Math.log10(2)));
  assert.equal($("m-winf").textContent, "−1/3");
  assert.equal($("m-winf").className, "warn");
  assert.equal($("diag-box").classList.contains("safe"), false);
  assert.ok(!$("diag-box").textContent.includes("−1/3 < −1/3"), "Must NEVER render contradiction −1/3 < −1/3");
  assert.match($("diag-box").textContent, /fails F3/);
  assert.match($("summary-line").textContent, /Table 2 ref\. score/);

  // 13. Scientific formatting for Rank 1 at log10D=-3 (R(0.5) not 0.0000, future pole not a = 1.0000).
  lab.dispatchHash("#g1/rank-1/w/-3");
  const r1TinyDiag = $("diag-box").textContent;
  assert.ok(!r1TinyDiag.includes("a = 1.0000"), "Near-present future pole must NOT round to a = 1.0000");
  assert.ok(!r1TinyDiag.includes("R(0.5) = 0.0000"), "Tiny positive R(0.5) must NOT round to 0.0000");
  assert.match(r1TinyDiag, /a = 1 \+ 1\.00e−9/);
  assert.match(r1TinyDiag, /R\(0\.5\) = 1\.44e−9/);
  assert.match($("summary-line").textContent, /Table 2 ref\. score 637\.17/);

  // 14. Scientific formatting for Rank 3 at log10D=-3 (tiny sample a must NOT render as R(0.000)).
  lab.dispatchHash("#g1/rank-3/rho/-3");
  const r3TinyDiag = $("diag-box").textContent;
  assert.ok(!r3TinyDiag.includes("R(0.000)"), "Tiny positive sample a must NOT round to R(0.000)");
  assert.match(r3TinyDiag, /R\(6\.84e−38\)/);
  assert.match($("summary-line").textContent, /Table 2 ref\. score 640\.87/);

  // 15. ZH custom-D score label uses "Table 2 参考分" when not at Table 2 fit, and "表 2 分数" at fit.
  const zhLab = createSimulatedLab("#g1/rank-1/w/-3", "zh");
  assert.match(zhLab.byId.get("summary-line").textContent, /Table 2 参考分 637\.17/);
  zhLab.dispatchHash("#g1/rank-1/w/fit");
  assert.match(zhLab.byId.get("summary-line").textContent, /表 2 分数 637\.17/);

  // 16. Controller reuses cached Table 2 cascade across all renders (never recomputes on drag/hash change).
  assert.equal(lab.getCascadeCalls(), 1, "CG.cascade() must only be called once at boot");
  assert.equal(zhLab.getCascadeCalls(), 1, "ZH controller must only call CG.cascade() once at boot");
});

test("exact sign classification, canonical state parity, formal vs accessible w_inf, and SVG/slider DOM checks", () => {
  // 1. Exact sign-based normalization & double-pole classification (no fuzzy tolerance bands).
  for (const [l10, deg, past, present, future] of [
    [-1e-15, false, 1, 0, 1],
    [0, true, 0, 1, 0],
    [1e-15, false, 0, 0, 0]
  ]) {
    const p2 = CG.findPoles(2, Math.pow(10, l10));
    assert.equal(p2.degenerate, deg, `Rank 2 degenerate at log10D=${l10}`);
    assert.equal(p2.past.length, past, `Rank 2 past poles at log10D=${l10}`);
    assert.equal(p2.present.length, present, `Rank 2 present poles at log10D=${l10}`);
    assert.equal(p2.future.length, future, `Rank 2 future poles at log10D=${l10}`);
  }
  // Rank 1 around D_crit: strict sign classification of f_min (no fuzzy double-pole band).
  const r1Below = CG.findPoles(1, Math.pow(10, -0.30380524554098));
  assert.equal(r1Below.future.length, 2, "Rank 1 at -0.30380524554098 has min < 0 -> 2 simple poles");
  assert.equal(r1Below.future[0].multiplicity, 1);
  assert.equal(r1Below.future[1].multiplicity, 1);
  assert.ok(r1Below.future[0].a < r1Below.future[1].a);

  const r1Exact = CG.findPoles(1, Math.pow(10, CG.getModel(1).criticalPoints[0].log10D), {exactCritical: true});
  assert.equal(r1Exact.future.length, 1, "Rank 1 at exact D_crit preset -> 1 double pole");
  assert.equal(r1Exact.future[0].multiplicity, 2);

  const r1Above = CG.findPoles(1, Math.pow(10, -0.30380524554097));
  assert.equal(r1Above.future.length, 0, "Rank 1 at -0.30380524554097 has min > 0 -> 0 poles");
  assert.equal(r1Above.all.length, 0);

  // 2. Canonical snapshot & URL round-trip parity (out-of-range clamp AND stage preservation across views).
  const snapOor = CG.snapshot(1, "rho", -4, "en", "F5");
  const parsedOor = CG.parseHash(new URL(snapOor.experiment).hash);
  assert.equal(parsedOor.valid, true);
  assert.equal(snapOor.selection.log10D, CG.LOG10_D_MIN);
  assert.equal(parsedOor.log10D, snapOor.selection.log10D);
  assert.equal(parsedOor.id, snapOor.selection.id);
  assert.equal(parsedOor.view, snapOor.selection.view);
  assert.equal(parsedOor.stageId, snapOor.selection.stageId);
  assert.equal(snapOor.metrics.w0, CG.summarize(1, CG.LOG10_D_MIN).w0);

  const snapHi = CG.snapshot(1, "w", 5, "en", "F5");
  const parsedHi = CG.parseHash(new URL(snapHi.experiment).hash);
  assert.equal(parsedHi.valid, true);
  assert.equal(snapHi.selection.log10D, CG.LOG10_D_MAX);
  assert.equal(parsedHi.log10D, CG.LOG10_D_MAX);

  const snapStage = CG.snapshot(1, "w", -0.130, "en", "F2");
  const parsedStage = CG.parseHash(new URL(snapStage.experiment).hash);
  assert.equal(parsedStage.valid, true);
  assert.equal(snapStage.experiment, "https://ephemeral6.github.io/OpenSciLang/cosmogen.html?lang=en#g1/rank-1/w/fit/F2");
  assert.equal(parsedStage.id, "rank-1");
  assert.equal(parsedStage.view, "w");
  assert.equal(parsedStage.log10D, -0.130);
  assert.equal(parsedStage.stageId, "F2");
  assert.equal(snapStage.selection.stageId, "F2");

  // 3. Nonzero exported logarithmic pole positions (log10_a) and exact critical_points coordinates.
  const snap20 = CG.snapshot("rank-20", "rho", 0.053, "en", "F5");
  assert.equal(snap20.metrics.past_poles.length, 1);
  assert.equal(snap20.metrics.future_poles.length, 1);
  approx(snap20.metrics.past_poles[0].log10_a, Math.log10(snap20.metrics.past_poles[0].a), 1e-12, "past log10_a");
  approx(snap20.metrics.future_poles[0].log10_a, Math.log10(snap20.metrics.future_poles[0].a), 1e-12, "future log10_a");
  assert.ok(snap20.metrics.past_poles[0].log10_a < -0.24, "past log10_a must be nonzero negative");
  assert.ok(snap20.metrics.future_poles[0].log10_a > 0.19, "future log10_a must be nonzero positive");
  assert.equal(snap20.metrics.poles.past[0].log10_a, snap20.metrics.past_poles[0].log10_a);
  assert.equal(snap20.metrics.poles.future[0].log10_a, snap20.metrics.future_poles[0].log10_a);

  const snap14 = CG.snapshot("rank-14", "w", 0.259, "en", "F5");
  assert.equal(snap14.metrics.critical_points.length, 2);
  assert.equal(snap14.metrics.critical_points[0].token, "crit-lo");
  assert.equal(snap14.metrics.critical_points[0].d, CG.D_CRIT_RANK14_LO);
  assert.equal(snap14.metrics.critical_points[0].log10_d, Math.log10(CG.D_CRIT_RANK14_LO));
  assert.equal(snap14.metrics.critical_points[1].token, "crit-hi");
  assert.equal(snap14.metrics.critical_points[1].d, CG.D_CRIT_RANK14_HI);
  assert.equal(snap14.metrics.critical_points[1].log10_d, Math.log10(CG.D_CRIT_RANK14_HI));

  // 4. Separate formal asymptotic w_inf from physically accessible accelerating future (Rank 6 & Rank 19).
  const r6Blocked = CG.summarize(6, -0.5);
  assert.equal(r6Blocked.formalWInfAccel, true);
  assert.equal(r6Blocked.accessibleAccelFuture, false);
  assert.equal(r6Blocked.finiteAccelFuture, false);
  assert.equal(r6Blocked.checks.F3, false);
  assert.equal(r6Blocked.poles.future.length, 2);
  approx(r6Blocked.poles.future[0].a, 1.4242503477, 1e-6, "Rank 6 log10D=-0.5 future pole");

  const r19Blocked = CG.summarize(19, -0.3);
  assert.equal(r19Blocked.formalWInfAccel, true);
  assert.equal(r19Blocked.accessibleAccelFuture, false);
  assert.equal(r19Blocked.finiteAccelFuture, false);
  assert.equal(r19Blocked.checks.F3, false);
  assert.equal(r19Blocked.checks.F4, false);
  assert.equal(r19Blocked.poles.future.length, 2);
  approx(r19Blocked.poles.future[0].a, 2.8600293661, 1e-6, "Rank 19 log10D=-0.3 future pole");

  const snap6Blocked = CG.snapshot(6, "w", -0.5, "en", "F5");
  assert.equal(snap6Blocked.metrics.formal_w_inf_accel, true);
  assert.equal(snap6Blocked.metrics.accessible_accel_future, false);

  // 5. Bilingual rendered pole summaries (catches .map(fmtPoleA) index-as-precision bug & zeroing summaries).
  const enLab = createSimulatedLab("#g1/rank-14/rho/0.5", "en");
  const zhLab = createSimulatedLab("#g1/rank-14/rho/0.5", "zh");
  const $en = id => enLab.byId.get(id);
  const $zh = id => zhLab.byId.get(id);

  assert.match($en("summary-line").textContent, /Past poles 0\.357, 0\.607/);
  assert.match($zh("summary-line").textContent, /过去奇点 0\.357, 0\.607/);

  enLab.dispatchHash("#g1/rank-14/w/crit-hi");
  zhLab.dispatchHash("#g1/rank-14/w/crit-hi");
  assert.match($en("summary-line").textContent, /Double past 0\.480/);
  assert.match($zh("summary-line").textContent, /过去二重极点 0\.480/);
  assert.ok(!$en("summary-line").textContent.endsWith(" 0"));
  assert.ok(!$zh("summary-line").textContent.endsWith(" 0"));

  enLab.dispatchHash("#g1/rank-1/rho/crit");
  zhLab.dispatchHash("#g1/rank-1/rho/crit");
  assert.match($en("summary-line").textContent, /Double future 1\.396/);
  assert.match($zh("summary-line").textContent, /未来二重极点 1\.396/);
  assert.ok(!$en("summary-line").textContent.endsWith(" 1"));
  assert.ok(!$zh("summary-line").textContent.endsWith(" 1"));

  // Blocked future-pole diagnostics & badge in EN and ZH for Rank 6 (-0.5) and Rank 19 (-0.3).
  enLab.dispatchHash("#g1/rank-6/w/-0.5");
  zhLab.dispatchHash("#g1/rank-6/w/-0.5");
  assert.equal($en("m-winf").className, "warn");
  assert.match($en("m-winf").textContent, /−0\.8946 \(blocked\)/);
  assert.match($en("diag-box").textContent, /1\.4243/);
  assert.match($en("diag-box").textContent, /blocked by this finite future pole/);
  assert.equal($zh("m-winf").className, "warn");
  assert.match($zh("m-winf").textContent, /−0\.8946（受阻）/);
  assert.match($zh("diag-box").textContent, /阻断/);

  enLab.dispatchHash("#g1/rank-19/w/-0.3");
  zhLab.dispatchHash("#g1/rank-19/w/-0.3");
  assert.equal($en("m-winf").className, "warn");
  assert.equal($en("m-winf").textContent, "−2/3 (blocked)");
  assert.match($en("diag-box").textContent, /2\.8600/);
  assert.match($en("diag-box").textContent, /blocked by this finite future pole/);
  assert.equal($zh("m-winf").textContent, "−2/3（受阻）");

  // 6. Actual SVG plotted numerical coordinates: w vs rho curve y-values AND pole-line x-coordinates.
  const parseCurvePoints = svg => [...svg.matchAll(/<polyline class="curve" points="([^"]+)"/g)]
    .flatMap(m => m[1].trim().split(/\s+/).map(pair => pair.split(",").map(Number)));
  const parsePoleXs = svg => [...svg.matchAll(/<line class="pole-line" x1="([0-9.]+)"/g)].map(m => Number(m[1]));

  // Simulated plot box is 560x292 -> left=50, right=544, top=26, bottom=252, aMin=0.05, aMax=3.0.
  const xOf = a => 50 + ((a - 0.05) / (3.0 - 0.05)) * (544 - 50);
  const yOf = (v, yMin, yMax) => 252 - ((v - yMin) / (yMax - yMin)) * (252 - 26);

  enLab.dispatchHash("#g1/rank-1/w/fit");
  const wPts = parseCurvePoints($en("plot").innerHTML);
  enLab.dispatchHash("#g1/rank-1/rho/fit");
  const rhoPts = parseCurvePoints($en("plot").innerHTML);
  assert.ok(wPts.length > 50 && rhoPts.length > 50);
  // Compare y-coordinate at the right endpoint a = 3.0: w(3) ≈ -0.041 (near top) vs R(3) ≈ 0.041 (near bottom).
  const wEnd = wPts[wPts.length - 1];
  const rhoEnd = rhoPts[rhoPts.length - 1];
  approx(wEnd[0], xOf(3.0), 0.5, "w curve right x");
  approx(rhoEnd[0], xOf(3.0), 0.5, "rho curve right x");
  approx(wEnd[1], yOf(CG.wOfA(1, 3.0), -2.0, 0.5), 1.5, "w(3) plotted y");
  approx(rhoEnd[1], yOf(CG.rOfA(1, 3.0), 0, 2.0), 1.5, "R(3) plotted y");
  assert.ok(Math.abs(rhoEnd[1] - wEnd[1]) > 140, "w(a) and R(a) must plot distinct y-coordinates");

  // Pole markers on Rank 20 must sit at x(a_pole), NOT at today x(1).
  enLab.dispatchHash("#g1/rank-20/rho/fit");
  const poleXs = parsePoleXs($en("plot").innerHTML);
  const r20Poles = CG.summarize(20).poles;
  assert.equal(poleXs.length, 2);
  const xToday = xOf(1.0);
  approx(poleXs[0], xOf(r20Poles.past[0].a), 0.5, "Rank 20 past pole SVG x1");
  approx(poleXs[1], xOf(r20Poles.future[0].a), 0.5, "Rank 20 future pole SVG x1");
  assert.ok(Math.abs(poleXs[0] - xToday) > 50, "Past pole marker must not sit at a=1");
  assert.ok(Math.abs(poleXs[1] - xToday) > 50, "Future pole marker must not sit at a=1");

  // 7. Controller slider input propagation: updates readout, plot, hash, and #language link href (EN & ZH).
  enLab.dispatchHash("#g1/rank-1/w/fit");
  const prevReadout = $en("d-readout").textContent;
  const prevPlot = $en("plot").innerHTML;
  const prevLangHref = $en("language").href;
  $en("log10d").value = "-0.500";
  $en("log10d").dispatchEvent("input");
  assert.equal(enLab.location.hash, "#g1/rank-1/w/-0.5");
  assert.notEqual($en("d-readout").textContent, prevReadout);
  assert.ok($en("d-readout").textContent.includes("−0.500"));
  assert.notEqual($en("plot").innerHTML, prevPlot);
  assert.ok(parsePoleXs($en("plot").innerHTML).length >= 1, "Slider move to -0.5 must render new future pole line");
  assert.notEqual($en("language").href, prevLangHref);
  assert.equal($en("language").href, "./zh/cosmogen.html#g1/rank-1/w/-0.5");

  zhLab.dispatchHash("#g1/rank-1/w/fit");
  $zh("log10d").value = "-0.500";
  $zh("log10d").dispatchEvent("input");
  assert.equal($zh("language").href, "../cosmogen.html#g1/rank-1/w/-0.5");
});

test("extreme-parameter diagnostics, mobile SVG bounds, and precision formatting", () => {
  // Rank 7 double-pole position checked directly against independent analytic tangency condition.
  // Tangency of f(a) = D^3 a^(a+2) - ln(a) satisfies ln(a_*) * (a_* ln(a_*) + a_* + 2) = 1.
  const p7Crit = CG.findPoles(7, CG.D_CRIT_RANK7, {exactCritical: true});
  assert.equal(p7Crit.future.length, 1);
  assert.equal(p7Crit.future[0].multiplicity, 2);
  const a7 = p7Crit.future[0].a;
  const x7 = p7Crit.future[0].x;
  approx(a7, 1.3131335262135, 1e-9, "Rank 7 double pole a_*");
  approx(x7, Math.log(a7), 1e-12, "Rank 7 double pole x_ln_a");
  approx(Math.pow(CG.D_CRIT_RANK7, 3) * Math.pow(a7, a7 + 2) - x7, 0, 1e-12, "Rank 7 f(a_*) = 0");
  approx(x7 * (a7 * x7 + a7 + 2) - 1, 0, 1e-10, "Rank 7 independent tangency condition");

  // Independent custom-D evaluation for Rank 13 (f(a) = D^a ln(Da) - a) at D=2.0, a=0.5 & a=0.75.
  for (const [D, a] of [[2.0, 0.5], [2.0, 0.75]]) {
    const f1 = Math.pow(D, 1) * Math.log(D) - 1;
    const fa = Math.pow(D, a) * Math.log(D * a) - a;
    const dfdx = Math.pow(D, a) * (a * Math.log(D) * Math.log(D * a) + 1) - a;
    const refR = f1 / fa;
    const refW = -1 + dfdx / (3 * fa);
    const ev = CG.evalModel(13, a, D);
    approx(ev.R, refR, 1e-12, `Rank 13 independent R(a=${a}, D=${D})`);
    approx(ev.w, refW, 1e-12, `Rank 13 independent w(a=${a}, D=${D})`);
  }

  // Custom-D Big Rip at D = 0.5 < 0.95 verified against independent small-step quadrature.
  const independentBigRip = (rank, D) => {
    const m = CG.getModel(rank);
    const k = rank === 12 ? 2 : 3;
    const gamma = -k * Math.log(D);
    const h0Inv = CG.H0_INV_GYR_100 / m.h;
    const xMax = Math.log(1 + 700 / gamma);
    const n = 20000;
    const dx = xMax / n;
    let sum = 0;
    for (let i = 0; i <= n; i++) {
      const x = i * dx;
      const a = Math.exp(x);
      const de = (1 - m.omegaM) * Math.exp(gamma * (a - 1));
      const invE = Number.isFinite(de) ? 1 / Math.sqrt(m.omegaM * Math.exp(-3 * x) + de) : 0;
      sum += (i === 0 || i === n ? 0.5 : 1) * invE;
    }
    return h0Inv * sum * dx;
  };
  for (const rank of [12, 17]) {
    const refT = independentBigRip(rank, 0.5);
    const gotT = CG.bigRipTimeGyr(rank, 0.5);
    assert.ok(Number.isFinite(gotT) && gotT > 0);
    approx(gotT, refT, 1e-4, `Rank ${rank} custom D=0.5 Big Rip Gyr`);
  }

  // Finite float64 pole export near exp(709.72) must NOT prematurely become "+Infinity".
  const snap6 = JSON.parse(JSON.stringify(CG.snapshot(6, "rho", -1.8195, "en")));
  assert.equal(snap6.metrics.future_poles.length, 2);
  assert.equal(typeof snap6.metrics.future_poles[1].a, "number", "Rank 6 -1.8195 future_poles[1].a must be finite number");
  assert.ok(Number.isFinite(snap6.metrics.future_poles[1].a));
  approx(
    snap6.metrics.future_poles[1].a / 1.6887670671197377e308,
    1,
    1e-12,
    "Rank 6 -1.8195 finite large future pole"
  );

  // Rank 14 large-root bracket for small D = 1e-5 succeeds cleanly.
  const p14Small = CG.findPoles(14, 1e-5);
  assert.equal(p14Small.degenerate, false);
  assert.equal(p14Small.past.length, 0);
  assert.equal(p14Small.future.length, 2);
  approx(p14Small.future[1].x, 2629523.426781621, 1e-3, "Rank 14 D=1e-5 second future root x_ln_a");
  const lnD14 = Math.log(1e-5);
  const x2 = p14Small.future[1].x;
  const residual14 = Math.exp(lnD14 + 1e-5 * x2) - lnD14 - x2;
  assert.ok(Math.abs(residual14) / x2 < 1e-12, `Rank 14 D=1e-5 root residual too large: ${residual14}`);

  // Accessible SVG names, diagnostic sample precision, scientific pole display, and slider step sync (EN & ZH).
  const enLab = createSimulatedLab("", "en");
  const zhLab = createSimulatedLab("", "zh");
  const $en = id => enLab.byId.get(id);
  const $zh = id => zhLab.byId.get(id);

  // Curve SVG accessible name is non-empty in w, rho, and cascade views.
  for (const view of ["w", "rho", "cascade"]) {
    enLab.viewButtons.find(b => b.dataset.view === view).click();
    const label = $en("plot").getAttribute("aria-label");
    assert.ok(typeof label === "string" && label.trim().length > 0, `plot aria-label must be non-empty in ${view} view`);
  }

  // Rendered cascade stage button counts (20, 19, 18, 10, 3, 2) verified in DOM & SVG bars.
  const stageChips = $en("cascade-detail").querySelectorAll("[data-stage-chip]");
  assert.deepEqual(
    stageChips.map(b => b.textContent),
    ["F0:20", "F1:19", "F2:18", "F3:10", "F4:3", "F5:2"]
  );
  const svgBarCounts = [...$en("plot").innerHTML.matchAll(/<text class="bar-count"[^>]*>(\d+)<\/text>/g)].map(m => Number(m[1]));
  assert.deepEqual(svgBarCounts, [20, 19, 18, 10, 3, 2]);

  // Helper to parse Unicode minus scientific/decimal numbers from diagnostic text.
  const parseDisplayNum = s => Number(s.replace(/−/g, "-"));

  // Rank 14 diagnostic sample R(aDisp) = valDisp matches independent evaluation & sign.
  for (const [lab, $] of [[enLab, $en], [zhLab, $zh]]) {
    lab.dispatchHash("#g1/rank-14/rho/0.466894");
    const diag = $("diag-box").textContent;
    assert.ok(!diag.includes("R(0.480)"), "Must NEVER round in-interval sample to out-of-interval R(0.480)");
    const m = /R\(([0-9.e−+-]+)\)\s*=\s*([0-9.e−+-]+)/.exec(diag);
    assert.ok(m, `Expected R(a) = val in diagnostic: ${diag}`);
    const aDisp = parseDisplayNum(m[1]);
    const rDisp = parseDisplayNum(m[2]);
    const s14 = CG.summarize(14, 0.466894);
    const negIv = s14.pastIntervals.find(iv => iv.negative);
    assert.ok(aDisp > negIv.lo && aDisp < negIv.hi, `Displayed a=${aDisp} must lie strictly in (${negIv.lo}, ${negIv.hi})`);
    const actualR = CG.rOfA(14, aDisp, s14.D);
    assert.ok(actualR < 0 && rDisp < 0, `Both actual (${actualR}) and displayed (${rDisp}) R must be negative`);
    assert.ok(Math.abs(rDisp - actualR) / Math.abs(actualR) < 0.01, `Displayed ${rDisp} must match actual ${actualR}`);
  }

  // Rank 2 log10D = -2.515 diagnostic sample R(aDisp) = valDisp matches actual R(aDisp).
  enLab.dispatchHash("#g1/rank-2/rho/-2.515");
  const diagR2 = $en("diag-box").textContent;
  assert.ok(!diagR2.includes("R(0.002)"), "Rank 2 -2.515 must NOT display inaccurate R(0.002)");
  const mR2 = /R\(([0-9.e−+-]+)\)\s*=\s*([0-9.e−+-]+)/.exec(diagR2);
  assert.ok(mR2, `Expected R(a) = val in Rank 2 diagnostic: ${diagR2}`);
  const aDisp2 = parseDisplayNum(mR2[1]);
  const rDisp2 = parseDisplayNum(mR2[2]);
  const actualR2 = CG.rOfA(2, aDisp2, Math.pow(10, -2.515));
  assert.ok(actualR2 < 0 && rDisp2 < 0);
  assert.ok(Math.abs(rDisp2 - actualR2) / Math.abs(actualR2) < 0.01, `Displayed ${rDisp2} must match actual ${actualR2}`);

  // Rank 20 at log10D = 1.8 uses scientific notation instead of 0.000 for its positive past pole.
  for (const [lab, $] of [[enLab, $en], [zhLab, $zh]]) {
    lab.dispatchHash("#g1/rank-20/rho/1.8");
    const sumTxt = $("summary-line").textContent;
    const diagTxt = $("diag-box").textContent;
    assert.ok(!sumTxt.includes("0.000"), `Summary must NOT show 0.000 pole: ${sumTxt}`);
    assert.ok(!diagTxt.includes("0.000"), `Diagnostic must NOT show 0.000 pole: ${diagTxt}`);
    assert.ok(sumTxt.includes("2.51e−4"), `Summary must show scientific past pole 2.51e−4: ${sumTxt}`);
    assert.ok(diagTxt.includes("2.51e−4"), `Diagnostic must show scientific past pole 2.51e−4: ${diagTxt}`);
  }

  // Rank 1 D_crit slider sync sets step="any", exact value, and localized aria-valuetext, restoring step="0.005" on ArrowRight.
  enLab.dispatchHash("#g1/rank-1/w/fit");
  $en("snap-crit").click();
  assert.equal($en("log10d").step, "any");
  assert.equal(Number($en("log10d").value), CG.getModel("rank-1").criticalPoints[0].log10D);
  assert.equal($en("log10d").getAttribute("aria-valuetext"), "log₁₀D = −0.303805 (exact D_crit double pole)");
  $en("log10d").dispatchEvent({type: "keydown", key: "ArrowRight"});
  assert.equal($en("log10d").step, "0.005", "ArrowRight must restore slider step to 0.005");

  zhLab.dispatchHash("#g1/rank-1/w/fit");
  $zh("snap-crit").click();
  assert.equal($zh("log10d").step, "any");
  assert.equal(Number($zh("log10d").value), CG.getModel("rank-1").criticalPoints[0].log10D);
  assert.equal($zh("log10d").getAttribute("aria-valuetext"), "log₁₀D = −0.303805（精确临界双极点）");
});

test("extreme log-space poles, underflow separation, off-scale density callouts, and cascade focus", () => {
  // Rank 13 future pole residual check (|f(a_pole; D)| < 1e-10).
  const p13Future = CG.findPoles(13, 1.5);
  assert.equal(p13Future.degenerate, false);
  assert.equal(p13Future.future.length, 1);
  const a13 = p13Future.future[0].a;
  const x13 = p13Future.future[0].x;
  approx(x13, Math.log(a13), 1e-12, "Rank 13 future pole x === ln(a)");
  const f13Future = Math.pow(1.5, a13) * Math.log(1.5 * a13) - a13;
  assert.ok(Math.abs(f13Future) < 1e-10, `Rank 13 future pole residual must be < 1e-10, got ${f13Future}`);
  const p13Past = CG.findPoles(13, 2.0);
  const a13p = p13Past.past[0].a;
  const f13Past = Math.pow(2.0, a13p) * Math.log(2.0 * a13p) - a13p;
  assert.ok(Math.abs(f13Past) < 1e-10, `Rank 13 past pole residual must be < 1e-10, got ${f13Past}`);

  // Custom Hubble parameter h in bigRipTimeGyr scales t_rip by 1/h (h=0.5 is 2x h=1.0).
  for (const rank of [12, 17]) {
    const tHalf = CG.bigRipTimeGyr(rank, undefined, 0.5);
    const tOne = CG.bigRipTimeGyr(rank, undefined, 1.0);
    const tDefault = CG.bigRipTimeGyr(rank);
    approx(tHalf / tOne, 2.0, 1e-12, `Rank ${rank} bigRipTimeGyr h=0.5 / h=1.0`);
    approx(tDefault / tOne, 1 / CG.getModel(rank).h, 1e-12, `Rank ${rank} bigRipTimeGyr default h scaling`);
    assert.notEqual(tHalf, tDefault);
  }

  // Rank 15 asymptotic acceleration boundary at D = sqrt(2) (D^2 < 2).
  const r15Pass = CG.summarize(15, Math.log10(Math.SQRT2 - 1e-6));
  const r15Fail = CG.summarize(15, Math.log10(Math.SQRT2 + 1e-6));
  assert.equal(r15Pass.formalWInfAccel, true, "Rank 15 at sqrt(2)-1e-6 passes formal w_inf accel");
  assert.equal(r15Pass.accessibleAccelFuture, true, "Rank 15 at sqrt(2)-1e-6 passes accessible accel future");
  assert.equal(r15Pass.checks.F3, true, "Rank 15 at sqrt(2)-1e-6 passes F3");
  assert.equal(r15Fail.formalWInfAccel, false, "Rank 15 at sqrt(2)+1e-6 fails formal w_inf accel");
  assert.equal(r15Fail.accessibleAccelFuture, false, "Rank 15 at sqrt(2)+1e-6 fails accessible accel future");
  assert.equal(r15Fail.checks.F3, false, "Rank 15 at sqrt(2)+1e-6 fails F3");

  // Preserve log10D sign for tiny nonzero values (±1e-17) where Math.pow(10, l10) rounds to 1.
  const r12TinyNeg = CG.summarize("rank-12", -1e-17);
  assert.equal(r12TinyNeg.wInf, -Infinity);
  assert.equal(r12TinyNeg.checks.F3, false);
  approx(r12TinyNeg.bigRipGyr, 598.478024, 1e-2, "Rank 12 at log10D=-1e-17 Big Rip Gyr");
  const r12TinyPos = CG.summarize("rank-12", 1e-17);
  assert.equal(r12TinyPos.wInf, Infinity);
  assert.equal(r12TinyPos.bigRipGyr, null);
  assert.equal(r12TinyPos.checks.F3, false);
  const r17TinyNeg = CG.summarize("rank-17", -1e-17);
  assert.equal(r17TinyNeg.wInf, -Infinity);
  assert.ok(Number.isFinite(r17TinyNeg.bigRipGyr) && r17TinyNeg.bigRipGyr > 600);

  const r2TinyNeg = CG.summarize("rank-2", -1e-17);
  assert.equal(r2TinyNeg.poles.degenerate, false);
  assert.equal(r2TinyNeg.poles.past.length, 1);
  assert.equal(r2TinyNeg.poles.future.length, 1);
  approx(r2TinyNeg.w0, -2 / 3, 1e-12, "Rank 2 at -1e-17 preserves w0 = -2/3");
  const r2TinyPos = CG.summarize("rank-2", 1e-17);
  assert.equal(r2TinyPos.poles.degenerate, false);
  assert.equal(r2TinyPos.poles.all.length, 0);
  approx(r2TinyPos.w0, -2 / 3, 1e-12, "Rank 2 at +1e-17 preserves w0 = -2/3");
  const r20TinyPos = CG.summarize("rank-20", 1e-17);
  assert.equal(r20TinyPos.poles.degenerate, false);
  assert.equal(r20TinyPos.poles.past.length, 1);
  assert.equal(r20TinyPos.poles.future.length, 1);

  // Underflow non-degeneracy, Rank 3 small-D bracket, Rank 1 1e-6 x_ln_a, and minimax verification.
  const p1Under = CG.findPoles(1, 1e-110);
  assert.equal(p1Under.degenerate, false, "findPoles(1, 1e-110) must NOT be degenerate");
  assert.equal(p1Under.past.length, 0);
  assert.equal(p1Under.future.length, 2);
  assert.ok(p1Under.future[0].x > 0 && p1Under.future[1].x > 250);

  const p12Under = CG.findPoles(12, 1e-200);
  assert.equal(p12Under.degenerate, false, "findPoles(12, 1e-200) must NOT be degenerate");
  assert.equal(p12Under.all.length, 0);

  const p3Tiny = CG.findPoles(3, 1e-30);
  assert.equal(p3Tiny.degenerate, false);
  assert.equal(p3Tiny.past.length, 1);
  assert.equal(p3Tiny.future.length, 1);
  const lnD3 = Math.log(1e-30);
  const resPast3 = Math.expm1(1e-30 * p3Tiny.past[0].x) * p3Tiny.past[0].x + lnD3;
  const resFut3 = Math.expm1(1e-30 * p3Tiny.future[0].x) * p3Tiny.future[0].x + lnD3;
  assert.ok(Math.abs(resPast3) / Math.abs(lnD3) < 1e-11, `Rank 3 1e-30 past residual ${resPast3}`);
  assert.ok(Math.abs(resFut3) / Math.abs(lnD3) < 1e-11, `Rank 3 1e-30 future residual ${resFut3}`);

  const p1Small = CG.findPoles(1, 1e-6);
  assert.equal(p1Small.degenerate, false);
  assert.equal(p1Small.future.length, 2);
  assert.ok(p1Small.future[0].x > 0 && p1Small.future[0].log10a > 0, "findPoles(1, 1e-6) keeps strictly positive x & log10a");
  approx(p1Small.future[0].x, 1e-18, 1e-28, "findPoles(1, 1e-6) future[0].x ≈ 1e-18");

  const minimaxAudit = CG.verifyMinimaxGaps(1e-9);
  assert.equal(minimaxAudit.ok, true, `verifyMinimaxGaps failed, maxAbsDiff=${minimaxAudit.maxAbsDiff}`);
  assert.equal(minimaxAudit.results.length, 20);
  assert.ok(minimaxAudit.maxAbsDiff < 1e-10, `Expected maxAbsDiff < 1e-10, got ${minimaxAudit.maxAbsDiff}`);
  for (const r of [6, 7, 9, 13, 15, 18]) {
    const res = CG.computeMinimaxGap(r);
    assert.equal(res.method, "numerical-minimax");
    approx(res.gap, CG.getModel(r).minimaxGap, 1e-10, `computeMinimaxGap(${r})`);
  }

  // Rank 14 at log10D = 0.5 negative-density middle branch must be visibly inside the SVG clip rectangle.
  const enLab = createSimulatedLab("#g1/rank-14/rho/0.5", "en", 560);
  const zhLab = createSimulatedLab("#g1/rank-14/rho/0.5", "zh", 560);
  const $en = id => enLab.byId.get(id);
  const $zh = id => zhLab.byId.get(id);

  const svg14 = $en("plot").innerHTML;
  const clipMatch = /<clipPath id="cg-clip"><rect x="([0-9.]+)" y="([0-9.]+)" width="([0-9.]+)" height="([0-9.]+)"/.exec(svg14);
  assert.ok(clipMatch, "SVG clipPath rect must exist");
  const clipX = Number(clipMatch[1]), clipY = Number(clipMatch[2]), clipW = Number(clipMatch[3]), clipH = Number(clipMatch[4]);
  const polylines14 = [...svg14.matchAll(/<polyline class="curve" points="([^"]+)"/g)]
    .map(m => m[1].trim().split(/\s+/).map(pair => pair.split(",").map(Number)));
  assert.equal(polylines14.length, 3, "#g1/rank-14/rho/0.5 must render all 3 branches including the middle negative branch");
  const midPts = polylines14[1];
  const visibleMidPts = midPts.filter(([px, py]) => px >= clipX && px <= clipX + clipW && py >= clipY && py <= clipY + clipH);
  assert.ok(visibleMidPts.length >= 6, `Expected middle negative branch visibly inside clip rect, got ${visibleMidPts.length} visible vertices`);
  assert.ok(svg14.includes(">−20<") || svg14.includes(">−25<") || svg14.includes(">−30<"), "Y-axis must expand below -6 for Rank 14 log10D=0.5");

  // Off-scale branch (> ±50) at #g1/rank-14/rho/0.466894 renders bilingual callout + <desc>.
  enLab.dispatchHash("#g1/rank-14/rho/0.466894");
  zhLab.dispatchHash("#g1/rank-14/rho/0.466894");
  assert.match($en("plot").innerHTML, /<desc\b[^>]*>.*Off-scale negative density branch/);
  assert.match($en("plot").innerHTML, /class="offscale-label" data-offscale="below"/);
  assert.match($zh("plot").innerHTML, /<desc\b[^>]*>.*负密度分支/);
  assert.match($zh("plot").innerHTML, /超界负分支/);

  // Separate fixed Table 2 cascade from custom-D checks at #g1/rank-12/cascade/0/F3 (UI EN/ZH + snapshot JSON).
  enLab.dispatchHash("#g1/rank-12/cascade/0/F3");
  zhLab.dispatchHash("#g1/rank-12/cascade/0/F3");
  assert.match($en("plot").innerHTML, /Table 2 published-fit cascade \(fixed at fitted D\)/);
  assert.match($zh("plot").innerHTML, /Table 2 发布拟合筛选级联（固定于拟合 D）/);
  const customEn = $en("cascade-detail").querySelector(".cascade-custom");
  const customZh = $zh("cascade-detail").querySelector(".cascade-custom");
  assert.equal(customEn.hidden, false);
  assert.match(customEn.textContent, /Custom D = 1.*passes F1–F5.*Table 2 fit.*fails F3/);
  assert.equal(customZh.hidden, false);
  assert.match(customZh.textContent, /自定义 D = 1.*通过 F1–F5.*Table 2 发布拟合点.*未通过 F3/);

  const snap12Custom = JSON.parse(JSON.stringify(CG.snapshot("rank-12", "cascade", 0, "en", "F3")));
  assert.deepEqual(snap12Custom.current_checks, {
    parameter_basis: "selected_D",
    F1: true, F2: true, F3: true, F4: true, F5: true
  });
  assert.equal(snap12Custom.table2_cascade.parameter_basis, "table2_published_fits");
  assert.deepEqual(snap12Custom.table2_cascade.stages.map(s => s.count), [20, 19, 18, 10, 3, 2]);
  assert.ok(snap12Custom.table2_cascade.stages[3].dropped_ranks.includes(12));

  // Verify controller renders tiny -1e-17 on Rank 2 & Rank 12 cleanly without throwing.
  enLab.dispatchHash("#g1/rank-12/w/-1e-17");
  assert.match($en("diag-box").textContent, /598\.4780 Gyr/);
  assert.equal($en("m-extra").textContent, "598.48 Gyr");
  enLab.dispatchHash("#g1/rank-2/rho/-1e-17");
  assert.match($en("diag-box").textContent, /Past singularity/);

  // Legend clarifies w_DE = -1/3 and degenerate selection marks w_inf explicitly as formal.
  enLab.dispatchHash("#g1/rank-2/w/0");
  zhLab.dispatchHash("#g1/rank-2/w/0");
  assert.equal($en("m-winf").textContent, "+∞ (formal)");
  assert.equal($zh("m-winf").textContent, "+∞（形式）");
  const enKeyTxt = $en("chart-key").children.map(s => s.textContent).join(" | ");
  const zhKeyTxt = $zh("chart-key").children.map(s => s.textContent).join(" | ");
  assert.ok(enKeyTxt.includes("w_DE = −1/3 (DE accel)"), `Legend must clarify w_DE = -1/3, got: ${enKeyTxt}`);
  assert.ok(zhKeyTxt.includes("w_DE = −1/3（暗能量加速界）"), `ZH legend must clarify w_DE = -1/3, got: ${zhKeyTxt}`);

  // Mobile cascade-title shortening at 280px width (EN & ZH), model <select> change, and #reset-fit / #reset-all.
  const mobileEn = createSimulatedLab("#g1/rank-12/cascade/fit/F3", "en", 280);
  const mobileZh = createSimulatedLab("#g1/rank-12/cascade/fit/F3", "zh", 280);
  assert.ok(mobileEn.byId.get("plot").innerHTML.includes(">Table 2 fit cascade (fixed D)<"), "280px EN cascade title must use shortened form");
  assert.ok(!mobileEn.byId.get("plot").innerHTML.includes("Table 2 published-fit cascade (fixed at fitted D)"), "280px EN cascade title must not use long desktop string");
  assert.ok(mobileZh.byId.get("plot").innerHTML.includes(">Table 2 拟合级联（固定 D）<"), "280px ZH cascade title must use shortened form");

  // Model <select> change handler updates state to selected model's Table 2 fit.
  enLab.dispatchHash("#g1/rank-1/w/0.5");
  $en("model").value = "rank-14";
  $en("model").dispatchEvent("change");
  assert.equal(enLab.location.hash, "#g1/rank-14/w/fit");
  assert.equal($en("scope-pill").textContent, "Table 2 fit");
  assert.ok($en("d-readout").textContent.includes("0.259"));

  // #reset-fit click resets to the model's Table 2 fit log10D (0.259), NOT 0!
  enLab.dispatchHash("#g1/rank-14/w/0.8");
  assert.equal($en("scope-pill").textContent, "Custom D");
  $en("reset-fit").click();
  assert.equal(enLab.location.hash, "#g1/rank-14/w/fit");
  assert.equal($en("scope-pill").textContent, "Table 2 fit");
  assert.ok($en("d-readout").textContent.includes("0.259"), "#reset-fit must restore Rank 14 fit 0.259, not 0");

  // #reset-all click resets to Rank 1 Table 2 fit (-0.130), NOT 0!
  enLab.dispatchHash("#g1/rank-14/cascade/0.8/F2");
  $en("reset-all").click();
  assert.equal(enLab.location.hash, "#g1/rank-1/w/fit");
  assert.equal($en("model").value, "rank-1");
  assert.ok($en("d-readout").textContent.includes("−0.130"), "#reset-all must restore Rank 1 fit -0.130, not 0");
});

test("copy feedback, Big Rip quadrature scaling, Rank 13 open-boundary label, and near-critical sampling", async () => {
  const enLab = createSimulatedLab("", "en", 560);
  const zhLab = createSimulatedLab("", "zh", 560);
  const $en = id => enLab.byId.get(id);
  const $zh = id => zhLab.byId.get(id);

  // Custom omega_m in bigRipTimeGyr (omega_m = 0.5 vs 0.3 changes t_rip).
  for (const rank of [12, 17]) {
    const tOm03 = CG.bigRipTimeGyr(rank, undefined, undefined, 0.3);
    const tOm05 = CG.bigRipTimeGyr(rank, undefined, undefined, 0.5);
    assert.ok(Number.isFinite(tOm03) && Number.isFinite(tOm05));
    assert.ok(tOm05 > tOm03 + 5, `Rank ${rank}: omega_m=0.5 (${tOm05}) must yield noticeably longer Big Rip than 0.3 (${tOm03})`);
  }

  // Near-critical bisection residual precision check (< 1e-10 across families).
  const p1Near = CG.findPoles(1, Math.pow(10, -0.30380524554098));
  assert.equal(p1Near.future.length, 2);
  for (const pole of p1Near.future) {
    const D = Math.pow(10, -0.30380524554098);
    const res = Math.pow(D, 3) * Math.exp(3 * pole.x) - pole.x;
    assert.ok(Math.abs(res) < 1e-10, `Rank 1 near-critical residual too large: ${res}`);
  }
  const p7Near = CG.findPoles(7, 0.479829162436287);
  for (const pole of p7Near.future) {
    const D = 0.479829162436287;
    const res = Math.pow(D, 3) * Math.pow(pole.a, pole.a + 2) - pole.x;
    assert.ok(Math.abs(res) < 1e-10, `Rank 7 near-critical residual too large: ${res}`);
  }
  const p18Near = CG.findPoles(18, 0.471400188537482);
  for (const pole of p18Near.future) {
    const D = 0.471400188537482;
    const res = D * D * Math.pow(pole.a, pole.a) - pole.x;
    assert.ok(Math.abs(res) < 1e-10, `Rank 18 near-critical residual too large: ${res}`);
  }
  const p14Near = CG.findPoles(14, CG.D_CRIT_RANK14_HI + 1e-7);
  assert.equal(p14Near.past.length, 2);
  for (const pole of p14Near.past) {
    const D = CG.D_CRIT_RANK14_HI + 1e-7;
    const res = D * Math.pow(pole.a, D) - Math.log(D * pole.a);
    assert.ok(Math.abs(res) < 1e-10, `Rank 14 near-critical residual too large: ${res}`);
  }

  // Off-scale callout labels use "sampled peak ≈" / "sampled trough ≈" (never <= / >=),
  // distinguish negative vs positive off-scale direction, and include exact stationary point a = D for Rank 8!
  enLab.dispatchHash("#g1/rank-8/rho/0.435");
  zhLab.dispatchHash("#g1/rank-8/rho/0.435");
  const svg8En = $en("plot").innerHTML;
  const svg8Zh = $zh("plot").innerHTML;
  assert.ok(svg8En.includes("▼ sampled peak ≈ −226.09 (off-scale)"), `Expected accurate sampled peak in EN SVG: ${svg8En}`);
  assert.ok(!svg8En.includes("≤") && !svg8En.includes("<=") && !svg8En.includes("≥") && !svg8En.includes(">="), "EN SVG must never assert <= or >= inequalities on sampled extrema");
  assert.ok(!svg8En.includes("−226.17"), "Rank 8 at 0.435 must hit stationary point a=D (-226.09), not off-peak -226.17");
  assert.match(svg8En, /<desc\b[^>]*>.*Off-scale negative density branch.*sampled peak ≈ −226\.09/);
  assert.ok(svg8Zh.includes("▼ 超界负分支 · 采样峰值 ≈ −226.09"), `Expected accurate sampled peak in ZH SVG: ${svg8Zh}`);
  assert.ok(!svg8Zh.includes("≤") && !svg8Zh.includes("<=") && !svg8Zh.includes("≥") && !svg8Zh.includes(">="), "ZH SVG must never assert <= or >= inequalities");

  // Also check Rank 7 at -0.32 (non-elementary stationary point): honest sampled estimate without false <=.
  enLab.dispatchHash("#g1/rank-7/rho/-0.32");
  const svg7En = $en("plot").innerHTML;
  assert.ok(svg7En.includes("▼ sampled peak ≈"), "Rank 7 -0.32 off-scale label must use sampled peak ≈");
  assert.ok(!svg7En.includes("≤") && !svg7En.includes("<="), "Rank 7 -0.32 must NOT assert false R <= inequality");

  // Positive off-scale branch (Rank 14 at log10D = 1.25) verifies opposite direction ("above", ▲, sampled trough ≈).
  enLab.dispatchHash("#g1/rank-14/rho/1.25");
  zhLab.dispatchHash("#g1/rank-14/rho/1.25");
  const svg14PosEn = $en("plot").innerHTML;
  const svg14PosZh = $zh("plot").innerHTML;
  assert.match(svg14PosEn, /class="offscale-label" data-offscale="above"/);
  assert.ok(svg14PosEn.includes("▲ sampled trough ≈ 126.85 (off-scale)"), `Expected positive off-scale label in EN: ${svg14PosEn}`);
  assert.ok(!svg14PosEn.includes("≥") && !svg14PosEn.includes(">=") && !svg14PosEn.includes("≤"));
  assert.match(svg14PosEn, /<desc\b[^>]*>.*Off-scale positive density branch.*sampled trough ≈ 126\.85/);
  assert.ok(svg14PosZh.includes("▲ 超界正分支 · 采样极小 ≈ 126.85"), `Expected positive off-scale label in ZH: ${svg14PosZh}`);
  const yBelow = Number(/data-offscale="below"[^>]*y="([0-9.]+)"/.exec(svg8En)[1]);
  const yAbove = Number(/data-offscale="above"[^>]*y="([0-9.]+)"/.exec(svg14PosEn)[1]);
  assert.ok(yBelow > 200 && yAbove < 60, `Below callout y (${yBelow}) must be near bottom, above (${yAbove}) near top`);

  // Copy-URL clipboard write verified non-empty and starting with "https://".
  enLab.dispatchHash("#g1/rank-14/w/fit");
  zhLab.dispatchHash("#g1/rank-14/w/fit");
  $en("copy-state").click();
  $zh("copy-state").click();
  await new Promise(r => setImmediate(r));
  assert.equal(enLab.clipboardWrites.length, 1);
  assert.ok(enLab.clipboardWrites[0].startsWith("https://"), `Clipboard write must start with https://, got ${enLab.clipboardWrites[0]}`);
  assert.equal(enLab.clipboardWrites[0], "https://ephemeral6.github.io/OpenSciLang/cosmogen.html?lang=en#g1/rank-14/w/fit");
  assert.equal($en("feedback").textContent, "Experiment link copied.");
  assert.equal(zhLab.clipboardWrites.length, 1);
  assert.equal(zhLab.clipboardWrites[0], "https://ephemeral6.github.io/OpenSciLang/zh/cosmogen.html#g1/rank-14/w/fit");
  assert.equal($zh("feedback").textContent, "已复制实验链接。");

  // Present-day marker cy coordinate in w view verified against w0 (not q0).
  // Plot box for 560px width: top=26, bottom=252, w-view yMin=-2.0, yMax=0.5.
  const yOfW = v => 252 - ((v - (-2.0)) / 2.5) * (252 - 26);
  const s14Fit = CG.summarize("rank-14");
  const svg14W = $en("plot").innerHTML;
  const dotMatch = /<circle class="marker-dot" cx="([0-9.]+)" cy="([0-9.]+)"/.exec(svg14W);
  const ringMatch = /<circle class="marker-ring" cx="([0-9.]+)" cy="([0-9.]+)"/.exec(svg14W);
  assert.ok(dotMatch && ringMatch, "Present-day marker circles must exist in w view");
  const dotCy = Number(dotMatch[2]);
  const ringCy = Number(ringMatch[2]);
  approx(dotCy, yOfW(s14Fit.w0), 0.2, "marker-dot cy must match w0");
  approx(ringCy, yOfW(s14Fit.w0), 0.2, "marker-ring cy must match w0");
  assert.ok(Math.abs(dotCy - yOfW(s14Fit.q0)) > 35, `marker-dot cy (${dotCy}) must NOT match q0 (${yOfW(s14Fit.q0)})`);

  // Rank 2 vs Rank 20 canonical E2 consistency near a = 0.5 and at exact dyadic poles.
  const l2Half = -Math.log10(2) / 2;
  const l20Half = Math.log10(2) / 4;
  const snap2Half = JSON.parse(JSON.stringify(CG.snapshot(2, "rho", l2Half)));
  const snap20Half = JSON.parse(JSON.stringify(CG.snapshot(20, "rho", l20Half)));
  approx(snap2Half.metrics.r_at_0_5 / 1.8147538266208198e17, 1, 1e-12, "Rank 2 -log10(2)/2 R(0.5)");
  assert.equal(snap2Half.metrics.r_at_0_5, snap20Half.metrics.r_at_0_5);
  // Exact dyadic poles (0.5 * 2^2 - 2 = 0 on Rank 2; 4^4 - 8^2 * 4 = 0 on Rank 20) still report exact +Infinity / NaN.
  const ev2Exact = CG.evalModel(2, 2, 0.5);
  const ev20Exact = CG.evalModel(20, 4, 8);
  assert.equal(ev2Exact.R, Infinity, "Rank 2 exact dyadic pole at a=2, D=0.5 must evaluate to +Infinity");
  assert.equal(ev20Exact.R, Infinity, "Rank 20 exact dyadic pole at a=4, D=8 must evaluate to +Infinity");
  assert.ok(Number.isNaN(ev2Exact.w) && Number.isNaN(ev20Exact.w));

  // Scaled small-root bracket for #g1/rank-2/rho/-1e-100 (|ln a_±| ≈ 1.517427e-50).
  const expectedScale2 = Math.sqrt(1e-100 * Math.LN10);
  const s2Tiny = CG.summarize(2, -1e-100);
  assert.equal(s2Tiny.poles.degenerate, false);
  assert.equal(s2Tiny.poles.past.length, 1);
  assert.equal(s2Tiny.poles.future.length, 1);
  approx(Math.abs(s2Tiny.poles.past[0].x) / expectedScale2, 1, 1e-12, "Rank 2 -1e-100 |ln a_-| ≈ 1.517e-50");
  approx(Math.abs(s2Tiny.poles.future[0].x) / expectedScale2, 1, 1e-12, "Rank 2 -1e-100 |ln a_+| ≈ 1.517e-50");
  assert.ok(Math.abs(s2Tiny.poles.past[0].x) < 2e-50 && Math.abs(s2Tiny.poles.future[0].x) < 2e-50);

  const s20Tiny = CG.summarize(20, 1e-100);
  const expectedScale20 = Math.sqrt(2e-100 * Math.LN10);
  approx(Math.abs(s20Tiny.poles.past[0].x) / expectedScale20, 1, 1e-12, "Rank 20 +1e-100 |ln a_-|");
  approx(Math.abs(s20Tiny.poles.future[0].x) / expectedScale20, 1, 1e-12, "Rank 20 +1e-100 |ln a_+|");

  // Log-space Big Rip cutoff for #g1/rank-12/rho/-1e-310 and #g1/rank-17/rho/-1e-310.
  const s12Tiny = CG.summarize(12, -1e-310);
  const s17Tiny = CG.summarize(17, -1e-310);
  assert.ok(Number.isFinite(s12Tiny.bigRipGyr), "Rank 12 -1e-310 Big Rip must be finite, not NaN");
  assert.ok(Number.isFinite(s17Tiny.bigRipGyr), "Rank 17 -1e-310 Big Rip must be finite, not NaN");
  approx(s12Tiny.bigRipGyr, 11314.6260, 0.05, "Rank 12 -1e-310 Big Rip Gyr");
  approx(s17Tiny.bigRipGyr, 11912.7775, 0.05, "Rank 17 -1e-310 Big Rip Gyr");
  enLab.dispatchHash("#g1/rank-12/rho/-1e-310");
  assert.equal($en("m-extra").textContent, "11314.63 Gyr");
  assert.ok(!$en("diag-box").textContent.includes("NaN"));
  enLab.dispatchHash("#g1/rank-17/rho/-1e-310");
  assert.equal($en("m-extra").textContent, "11912.78 Gyr");
  assert.ok(!$en("diag-box").textContent.includes("NaN"));

  // Normalization invariant evalModel(1, 1, 1e-110) returns R === 1 (not Infinity) and analytic w (not NaN).
  const ev1Under = CG.evalModel(1, 1, 1e-110);
  assert.equal(ev1Under.R, 1);
  assert.ok(!Number.isNaN(ev1Under.w));
  assert.equal(ev1Under.w, -Infinity);
  const ev11Under = CG.evalModel(11, 1, 1e-110);
  assert.equal(ev11Under.R, 1);
  assert.equal(ev11Under.w, -1);

  // sampleCurve(2, -1e-15) always contains exact a === 1 with R === 1 and w === -2/3.
  const sc2Near = CG.sampleCurve(2, -1e-15);
  assert.equal(sc2Near.degenerate, false);
  const ptExactOne = sc2Near.segments.flat().find(pt => pt.a === 1);
  assert.ok(ptExactOne, "sampleCurve(2, -1e-15) must include exact a === 1");
  assert.equal(ptExactOne.R, 1);
  approx(ptExactOne.w, -2 / 3, 1e-15, "sampleCurve(2, -1e-15) w(1) === -2/3");

  // Rank 13 at D = 1 aria-valuetext describes open-boundary threshold (EN & ZH).
  enLab.dispatchHash("#g1/rank-13/w/crit");
  zhLab.dispatchHash("#g1/rank-13/w/crit");
  assert.match($en("log10d").getAttribute("aria-valuetext"), /pole onset for D > 1; pole-free at D = 1/);
  assert.match($zh("log10d").getAttribute("aria-valuetext"), /D > 1 起出现奇点；D = 1 本身无奇点/);
});

test("critical double-pole evaluation, log-space asymptotes, dropdown labels, and raw-equation pole residuals", () => {
  // All 12 critical double-pole families (including Ranks 4, 7, 14 lo/hi, 18)
  // evaluate to exact R = Infinity, w = NaN at pole.a AND accurate finite positive R at x_* +- 1e-9.
  for (const rank of [1, 4, 6, 7, 8, 9, 10, 14, 15, 16, 18, 19]) {
    const m = CG.getModel(rank);
    for (const cp of m.criticalPoints) {
      const critOpts = {exactCritical: true, criticalToken: cp.token};
      for (const dVal of [cp.d, Math.pow(10, cp.log10D)]) {
        const p = CG.findPoles(rank, dVal, critOpts);
        assert.equal(p.all.length, 1, `Rank ${rank} ${cp.token} must have a single double pole`);
        const pole = p.all[0];
        assert.equal(pole.multiplicity, 2, `Rank ${rank} ${cp.token} must have multiplicity 2`);

        const evPole = CG.evalModel(rank, pole.a, dVal, critOpts);
        assert.equal(evPole.R, Infinity, `Rank ${rank} ${cp.token} at pole.a must return R = Infinity`);
        assert.ok(Number.isNaN(evPole.w), `Rank ${rank} ${cp.token} at pole.a must return w = NaN`);

        const evMinus = CG.evalModel(rank, Math.exp(pole.x - 1e-9), dVal, critOpts);
        const evPlus = CG.evalModel(rank, Math.exp(pole.x + 1e-9), dVal, critOpts);
        assert.ok(Number.isFinite(evMinus.R) && evMinus.R > 0, `Rank ${rank} ${cp.token} at x_*-1e-9 must have finite R > 0, got ${evMinus.R}`);
        assert.ok(Number.isFinite(evPlus.R) && evPlus.R > 0, `Rank ${rank} ${cp.token} at x_*+1e-9 must have finite R > 0, got ${evPlus.R}`);
        assert.ok(Math.abs(evMinus.R / evPlus.R - 1) < 1e-6, `Rank ${rank} ${cp.token} R(x_*+-1e-9) must be symmetric: ${evMinus.R} vs ${evPlus.R}`);
      }
    }
  }
  // Exact quadratic value check on Rank 4 at x = 0.5 +- 1e-9: f = 0.5 * (2e-9)^2 / 2 = 1e-18, f1 = 1/(2e).
  const d4Crit = CG.getModel(4).dCrit;
  const expectedR4Near = (1 / (2 * Math.E)) / 1e-18;
  approx(CG.evalModel(4, Math.exp(0.5 - 1e-9), d4Crit, {exactCritical: true}).R / expectedR4Near, 1, 1e-7, "Rank 4 R(0.5 - 1e-9)");
  approx(CG.evalModel(4, Math.exp(0.5 + 1e-9), d4Crit, {exactCritical: true}).R / expectedR4Near, 1, 1e-7, "Rank 4 R(0.5 + 1e-9)");

  // Closely spaced distinct roots slightly past dCrit must NOT be erased.
  for (const [rank, dVal] of [
    [4, CG.getModel(4).dCrit * (1 - 1e-10)],
    [7, CG.D_CRIT_RANK7 * (1 - 1e-10)],
    [14, CG.D_CRIT_RANK14_LO * (1 - 1e-10)],
    [14, CG.D_CRIT_RANK14_HI * (1 + 1e-10)],
    [18, CG.D_CRIT_RANK18 * (1 - 1e-10)]
  ]) {
    const p = CG.findPoles(rank, dVal);
    assert.equal(p.all.length, 2, `Rank ${rank} slightly past dCrit must keep 2 distinct roots`);
    assert.ok(p.all[1].x > p.all[0].x, `Rank ${rank} distinct roots must be ordered`);
    const midEv = CG.evalModel(rank, Math.exp(0.5 * (p.all[0].x + p.all[1].x)), dVal);
    assert.ok(Number.isFinite(midEv.R) && midEv.R < 0, `Rank ${rank} midpoint between split roots must have negative R, got ${midEv.R}`);
  }

  // Rank 13 log-space pole solver for #g1/rank-13/rho/1e-310 & Rank 3 extreme D = 1e-310.
  const s13Extreme = CG.summarize(13, 1e-310);
  assert.equal(s13Extreme.poles.future.length, 1);
  const p13 = s13Extreme.poles.future[0];
  approx(p13.x, 719.536769122066, 1e-9, "Rank 13 1e-310 ln(a)");
  approx(p13.log10a, 312.490848356207, 1e-9, "Rank 13 1e-310 log10(a)");
  const L13 = 1e-310 * Math.LN10;
  const res13 = Math.abs(Math.exp(p13.x + Math.log(L13)) - (p13.x - Math.log(p13.x + L13)));
  assert.ok(res13 < 1e-11 * Math.max(1, p13.x), `Rank 13 1e-310 log-space residual too large: ${res13}`);

  const snap13Ext = JSON.parse(JSON.stringify(CG.snapshot(13, "rho", 1e-310)));
  approx(snap13Ext.metrics.future_poles[0].x_ln_a, 719.536769122066, 1e-9, "Snapshot Rank 13 x_ln_a");
  approx(snap13Ext.metrics.future_poles[0].log10_a, 312.490848356207, 1e-9, "Snapshot Rank 13 log10_a");

  const p3Extreme = CG.findPoles(3, 1e-310);
  assert.equal(p3Extreme.past.length, 1);
  assert.equal(p3Extreme.future.length, 1);
  assert.ok(Number.isFinite(p3Extreme.past[0].x) && Number.isFinite(p3Extreme.past[0].log10a), "findPoles(3, 1e-310) past log coords must be finite");
  assert.ok(Number.isFinite(p3Extreme.future[0].x) && Number.isFinite(p3Extreme.future[0].log10a), "findPoles(3, 1e-310) future log coords must be finite");
  const expectedX3 = Math.sqrt(-Math.log(1e-310)) / Math.sqrt(1e-310);
  approx(Math.abs(p3Extreme.past[0].x) / expectedX3, 1, 1e-12, "findPoles(3, 1e-310) |x_past|");
  approx(p3Extreme.future[0].x / expectedX3, 1, 1e-12, "findPoles(3, 1e-310) x_future");

  // Near-critical slider value #g1/rank-2/rho/-1e-16 preserved losslessly (not snapped to -0.000/0).
  const enLab = createSimulatedLab("#g1/rank-2/rho/-1e-16", "en", 560);
  const $en = id => enLab.byId.get(id);
  assert.equal($en("log10d").step, "any", "Near-critical -1e-16 must use step=any");
  assert.equal($en("log10d").value, "-1e-16", "Near-critical -1e-16 must NOT snap to -0.000 or 0");
  assert.equal(Number($en("log10d").value), -1e-16);
  assert.equal(enLab.location.hash, "#g1/rank-2/rho/-1e-16");
  const s2Near = CG.summarize("rank-2", -1e-16);
  assert.equal(s2Near.poles.degenerate, false);
  assert.equal(s2Near.poles.past.length, 1);
  assert.equal(s2Near.poles.future.length, 1);
  assert.match($en("diag-box").textContent, /Past singularity/);
  const snap2Near = JSON.parse(JSON.stringify(CG.snapshot("rank-2", "rho", -1e-16)));
  assert.equal(snap2Near.selection.log10D, -1e-16);
  assert.equal(snap2Near.metrics.degenerate_normalization, false);
  assert.equal(snap2Near.metrics.past_poles.length, 1);
  assert.equal(snap2Near.metrics.future_poles.length, 1);

  // Also verify #g1/rank-13/rho/1e-310 renders corrected log₁₀(a) = 312.49 in diagnostics and 10^312.5 in summary (NOT 308.25).
  enLab.dispatchHash("#g1/rank-13/rho/1e-310");
  assert.ok($en("diag-box").textContent.includes("312.49"), `Expected 312.49 in diag-box, got: ${$en("diag-box").textContent}`);
  assert.ok(!$en("diag-box").textContent.includes("308.25"), "Must not display overflowed 308.25");
  assert.ok($en("summary-line").textContent.includes("10^312.5"), `Expected 10^312.5 in summary-line, got: ${$en("summary-line").textContent}`);

  // Accessibility HTML structure — no <output> nested inside <label>.
  for (const relPath of ["cosmogen.html", "zh/cosmogen.html"]) {
    const html = read(relPath);
    assert.ok(!/<label\b[^>]*>(?:(?!<\/label>)[\s\S])*?<output\b/i.test(html), `${relPath} must not nest <output> inside <label>`);
    assert.match(html, /<div class="slider-head">\s*<label for="log10d">log₁₀\(D\)<\/label>\s*<output for="log10d" id="d-readout"><\/output>\s*<\/div>/);
  }

  // Verify all 20 dropdown labels carry their model ID and short expression.
  const opts = $en("model").children;
  assert.equal(opts.length, 20);
  assert.equal(opts[0].textContent, "#1 · A/(D³a³−ln a)");
  for (let i = 0; i < 20; i++) {
    const m = CG.MODELS[i];
    assert.equal(opts[i].value, m.id, `Dropdown option ${i} value`);
    assert.equal(opts[i].textContent, `#${m.rank} · ${m.shortExpr}`, `Dropdown option ${i} label`);
  }

  // Custom-parameter future & past asymptotes on both sides of every critical boundary.
  const wInfCases = [
    [13, -0.5, -2 / 3, true], [13, 0, -2 / 3, true], [13, 0.1, Infinity, false], [13, 0.4, Infinity, false],
    [12, -0.1, -Infinity, false], [12, 0, -1, true], [12, 0.1, Infinity, false],
    [17, -0.1, -Infinity, false], [17, 0, -1, true], [17, 0.1, Infinity, false],
    [6, -0.5, (Math.pow(10, -0.5) - 3) / 3, true], [6, 0.4, (Math.pow(10, 0.4) - 3) / 3, false],
    [11, 0.2, (Math.pow(10, 0.2) - 3) / 3, true], [11, 0.5, (Math.pow(10, 0.5) - 3) / 3, false],
    [14, -0.4, (Math.pow(10, -0.4) - 3) / 3, true], [14, 0.2, (Math.pow(10, 0.2) - 3) / 3, true], [14, 0.6, (Math.pow(10, 0.6) - 3) / 3, false],
    [15, -0.3, (Math.pow(10, -0.6) - 3) / 3, true], [15, 0.1, (Math.pow(10, 0.2) - 3) / 3, true], [15, 0.3, (Math.pow(10, 0.6) - 3) / 3, false],
    [1, -0.4, 0, false], [1, 0.1, 0, false], [2, -0.2, Infinity, false], [2, 0.2, Infinity, false],
    [3, -0.2, Infinity, false], [3, 0.2, Infinity, false], [4, -0.4, -1 / 3, false], [4, 0.1, -1 / 3, false],
    [5, -0.5, -2 / 3, true], [5, 0.5, -2 / 3, true], [7, -0.4, Infinity, false], [7, 0.1, Infinity, false],
    [8, 0.2, -2 / 3, true], [8, 0.6, -2 / 3, true], [9, 0.1, -2 / 3, true], [9, 0.5, -2 / 3, true],
    [10, -0.3, -2 / 3, true], [10, 0.2, -2 / 3, true], [16, -0.4, -2 / 3, true], [16, 0.2, -2 / 3, true],
    [18, -0.4, Infinity, false], [18, 0.1, Infinity, false], [19, -0.4, -2 / 3, true], [19, 0.2, -2 / 3, true],
    [20, -0.2, Infinity, false], [20, 0.2, Infinity, false]
  ];
  for (const [rank, l10, expWInf, expFormal] of wInfCases) {
    const s = CG.summarize(rank, l10);
    if (Number.isFinite(expWInf)) {
      approx(s.wInf, expWInf, 1e-12, `Rank ${rank} at log10D=${l10} wInf`);
    } else {
      assert.equal(s.wInf, expWInf, `Rank ${rank} at log10D=${l10} wInf must be ${expWInf}`);
    }
    assert.equal(s.formalWInfAccel, expFormal, `Rank ${rank} at log10D=${l10} formalWInfAccel`);
    // Past asymptote (a -> 0+): all 20 families satisfy lim_{a -> 0+} w(a; D) = -1.
    const pastW = CG.wOfA(rank, 1e-6, Math.pow(10, l10));
    assert.ok(Math.abs(pastW - (-1)) < 0.05, `Rank ${rank} at log10D=${l10} past w(1e-6)=${pastW} vs -1`);
  }

  // Independent raw-equation residual & bracket sign-change check for every pole family
  // (catches halving Rank 9's past-pole coordinate or corrupting any other pole solver).
  const poleTestCases = [
    [1, 0.4, 0, 2], [2, 0.6, 1, 1], [3, 0.6, 1, 1], [4, 0.35, 0, 2], [6, 0.5, 0, 2],
    [7, 0.4, 0, 2], [8, 3.2, 0, 2], [9, 1.7, 0, 2], [9, 2.5, 1, 1], [10, 0.65, 0, 2],
    [13, 1.2, 0, 1], [13, 2.5, 1, 0], [14, 0.4, 0, 2], [14, 3.5, 2, 0], [15, 0.65, 0, 2],
    [16, 0.5, 0, 2], [18, 0.4, 0, 2], [19, 0.5, 0, 2], [20, 1.2, 1, 1]
  ];
  for (const [rank, D, expPast, expFuture] of poleTestCases) {
    const p = CG.findPoles(rank, D);
    assert.equal(p.past.length, expPast, `Rank ${rank} D=${D} past pole count`);
    assert.equal(p.future.length, expFuture, `Rank ${rank} D=${D} future pole count`);
    for (const pole of p.all) {
      assert.equal(pole.multiplicity, 1);
      const res = rawF(rank, Math.exp(pole.x), D);
      const scale = Math.max(1, Math.abs(pole.x), Math.abs(pole.a), D);
      assert.ok(Math.abs(res) < 1e-10 * scale, `Rank ${rank} D=${D} ${pole.side} pole x=${pole.x} residual=${res}`);
      const fLeft = rawF(rank, Math.exp(pole.x - 1e-7), D);
      const fRight = rawF(rank, Math.exp(pole.x + 1e-7), D);
      assert.ok(fLeft * fRight < 0, `Rank ${rank} D=${D} ${pole.side} pole x=${pole.x} missing sign change: ${fLeft}, ${fRight}`);
    }
  }
});

test("critical-point exact f_min=0, double-double normalization near D ln D=1, log-space curve splitting, scaled extreme-D ratios, full minimax precision, and rendered invariants", () => {
  const enLab = createSimulatedLab("#g1/rank-1/rho/crit", "en", 560);
  const zhLab = createSimulatedLab("#g1/rank-1/rho/crit", "zh", 560);
  const $en = id => enLab.byId.get(id);
  const $zh = id => zhLab.byId.get(id);

  // 1. Authoritative critical-point extremum semantics:
  // Strictly concave denominators (Ranks 8 & 9, f'' = -D/a^2 < 0) MUST report f_max === 0 (never f_min!),
  // while convex denominators (1, 4, 6, 7, 10, 14, 15, 16, 18, 19) MUST report f_min === 0,
  // with warning class in BOTH EN and ZH UI and matching JSON snapshot fields.
  const critDoubleHashes = [
    [1, "#g1/rank-1/rho/crit", Math.exp(1 / 3), "min"],
    [4, "#g1/rank-4/rho/crit", Math.exp(0.5), "min"],
    [6, "#g1/rank-6/rho/crit", Math.exp(Math.exp(0.5)), "min"],
    [7, "#g1/rank-7/rho/crit", Math.exp(0.27241628590666134), "min"],
    [8, "#g1/rank-8/rho/crit", Math.E, "max"],
    [9, "#g1/rank-9/rho/crit", Math.exp(0.5), "max"],
    [10, "#g1/rank-10/rho/crit", Math.E, "min"],
    [14, "#g1/rank-14/rho/crit-lo", null, "min"],
    [14, "#g1/rank-14/rho/crit-hi", null, "min"],
    [15, "#g1/rank-15/rho/crit", Math.exp(Math.exp(2 / 3)), "min"],
    [16, "#g1/rank-16/rho/crit", Math.E, "min"],
    [18, "#g1/rank-18/rho/crit", Math.exp(0.4441302288239666), "min"],
    [19, "#g1/rank-19/rho/crit", Math.exp(1.5), "min"]
  ];
  for (const [rank, hash, expectedAExt, expectedKind] of critDoubleHashes) {
    const parsed = CG.parseHash(hash);
    assert.equal(parsed.exactCritical, true, `${hash}: must parse as exactCritical`);
    const critOpts = {exactCritical: parsed.exactCritical, criticalToken: parsed.criticalToken};
    const s = CG.summarize(rank, parsed.log10D, critOpts);
    assert.equal(s.extremumKind, expectedKind, `${hash}: extremumKind must be ${expectedKind}`);
    assert.equal(s.fExtremum, 0, `${hash}: summarize().fExtremum must be exact 0`);
    if (expectedKind === "max") {
      assert.equal(s.fMax, 0, `${hash}: summarize().fMax must be exact 0`);
      assert.equal(s.fMin, null, `${hash}: concave rank MUST NOT report fMin`);
      assert.equal(s.aMin, null, `${hash}: concave rank MUST NOT report aMin`);
      if (expectedAExt !== null) approx(s.aMax, expectedAExt, 1e-12, `${hash}: authoritative aMax`);
    } else {
      assert.equal(s.fMin, 0, `${hash}: summarize().fMin must be exact 0, got ${s.fMin}`);
      assert.equal(s.fMax, null, `${hash}: convex rank MUST NOT report fMax`);
      assert.equal(s.aMax, null, `${hash}: convex rank MUST NOT report aMax`);
      if (expectedAExt !== null) approx(s.aMin, expectedAExt, 1e-12, `${hash}: authoritative aMin`);
    }
    const snap = JSON.parse(JSON.stringify(CG.snapshot(rank, "rho", parsed.log10D, "en", "F5", null, critOpts)));
    assert.equal(snap.metrics.f_extremum_kind, expectedKind, `${hash}: exported f_extremum_kind`);
    assert.equal(snap.metrics.f_extremum, 0, `${hash}: exported f_extremum === 0`);
    if (expectedKind === "max") {
      assert.equal(snap.metrics.f_max, 0, `${hash}: exported metrics.f_max must be exact 0`);
      assert.equal(snap.metrics.f_min, null, `${hash}: exported metrics.f_min must be null for concave rank`);
    } else {
      assert.equal(snap.metrics.f_min, 0, `${hash}: exported metrics.f_min must be exact 0`);
      assert.equal(snap.metrics.f_max, null, `${hash}: exported metrics.f_max must be null for convex rank`);
    }

    const expectedLabel = expectedKind === "max" ? "f_max" : "f_min";
    enLab.dispatchHash(hash);
    zhLab.dispatchHash(hash);
    assert.equal($en("m-extra-label").textContent, expectedLabel, `${hash}: EN extra label must show ${expectedLabel}`);
    assert.equal($en("m-extra").textContent, "0", `${hash}: EN displayed ${expectedLabel} must be exact "0"`);
    assert.equal($en("m-extra").className, "warn", `${hash}: EN critical double-pole ${expectedLabel} must render warn class`);
    assert.equal($zh("m-extra-label").textContent, expectedLabel, `${hash}: ZH extra label must show ${expectedLabel}`);
    assert.equal($zh("m-extra").textContent, "0", `${hash}: ZH displayed ${expectedLabel} must be exact "0"`);
    assert.equal($zh("m-extra").className, "warn", `${hash}: ZH critical double-pole ${expectedLabel} must render warn class`);
  }

  // 2. Cancellation-resistant Rank 9 and Rank 13 on BOTH representable float64 sides of e^Omega.
  const dBelow = Math.pow(10, 0.24630720147342255);
  assert.equal(dBelow, 1.7632228343518965);
  const ev9Below = CG.evalModel(9, 0.5, dBelow);
  approx(ev9Below.f1, -2.8469590701441728e-16, 1e-28, "Rank 9 f(1) just below e^Omega");
  approx(ev9Below.R, 3.942212352365843e-16, 1e-28, "Rank 9 R(0.5) just below e^Omega");
  const s9Below = CG.summarize(9, 0.24630720147342255);
  approx(s9Below.poles.future[0].x, 1.959046445815407e-16, 1e-26, "Rank 9 nearest future pole x > 0");
  enLab.dispatchHash("#g1/rank-9/rho/0.24630720147342255");
  assert.match($en("diag-box").textContent, /Future singularity onset/);
  const ev9Above = CG.evalModel(9, 0.5, 1.763222834351897);
  approx(ev9Above.f1, 4.112555185454909e-16, 1e-28, "Rank 9 f(1) just above e^Omega");
  assert.ok(ev9Above.f1 > 0 && ev9Above.R < 0);
  for (const rank of [9, 13]) {
    const sAbove = CG.summarize(rank, Math.log10(1.763222834351897));
    assert.ok(!sAbove.poles.degenerate && sAbove.poles.past.length === 1 && sAbove.poles.past[0].x < 0 && !sAbove.checks.F1);
  }

  // 3. Log-space pole ordering in sampleCurve & expm1(-x) redshift for #g1/rank-2/rho/-1e-100 & #g1/rank-20/rho/1e-100.
  for (const [rank, l10, hash] of [
    [2, -1e-100, "#g1/rank-2/rho/-1e-100"],
    [20, 1e-100, "#g1/rank-20/rho/1e-100"]
  ]) {
    const sc = CG.sampleCurve(rank, l10);
    assert.equal(sc.degenerate, false);
    assert.equal(sc.segments.length, 2, `${hash}: outer negative branches must stay separate`);
    assert.equal(sc.subResolutionBranches.length, 1, `${hash}: inner sub-resolution branch must be flagged`);
    assert.equal(sc.subResolutionBranches[0].containsPresent, true);
    for (const seg of sc.segments) {
      for (const pt of seg) {
        assert.notEqual(pt.a, 1, `${hash}: outer branch must NEVER include a = 1`);
        assert.ok(pt.R < 0, `${hash}: outer branch must remain strictly negative, got R=${pt.R} at a=${pt.a}`);
      }
    }
    enLab.dispatchHash(hash);
    const svgHtml = $en("plot").innerHTML;
    assert.equal((svgHtml.match(/<polyline class="curve"/g) || []).length, 2, `${hash}: SVG must render 2 separated outer curves`);
    assert.match(svgHtml, /data-subres="present"/, `${hash}: SVG must note sub-resolution inner branch`);
    assert.match(svgHtml, /class="marker-dot"/, `${hash}: isolated present-day marker must still render`);
    assert.ok(!$en("diag-box").textContent.includes("z = 0.00"), `${hash}: redshift must NOT round to z = 0.00`);
    assert.match($en("diag-box").textContent, /z = \d\.\d{2}e−50/, `${hash}: redshift must use scientific notation via expm1(-x)`);
  }

  // 4. Extreme-D overflow-safe roots and scaled ratios: findPoles(14, 1e-310) & evalModel(1/19/4/7/10/16/18, 0.5, huge D).
  const p14Tiny = CG.findPoles(14, 1e-310);
  assert.equal(p14Tiny.degenerate, false);
  assert.equal(p14Tiny.past.length, 0);
  assert.equal(p14Tiny.future.length, 2, "findPoles(14, 1e-310) must find BOTH future poles");
  approx(p14Tiny.future[0].x, -Math.log(1e-310), 1e-9, "findPoles(14, 1e-310) first future pole x ≈ -ln(D)");
  assert.equal(p14Tiny.future[1].side, "future");

  const ev1Huge = CG.evalModel(1, 0.5, 1e110);
  approx(ev1Huge.R, 8, 1e-12, "evalModel(1, 0.5, 1e110).R ≈ 8");
  approx(ev1Huge.w, 0, 1e-12, "evalModel(1, 0.5, 1e110).w === 0");
  const ev19Huge = CG.evalModel(19, 0.5, 1e110);
  approx(ev19Huge.R, 2, 1e-12, "evalModel(19, 0.5, 1e110).R ≈ 2");
  approx(ev19Huge.w, -2 / 3, 1e-12, "evalModel(19, 0.5, 1e110).w === -2/3");
  approx(CG.evalModel(4, 0.5, 1e160).R, 4, 1e-12, "evalModel(4, 0.5, 1e160).R ≈ 4");
  approx(CG.evalModel(7, 0.5, 1e110).R, Math.pow(2, 2.5), 1e-12, "evalModel(7, 0.5, 1e110).R ≈ 2^2.5");
  approx(CG.evalModel(10, 0.5, 1e110).R, 2, 1e-12, "evalModel(10, 0.5, 1e110).R ≈ 2");
  approx(CG.evalModel(16, 0.5, 1e160).R, 2, 1e-12, "evalModel(16, 0.5, 1e160).R ≈ 2");
  approx(CG.evalModel(18, 0.5, 1e160).R, Math.SQRT2, 1e-12, "evalModel(18, 0.5, 1e160).R ≈ sqrt(2)");

  // 5. Full binary64 minimax gaps (> 12 significant digits) in both model metadata and 20-row exported JSON snapshot.
  const fullSnap = JSON.parse(JSON.stringify(CG.snapshot(6, "w", undefined, "en", "F5")));
  assert.equal(fullSnap.all_models.length, 20);
  for (const r of [6, 7, 9, 13, 15, 18]) {
    const computed = CG.computeMinimaxGap(r).gap;
    const stored = CG.getModel(r).minimaxGap;
    const exported = fullSnap.all_models[r - 1].minimax_w_gap;
    approx(stored, computed, 1e-15, `Rank ${r} stored minimax gap matches full binary64`);
    assert.equal(exported, stored, `Rank ${r} exported all_models minimax_w_gap matches stored`);
    assert.notEqual(exported, Number(exported.toFixed(6)), `Rank ${r} minimax gap must not be rounded to 6 decimals`);
    assert.notEqual(exported, Number(exported.toFixed(12)), `Rank ${r} minimax gap must retain > 12 decimal digits`);
  }

  // 6. Rank 15 stationary-point exponent (D^2 formula) verified inside sampleCurve.
  const d15 = 0.85;
  const expectedAStar15 = Math.exp((-3 * Math.log(d15)) / (d15 * d15));
  const sc15 = CG.sampleCurve(15, Math.log10(d15));
  const ptStar15 = sc15.segments.flat().find(pt => Math.abs(pt.a - expectedAStar15) < 1e-14);
  assert.ok(ptStar15, `Rank 15 sampleCurve at D=${d15} must include exact stationary point a_* = exp(-3 ln D / D^2)`);
  approx(ptStar15.w, -1, 1e-13, "Rank 15 stationary point must satisfy w(a_*) = -1");

  // 7. Independent off-fit evaluation across ALL 20 models (including Rank 13 at D = 3 > 2).
  for (const aVal of [0.5, 2.0]) {
    const d13 = 3.0;
    const refF = rawF(13, aVal, d13);
    const refF1 = rawF(13, 1, d13);
    const ev13 = CG.evalModel(13, aVal, d13);
    approx(ev13.R, refF1 / refF, 1e-12, `Rank 13 off-fit D=3 a=${aVal} R`);
    const eps = 1e-6;
    const refW = -1 + (rawF(13, aVal * Math.exp(eps), d13) - rawF(13, aVal * Math.exp(-eps), d13)) / (6 * eps * refF);
    approx(ev13.w, refW, 1e-8, `Rank 13 off-fit D=3 a=${aVal} w`);
  }
  for (let rank = 1; rank <= 20; rank++) {
    const dOff = rank === 13 ? 3.0 : (rank === 9 ? 0.75 : (rank === 8 ? 1.4 : 1.35));
    const aOff = 0.65;
    const refF = rawF(rank, aOff, dOff);
    const refF1 = rawF(rank, 1, dOff);
    const ev = CG.evalModel(rank, aOff, dOff);
    approx(ev.R, refF1 / refF, 1e-11, `Rank ${rank} off-fit D=${dOff} a=${aOff} R`);
    const eps = 1e-6;
    const refW = -1 + (rawF(rank, aOff * Math.exp(eps), dOff) - rawF(rank, aOff * Math.exp(-eps), dOff)) / (6 * eps * refF);
    approx(ev.w, refW, 1e-7, `Rank ${rank} off-fit D=${dOff} a=${aOff} w`);
  }

  // 8. SVG w = -1/3 acceleration reference line y-coordinate verified geometrically (not shifted to -1/2).
  enLab.dispatchHash("#g1/rank-1/w/fit");
  const wSvg = $en("plot").innerHTML;
  const vbMatch = /^0 0 (\d+) (\d+)$/.exec($en("plot").getAttribute("viewBox"));
  assert.ok(vbMatch);
  const svgH = Number(vbMatch[2]);
  const topY = 26, bottomY = svgH - 40;
  const expectedYAccel = bottomY - ((-1 / 3 - (-2.0)) / (0.5 - (-2.0))) * (bottomY - topY);
  const accelLine = /<line class="ref-accel"[^>]*y1="([0-9.]+)"[^>]*y2="([0-9.]+)"/.exec(wSvg);
  assert.ok(accelLine, "w(a) SVG must render ref-accel reference line");
  approx(Number(accelLine[1]), expectedYAccel, 0.15, "ref-accel y1 must map from w = -1/3");
  approx(Number(accelLine[2]), expectedYAccel, 0.15, "ref-accel y2 must map from w = -1/3");

  // 9. Skip link href="#main" and target <main id="main"> verified in BOTH EN and ZH pages.
  for (const relPath of ["cosmogen.html", "zh/cosmogen.html"]) {
    const html = read(relPath);
    assert.match(html, /<a class="skip" href="#main"/, `${relPath} skip link must target #main`);
    assert.match(html, /<main id="main"/, `${relPath} must define <main id="main">`);
  }

  // 10. Rendered #m-q0 displays exact computed q_0 for Rank 1 (−0.4242) and Rank 14 (+0.0746 with warn class).
  enLab.dispatchHash("#g1/rank-1/w/fit");
  zhLab.dispatchHash("#g1/rank-1/w/fit");
  assert.equal($en("m-q0").textContent, "−0.4242");
  assert.equal($zh("m-q0").textContent, "−0.4242");
  assert.equal($en("m-q0").className, "");
  enLab.dispatchHash("#g1/rank-14/w/fit");
  zhLab.dispatchHash("#g1/rank-14/w/fit");
  assert.equal($en("m-q0").textContent, "+0.0746");
  assert.equal($zh("m-q0").textContent, "+0.0746");
  assert.equal($en("m-q0").className, "warn");
});

test("unified critical-extremum residual, snapshot URL parity, extreme Rank 9 solver, blocked asymptotes, full-precision exports, and survivor copy", () => {
  const enLab = createSimulatedLab("#g1/rank-1/w/fit", "en", 560);
  const zhLab = createSimulatedLab("#g1/rank-1/w/fit", "zh", 560);
  const $en = id => enLab.byId.get(id);
  const $zh = id => zhLab.byId.get(id);

  // 1. Numeric hashes strictly on the pole-free side of dCrit never snap to double poles.
  const h14Safe = "#g1/rank-14/rho/0.46689399147313665";
  const p14Safe = CG.parseHash(h14Safe);
  assert.equal(p14Safe.valid, true);
  assert.equal(p14Safe.exactCritical, false);
  const s14Safe = CG.summarize(p14Safe.id, p14Safe.log10D, {exactCritical: p14Safe.exactCritical});
  assert.deepEqual(s14Safe.poles.past, [], `${h14Safe} must have NO past poles`);
  assert.deepEqual(s14Safe.poles.future, [], `${h14Safe} must have NO future poles`);
  assert.equal(s14Safe.poles.all.length, 0);
  assert.equal(s14Safe.checks.F1, true, `${h14Safe} must pass F1`);
  assert.equal(s14Safe.matchedCriticalPoint, null);
  enLab.dispatchHash(h14Safe);
  assert.equal(enLab.location.hash, h14Safe);
  assert.equal($en("scope-pill").textContent, "Custom D");
  assert.ok(!$en("diag-box").textContent.includes("Double past pole"), `${h14Safe} must not claim a double past pole`);

  const h19Safe = "#g1/rank-19/rho/-0.21714724095162588";
  const p19Safe = CG.parseHash(h19Safe);
  assert.equal(p19Safe.valid, true);
  assert.equal(p19Safe.exactCritical, false);
  const s19Safe = CG.summarize(p19Safe.id, p19Safe.log10D, {exactCritical: p19Safe.exactCritical});
  assert.deepEqual(s19Safe.poles.past, [], `${h19Safe} must have NO past poles`);
  assert.deepEqual(s19Safe.poles.future, [], `${h19Safe} must have NO future poles`);
  assert.equal(s19Safe.poles.all.length, 0);
  assert.equal(s19Safe.checks.F1, true, `${h19Safe} must pass F1`);
  assert.equal(s19Safe.checks.F2, true, `${h19Safe} must pass F2`);
  assert.equal(s19Safe.checks.F3, true, `${h19Safe} must pass F3`);
  assert.equal(s19Safe.checks.F4, true, `${h19Safe} must pass F4`);
  assert.equal(s19Safe.matchedCriticalPoint, null);
  enLab.dispatchHash(h19Safe);
  assert.equal(enLab.location.hash, h19Safe);
  assert.equal($en("scope-pill").textContent, "Custom D");
  assert.match($en("diag-box").textContent, /pole-free at this D/);

  // Explicit /crit presets still display exact analytical critical tangency.
  enLab.dispatchHash("#g1/rank-14/rho/crit");
  assert.equal($en("m-extra-label").textContent, "f_min");
  assert.equal($en("m-extra").textContent, "0");
  assert.equal($en("m-extra").className, "warn");
  assert.match($en("diag-box").textContent, /Double past pole tangency/);

  enLab.dispatchHash("#g1/rank-19/rho/crit");
  assert.equal($en("m-extra-label").textContent, "f_min");
  assert.equal($en("m-extra").textContent, "0");
  assert.equal($en("m-extra").className, "warn");
  assert.match($en("diag-box").textContent, /Double future pole tangency/);

  // 2. Unified 106-bit double-double critical-extremum consistency across all 6 near-critical numeric hashes.
  const twoSimplePoleHashes = [
    {rank: 1, l10: -0.30380524554097144, expFMin: -3.27182367449e-17, expX1: null, expX2: null},
    {rank: 4, l10: -0.36766223878361654, expFMin: -5.44926136863e-17, expX1: null, expX2: null},
    {rank: 7, l10: -0.31891336053426395, expFMin: -9.89376540217e-17, expX1: 0.2724162792634871, expX2: 0.2724162925498357},
    {rank: 18, l10: -0.3266102480712532, expFMin: -4.23086506303e-17, expX1: 0.4441302241920752, expX2: 0.444130233455858}
  ];
  for (const {rank, l10, expFMin, expX1, expX2} of twoSimplePoleHashes) {
    const s = CG.summarize(rank, l10);
    assert.equal(s.poles.future.length, 2, `Rank ${rank} at ${l10} must have 2 simple future poles`);
    assert.equal(s.poles.future[0].multiplicity, 1);
    assert.equal(s.poles.future[1].multiplicity, 1);
    assert.ok(s.poles.future[0].x < s.poles.future[1].x, `Rank ${rank} at ${l10} must have distinct simple poles`);
    if (expX1 !== null) approx(s.poles.future[0].x, expX1, 1e-13, `Rank ${rank} x_-`);
    if (expX2 !== null) approx(s.poles.future[1].x, expX2, 1e-13, `Rank ${rank} x_+`);
    assert.ok(typeof s.fMin === "number" && s.fMin < 0, `Rank ${rank} at ${l10} must have fMin < 0, got ${s.fMin}`);
    assert.ok(Math.abs(s.fMin - expFMin) / Math.abs(expFMin) < 1e-9, `Rank ${rank} fMin=${s.fMin} expected ${expFMin}`);
    const curve = CG.sampleCurve(rank, l10);
    assert.equal(curve.segments.length, 3, `Rank ${rank} at ${l10} must split into 3 curve segments around the 2 poles`);
    const inner = curve.segments[1];
    assert.ok(inner.length > 0, `Rank ${rank} inner branch must have samples`);
    for (const pt of inner) {
      assert.ok(Number.isFinite(pt.R) && pt.R < 0, `Rank ${rank} inner density must be finite negative, got ${pt.R} at a=${pt.a}`);
      assert.ok(Number.isFinite(pt.w), `Rank ${rank} inner w must be finite, got ${pt.w} at a=${pt.a}`);
    }
  }

  for (const [rank, l10, expFMax] of [
    [8, 0.4342944819032518, -6.87446530276e-17],
    [9, 0.2171472409516259, -4.16957397525e-17]
  ]) {
    const s = CG.summarize(rank, l10);
    assert.deepEqual(s.poles.all, [], `Rank ${rank} at ${l10} must be pole-free`);
    assert.ok(typeof s.fMax === "number" && s.fMax < 0, `Rank ${rank} at ${l10} must have fMax < 0, got ${s.fMax}`);
    assert.ok(Math.abs(s.fMax - expFMax) / Math.abs(expFMax) < 1e-9, `Rank ${rank} fMax=${s.fMax} expected ${expFMax}`);
    const atPeak = CG.evalModel(rank, s.aMax, s.D, s.lnD, {exactCritical: false, log10D: l10});
    assert.ok(Number.isFinite(atPeak.R) && atPeak.R > 0, `Rank ${rank} peak density must be finite positive, got ${atPeak.R}`);
    assert.ok(Number.isFinite(atPeak.w), `Rank ${rank} peak w must be finite, got ${atPeak.w}`);
    const curve = CG.sampleCurve(rank, l10);
    assert.equal(curve.segments.length, 1, `Rank ${rank} at ${l10} must remain a single continuous branch`);
    for (const pt of curve.segments[0]) {
      assert.ok(Number.isFinite(pt.R) && pt.R > 0, `Rank ${rank} sampled density must be finite positive, got ${pt.R}`);
      assert.ok(Number.isFinite(pt.w), `Rank ${rank} sampled w must be finite, got ${pt.w}`);
    }
  }

  // 3. Snapshot URL round-trip parity: never silently promote numeric log10D to /crit.
  const snap14Num = CG.snapshot(14, "rho", CG.getModel(14).log10DCrit, "en", "F5");
  assert.equal(snap14Num.selection.paramToken, String(CG.getModel(14).log10DCrit));
  assert.equal(snap14Num.selection.atCriticalPoint, null);
  assert.equal(snap14Num.selection.dIsSymbolicApprox, false);
  assert.equal(snap14Num.metrics.poles.double_poles.length, 0, "Numeric log10DCrit must not promote to an exact double pole");
  const parsed14Num = CG.parseHash(snap14Num.experiment.slice(snap14Num.experiment.indexOf("#")));
  assert.equal(parsed14Num.valid, true);
  assert.equal(parsed14Num.exactCritical, false);
  const reSnap14Num = CG.snapshot(parsed14Num.id, parsed14Num.view, parsed14Num.log10D, "en", parsed14Num.stageId, null, {
    exactCritical: parsed14Num.exactCritical,
    criticalToken: parsed14Num.criticalToken
  });
  assert.deepEqual(reSnap14Num.current_checks, snap14Num.current_checks);
  assert.deepEqual(reSnap14Num.metrics.poles, snap14Num.metrics.poles);

  // 4. Public pole finder numerical domain (Rank 9 extreme D = 1e307, Rank 15 huge D, Ranks 7 & 18 tiny D).
  const p9Extreme = CG.findPoles(9, 1e307);
  assert.equal(p9Extreme.degenerate, false);
  assert.equal(p9Extreme.past.length, 1);
  assert.equal(p9Extreme.future.length, 1);
  approx(p9Extreme.future[0].x, 714.1527723268952, 1e-11, "findPoles(9, 1e307) future x_ln_a");
  const lnD9Ext = Math.log(1e307);
  const res9Ext = p9Extreme.future[0].x - lnD9Ext - Math.log(lnD9Ext + p9Extreme.future[0].x);
  assert.ok(Math.abs(res9Ext) < 1e-12, `findPoles(9, 1e307) future residual=${res9Ext}`);
  approx(p9Extreme.past[0].x, -lnD9Ext, 1e-11, "findPoles(9, 1e307) past x_ln_a");

  const p15Huge = CG.findPoles(15, 1e155);
  assert.equal(p15Huge.degenerate, false);
  assert.deepEqual(p15Huge.past, []);
  assert.deepEqual(p15Huge.present, []);
  assert.deepEqual(p15Huge.future, []);
  assert.deepEqual(p15Huge.all, []);

  const p7Tiny = CG.findPoles(7, 1e-104);
  assert.equal(p7Tiny.past.length, 0);
  assert.equal(p7Tiny.future.length, 2);
  assert.ok(p7Tiny.future[0].x > 0 && Math.abs(p7Tiny.future[0].x / 1e-312 - 1) < 1e-12,
    `findPoles(7, 1e-104) first x must be ~1e-312, got ${p7Tiny.future[0].x}`);
  const x2_7 = p7Tiny.future[1].x;
  const res7 = 3 * Math.log(1e-104) + (Math.exp(x2_7) + 2) * x2_7 - Math.log(x2_7);
  assert.ok(Math.abs(res7) < 1e-10, `findPoles(7, 1e-104) second root residual=${res7}`);

  const p18Tiny = CG.findPoles(18, 1e-155);
  assert.equal(p18Tiny.past.length, 0);
  assert.equal(p18Tiny.future.length, 2);
  assert.ok(p18Tiny.future[0].x > 0 && Math.abs(p18Tiny.future[0].x / 1e-310 - 1) < 1e-12,
    `findPoles(18, 1e-155) first x must be ~1e-310, got ${p18Tiny.future[0].x}`);
  const x2_18 = p18Tiny.future[1].x;
  const res18 = 2 * Math.log(1e-155) + Math.exp(x2_18) * x2_18 - Math.log(x2_18);
  assert.ok(Math.abs(res18) < 1e-10, `findPoles(18, 1e-155) second root residual=${res18}`);

  // 5. Blocked/formal w_inf labeling for ALL finite future-pole models (including Rank 20) in EN & ZH readout and table.
  enLab.dispatchHash("#g1/rank-20/rho/fit");
  zhLab.dispatchHash("#g1/rank-20/rho/fit");
  assert.equal($en("m-winf").textContent, "+∞ (blocked)");
  assert.equal($en("m-winf").className, "warn");
  assert.equal($zh("m-winf").textContent, "+∞（受阻）");
  assert.equal($zh("m-winf").className, "warn");
  const enR20Row = $en("model-rows").children.find(tr => tr.dataset.id === "rank-20");
  const zhR20Row = $zh("model-rows").children.find(tr => tr.dataset.id === "rank-20");
  assert.equal(enR20Row.children[5].textContent, "+∞ (blocked)", "EN comparison table Rank 20 w_inf must be marked blocked");
  assert.equal(zhR20Row.children[5].textContent, "+∞（受阻）", "ZH comparison table Rank 20 w_inf must be marked blocked");

  // 6. Dynamic DELTA_1 derivation and affirmative survivor statements (Ranks 5 & 11, 2 of 20) in EN & ZH HTML.
  const audit = CG.verifyMinimaxGaps(1e-12);
  assert.equal(audit.ok, true);
  assert.ok(Math.abs(audit.delta1Residual) < 1e-14, `DELTA_1 residual=${audit.delta1Residual}`);
  approx(CG.DELTA_1_Y * Math.exp(CG.DELTA_1_Y) - (CG.DELTA_1_Y + 1) * (CG.DELTA_1_Y + 2), 0, 1e-14, "y e^y = (y+1)(y+2)");
  approx(CG.DELTA_1, 1 / (3 * (1 + CG.DELTA_1_Y)), 1e-15, "DELTA_1 = 1 / (3*(1+y))");
  const enHtml = read("cosmogen.html");
  const zhHtml = read("zh/cosmogen.html");
  for (const [relPath, html] of [["cosmogen.html", enHtml], ["zh/cosmogen.html", zhHtml]]) {
    assert.ok(html.includes("y e^y = (y+1)(y+2)"), `${relPath} must document y e^y = (y+1)(y+2)`);
    assert.ok(html.includes("Δ₁ = 1 / [3(1+y)]"), `${relPath} must document Δ₁ = 1 / [3(1+y)]`);
    assert.ok(html.includes("20 → 19 → 18 → 10 → 3 → 2"), `${relPath} must state the 20→2 survivor count cascade`);
  }
  assert.ok(
    enHtml.includes("Ranks 5 and 11 survive all five background stages"),
    "cosmogen.html must affirmatively state that Ranks 5 and 11 survive all five background stages"
  );
  assert.ok(
    zhHtml.includes("幸存的第 5 名与第 11 名在背景层面全局无奇点"),
    "zh/cosmogen.html must affirmatively state that Ranks 5 and 11 survive all five background stages"
  );

  // 7. Full binary64 precision verification (1e-13) of EVERY exported numeric field in all_models[] against independent raw formulas.
  const extremumKinds = {1: "min", 4: "min", 5: "min", 6: "min", 7: "min", 8: "max", 9: "max", 10: "min", 11: "min", 14: "min", 15: "min", 16: "min", 18: "min", 19: "min"};
  const rawW0 = (rank, D) => {
    const lnD = Math.log(D);
    switch (rank) {
      case 1: case 7: return -1 / (3 * D * D * D);
      case 2: case 3: case 20: return -2 / 3;
      case 4: return -1 / 3 - 1 / (3 * D * D);
      case 5: return -1 + (D - 1) / (3 * (D - lnD));
      case 6: return -1 + (D - 1 / D) / 3;
      case 8: return -(D + 2) / 3;
      case 9: return -1 + (D - 1) / (3 * (D * lnD - 1));
      case 10: return -2 / 3 - 1 / (3 * D * D * D);
      case 11: return -1;
      case 12: return -1 + (2 / 3) * lnD;
      case 13: return -1 + (D * (lnD * lnD + 1) - 1) / (3 * (D * lnD - 1));
      case 14: return -1 + (D * D - 1) / (3 * (D - lnD));
      case 15: return -1 + (D * D - 1 / D) / 3;
      case 16: case 18: return -2 / 3 - 1 / (3 * D * D);
      case 17: return -1 + lnD;
      case 19: return -1 + (D * D * D - 1) / (3 * (D * D * D - lnD));
      default: throw new Error("unexpected rank");
    }
  };
  const snapAll = JSON.parse(JSON.stringify(CG.snapshot("rank-1", "w", undefined, "en", "F5")));
  assert.equal(snapAll.all_models.length, 20);
  for (const [rank, , , , , expLog10D, expH, expOm, expS8] of REF_TABLE2_META) {
    const expKind = extremumKinds[rank] || null;
    const row = snapAll.all_models[rank - 1];
    const D = Math.pow(10, expLog10D);
    const expW0 = rawW0(rank, D);
    const expQ0 = 0.5 * (expOm + (1 + 3 * expW0) * (1 - expOm));
    const expR05 = rawF(rank, 1, D) / rawF(rank, 0.5, D);
    assert.equal(row.rank, rank);
    assert.equal(row.log10D, expLog10D);
    assert.equal(row.h, expH);
    assert.equal(row.omega_m, expOm);
    assert.equal(row.s8, expS8);
    approx(row.w0, expW0, 1e-13, `all_models[${rank - 1}].w0`);
    approx(row.q0, expQ0, 1e-13, `all_models[${rank - 1}].q0`);
    approx(row.r_at_0_5, expR05, 1e-13, `all_models[${rank - 1}].r_at_0_5`);
    assert.equal(row.f_extremum_kind, expKind, `all_models[${rank - 1}].f_extremum_kind`);
    if (expKind === "max") {
      assert.equal(row.f_min, null);
      assert.equal(row.a_min, null);
      assert.ok(typeof row.f_max === "number" && Number.isFinite(row.f_max));
    }
  }

  // 8. Clicking each SVG cascade bar (F0..F5) updates the active stage and hash in both EN and ZH.
  enLab.dispatchHash("#g1/rank-1/cascade/fit/F5");
  zhLab.dispatchHash("#g1/rank-1/cascade/fit/F5");
  for (const lab of [enLab, zhLab]) {
    const $l = id => lab.byId.get(id);
    for (const stageId of ["F0", "F1", "F2", "F3", "F4", "F5"]) {
      const bars = $l("plot").querySelectorAll("[data-stage]");
      assert.equal(bars.length, 6, "Cascade SVG must render all 6 clickable stage bars");
      const targetBar = bars.find(b => b.getAttribute("data-stage") === stageId);
      assert.ok(targetBar, `SVG cascade bar ${stageId} must exist`);
      targetBar.click();
      assert.equal(lab.location.hash, `#g1/rank-1/cascade/fit/${stageId}`, `Clicking SVG bar ${stageId} must update hash to ${stageId}`);
      const activeChip = $l("cascade-detail").querySelector(`[data-stage-chip="${stageId}"]`);
      assert.equal(activeChip.getAttribute("aria-pressed"), "true", `Stage chip ${stageId} must be aria-pressed=true after clicking SVG bar ${stageId}`);
      assert.match($l("plot").innerHTML, new RegExp(`class="bar-fill active" data-stage="${stageId}"`), `SVG bar ${stageId} must carry active class`);
    }
  }
});

test("double-double log10D normalization, zero-tolerance presets, 106-bit E2 poles, representable overflows, adaptive diagnostics, and CSS/HTML layout invariants", () => {
  const enLab = createSimulatedLab("#g1/rank-9/rho/0.2463072014734226", "en", 560);
  const zhLab = createSimulatedLab("#g1/rank-9/rho/0.2463072014734226", "zh", 560);
  const $en = id => enLab.byId.get(id);
  const $zh = id => zhLab.byId.get(id);

  // 1. Preserve log10D through 106-bit double-double D*ln(D) - 1 on Ranks 9 & 13.
  for (const rank of [9, 13]) {
    for (const [l10, expF1, expSide] of [
      [0.24630720147342255, -1.495188981002244e-16, "future"],
      [0.24630720147342258, 2.707749793404962e-17, "past"],
      [0.2463072014734226, 2.036738939683237e-16, "past"]
    ]) {
      const s = CG.summarize(rank, l10);
      const snap = CG.snapshot(rank, "rho", l10, "en", "F5");
      const ev = CG.evalModel(rank, 0.5, s.D, s.lnD, {log10D: l10});
      assert.equal(s.poles.degenerate, false);
      assert.equal(snap.metrics.degenerate_normalization, false);
      approx(ev.f1, expF1, 1e-28, `Rank ${rank} f(1) at log10D=${l10}`);
      if (expSide === "past") {
        assert.ok(ev.f1 > 0 && s.poles.past.length === 1 && s.poles.past[0].x < 0 && !s.checks.F1);
      } else {
        assert.ok(ev.f1 < 0 && s.poles.past.length === 0 && s.poles.future.length >= 1 && s.poles.future[0].x > 0 && s.checks.F1);
      }
    }
  }
  assert.ok(!$en("diag-box").textContent.includes("Degenerate normalization"));
  assert.match($en("diag-box").textContent, /Past singularity/);
  assert.match($zh("diag-box").textContent, /过去奇点/);

  // 2. Zero-tolerance exactCritical & exactDegenerate guards across all APIs and lossless round-trips.
  const r14 = CG.getModel(14);
  for (const fn of [
    () => CG.snapshot(1, "rho", 0, "en", "F5", null, {exactCritical: true}),
    () => CG.summarize(1, 0, {exactCritical: true}),
    () => CG.formatHash(1, "rho", 0, "F5", {exactCritical: true}),
    () => CG.sampleCurve(1, 0, {exactCritical: true}),
    () => CG.snapshot(5, "w", 0, "en", "F5", null, {exactCritical: true}),
    () => CG.snapshot(14, "rho", r14.criticalPoints[1].log10D, "en", "F5", null, {exactCritical: true, criticalToken: "crit-lo"})
  ]) {
    assert.throws(fn, {name: "RangeError", message: /exactCritical option does not match supplied log10D/});
  }
  for (const rank of [2, 3, 20]) {
    for (const fn of [
      () => CG.snapshot(rank, "rho", 5e-13, "en", "F5", null, {exactCritical: true}),
      () => CG.summarize(rank, -5e-13, {exactCritical: true}),
      () => CG.formatHash(rank, "rho", 5e-13, "F5", {exactCritical: true}),
      () => CG.evalModel(rank, 0.5, 1 + 1e-13, {exactCritical: true}),
      () => CG.findPoles(rank, 1 + 1e-13, {exactCritical: true})
    ]) {
      assert.throws(fn, RangeError);
    }
  }
  for (const m of CG.MODELS) {
    for (const cp of m.criticalPoints) {
      const shifted = cp.log10D + (cp.log10D === 0 ? 5e-13 : 1e-13);
      assert.throws(
        () => CG.snapshot(m.rank, "rho", shifted, "en", "F5", null, {exactCritical: true, criticalToken: cp.token}),
        RangeError
      );
      const snap = CG.snapshot(m.rank, "rho", cp.log10D, "en", "F5", null, {exactCritical: true, criticalToken: cp.token});
      const parsed = CG.parseHash(snap.experiment.slice(snap.experiment.indexOf("#")));
      assert.equal(parsed.valid, true);
      assert.equal(parsed.exactCritical, true);
      assert.equal(parsed.log10D, cp.log10D);
      assert.deepEqual(CG.snapshot(parsed.id, parsed.view, parsed.log10D, "en", parsed.stageId, null, parsed), snap);
    }
  }
  for (const rank of [9, 13]) {
    for (const fn of [
      () => CG.snapshot(rank, "rho", 0.2463072014734226, "en", "F5", null, {exactDegenerate: true}),
      () => CG.summarize(rank, 0.2463072014734226, {exactDegenerate: true}),
      () => CG.formatHash(rank, "rho", 0.2463072014734226, "F5", {exactDegenerate: true}),
      () => CG.sampleCurve(rank, 0.2463072014734226, {exactDegenerate: true}),
      () => CG.findPoles(rank, CG.D_DEG_LOG + 1e-12, {exactDegenerate: true})
    ]) {
      assert.throws(fn, RangeError);
    }
    const degSnap = CG.snapshot(rank, "rho", CG.LOG10_D_DEG_9_13, "en", "F5", null, {exactDegenerate: true});
    assert.equal(degSnap.selection.paramToken, "degen");
    assert.equal(degSnap.metrics.degenerate_normalization, true);
    assert.equal(degSnap.metrics.q0, null);
    assert.equal(degSnap.metrics.w0, null);
    assert.equal(degSnap.metrics.r_at_0_5, null);
    const parsedDeg = CG.parseHash(degSnap.experiment.slice(degSnap.experiment.indexOf("#")));
    assert.equal(parsedDeg.valid, true);
    assert.equal(parsedDeg.exactDegenerate, true);
    assert.equal(parsedDeg.log10D, CG.LOG10_D_DEG_9_13);
    assert.deepEqual(CG.snapshot(parsedDeg.id, parsedDeg.view, parsedDeg.log10D, "en", parsedDeg.stageId, null, parsedDeg), degSnap);
  }
  for (const rank of [2, 3, 20]) {
    assert.throws(() => CG.snapshot(rank, "rho", 5e-13, "en", "F5", null, {exactDegenerate: true}), RangeError);
    const degSnap = CG.snapshot(rank, "rho", 0, "en", "F5", null, {exactDegenerate: true});
    assert.equal(degSnap.selection.paramToken, "degen");
    const parsedDeg = CG.parseHash(degSnap.experiment.slice(degSnap.experiment.indexOf("#")));
    assert.equal(parsedDeg.valid, true);
    assert.equal(parsedDeg.exactDegenerate, true);
    assert.deepEqual(CG.snapshot(parsedDeg.id, parsedDeg.view, parsedDeg.log10D, "en", parsedDeg.stageId, null, parsedDeg), degSnap);
  }
  for (const nonDegRank of [1, 4, 5, 6, 7, 8, 10, 11, 12, 14, 15, 16, 17, 18, 19]) {
    assert.throws(() => CG.snapshot(nonDegRank, "rho", 0, "en", "F5", null, {exactDegenerate: true}), RangeError);
    assert.equal(CG.parseHash(`#g1/rank-${nonDegRank}/rho/degen`).valid, false);
  }

  // 3. 106-bit E2 near-pole evaluation & representable overflow regressions (Ranks 6, 15, 20).
  for (const [l10R2, refR05] of [
    [-0.15051499783199063, +8.725176841017588e15],
    [-0.15051499783199060, +1.8147538266208198e17],
    [-0.15051499783199057, -9.653434087858742e15],
    [-0.15051499783199054, -4.701666400598341e15]
  ]) {
    const s2 = CG.summarize(2, l10R2);
    const s20 = CG.summarize(20, -0.5 * l10R2);
    assert.ok(Number.isFinite(s2.r05) && Number.isFinite(s20.r05));
    assert.equal(Math.sign(s2.r05), Math.sign(refR05));
    assert.equal(Math.sign(s20.r05), Math.sign(refR05));
    assert.ok(Math.abs(s2.r05 - refR05) / Math.abs(refR05) < 1e-6);
    assert.ok(Math.abs(s20.r05 - refR05) / Math.abs(refR05) < 1e-6);
  }
  const r20Tiny = CG.rOfA(20, 1e-310);
  const d20Fit = CG.getModel(20).dFit;
  approx(r20Tiny, 1 - d20Fit * d20Fit, 1e-12, "CG.rOfA(20, 1e-310)");
  const r15Overflow = CG.rOfA(15, 1.0725, 100);
  assert.ok(Math.abs(r15Overflow - 1.0641220253682416e-304) / 1.0641220253682416e-304 < 1e-10);
  const p6Tiny = CG.findPoles(6, 1e-305);
  assert.equal(p6Tiny.future.length, 2);
  assert.ok(Math.abs(p6Tiny.future[1].x - 1.411829548420718e308) / 1.411829548420718e308 < 1e-12);
  const p15Tiny = CG.findPoles(15, 1e-200);
  assert.equal(p15Tiny.future[0].x, 1e-200);
  assert.equal(p15Tiny.future[1].x, Infinity);
  assert.equal(p15Tiny.future[1].log10A, Infinity);
  assert.equal(p15Tiny.future[1].overflow, true);
  const p15Fin = CG.findPoles(15, 1e-150);
  const x2_150 = p15Fin.future[1].x;
  assert.ok(Number.isFinite(x2_150) && x2_150 > 1e300);
  assert.ok(Math.abs(Math.log(1e-150) + (1e-150 * 1e-150) * x2_150 - Math.log(x2_150)) < 1e-10);

  // 4. Adaptive diagnostic precision & distinct multi-pole display (EN & ZH).
  enLab.dispatchHash("#g1/rank-20/rho/fit");
  zhLab.dispatchHash("#g1/rank-20/rho/fit");
  assert.ok($en("diag-box").textContent.includes("z = 0.76") && $zh("diag-box").textContent.includes("z = 0.76"));
  const s9Small = CG.summarize(9, 0.2465);
  const z9Exact = Math.expm1(-s9Small.poles.past[0].x);
  enLab.dispatchHash("#g1/rank-9/rho/0.2465");
  zhLab.dispatchHash("#g1/rank-9/rho/0.2465");
  for (const diag of [$en("diag-box").textContent, $zh("diag-box").textContent]) {
    assert.ok(!diag.includes("z = 0.00)") && !diag.includes("z = 0.00）") && !diag.includes("−0.00)") && !diag.includes("−0.00）"));
    const zDisp = Number(/z = ([0-9.e−-]+)/.exec(diag)[1].replace(/−/g, "-"));
    const rDisp = Number(/R\(0\.5\) = (−[0-9.e−-]+)/.exec(diag)[1].replace(/−/g, "-"));
    assert.ok(Math.abs(zDisp - z9Exact) / z9Exact < 0.01);
    assert.ok(rDisp < 0 && Math.abs(rDisp - s9Small.r05) / Math.abs(s9Small.r05) < 0.01);
  }
  enLab.dispatchHash(`#g1/rank-14/rho/${r14.criticalPoints[1].log10D + 1e-13}`);
  const r14Pair = /Two past singularities at a = ([^ ]+) and ([^:]+):/.exec($en("diag-box").textContent);
  assert.ok(r14Pair && r14Pair[1] !== r14Pair[2]);

  for (const [hash, enRe, zhRe] of [
    ["#g1/rank-14/rho/0.4668939914731377", /Past poles\s+([0-9.]+),\s*([0-9.]+)/, /过去奇点\s+([0-9.]+),\s*([0-9.]+)/],
    [`#g1/rank-14/rho/${r14.criticalPoints[0].log10D - 1e-13}`, /Future poles\s+([0-9.]+),\s*([0-9.]+)/, /未来奇点\s+([0-9.]+),\s*([0-9.]+)/]
  ]) {
    enLab.dispatchHash(hash);
    zhLab.dispatchHash(hash);
    for (const [lab, re] of [[enLab, enRe], [zhLab, zhRe]]) {
      const m = re.exec(lab.byId.get("summary-line").textContent);
      assert.ok(m && m[1] !== m[2], `Distinct poles required for ${hash}`);
    }
  }
  enLab.dispatchHash("#g1/rank-9/rho/degen");
  assert.ok($en("summary-line").textContent.includes("Degenerate f(1)=0"));
  assert.ok($en("diag-box").textContent.includes("Degenerate normalization"));

  // 5. CSS & HTML layout invariants: .table-wrap overflow-x: auto, opaque .chart-key swatches, visible .curve, preset mapping.
  const css = read("web/experiments/cosmogen.css").replace(/\/\*[\s\S]*?\*\//g, "");
  assert.match(/\.table-wrap\s*\{([^}]*)\}/.exec(css)[1], /overflow-x\s*:\s*auto\b/);
  assert.doesNotMatch(/\.table-wrap\s*\{([^}]*)\}/.exec(css)[1], /overflow-x\s*:\s*hidden\b/);
  assert.match(/\.chart-key\s*\{([^}]*)\}/.exec(css)[1], /color\s*:\s*#[0-9a-f]{6}\b/i);
  assert.match(/\.chart-key\s+i\.dash\s*\{([^}]*)\}/.exec(css)[1], /border-top\s*:\s*2px\s+dashed\s+currentColor\b/);
  for (const [view, expectedCount] of [["w", 4], ["rho", 4], ["cascade", 2]]) {
    enLab.dispatchHash(`#g1/rank-1/${view}/fit`);
    zhLab.dispatchHash(`#g1/rank-1/${view}/fit`);
    for (const lab of [enLab, zhLab]) {
      const keyEl = lab.byId.get("chart-key");
      assert.equal(keyEl.children.length, expectedCount);
      for (const span of keyEl.children) {
        const icon = span.children[0];
        const colorVal = icon.className === "dash" ? icon.style.color : icon.style.background;
        assert.match(colorVal, /^#[0-9a-f]{6}$/i);
      }
    }
  }
  const curveRules = [...css.matchAll(/([^{}@]+)\{([^{}]+)\}/g)]
    .map(m => ({selector: m[1].trim(), body: m[2].trim()}))
    .filter(r => /(?:^|[\s,>+~])(?:\.curve|polyline|path)(?:$|[\s,.:#\[>+~])/.test(r.selector));
  assert.ok(curveRules.length > 0);
  for (const rule of curveRules) {
    assert.doesNotMatch(rule.body, /\b(?:display\s*:\s*none|visibility\s*:\s*hidden|opacity\s*:\s*0(?:\.0+)?(?:\s*;|\s*$)|stroke\s*:\s*(?:none|transparent)|stroke-opacity\s*:\s*0(?:\.0+)?(?:\s*;|\s*$))/i);
  }
  const plotCurveRule = curveRules.find(r => r.selector.includes(".curve"));
  assert.match(plotCurveRule.body, /\bstroke\s*:\s*#[0-9a-f]{3,6}\b/i);
  assert.match(plotCurveRule.body, /\bstroke-width\s*:\s*[1-9]/i);

  for (const relPath of ["cosmogen.html", "zh/cosmogen.html"]) {
    const html = read(relPath);
    const found = [];
    for (const bm of html.matchAll(/<button\b([^>]*\bdata-preset="([^"]+)"[^>]*)>([\s\S]*?)<\/button>/g)) {
      const targetRank = Number(/^rank-([1-9]|1[0-9]|20)$/.exec(bm[2])[1]);
      const labelText = bm[3].replace(/<[^>]+>/g, "").trim();
      assert.equal(targetRank, Number(/^#(\d+)\b/.exec(labelText)[1]));
      const zhMatch = /\bdata-zh="([^"]+)"/.exec(bm[1]);
      if (zhMatch) assert.equal(targetRank, Number(/^#(\d+)\b/.exec(zhMatch[1])[1]));
      found.push(targetRank);
    }
    assert.deepEqual(found, [1, 14, 20, 12, 5]);
  }
});

test("universal 106-bit simple-pole DD, unified ddLnD poles, strict parameter consistency, hash underflow rejection, mobile CSS bounds, and SVG <desc> parity", () => {
  // 1. Universal 106-bit double-double denominator evaluation near ordinary simple poles.
  // Exact 65-digit Python Decimal references at a = 0.5 for Ranks 3, 9, and 13:
  const simplePoleRefs = [
    [3, -0.12254915496931125, -2.57744220603101255279e17],
    [9, 0.389577583035497, -6.61233216593099587850e15],
    [13, 0.4329417353491736, -9.18674656410174702763e16]
  ];
  for (const [rank, l10, refR05] of simplePoleRefs) {
    const s = CG.summarize(rank, l10);
    assert.ok(Number.isFinite(s.r05), `Rank ${rank} R(0.5) at ${l10} must be finite, got ${s.r05}`);
    assert.equal(Math.sign(s.r05), Math.sign(refR05), `Rank ${rank} R(0.5) sign at ${l10}`);
    assert.ok(
      Math.abs(s.r05 - refR05) / Math.abs(refR05) < 1e-13,
      `Rank ${rank} R(0.5) at ${l10}: got ${s.r05}, ref ${refR05}`
    );
    const ev = CG.evalModel(rank, 0.5, s.D, s.lnD, {log10D: l10});
    assert.equal(ev.R, s.r05);
  }
  // Points immediately on both sides of simple poles across ALL 16 pole-bearing models:
  const nearPoleModels = [
    [1, -0.4], [2, -0.15], [3, -0.12254915496931125], [4, -0.5], [6, -0.3], [7, -0.4],
    [8, 0.5], [9, 0.389577583035497], [10, -0.2], [13, 0.4329417353491736],
    [14, 0.5], [15, -0.2], [16, -0.3], [18, -0.4], [19, -0.3], [20, 0.15]
  ];
  for (const [rank, l10] of nearPoleModels) {
    const s = CG.summarize(rank, l10);
    assert.ok(s.poles.all.length >= 1, `Rank ${rank} at ${l10} must have at least one simple pole`);
    const p = s.poles.all[0];
    const rLeft = CG.evalModel(rank, p.a * (1 - 1e-13), s.D, s.lnD, {log10D: l10}).R;
    const rRight = CG.evalModel(rank, p.a * (1 + 1e-13), s.D, s.lnD, {log10D: l10}).R;
    assert.ok(Number.isFinite(rLeft) && Number.isFinite(rRight), `Rank ${rank} both sides of pole must be finite`);
    assert.ok(rLeft * rRight < 0, `Rank ${rank} simple pole at a=${p.a} must flip sign across +-1e-13 (${rLeft} vs ${rRight})`);
  }

  // 2. Unified authoritative 106-bit ddLnD across pole finder, evaluator, classifier, and sampler.
  const s2Neg12 = CG.summarize(2, -1e-12);
  assert.equal(s2Neg12.poles.past.length, 1);
  approx(s2Neg12.poles.past[0].a, 0.9999984825734463, 1e-15, "Rank 2 log10D=-1e-12 past pole a");
  const r2Below = CG.evalModel(2, 0.99999848257, s2Neg12.D, s2Neg12.lnD, {log10D: s2Neg12.log10D}).R;
  const r2Above = CG.evalModel(2, 0.99999848258, s2Neg12.D, s2Neg12.lnD, {log10D: s2Neg12.log10D}).R;
  assert.ok(0.99999848257 < s2Neg12.poles.past[0].a && r2Below < 0, "0.99999848257 lies below past pole with R < 0");
  approx(r2Below, -220156.3420698751, 1e-4, "Rank 2 R(0.99999848257)");
  assert.ok(0.99999848258 > s2Neg12.poles.past[0].a && r2Above > 0, "0.99999848258 lies above past pole with R > 0");
  // Strict sign agreement on both sides of every reported pole across +-1e-12, +-1e-13, +-1e-15 for Ranks 2 & 20.
  for (const rank of [2, 20]) {
    for (const l10 of [-1e-12, 1e-12, -1e-13, 1e-13, -1e-15, 1e-15]) {
      const s = CG.summarize(rank, l10);
      const expectPoles = rank === 2 ? l10 < 0 : l10 > 0;
      if (!expectPoles) {
        assert.deepEqual(s.poles.all, [], `Rank ${rank} at ${l10} must be pole-free`);
        continue;
      }
      assert.equal(s.poles.past.length, 1);
      assert.equal(s.poles.future.length, 1);
      for (const [pole, expectLeftNeg] of [[s.poles.past[0], true], [s.poles.future[0], false]]) {
        const rL = CG.evalModel(rank, pole.a - 2e-15, s.D, s.lnD, {log10D: l10}).R;
        const rR = CG.evalModel(rank, pole.a + 2e-15, s.D, s.lnD, {log10D: l10}).R;
        assert.equal(rL < 0, expectLeftNeg, `Rank ${rank} l10=${l10} left of ${pole.side} pole sign`);
        assert.equal(rR > 0, expectLeftNeg, `Rank ${rank} l10=${l10} right of ${pole.side} pole sign`);
      }
    }
  }

  // 3. Reject contradictory API arguments before any exact-preset fast path.
  assert.throws(() => CG.findPoles(1, 1, CG.parseHash("#g1/rank-1/w/crit")), RangeError);
  assert.throws(() => CG.findPoles(9, 2, CG.parseHash("#g1/rank-9/w/degen")), RangeError);
  assert.throws(() => CG.evalModel(2, 0.5, 1, Math.log(2)), RangeError);
  assert.throws(() => CG.rOfA(2, 0.5, 1, Math.log(2)), RangeError);
  assert.throws(() => CG.wOfA(2, 0.5, 1, Math.log(2)), RangeError);
  assert.throws(() => CG.evalModel(1, 0.5, 1, CG.parseHash("#g1/rank-1/w/crit")), RangeError);
  assert.throws(() => CG.evalModel(9, 0.5, 2, CG.parseHash("#g1/rank-9/w/degen")), RangeError);
  assert.throws(() => CG.summarize(1, 0.5, {log10D: -0.130}), RangeError);
  assert.throws(() => CG.snapshot(1, "w", 0.5, "en", "F5", null, {log10D: -0.130}), RangeError);
  assert.throws(() => CG.sampleCurve(1, 0.5, {log10D: -0.130}), RangeError);

  // 4. Reject nonzero numeric hash tokens that underflow to 0 / -0.
  for (const underflowHash of ["#g1/rank-12/w/-1e-400", "#g1/rank-2/w/1e-400", "#g1/rank-12/w/-1e-350", "#g1/rank-12/w/-1e-324"]) {
    const parsed = CG.parseHash(underflowHash);
    assert.equal(parsed.valid, false, `${underflowHash} must be rejected, not silently converted to log10D=0`);
    assert.equal(parsed.id, "rank-1");
    assert.equal(parsed.log10D, CG.getModel("rank-1").log10D);
  }
  for (const zeroHash of ["#g1/rank-12/w/0", "#g1/rank-12/w/-0", "#g1/rank-12/w/0.0", "#g1/rank-12/w/0e-400"]) {
    const parsed = CG.parseHash(zeroHash);
    assert.equal(parsed.valid, true, `${zeroHash} denotes mathematical zero and must remain valid`);
    assert.equal(parsed.log10D, 0);
  }
  const underflowLab = createSimulatedLab("#g1/rank-12/w/-1e-400", "en");
  assert.equal(underflowLab.byId.get("model").value, "rank-1", "Controller must fall back safely on underflowed hash");
  assert.equal(underflowLab.byId.get("scope-pill").textContent, "Table 2 fit");
  assert.ok(underflowLab.byId.get("d-readout").textContent.includes("−0.130"), "Fallback must use Rank 1 fit, not log10D=0");

  // 5. Mobile CSS breakpoint switches layout grids (.cg-lab & .notes-grid) to single column (1fr) and avoids wide fixed min-width on .cg-lab.
  const css = read("web/experiments/cosmogen.css").replace(/\/\*[\s\S]*?\*\//g, "");
  const mobileMediaBlocks = [];
  const mediaRe = /@media\s*\(\s*max-width\s*:\s*(\d+)px\s*\)\s*\{([\s\S]*?)\n\}/g;
  let mm;
  while ((mm = mediaRe.exec(css)) !== null) {
    if (Number(mm[1]) <= 900) mobileMediaBlocks.push(mm[2]);
  }
  assert.ok(mobileMediaBlocks.length > 0, "cosmogen.css must declare a mobile @media(max-width: <=900px) block");
  const mobileCss = mobileMediaBlocks.join("\n");
  for (const cls of [".cg-lab", ".notes-grid"]) {
    const re = new RegExp(`\\${cls}\\s*\\{([^}]*)\\}`);
    const match = re.exec(mobileCss);
    assert.ok(match, `Mobile @media block must include ${cls}`);
    assert.match(
      match[1],
      /grid-template-columns\s*:\s*(?:minmax\(\s*0\s*,\s*1fr\s*\)|1fr)\s*(?:;|$)/,
      `${cls} must switch to a single column (1fr / minmax(0,1fr)) on mobile, got: ${match[1]}`
    );
    assert.doesNotMatch(match[1], /repeat\s*\(\s*2\b/i, `${cls} must NOT stay 2 columns on mobile`);
  }
  const cgLabRuleRe = /(?:^|[}\s,])\.cg-lab\s*\{([^}]*)\}/g;
  let labMatch;
  let cgLabRuleCount = 0;
  while ((labMatch = cgLabRuleRe.exec(css)) !== null) {
    cgLabRuleCount++;
    for (const mw of labMatch[1].matchAll(/\bmin-width\s*:\s*([0-9.]+)\s*(px|rem|em|vw|ch)\b/gi)) {
      const val = Number(mw[1]);
      const unit = mw[2].toLowerCase();
      const approxPx = unit === "px" ? val : (unit === "rem" || unit === "em") ? val * 16 : unit === "ch" ? val * 8 : val * 3.2;
      assert.ok(approxPx <= 320, `.cg-lab must not declare min-width wider than 320px (found ${mw[0]})`);
    }
  }
  assert.ok(cgLabRuleCount > 0, "cosmogen.css must declare .cg-lab rules");

  // 6. Accessibility: SVG <desc id="plot-desc"> and aria-describedby cover curves/bars, reference lines, and poles in EN & ZH.
  const enLab = createSimulatedLab("#g1/rank-20/w/fit", "en", 560);
  const zhLab = createSimulatedLab("#g1/rank-20/w/fit", "zh", 560);
  for (const [langTag, lab, wTok, rTok, cTok] of [
    ["EN", enLab, /w = −1.*w_DE = −1\/3.*pole/i, /R = 1.*R = 0.*pole/i, /F0: 20.*F5: 2/],
    ["ZH", zhLab, /w = −1.*w_DE = −1\/3.*奇点/, /R = 1.*R = 0.*奇点/, /F0: 20.*F5: 2/]
  ]) {
    const $l = id => lab.byId.get(id);
    for (const [view, tok] of [["w", wTok], ["rho", rTok], ["cascade", cTok]]) {
      lab.dispatchHash(`#g1/rank-20/${view}/fit`);
      assert.equal($l("plot").getAttribute("aria-describedby"), "plot-desc summary-line", `${langTag} ${view} aria-describedby`);
      const descMatch = /<desc id="plot-desc">([\s\S]*?)<\/desc>/.exec($l("plot").innerHTML);
      assert.ok(descMatch, `${langTag} ${view} SVG must emit <desc id="plot-desc">`);
      assert.match(descMatch[1], tok, `${langTag} ${view} <desc> must describe curves/bars, reference lines, and poles`);
    }
  }
});

test("present-day w(1) DD precision near D*ln(D)=1, strict near-unity parameter guards, Rank 3 overflow-safe density, and unified SVG marker/<desc> visibility", () => {
  // 1. Direct-D evaluation of w(1) for Ranks 9 and 13 at D_DEG_LOG and its immediate binary64 neighbors
  //    against 75-digit Decimal reference values.
  const nextBinary64 = (x, delta) => {
    const buf = new ArrayBuffer(8);
    const f64 = new Float64Array(buf);
    const u64 = new BigUint64Array(buf);
    f64[0] = x;
    u64[0] += BigInt(delta);
    return f64[0];
  };
  const degNeighbors = [
    ["nextDown(D_DEG_LOG)", nextBinary64(CG.D_DEG_LOG, -1), -8.93611763226891125e14, -1.55764576867662275e15],
    ["D_DEG_LOG", CG.D_DEG_LOG, 4.02036018241362500e15, 7.00784981173367200e15],
    ["nextUp(D_DEG_LOG)", nextBinary64(CG.D_DEG_LOG, 1), 6.18612030667476000e14, 1.07829647244358462e15]
  ];
  for (const [label, d, w9Ref, w13Ref] of degNeighbors) {
    for (const [rank, ref] of [[9, w9Ref], [13, w13Ref]]) {
      const ev = CG.evalModel(rank, 1, d);
      assert.ok(Number.isFinite(ev.w), `Rank ${rank} w(1) at ${label} must be finite`);
      assert.equal(Math.sign(ev.w), Math.sign(ref), `Rank ${rank} w(1) sign at ${label}`);
      assert.ok(
        Math.abs(ev.w - ref) / Math.abs(ref) < 1e-12,
        `Rank ${rank} w(1) at ${label}: got ${ev.w}, ref ${ref}`
      );
      assert.equal(CG.wOfA(rank, 1, d), ev.w);
    }
  }

  // 2. Reject contradictory near-unity (D, lnD, opts.log10D) arguments while preserving D === 1 tiny-lnD support.
  const dAbove = 1 + 1e-13;
  const dBelow = 1 - 1e-13;
  for (const fn of [
    () => CG.findPoles(2, dAbove, -Math.log(dAbove)),
    () => CG.evalModel(2, 0.5, dAbove, -Math.log(dAbove)),
    () => CG.findPoles(2, dAbove, 0),
    () => CG.findPoles(2, dBelow, Math.log(dAbove)),
    () => CG.evalModel(2, 0.5, dAbove, {log10D: -Math.log10(dAbove)}),
    () => CG.findPoles(2, dAbove, 2 * Math.log(dAbove)),
    () => CG.findPoles(2, 1, 1e-12),
    () => CG.evalModel(2, 0.5, 1.0, 1e-16 * Math.LN10, {log10D: -1e-16})
  ]) {
    assert.throws(fn, RangeError);
  }
  const s2Tiny = CG.summarize(2, -1e-16);
  assert.equal(s2Tiny.poles.past.length, 1);
  assert.equal(s2Tiny.poles.future.length, 1);
  const ev2Tiny = CG.evalModel(2, 0.5, 1.0, -1e-16 * Math.LN10, {log10D: -1e-16});
  assert.ok(Number.isFinite(ev2Tiny.R) && ev2Tiny.R < 0);

  // 3. Rank 3 log-space normalized density R(a) when denominator D*a^(a^D) overflows binary64.
  const r3RefLog = 1.65775796740577475e-308;
  const r3RefFloat = 1.65775796740590123e-308;
  const sc3End = CG.sampleCurve(3, 0.77).segments[0].at(-1);
  assert.equal(sc3End.a, 3);
  assert.ok(Number.isFinite(sc3End.R) && sc3End.R > 0, "Rank 3 R(3) at log10D=0.77 must stay representable");
  assert.ok(
    Math.abs(sc3End.R - r3RefLog) / r3RefLog < 1e-12,
    `Rank 3 sampleCurve R(3) at log10D=0.77: got ${sc3End.R}, ref ${r3RefLog}`
  );
  const r3Direct = CG.rOfA(3, 3, Math.pow(10, 0.77));
  assert.ok(
    Math.abs(r3Direct - r3RefFloat) / r3RefFloat < 1e-12,
    `Rank 3 rOfA(3, 3, 10^0.77): got ${r3Direct}, ref ${r3RefFloat}`
  );
  const r3Subnormal = CG.rOfA(3, 3, Math.pow(10, 0.773));
  assert.ok(r3Subnormal > 0 && r3Subnormal < 2.2250738585072014e-308, `Rank 3 subnormal R(3) at log10D=0.773: got ${r3Subnormal}`);

  // 4. Unified present-day marker visibility and bilingual <desc> announcement for off-scale vs on-scale w(1).
  const enLab = createSimulatedLab("#g1/rank-5/w/fit", "en", 560);
  const zhLab = createSimulatedLab("#g1/rank-5/w/fit", "zh", 560);
  const offScaleHashes = [
    "#g1/rank-1/w/crit",
    "#g1/rank-7/w/crit",
    "#g1/rank-9/w/crit",
    "#g1/rank-15/w/2"
  ];
  for (const hash of offScaleHashes) {
    enLab.dispatchHash(hash);
    zhLab.dispatchHash(hash);
    const enSvg = enLab.byId.get("plot").innerHTML;
    const zhSvg = zhLab.byId.get("plot").innerHTML;
    assert.doesNotMatch(enSvg, /class="marker-(?:dot|ring)"/, `${hash} EN must not draw off-scale present-day marker`);
    assert.doesNotMatch(zhSvg, /class="marker-(?:dot|ring)"/, `${hash} ZH must not draw off-scale present-day marker`);
    const enDesc = /<desc id="plot-desc">([\s\S]*?)<\/desc>/.exec(enSvg)[1];
    const zhDesc = /<desc id="plot-desc">([\s\S]*?)<\/desc>/.exec(zhSvg)[1];
    assert.match(enDesc, /off-scale.*no present-day dot is drawn/i, `${hash} EN <desc> must state off-scale and no drawn dot`);
    assert.doesNotMatch(enDesc, /with present-day marker/i, `${hash} EN <desc> must not falsely claim a drawn marker`);
    assert.match(zhDesc, /超出绘图纵轴范围.*未绘制今日圆点/, `${hash} ZH <desc> must state off-scale and no drawn dot`);
    assert.doesNotMatch(zhDesc, /含今日标记点/, `${hash} ZH <desc> must not falsely claim a drawn marker`);
  }
  for (const onScaleHash of ["#g1/rank-5/w/fit", "#g1/rank-5/rho/fit"]) {
    enLab.dispatchHash(onScaleHash);
    zhLab.dispatchHash(onScaleHash);
    const enSvg = enLab.byId.get("plot").innerHTML;
    const zhSvg = zhLab.byId.get("plot").innerHTML;
    assert.match(enSvg, /<circle class="marker-dot"/, `${onScaleHash} EN must draw present-day dot`);
    assert.match(zhSvg, /<circle class="marker-dot"/, `${onScaleHash} ZH must draw present-day dot`);
    const enDesc = /<desc id="plot-desc">([\s\S]*?)<\/desc>/.exec(enSvg)[1];
    const zhDesc = /<desc id="plot-desc">([\s\S]*?)<\/desc>/.exec(zhSvg)[1];
    assert.match(enDesc, /with present-day marker at a = 1/i, `${onScaleHash} EN <desc> must announce drawn marker`);
    assert.doesNotMatch(enDesc, /no present-day dot is drawn/i);
    assert.match(zhDesc, /含今日标记点 a = 1/, `${onScaleHash} ZH <desc> must announce drawn marker`);
    assert.doesNotMatch(zhDesc, /未绘制今日圆点/);
  }
});

test("pole-adjacent SVG clipping, adjacent-float critical poles, unified critical metadata, extreme API, and Rank 20 SVG sign", () => {
  // 1. Pole-adjacent SVG clipping: #g1/rank-9/rho/0.245 must reach both plot boundaries (not stop at +1.19 / -1.22),
  // and #g1/rank-15/rho/2 must render its steep incoming branch before a = 1.
  const lab = createSimulatedLab("#g1/rank-9/rho/0.245", "en", 560);
  const svg9 = lab.byId.get("plot").innerHTML;
  const clipM = /<clipPath[^>]*><rect[^>]*y="([^"]+)"[^>]*height="([^"]+)"/.exec(svg9);
  assert.ok(clipM, "plot clipPath rect missing");
  const plotTop = Number(clipM[1]);
  const plotBot = plotTop + Number(clipM[2]);
  const allPts9 = [...svg9.matchAll(/<polyline class="curve" points="([^"]+)"/g)]
    .flatMap(m => m[1].trim().split(/\s+/).map(p => p.split(",").map(Number)));
  assert.ok(allPts9.some(([, y]) => y <= plotTop + 2), "Rank 9 left-of-pole branch must climb to top plot boundary");
  assert.ok(allPts9.some(([, y]) => y >= plotBot - 2), "Rank 9 right-of-pole branch must descend to bottom plot boundary");

  lab.dispatchHash("#g1/rank-15/rho/2");
  const svg15 = lab.byId.get("plot").innerHTML;
  const dot15 = /<circle class="marker-dot" cx="([^"]+)"/.exec(svg15);
  assert.ok(dot15, "Rank 15 today marker missing");
  const xToday15 = Number(dot15[1]);
  const allPts15 = [...svg15.matchAll(/<polyline class="curve" points="([^"]+)"/g)]
    .flatMap(m => m[1].trim().split(/\s+/).map(p => p.split(",").map(Number)));
  assert.ok(allPts15.some(([x, y]) => x <= xToday15 && y <= plotTop + 2), "Rank 15 #g1/rank-15/rho/2 must include steep incoming branch reaching top plot boundary at/left of a = 1");

  // 2. Adjacent binary64 neighbors of exact critical poles must remain finite (no manufactured pole).
  const adj8 = CG.evalModel(8, 2.7182818284590455, Math.E, {exactCritical: true});
  assert.ok(Number.isFinite(adj8.R) && Math.abs(adj8.R - 6.05982e31) / 6.05982e31 < 1e-4, `Rank 8 neighbor R=${adj8.R}`);
  assert.ok(Number.isFinite(adj8.w) && Math.abs(adj8.w - 6.05022e15) / 6.05022e15 < 1e-4, `Rank 8 neighbor w=${adj8.w}`);
  for (const rank of [10, 16]) {
    const m = CG.getModel(rank);
    const cp = m.criticalPoints[0];
    const adj = CG.evalModel(rank, 2.7182818284590455, cp.d, {exactCritical: true, log10D: cp.log10D});
    assert.ok(Number.isFinite(adj.R) && Number.isFinite(adj.w), `Rank ${rank} neighbor of e must remain finite`);
  }

  // 3. Rank 14 crit-hi snapshot selection.D must match critical_points[1].d and nearest binary64 2.93017792011624.
  const snap14 = CG.snapshot(14, "w", CG.getModel(14).criticalPoints[1].log10D, "en", "F5", null, {
    exactCritical: true,
    criticalToken: "crit-hi"
  });
  assert.equal(snap14.selection.D, 2.93017792011624);
  assert.equal(snap14.selection.D, snap14.metrics.critical_points[1].d);
  assert.equal(snap14.selection.dIsSymbolicApprox, true);

  // 4. Extreme-parameter API evaluations stay finite and accurate.
  const e15 = CG.evalModel(15, 0.5, 1e200);
  approx(e15.R, 1e200 / Math.LN2, 1e188, "Rank 15 R(0.5, 1e200)");
  approx(e15.w, -1 - 1 / (3 * Math.LN2), 1e-12, "Rank 15 w(0.5, 1e200)");
  approx(CG.wOfA(14, 1, 1e200), 1e200 / 3, 1e188, "Rank 14 w(1, 1e200)");
  approx(CG.wOfA(5, 1, 1e308), -2 / 3, 1e-12, "Rank 5 w(1, 1e308)");

  // 5. Rank 20 rendered SVG curves must actually enter the negative-density region (y > yZero) on past & future outer branches.
  lab.dispatchHash("#g1/rank-20/rho/fit");
  const svg20 = lab.byId.get("plot").innerHTML;
  const zeroLine = /<line class="ref-zero"[^>]*y1="([^"]+)"/.exec(svg20);
  assert.ok(zeroLine, "Rank 20 rho plot must draw y = 0 reference line");
  const yZero = Number(zeroLine[1]);
  const poles20 = [...svg20.matchAll(/<line class="pole-line" x1="([^"]+)"/g)].map(m => Number(m[1])).sort((u, v) => u - v);
  assert.equal(poles20.length, 2, "Rank 20 rho plot must draw both pole markers");
  const [xPolePast, xPoleFuture] = poles20;
  const pts20 = [...svg20.matchAll(/<polyline class="curve" points="([^"]+)"/g)]
    .flatMap(m => m[1].trim().split(/\s+/).map(p => p.split(",").map(Number)));
  const pastOuter = pts20.filter(([x]) => x < xPolePast - 2);
  const middle = pts20.filter(([x]) => x > xPolePast + 2 && x < xPoleFuture - 2);
  const futureOuter = pts20.filter(([x]) => x > xPoleFuture + 2);
  assert.ok(pastOuter.length > 0 && pastOuter.every(([, y]) => y > yZero), "Rank 20 past branch (a < a_-) must plot strictly below y = 0 (negative R)");
  assert.ok(middle.length > 0 && middle.every(([, y]) => y < yZero), "Rank 20 middle branch (a_- < a < a_+) must plot strictly above y = 0 (positive R)");
  assert.ok(futureOuter.length > 0 && futureOuter.every(([, y]) => y > yZero), "Rank 20 future branch (a > a_+) must plot strictly below y = 0 (negative R)");
});
