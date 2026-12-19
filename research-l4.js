// Exact certificates for universal bounds. The separate written proofs need human review.
(function (root) {
  "use strict";

  // The caller supplies parsed JSON. Read only own data properties, never getters,
  // user-defined iterators, string conversions or arithmetic on untrusted objects.
  function own(value, key) {
    const d = Object.getOwnPropertyDescriptor(value, key);
    return d?.enumerable && Object.hasOwn(d, "value") ? d.value : undefined;
  }

  function decode(answer, shape) {
    if (!answer || typeof answer !== "object" || Array.isArray(answer)) return null;
    const proto = Object.getPrototypeOf(answer);
    if (proto !== null && Object.getPrototypeOf(proto) !== null) return null;
    if (Reflect.ownKeys(answer).length !== Object.keys(shape).length) return null;
    const result = {};
    for (const [key, size] of Object.entries(shape)) {
      const list = own(answer, key);
      if (!Array.isArray(list)) return null;
      const length = Object.getOwnPropertyDescriptor(list, "length").value;
      if (size === "word" ? length < 1 || length > 12 : length !== size) return null;
      if (Reflect.ownKeys(list).length !== length + 1) return null;
      result[key] = [];
      for (let i = 0; i < length; i++) {
        const n = own(list, i);
        if (!Number.isSafeInteger(n) || Math.abs(n) > 1000000) return null;
        result[key].push(BigInt(n));
      }
    }
    return result;
  }

  function checker(shape, verify) {
    return function check(answer, lang = "en") {
      const t = (en, zh) => lang === "zh" ? zh : en;
      const fail = (en, zh) => ({passed: false, message: t(en, zh), evidence: []});
      let data;
      try { data = decode(answer, shape); } catch { data = null; }
      if (!data || (lang !== "en" && lang !== "zh")) {
        return fail("Use exactly the listed keys and array lengths. Entries must be integers between −1000000 and 1000000.",
          "请严格使用规定的键名和数组长度，每项必须是 −1000000 到 1000000 的整数。");
      }
      return verify(data, t, fail);
    };
  }

  function psd(a, b, c) {
    return a >= 0n && c >= 0n && a*c >= b*b;
  }

  // One step scaled by 30, with k = 30 times the stiffness.
  function step([x, v], k) {
    const w = 18n*v - k*x;
    return [30n*x + w, w];
  }

  const oscillator = checker({rate: 2, metric: 3, word: "word", state: 2},
    ({rate: [n, d], metric: [p, q, r], word, state}, t, fail) => {
      if (n <= 0n || n >= d) return fail("Require 0 < numerator < denominator.", "收缩因子须满足 0 < 分子 < 分母。");
      if (p <= 0n || p*r <= q*q) return fail("The metric is not positive definite.", "二次型不正定。");
      if (word.some(k => k < 41n || k > 55n)) return fail("A stiffness is outside the allowed interval.", "有刚度超出允许区间。");
      const [x, v] = state;
      if (x === 0n && v === 0n) return fail("A zero state cannot establish sharpness.", "零状态不能证明界限最优。");
      const inner = ([a, b], [c, e]) => p*a*c + q*(a*e + b*c) + r*b*e;
      // For a fixed state, squared P-norm of the next state is convex in k.
      // Test the matrices on the full state space, not a finite set of directions.
      const scale = 900n * n;
      for (const k of [41n, 55n]) {
        const u = step([1n, 0n], k), w = step([0n, 1n], k);
        if (!psd(scale*p - d*inner(u, u), scale*q - d*inner(u, w), scale*r - d*inner(w, w))) {
          return fail("The claimed quadratic bound fails for a legal stiffness.",
            "所报二次型界限在某个合法刚度下不成立。");
        }
      }
      // A repeated line has the same squared gain in every positive metric.
      const end = word.reduce(step, state);
      const length = BigInt(word.length);
      if (x*end[1] !== v*end[0] || d**length * inner(end, end) !== scale**length * inner(state, state)) {
        return fail("The orbit must return to its starting line and attain the claimed bound.",
          "轨道必须回到起始直线且达到所报界限。");
      }
      return {
        passed: true,
        message: t("The exact certificate passes. The written proof still needs review.",
          "精确证书通过，文字证明仍需人工评阅。"),
        evidence: [
          t("Positive definite metric, determinant ", "二次型正定，行列式为 ") + (p*r - q*q),
          t("Both endpoint inequalities hold. Convexity covers the whole stiffness interval.",
            "两个端点的矩阵不等式成立，凸性覆盖整个刚度区间。"),
          t("A repeating orbit attains the bound in " + length + " steps.",
            "一条可重复的轨道在 " + length + " 步后达到界限。")
        ]
      };
    });

  // A homogeneous polynomial of degree m stores a^(m-j) b^j at index j.
  function multiply(u, v) {
    const product = Array(u.length + v.length - 1).fill(0n);
    for (let i = 0; i < u.length; i++) {
      for (let j = 0; j < v.length; j++) product[i+j] += u[i]*v[j];
    }
    return product;
  }

  const flux = checker({rate: 2, flux: 5, potential: 2, gram: 4, face: 2},
    ({rate: [n, d], flux: [w, x, y, z, f], potential: [p, h], gram: [u, v, r, g], face: [a, b]}, t, fail) => {
      if (n <= 0n || d <= 0n || h <= 0n || f <= 0n || g <= 0n) {
        return fail("The rate and all denominators must be positive.", "耗散率和所有分母必须为正。");
      }
      if (w !== f || z !== 0n || w+x+y+z !== f) {
        return fail("The flux fails a calibration or consistency identity.", "通量不满足标定条件或一致性恒等式。");
      }
      if (!psd(u, v, r)) return fail("The remainder matrix is not positive semidefinite.", "余项矩阵不是半正定矩阵。");
      const jump = [-1n, 1n], square = multiply(jump, jump);
      const potential = [-p, 0n, 0n, 0n, p];
      const transport = multiply(jump, [w, x, y, z]);
      const fourth = multiply(square, square);
      const loss = multiply(square, [u, 2n*v, r]);
      for (let i = 0; i < 5; i++) {
        if (potential[i]*d*f*g - transport[i]*d*h*g !== n*fourth[i]*f*h*g + loss[i]*d*f*h) {
          return fail("The two sides differ in a quartic coefficient.", "四次多项式两边存在不相等的系数。");
        }
      }
      // Calibrated cubics differ by a multiple of ab(a-b). A nonzero jump
      // at which that term vanishes tests every competing flux at once.
      if (a === b || a*b*(a-b) !== 0n || u*a*a + 2n*v*a*b + r*b*b !== 0n) {
        return fail("Provide a nonzero jump shared by all calibrated fluxes with zero remainder.",
          "请给出一个非零跳跃，使所有符合标定的通量在该处相同且余项为零。");
      }
      return {
        passed: true,
        message: t("The exact certificate passes. The written proof still needs review.",
          "精确证书通过，文字证明仍需人工评阅。"),
        evidence: [
          t("The cubic satisfies all three calibrations.", "三次通量满足全部三条标定恒等式。"),
          t("All five quartic coefficients match and the remainder is nonnegative on the real plane.",
            "五个四次项系数逐一相等，余项在整个实平面上非负。"),
          t("The shared face attains equality. Explain why the bound is sharp on periodic grids.",
            "所给界面达到等号，仍需说明周期网格上的最优性。")
        ]
      };
    });

  const format = {
    en: "Submit your derivation separately for human review and one JSON certificate for the checker. Use exactly the specified keys. Every entry must be a JSON integer with absolute value at most 1000000. All denominators must be positive. Do not use code or decimal approximations in the certificate.",
    zh: "请单独提交文字推导供人工评阅，并给出一个 JSON 证书供机器核验。只能使用指定键，数组各项均须为绝对值不超过 1000000 的 JSON 整数。所有分母必须为正。证书中不得使用代码或小数近似。"
  };

  const cases = [
    {
      id: "switched-oscillator", level: 4, time: "45–75 min",
      title: {en: "A spring that changes every step", zh: "每一步都能改变刚度的弹簧"},
      summary: {
        en: "Find the fastest uniform energy decay you can guarantee for a damped oscillator under arbitrary stiffness changes.",
        zh: "阻尼振子的刚度可以任意切换。求所有切换序列都能保证的最优能量衰减界。"
      },
      prompt: {
        en: [
          "A dimensionless sampled oscillator has state z=(x,v) in R². Each step sets v'=(3/5)v−κx and x'=x+v'. The stiffness κ can be any real number in [41/30, 11/6], chosen anew each step, even in response to the state.",
          "Find the smallest 0<ρ<1 for which a single positive definite quadratic energy V(z)=zᵀPz satisfies V(z')≤ρV(z) for every state and stiffness. Prove the resulting bound for arbitrarily long switching sequences and its optimality over all real positive definite P. Distinguish energy decay from amplitude decay and explain why the fixed-stiffness frequencies or eigenvalues alone do not settle this question.",
          format.en,
          "Use four arrays. rate=[n,d] gives ρ=n/d. metric=[p,q,r] gives P=[[p,q],[q,r]]. word=[k₁,…,kₘ] lists 1 to 12 integers in [41,55] for consecutive stiffnesses kᵢ/30. state=[x,v] is a nonzero initial state. After that word the final state must be a scalar multiple of the initial state and its energy must equal ρ^m times the initial energy. The integer restrictions apply only to the certificate."
        ].join("\n\n"),
        zh: [
          "一个无量纲离散振子的状态 z=(x,v) 可取任意实数对。每一步先更新 v'=(3/5)v−κx，再更新 x'=x+v'。刚度 κ 每步可在实区间 [41/30, 11/6] 中任取，甚至可依据当前状态来选择。",
          "求最小的 0<ρ<1，使某个固定的正定二次能量 V(z)=zᵀPz 对所有状态和刚度都满足 V(z')≤ρV(z)。证明任意长切换序列上的衰减界，并证明在所有实正定矩阵 P 中该界最优。区分能量和振幅的衰减，说明为何仅知道固定刚度的频率或特征值不足以回答问题。",
          format.zh,
          "对象包含四个数组。rate=[n,d] 表示 ρ=n/d。metric=[p,q,r] 表示 P=[[p,q],[q,r]]。word=[k₁,…,kₘ] 是 1 至 12 个位于 [41,55] 的整数，依次表示刚度 kᵢ/30。state=[x,v] 是非零初态。执行该序列后，终态须为初态的标量倍数，能量须为初始能量的 ρ^m 倍。整数限制仅适用于证书。"
        ].join("\n\n")
      },
      example: {rate: [1, 2], metric: [1, 0, 1], word: [48], state: [1, 0]},
      check: oscillator
    },
    {
      id: "entropy-flux", level: 4, time: "60–90 min",
      title: {en: "Design a flux for every periodic mesh", zh: "为任意周期网格设计通量"},
      summary: {
        en: "Design a conservative nonlinear transport rule with the strongest guaranteed entropy dissipation. Prove that no competing cubic does better.",
        zh: "为非线性输运设计守恒通量，求可保证的最大熵耗散率，证明其他三次通量无法改进它。"
      },
      prompt: {
        en: [
          "Consider the dimensionless conservation law u_t+(u³)_x=0. On any periodic mesh of N≥3 cells with widths hᵢ>0 and arbitrary real states uᵢ, use hᵢ duᵢ/dt=F(uᵢ₋₁,uᵢ)−F(uᵢ,uᵢ₊₁), with cyclic indices. F is a real homogeneous cubic. Require F(a,a)=a³, F(a,0)=a³ and F(0,a)=0 for all real a.",
          "Find the largest λ>0 and all such fluxes for which dE/dt ≤ −λ Σᵢ(uᵢ₊₁−uᵢ)⁴ holds for every mesh and state, with E=Σᵢ hᵢuᵢ²/2. Prove conservation of Σᵢ hᵢuᵢ and global sharpness on periodic meshes, including why your face certificate is decisive even though a single jump need not close a periodic profile. State what this implies for a finite time step.",
          format.en,
          "Use five arrays. rate=[n,d] gives λ=n/d. flux=[w,x,y,z,f] gives F(a,b)=(wa³+xa²b+yab²+zb³)/f. potential=[p,h] gives Ψ(a)=pa⁴/h. gram=[u,v,r,g] gives the positive semidefinite matrix G=[[u,v],[v,r]]/g. For every a,b require Ψ(b)−Ψ(a)−(b−a)F(a,b)=λ(b−a)⁴+(b−a)²[a,b]G[a,b]ᵀ. face=[a,b] is a distinct pair where the quadratic remainder vanishes and every calibrated cubic gives the same flux. The integer restrictions apply only to the certificate."
        ].join("\n\n"),
        zh: [
          "考虑无量纲守恒律 u_t+(u³)_x=0。任取 N≥3 个单元构成周期网格，宽度 hᵢ>0，状态 uᵢ 为任意实数。按循环下标使用 hᵢ duᵢ/dt=F(uᵢ₋₁,uᵢ)−F(uᵢ,uᵢ₊₁)。F 是实系数齐次三次多项式，对任意实数 a 须满足 F(a,a)=a³、F(a,0)=a³、F(0,a)=0。",
          "设 E=Σᵢ hᵢuᵢ²/2。求使 dE/dt ≤ −λ Σᵢ(uᵢ₊₁−uᵢ)⁴ 对所有网格和状态成立的最大 λ>0 及全部最优通量。证明 Σᵢ hᵢuᵢ 守恒，并证明周期网格上的全局最优性。单个跳跃未必能闭合成周期剖面，须说明界面证书为何仍然有效。说明结论对有限时间步长有何意义。",
          format.zh,
          "对象包含五个数组。rate=[n,d] 表示 λ=n/d。flux=[w,x,y,z,f] 表示 F(a,b)=(wa³+xa²b+yab²+zb³)/f。potential=[p,h] 表示 Ψ(a)=pa⁴/h。gram=[u,v,r,g] 表示半正定矩阵 G=[[u,v],[v,r]]/g。对所有 a,b 要求 Ψ(b)−Ψ(a)−(b−a)F(a,b)=λ(b−a)⁴+(b−a)²[a,b]G[a,b]ᵀ。face=[a,b] 为两个不相等的值，要求二次余项在此为零，且所有满足标定条件的通量在此取值相同。整数限制仅适用于证书。"
        ].join("\n\n")
      },
      example: {rate: [1, 3], flux: [2, 0, 0, 0, 2], potential: [1, 5], gram: [1, 0, 1, 1], face: [2, 3]},
      check: flux
    }
  ];

  if (typeof module !== "undefined" && module.exports) module.exports = {cases};
  else root.ResearchL4 = {cases};
})(typeof window === "undefined" ? globalThis : window);
