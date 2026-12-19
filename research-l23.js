// Constructive certificates. These checks do not assess the accompanying proofs.
(function (root) {
  "use strict";

  const same = (a, b) => a.length === b.length && a.every((x, i) => x === b[i]);
  const sum = a => a.reduce((s, x) => s + x, 0);
  const dot = (a, b) => sum(a.map((v, i) => v * b[i]));
  const diff = (a, b) => a.map((v, i) => v - b[i]);
  const independent = (a, b) => a.some((x, i) => a.some((y, j) => x * b[j] !== y * b[i]));
  const inRange = (a, lo, hi) => a.every(v => v >= lo && v <= hi);
  function gcd(a, b) {
    while (b) [a, b] = [b, a % b];
    return Math.abs(a);
  }

  // Copy only bounded, dense, own JSON data. Never iterate a supplied array
  // or coerce a supplied object. The examples define shapes, not expected values.
  function field(object, key) {
    const desc = Object.getOwnPropertyDescriptor(object, key);
    return desc?.enumerable && Object.hasOwn(desc, "value") ? desc.value : undefined;
  }
  function read(input, shape) {
    if (!input || typeof input !== "object" || Array.isArray(input)) return null;
    const proto = Object.getPrototypeOf(input);
    if (proto !== null && Object.getPrototypeOf(proto) !== null) return null;
    if (Reflect.ownKeys(input).length !== Object.keys(shape).length) return null;
    const out = {};
    for (const [key, n] of Object.entries(shape)) {
      const xs = field(input, key);
      if (!Array.isArray(xs) || Object.getOwnPropertyDescriptor(xs, "length").value !== n ||
          Reflect.ownKeys(xs).length !== n + 1) return null;
      out[key] = [];
      for (let i = 0; i < n; i++) {
        const v = field(xs, i);
        if (!Number.isSafeInteger(v) || Math.abs(v) > 1000000 || Object.is(v, -0)) return null;
        out[key].push(v);
      }
    }
    return out;
  }

  const format = {
    en: "Give your derivation and proof first for human review. Then give exactly one standalone JSON object, separate from the prose. Use only the named keys, each with a flat array of the specified length. Use integers from −1000000 to 1000000, no negative zero. No extra fields. Only the certificate is checked automatically.",
    zh: "先写推导和证明，供人工评阅。另起一段单独给出一个 JSON 对象。只用指定键，每个值均为规定长度的一维数组。元素限 −1000000 至 1000000 的整数，不用负零。不要加字段。程序只核验证书。"
  };
  function problem(id, level, time, title, summary, prompt, example, verify) {
    const shape = Object.fromEntries(Object.entries(example).map(([k, xs]) => [k, xs.length]));
    return {id, level, time, title, summary, example,
      prompt: {en: prompt.en + "\n\n" + format.en, zh: prompt.zh + "\n\n" + format.zh},
      check(answer, lang = "en") {
        const t = (en, zh) => lang === "zh" ? zh : en;
        const fail = (en, zh) => ({passed: false, message: t(en, zh), evidence: []});
        let copy;
        try { copy = read(answer, shape); } catch { copy = null; }
        if (!copy || !["en", "zh"].includes(lang)) {
          return fail("Check the keys, array lengths and integer limits.", "请检查键名、数组长度和整数范围。");
        }
        const pass = (...evidence) => ({
          passed: true,
          message: t("Certificate verified. Review the derivation separately.", "证书核验通过。推导仍须单独审阅。"),
          evidence
        });
        return verify(copy, t, fail, pass);
      }
    };
  }

  const x0 = 14102889, y0 = -1321964;
  function stage(a, b) {
    const dx = 43*a + 29*b - x0, dy = 17*a - 31*b - y0;
    return {a, b, dx, dy, loss: Math.max(2*Math.abs(dx), 3*Math.abs(dy))};
  }
  // Two legal seeds with different losses bound both requested levels. Invert
  // the displacement matrix on that entire rectangle, including its boundary.
  function pulseFrontier() {
    const da = 31*x0 + 29*y0, db = 17*x0 - 43*y0, det = 1826;
    const b0 = Math.floor(db/det), a0 = Math.floor(da/det);
    const a1 = a0 + (3 - (a0 + 2*b0) % 11 + 11) % 11;
    const radius = Math.max(stage(a1, b0).loss, stage(a1 + 11, b0).loss);
    const x = Math.floor(radius/2), y = Math.floor(radius/3);
    const ra = 31*x + 29*y, rb = 17*x + 43*y;
    const options = [];
    for (let a = Math.ceil((da-ra)/det); a*det <= da+ra; a++) {
      for (let b = Math.ceil((db-rb)/det); b*det <= db+rb; b++) {
        if ((a+2*b)%11 === 3 && inRange([a,b], 0, 1000000)) options.push(stage(a,b));
      }
    }
    options.sort((u,v) => u.loss-v.loss || u.a+u.b-v.a-v.b || u.a-v.a);
    const best = options[0], next = options.find(o => o.loss > best.loss);
    return {best, next, count: options.filter(o => o.loss === best.loss).length};
  }
  function pulses({drive, residual, scores, runner}, t, fail, pass) {
    if (![drive, runner].every(([a,b]) => a >= 0 && b >= 0 && (a+2*b)%11 === 3)) {
      return fail("A pulse pair violates the controller limits.", "脉冲数不满足控制器约束。");
    }
    const s = stage(...drive), r = stage(...runner);
    if (!same(residual, [s.dx, s.dy]) || scores[0] !== s.loss || scores[2] !== r.loss || r.loss <= s.loss) {
      return fail("Recheck signed residuals and the two distinct losses.", "请复核有符号残差和两个不同的损失值。");
    }
    const {best, next, count} = pulseFrontier();
    if (!same(drive, [best.a, best.b]) || scores[1] !== count || r.loss !== next.loss) {
      return fail("The optimum, its multiplicity, the tie break or the next loss fails.", "最优值、并列数、优先顺序或次优值不符。");
    }
    return pass(t("Signed errors in nm", "有符号误差（nm）") + " · " + residual.join(", "),
      t("Minimum / multiplicity / next distinct loss", "最小损失 / 并列数 / 严格次小损失") + " · " + scores.join(" / "));
  }

  // All constraints have form A*g + B*b <= C, with an optional strict flag.
  const planes = [[-1,0,-2],[20,0,57],[0,-1,-3],[0,1,4],
    [-4,-2,-19],[4,2,21],[-12,-2,-41,1],[12,2,43,1]];
  const slack = ([a,b,c], [u,v,d]) => c*d - a*u - b*v;
  function adcBounds() {
    const corners = [];
    for (const [a,b,c] of planes) for (const [p,q,r] of planes) {
      const den = a*q-b*p;
      if (den <= 0) continue;
      const z = [c*q-b*r, a*r-c*p, den];
      if (planes.every(h => slack(h,z) >= 0)) corners.push(z);
    }
    const raw = ([u,v]) => 30*u+v;
    const compare = (z,w) => raw(z)*w[2] - raw(w)*z[2];
    corners.sort(compare);
    return [corners[0], corners[corners.length-1]].map(z => {
      const face = corners.filter(w => compare(z,w) === 0);
      // Averaging the face vertices makes every non-forced inequality strict.
      const closed = planes.every(h => !h[3] || face.some(w => slack(h,w) > 0));
      const g = gcd(raw(z), z[2]);
      return [raw(z)/g, z[2]/g, Number(closed)];
    });
  }
  function rounded(n,d,side = 0) {
    const k = Math.floor(n/d), delta = 2*n - (2*k+1)*d;
    if (delta) return k + Number(delta > 0);
    return k + (side ? Number(side > 0) : k%2);
  }
  function adc({lower, upper, codes, first, last}, t, fail, pass) {
    const [lo, hi] = adcBounds();
    if (!same(lower,lo) || !same(upper,hi)) {
      return fail("The raw interval or endpoint inclusion is incorrect.", "原始读数区间或端点开闭不正确。");
    }
    if (!same(codes, [rounded(lo[0],lo[1],1-lo[2]), rounded(hi[0],hi[1],hi[2]-1)])) {
      return fail("The attainable displayed codes have different extremes.", "可达到的显示码上下限不符。");
    }
    for (const [i,[a,b,c,d]] of [first,last].entries()) {
      if (b <= 0 || d <= 0 || gcd(a,b) !== 1 || gcd(c,d) !== 1) {
        return fail("Give reduced fractions with positive denominators.", "请使用正分母的最简分数。");
      }
      // Common denominator <= 10^12. Every cross product is below 2^53.
      const u = a*d, v = b*c, den = b*d;
      if (planes.some(h => slack(h,[u,v,den]) < (h[3] || 0)) ||
          rounded(30*u+v,den) !== codes[i]) {
        return fail("A calibration fails an observation or misses its target code.", "某组标定参数不符合观测或未产生目标显示码。");
      }
    }
    return pass(t("Raw range", "原始读数范围") + " · " + (lo[2] ? "[" : "(") +
      lo[0]+"/"+lo[1]+", "+hi[0]+"/"+hi[1]+(hi[2] ? "]" : ")"),
      t("Attained display limits", "已达到的显示上下限") + " · " + codes.join(" … "));
  }

  const P = [1,2,4,7], Q = [5,2,3,1], extra = [[2,8,13,23],[2,8,13,24]];
  const pTotal = 7886, qTotal = 5620;
  function mixed({low, high, totals, below, above, identity}, t, fail, pass) {
    const samples = [low,high,below,above];
    if (!samples.every(x => inRange(x,0,1000) && dot(x,P) === pTotal && dot(x,Q) === qTotal)) {
      return fail("A population violates a count limit or a measured mixture.", "某个总体的计数越界或不符合已有混合观测。");
    }
    // A linear combination eliminates three coordinates. The remaining
    // congruence bounds all feasible totals. Submitted witnesses must attain both.
    const u = Q[0]-Q[2], v = P[2]-P[0], den = u*P[0]+v*Q[0];
    const weight = den-u*P[1]-v*Q[1];
    let min = Infinity, max = -Infinity;
    for (let k = 0; k <= 1000; k++) {
      const n = u*pTotal+v*qTotal+weight*k;
      if (n % den === 0) { min = Math.min(min,n/den); max = Math.max(max,n/den); }
    }
    if (!same(totals,[sum(low),sum(high)]) || !same(totals,[min,max])) {
      return fail("The two populations do not certify the sharp integer range.", "两组总体未能证实整数域的精确上下界。");
    }
    const [choice,a,b,c,d] = identity;
    if (![1,2].includes(choice) || d <= 0 || !c || [a,b,c,d].reduce(gcd) !== 1 ||
        !P.every((p,i) => a*p+b*Q[i]+c*extra[choice-1][i] === d)) {
      return fail("The primitive identity must hold for every population.", "最简整数恒等式必须对所有总体成立。");
    }
    if (sum(below) >= 2000 || sum(above) <= 2000 || dot(extra[2-choice],diff(above,below)) !== 0 ||
        !independent(diff(high,low),diff(above,below)) ||
        [below,above].some(x => same(x,low) || same(x,high))) {
      return fail("The independent control pair fails the unused schedule or the benchmark test.", "独立对照未满足未选方案的等读数约束或基准两侧条件。");
    }
    return pass(t("Sharp uniform-rate bounds", "等权比例的精确界") + " · " + min + "/4000 … " + max + "/4000",
      t("Indistinguishable control rates", "无法区分的对照比例") + " · " + sum(below) + "/4000, " + sum(above) + "/4000",
      t("Universal identity verified on all four strata.", "恒等式已在四个分组上逐一核验。"));
  }

  // Every division is tested for integrality. Pool the actual final states
  // under each protocol, independently of the inverse design calculation.
  function measurement([a,b,c]) {
    const u = (3*a-2*b)/10, v = (5*b-3*c)/16;
    const fresh = (5*(b+u)-3*c)/16, reverse = (3*a-2*(b-v))/10;
    if (![u,v,fresh,reverse].every(n => Number.isInteger(n) && n >= 0)) return null;
    const states = [[a-u,b+u-fresh,c+fresh],[a-u,b+u-v,c+v],[a-reverse,b-v+reverse,c+v]];
    if (a < u || b < v || states.some(row => row.some(x => x < 0) || sum(row) !== a+b+c)) return null;
    return states.map(row => dot([1,3,4],row));
  }
  function gap([normal,stale,reversed], index) {
    const [x,y,z] = [[normal,reversed,stale],[normal,stale,reversed],[stale,reversed,normal]][index];
    return x === y ? Math.abs(x-z) : 0;
  }
  const noncollinear = ([a,b,c]) => independent(diff(b,a),diff(c,a));
  function optimumDesign() {
    // For fixed mass and row type the readout gap determines both initial
    // transfers. All legal masses are multiples of 10 and gaps <= mass/8.
    for (let n=10; n<=2000; n+=10) {
      const sets = [[],[],[]];
      for (let g=18; 8*g<=n; g++) {
        for (let i=0; i<3; i++) {
          if ((i !== 1 && g%5) || (i !== 2 && g%2)) continue;
          const u = i === 1 ? 0 : 16*g/5, v = i === 2 ? 0 : 5*g/2;
          const load = [(3*n+40*u+16*v)/15, (3*n-10*u+16*v)/10, (3*n-10*u-16*v)/6];
          if (!load.every(x => Number.isInteger(x) && x > 0)) continue;
          const row = measurement(load);
          if (row && gap(row,i) === g) sets[i].push({load,g});
        }
      }
      let score = -1;
      for (const a of sets[0]) for (const b of sets[1]) for (const c of sets[2]) {
        if (noncollinear([a.load,b.load,c.load])) score = Math.max(score,a.g+b.g+c.g);
      }
      if (score >= 0) return [n,score];
    }
    return [];
  }
  function tank({loads, readings, gaps, objective}, t, fail, pass) {
    const rows = [0,3,6].map(i => loads.slice(i,i+3));
    const n = objective[0];
    if (n < 3 || n > 2000 || !inRange(loads,1,n) || rows.some(row => sum(row) !== n) || !noncollinear(rows)) {
      return fail("Use positive, equal-mass preparations that are not collinear.", "各次配料须为正整数，总量相等，且三个配料点不共线。");
    }
    for (const [i,load] of rows.entries()) {
      const observed = measurement(load);
      if (!observed || !same(observed,readings.slice(3*i,3*i+3))) {
        return fail("A transfer is illegal or a reported reading is inconsistent.", "存在非法转移或传感器读数不符。");
      }
      if (gap(observed,i) !== gaps[i] || gaps[i] < 18) {
        return fail("A control fails its required equality or separation.", "对照未达到指定的相等或分离条件。");
      }
    }
    if (sum(gaps) !== objective[1] || !same(objective,optimumDesign())) {
      return fail("The mass and total separation do not satisfy both optimization criteria.", "总量与间隔之和未同时满足两级最优化要求。");
    }
    return pass(t("Conserved mass per run", "每次实验的守恒总量") + " · " + n,
      t("Independent controls, gaps", "独立对照的读数间隔") + " · " + gaps.join(" + ") + " = " + objective[1]);
  }

  const cases = [
    problem("pulse-lock", 2, "15–25 min",
      {en: "Lock a two-axis stage", zh: "双轴平台能对准吗？"},
      {en: "Find the best integer pulse setting under a controller constraint. Certify every tie and the next distinct loss.",
        zh: "在控制器限制下找到最优整数脉冲设置，核对并列数和严格次小损失。"},
      {
        en: [
          "Two motors on a positioning stage take integer pulse counts a,b from 0 through 1000000 inclusive. The controller accepts only a+2b ≡ 3 (mod 11). The displacements in nm are X=43a+29b and Y=17a−31b. The target is (14102889, −1321964) nm.",
          "Let (dx,dy) be actual minus target. Minimize L=max(2|dx|,3|dy|). Is exact alignment reachable? Count all pairs at minimum L, then choose the one with smallest a+b, breaking any further tie by smallest a. Find the next strictly larger attainable loss and give a pair attaining it. Prove completeness over the full domain.",
          "Use drive=[a,b] for the chosen minimizer, residual=[dx,dy] for that setting, scores=[minimum L,number of minimizers before tie breaking,next distinct L], runner=[a,b] for any setting at the next loss."
        ].join("\n\n"),
        zh: [
          "定位平台有两个电机，脉冲数 a,b 均为 0 至 1000000 的整数，含端点。控制器只接受 a+2b ≡ 3 (mod 11)。位移以 nm 计，X=43a+29b，Y=17a−31b。目标位置为 (14102889, −1321964) nm。",
          "令 (dx,dy) 为实际位置减目标位置。最小化 L=max(2|dx|,3|dy|)。能否精确对准？统计达到最小 L 的全部脉冲对数，再从中选 a+b 最小的一对，若仍并列则选 a 最小的。另求严格大于最小值的最小可达损失及一组对应设置。证明结论覆盖整个定义域。",
          "drive=[a,b] 是选定的最优设置，residual=[dx,dy] 为其有符号残差，scores=[最小 L,筛选前并列最优的脉冲对数,严格次小 L]，runner=[a,b] 是任意达到严格次小值的设置。"
        ].join("\n\n")
      },
      {drive:[0,0], residual:[0,0], scores:[0,0,0], runner:[0,0]}, pulses),

    problem("adc-window", 2, "15–25 min",
      {en: "Extrapolate a rounded sensor", zh: "从舍入读数外推传感器响应"},
      {en: "Recover a continuous calibration range and decide exactly which display codes the sensor can produce.",
        zh: "恢复连续标定范围，判断哪些显示码确实可达。"},
      {
        en: [
          "A sensor with constant real gain g and offset b has raw response y(x)=gx+b in counts, with input x in mV. Gain is in [2,57/20] counts/mV and offset in [3,4] counts. The display rounds to the nearest integer, resolving exact halves toward the even integer. There is no other noise or clipping. At x=2 the display reads 10 and at x=6 it reads 21.",
          "At x=30 determine the exact raw interval including endpoint attainability, and all possible integer displays. Prove both bounds and whether any code is skipped. Give a calibration realizing each extreme display. Parameters in the proof may be arbitrary reals.",
          "Use lower=[p,q,e] and upper=[p,q,e] for the raw endpoints p/q, where e=1 if attained, 0 otherwise. Use codes=[least display,greatest display]. Give first=[a,b₁,c,d] and last=[a,b₁,c,d] for the calibrations realizing these two displays respectively, with gain a/b₁ and offset c/d. Every certificate fraction must be reduced with positive denominator."
        ].join("\n\n"),
        zh: [
          "传感器的实数增益 g 和偏置 b 固定，原始响应 y(x)=gx+b，输入 x 以 mV 计。增益在 [2,57/20] 计数/mV 内，偏置在 [3,4] 计数内。显示器舍入到最近整数，恰好在两整数中间时取偶数。无其他噪声或限幅。x=2 时显示 10，x=6 时显示 21。",
          "求 x=30 时原始响应的精确区间及端点能否达到，列出全部可显示整数。证明上下界并判断中间有无缺失的显示码。分别给出达到最小、最大显示码的标定参数。推导须覆盖实数参数。",
          "lower=[p,q,e]、upper=[p,q,e] 表示原始响应下、上端点 p/q，可达时 e=1，否则 e=0。codes=[最小显示码,最大显示码]。first=[a,b₁,c,d]、last=[a,b₁,c,d] 依次给出达到这两个显示码的参数，增益 a/b₁，偏置 c/d。证书中的分数均用正分母的最简形式。"
        ].join("\n\n")
      },
      {lower:[0,1,0], upper:[0,1,0], codes:[0,0], first:[0,1,0,1], last:[0,1,0,1]}, adc),

    problem("mixed-samples", 3, "30–50 min",
      {en: "Can two mixtures identify a gain?", zh: "两次混合抽样能证明提升吗？"},
      {en: "Bound a hidden population rate, choose one extra measurement and construct an independent control against the other.",
        zh: "求隐藏总体比例的精确界，选择一次补测，再用独立对照检验另一方案。"},
      {
        en: [
          "A detector is tested on four equally large strata of 1000 events. Unknown integer counts x=(x₁,x₂,x₃,x₄) of detected events lie in [0,1000] per stratum. A schedule w reports the exact weighted rate (w·x)/(1000 Σwᵢ), with no sampling noise. Two schedules P=(1,2,4,7), Q=(5,2,3,1) report 7886/14000 and 5620/11000 respectively.",
          "Does this establish that the equal-stratum rate S/4000, S=Σxᵢ, exceeds 1/2? Prove the sharp integer bounds on S and realize both. One more rate can be measured using schedule 1=(2,8,13,23) or 2=(2,8,13,24). Which one always determines S? Supply an identity for all populations, using unnormalized numerators.",
          "For the rejected schedule give two more populations with identical readings on P, Q and that schedule, one strictly below 1/2 and one strictly above. Both must fit the original observations, differ from your two extremizers and have a difference vector linearly independent of the extremizers’ difference.",
          "Use low, high, below, above as four-entry count arrays in stratum order. Use totals=[minimum S,maximum S] and identity=[j,a,b,c,d], where j is the selected schedule U’s number and a(P·x)+b(Q·x)+c(U·x)=dS for all x. Require d>0 and gcd(a,b,c,d)=1."
        ].join("\n\n"),
        zh: [
          "检测器面对四个等大的事件组，每组 1000 个事件。各组检出数 x=(x₁,x₂,x₃,x₄) 均为 [0,1000] 内的未知整数。方案 w 报告精确加权比例 (w·x)/(1000 Σwᵢ)，不含抽样噪声。P=(1,2,4,7)、Q=(5,2,3,1) 两方案分别报告 7886/14000 和 5620/11000。",
          "这能证明等权比例 S/4000 超过 1/2 吗？其中 S=Σxᵢ。证明 S 在整数域的精确上下界，并分别构造达到两端的总体。还可补测一次，备选方案 1=(2,8,13,23)、2=(2,8,13,24)。哪个方案总能确定 S？以未归一化的分子写出对所有总体成立的恒等式。",
          "为未选的方案再构造一对总体。它们须符合原观测，在 P、Q 和未选方案上的读数分别相同，等权比例却严格分居 1/2 两侧。两者均须不同于你给出的两个极值总体。这组对照的差向量须与极值总体的差向量线性无关。",
          "low、high、below、above 均为按组序排列的四项检出数，依次对应最小值、最大值、低于和高于基准的对照。totals=[最小 S,最大 S]。identity=[j,a,b,c,d]，j 为所选方案 U 的编号，要求对全部 x 有 a(P·x)+b(Q·x)+c(U·x)=dS，d>0，gcd(a,b,c,d)=1。"
        ].join("\n\n")
      },
      {low:[0,0,0,0], high:[0,0,0,0], totals:[0,0], below:[0,0,0,0], above:[0,0,0,0], identity:[0,0,0,0,0]}, mixed),

    problem("tank-order", 3, "40–60 min",
      {en: "Diagnose a transfer sequence", zh: "辨别三容器转移故障"},
      {en: "Design three independent controls that distinguish stale readings from reversed operations at minimum tracer cost.",
        zh: "以最少的示踪剂设计三组独立对照，区分读数过期与操作顺序颠倒。"},
      {
        en: [
          "Three closed tanks start with positive integer tracer counts (a,b,c). On current counts (A,B,C), step L moves (3A−2B)/10 units from tank 1 to 2. Step R moves (5B−3C)/16 units from 2 to 3. Each step subtracts and adds the same amount. For every protocol all transfers must be nonnegative integers, zero allowed, with no negative tank count at any stage. No rounding.",
          "Protocol F runs L then R on fresh counts. S runs L then R but computes the R amount from the initial counts and applies it to the updated tanks. T runs R then L, both fresh. The only final signal is H=A+3B+4C.",
          "Design three preparations of the same total N≤2000 each. For each row two protocols must have identical signals and the remaining protocol must differ by an absolute gap of at least 18. Row 1 requires F=T, row 2 F=S, row 3 S=T. The three initial triples must not be collinear. Minimize N first. Among designs at that N maximize the sum of the three gaps. Prove both optima, conservation and why a single matching signal can lead to a wrong diagnosis.",
          "Use loads=[a₁,b₁,c₁,a₂,b₂,c₂,a₃,b₃,c₃]. Use readings as nine final signals in the same row order, columns F,S,T within each row. Use gaps=[gap₁,gap₂,gap₃] and objective=[N,sum of gaps]."
        ].join("\n\n"),
        zh: [
          "三个密闭容器初始示踪剂计数 (a,b,c) 均为正整数。当前计数为 (A,B,C) 时，步骤 L 从容器 1 向 2 转移 (3A−2B)/10 个单位，步骤 R 从 2 向 3 转移 (5B−3C)/16 个单位。每步扣减量与加入量相同。所有方案的每次转移量必须是非负整数，允许零，不作舍入，任一中间或最终计数不得为负。",
          "方案 F 先 L 后 R，每次用当前计数。S 也是先 L 后 R，但用初始计数计算 R 的转移量，再从更新后的容器中转移。T 先 R 后 L，每次用当前计数。唯一的最终信号是 H=A+3B+4C。",
          "设计三次初始配料，每次总数均为同一 N≤2000。各行指定两个方案的信号相等，余下方案与它们的绝对间隔至少为 18。第一行要求 F=T，第二行 F=S，第三行 S=T。三个初始配料点不得共线。先最小化 N，再在该 N 下最大化三个间隔之和。证明两级最优性和总量守恒，并解释只凭一次信号吻合为何可能误判故障。",
          "loads=[a₁,b₁,c₁,a₂,b₂,c₂,a₃,b₃,c₃]。readings 按同样的行序给出九个最终信号，每行按 F,S,T 排列。gaps=[间隔₁,间隔₂,间隔₃]，objective=[N,三个间隔之和]。"
        ].join("\n\n")
      },
      {loads:[0,0,0,0,0,0,0,0,0], readings:[0,0,0,0,0,0,0,0,0], gaps:[0,0,0], objective:[0,0]}, tank)
  ];
  if (typeof module !== "undefined" && module.exports) module.exports = {cases};
  else root.ResearchL23 = {cases};
})(typeof window === "undefined" ? globalThis : window);
