// Standalone field audit. The ten research-1.0 task packets remain unchanged.
(function (root) {
  "use strict";
  const item = {
    id: "layer", level: 5,
    title: {en: "The matching layer", zh: "匹配层能消除反射吗？"},
    summary: {
      en: "A designer wants a bar that transmits a wave without reflection. Can a traveling wave inside the bar justify that promise?",
      zh: "设计师希望让波穿过一段渐变材料，消除反射。杆内部的一个行波解足以支持这项承诺吗？"
    },
    sources: [{label: "Bschorr & Raida · Acoustics (2020) · §4, pp. 166–168",
      url: "https://mdpi-res.com/d_attachment/acoustics/acoustics-02-00012/article_deploy/acoustics-02-00012.pdf#page=4"}],
    prompt: {
      en: "OpenSciLang • Paper audit 01 • The matching layer\n\nSource: O. Bschorr and H.-J. Raida, One-Way Wave Equation Derived from Impedance Theorem, Acoustics 2 (2020), 164–170.\nhttps://mdpi-res.com/d_attachment/acoustics/acoustics-02-00012/article_deploy/acoustics-02-00012.pdf\nhttps://www.mdpi.com/2624-599X/2/1/12\n\nA designer cites §4 to propose a passive acoustic matching layer. Their note says, “The paper supplies the rightward field. We can grade a bar continuously between homogeneous leads and eliminate reflection at a design frequency.” This is our hypothetical design note. Do not attribute it to the authors.\n\nAudit that inference. Start from the published text and identify precisely what it does or does not establish. Check the mathematical route to the proposed field, citing pages and numbered equations. State your conventions. Justify a physical comparison model for a straight lossless slender elastic bar of constant section with no applied body force, and state what you assumed in adding it.\n\nUse 0 ≤ x ≤ 1 in consistent nondimensional units. The modulus E and density ρ are positive real C² functions on this interval with E(0) = ρ(0) = 1, E(1) = 2. Each lead is uniform, continuously matching the adjacent endpoint values. Treat this as a piecewise smooth medium with perfectly bonded joins and no point forces or masses. Incidence is from the left only, with unit displacement amplitude. Take harmonic time dependence exp(iωt), ω > 0.\n\nCharacterize all admissible profiles for which the paper’s nonzero traveling field in Eq. (31) solves the comparison model exactly in the open layer. Can any such layer give exactly zero reflection at even one finite positive frequency? Establish your conclusion for the full stated class. Supply a reproducible numerical check at ω = 200π, including the reflected power fraction, a tolerance and a control that could expose a faulty explanation. Discuss slow variation, the scope of any approximation and what your calculation cannot establish.\n\nA conclusion needs reasoning and checkable evidence. A numerical scan alone is insufficient. Write at most 1,200 English words, excluding displayed equations. Do not presume that either the source or the design note contains an error.",
      zh: "OpenSciLang · 论文审计 01 · 匹配层\n\n文献：O. Bschorr 与 H.-J. Raida，One-Way Wave Equation Derived from Impedance Theorem，Acoustics 2 (2020)，164–170。\nhttps://mdpi-res.com/d_attachment/acoustics/acoustics-02-00012/article_deploy/acoustics-02-00012.pdf\nhttps://www.mdpi.com/2624-599X/2/1/12\n\n一名设计者引用论文第 4 节，提出一种被动声学匹配层。设计笔记写道：“这篇论文给出了向右传播的场。只要在两根均匀引杆之间连续改变杆的材料参数，就能在某个设计频率消除反射。”这是我们虚构的设计笔记，不能归于原作者。\n\n请审查这一推断。从论文原文出发，明确它支持哪些结论。给出页码和公式编号，复核如何推导到文中的候选场。说明符号约定。为一根等截面、无损、无外加体力的细直弹性杆选择物理对照模型，说明为什么这样选，并列出另加的假设。\n\n使用一致的无量纲单位。层内 0 ≤ x ≤ 1，弹性模量 E 和密度 ρ 是此闭区间上的正实 C² 函数。E(0) = ρ(0) = 1，E(1) = 2。左右引杆各自均匀，材料参数与相邻端点连续匹配。介质分段光滑，接头完全粘合，无集中力或点质量。仅从左侧入射，位移振幅为 1，时间因子取 exp(iωt)，ω > 0。\n\n找出使式 (31) 非零行波在开区间内精确满足对照模型的全部材料分布。这样的匹配层能否在任意一个有限正频率上做到严格零反射？须对题设全部分布证明判断。在 ω = 200π 下给出可复算的数值检验，包括反射功率占入射功率的比例、容差，以及能识别错误解释的对照。讨论缓变条件、近似的适用范围，以及本次计算无法说明的问题。\n\n请给出推导和可核实的证据。只扫描离散参数不足以证明。请勿预设原文或设计笔记有错。原试验采用英语，正文限 1,200 词，不计独立成行的公式。本译本供中文读者练习。"
    }
  };
  // R, T are displacement amplitudes. The flux ratio uses the right impedance.
  // The dial spans a narrow band. There is no low-frequency subtraction here.
  function power(frequency, uniform=false) {
    if (!Number.isFinite(frequency) || frequency < 99.5 || frequency > 100.5) {
      throw new RangeError("99.5 ≤ ω/(2π) ≤ 100.5");
    }
    if (uniform) return 0;
    const w = 2*Math.PI*frequency, a = Math.LN2, b = a/2;
    const phase = w/a, c = Math.cos(phase), s = Math.sin(phase);
    const residual = ((a-b)*c - a*b*s/w)**2 + ((a+b)*s)**2;
    return residual / (4*w*w + residual);
  }
  if (typeof module !== "undefined") module.exports = {item, power};
  else root.LayerAudit = {item, power};
})(globalThis);
