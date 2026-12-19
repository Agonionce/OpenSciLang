// Public research prompts only. A human reader evaluates the evidence.
(function (root, build) {
  "use strict";
  if (typeof module === "object" && module.exports) module.exports = build();
  else root.ResearchL5 = build();
})(typeof window === "undefined" ? globalThis : window, function () {
  "use strict";

  const replication = {
    en: "In reproduction, give a rerunnable example with labeled inputs, units, operations, expected values and justified numerical tolerances. Separate your test tolerances from measurement errors. Cite a page and an equation, table or passage for each source used. Distinguish the authors’ claim from your extension. Explain what the evidence supports, challenges or leaves undecided.",
    zh: "在 reproduction 中给出可复算的例子，逐项注明输入、单位、运算、预期值和数值容差的依据。分清检验容差与测量误差。每份引用都要给出页码和公式、表格或段落。分开陈述原作者主张和你的外推，说明证据支持什么、质疑什么、哪些仍无法判定。"
  };

  const cases = [
    {
      id: "transit",
      level: 5,
      title: { en: "A planet from four numbers", zh: "四个数能确定一颗行星吗？" },
      summary: {
        en: "Decide what an ideal transit light curve lets an observer put in a planet catalogue.",
        zh: "从一条理想凌星光变曲线出发，判断哪些物理量可以写入行星目录。"
      },
      prompt: {
        en: [
          "A catalogue editor cites Seager & Mallén-Ornelas (astro-ph/0206228v1) for a unique solution. Audit what that means for the stellar mass and radius, orbital size and inclination, and planet radius. Reconstruct the paper’s assumptions and identify the provenance of each constraint.",
          "Use this synthetic observation of consecutive transits. Period 259200 s, fractional flux loss 0.010000, first-to-fourth contact 8107.059732 s, second-to-third contact 6187.709016 s. Use GM☉ = 1.3271244 × 10²⁰ m³/s² and R☉ = 6.957 × 10⁸ m as unit conventions. Work with the exact contact geometry. For any extra physical calibration, justify it from the paper and specify its normalization.",
          "Build one admissible system and predict the four inputs back from it. Decide whether a second system with different absolute radii can give the same data. Prove your answer within the authors’ model, then repeat after changing just one non-observational premise. Give a numerical witness or an exclusion argument for each verdict. As a separate control, increase only the second-to-third contact duration by 60 s. Quantify one inference that changes and explain how to tell a physical ambiguity from a numerical one.",
          replication.en
        ].join("\n\n"),
        zh: [
          "一名星表编辑援引 Seager 与 Mallén-Ornelas（astro-ph/0206228v1）的唯一解结论。请审查这对恒星质量、恒星半径、轨道尺度、倾角和行星半径分别意味着什么。还原原文的假设，逐条说明各项约束从何而来。",
          "给定连续两次凌星的合成观测。周期 259200 s，相对通量下降 0.010000，第一至第四接触历时 8107.059732 s，第二至第三接触历时 6187.709016 s。单位换算约定 GM☉ = 1.3271244 × 10²⁰ m³/s²、R☉ = 6.957 × 10⁸ m。用精确接触几何。若另加物理标定，须交代原文依据和归一化约定。",
          "构造一组物理上允许的系统参数，正向算回四项输入。绝对半径不同的另一组系统能否给出同样的数据？先在作者的模型内证明判断，再只改变一条非观测前提重做判断。每次都给出数值见证或排除论证。另做一组对照，仅将第二至第三接触历时延长 60 s，量化一项推断的变化，说明如何区分物理歧义和数值误差。",
          replication.zh
        ].join("\n\n")
      },
      sources: [
        { label: "Seager & Mallén-Ornelas · astro-ph/0206228v1", url: "https://arxiv.org/pdf/astro-ph/0206228v1" }
      ]
    },
    {
      id: "opera",
      level: 5,
      title: { en: "Timing the Gran Sasso beam", zh: "格兰萨索的飞行时间" },
      summary: {
        en: "Decide which timing claims survive a comparison of two OPERA analyses and two other measurements.",
        zh: "交叉核对两版 OPERA 分析和另外两组测量，判断哪些计时结论站得住。"
      },
      prompt: {
        en: [
          "Audit the evidence for a propagation-time difference between CNGS neutrinos and light in vacuum. Start with the 2009–2011 main sample in OPERA 1109.4897v2 and v4. Give the claim each version actually makes, including uncertainty and scope. Keep the special beam runs distinct.",
          "Build a signed model from the detector timing chain. Quantitatively account for the change between the two main estimates as far as the published inputs allow. Predict what your model would do to identical test events at two different positions within a data acquisition cycle. Compare with a competing explanation that fits one observation and identify a measurement that discriminates.",
          "Use LVD–OPERA 1206.2488v1 to reconstruct a contrast from the reported groups and ICARUS 1208.2629v2 to check a prediction for a different detector. Translate sign conventions, propagate the relevant uncertainties and state what is shared across checks. Separate measured, inferred and hypothetical quantities. What, if anything, can you conclude about the neutrinos themselves?",
          replication.en
        ].join("\n\n"),
        zh: [
          "审查 CNGS 中微子与真空中光的飞行时间差证据。从 OPERA 1109.4897v2 和 v4 的 2009–2011 年主样本入手，分别说明两个版本的原意、不确定度和适用范围。特殊束流的测量须单独处理。",
          "从探测器计时链建立带符号的模型。在公开输入允许的范围内，定量解释两版主估计的差异。把相同测试事件分别放在一个数据采集周期内的两个不同位置，预测模型会给出什么。再提出一个能解释其中一项观测的竞争解释，找出能区分二者的测量。",
          "用 LVD–OPERA 1206.2488v1 的分组数据独立算出一个对比量，再用 ICARUS 1208.2629v2 检查模型对另一台探测器的预测。统一符号方向，传播相关不确定度，说明各项检验共享哪些条件。区分实测、反推与假设量。证据对中微子自身的性质能说明什么？",
          replication.zh
        ].join("\n\n")
      },
      sources: [
        { label: "OPERA · 1109.4897v2", url: "https://arxiv.org/pdf/1109.4897v2" },
        { label: "OPERA · 1109.4897v4", url: "https://arxiv.org/pdf/1109.4897v4" },
        { label: "LVD–OPERA · 1206.2488v1", url: "https://arxiv.org/pdf/1206.2488v1" },
        { label: "ICARUS · 1208.2629v2", url: "https://arxiv.org/pdf/1208.2629v2" }
      ]
    },
    {
      id: "pulsar",
      level: 5,
      title: { en: "An orbit against the clock", zh: "用脉冲星检验轨道衰减" },
      summary: {
        en: "Audit the strength of a gravitational radiation test using decades of pulsar timing.",
        zh: "用数十年的双星计时结果，审查引力辐射检验的证据强度。"
      },
      prompt: {
        en: [
          "Assess the quantitative claim about gravitational radiation in §5.1 of Weisberg & Huang (1606.02744v1) for PSR B1913+16. What degree of agreement between timing and theory can an independent reader defend from the printed data?",
          "Start with the two component masses reported in §4.3 and orbital measurements in Table 2. Build the prediction without fitting to the measured decay. Independently construct the observational quantity that belongs in the comparison. Explain which measurements and theoretical assumptions enter both paths. Show the signed rates, their ratio and a quantitative measure of agreement.",
          "Audit the precision of the reported comparison. Bound the effect of the displayed precision on both paths and explain which uncertainties you can reconstruct. As a control, change one physically motivated modeling choice while keeping the measurements fixed. Quantify whether this changes the verdict and justify which calculation tests the published claim.",
          replication.en
        ].join("\n\n"),
        zh: [
          "审查 Weisberg 与 Huang（1606.02744v1）第 5.1 节关于 PSR B1913+16 引力辐射的定量论断。独立读者仅凭刊出数据，能为计时结果与理论预言之间怎样的符合程度辩护？",
          "从第 4.3 节给出的两颗星的质量及表 2 的轨道测量出发，不用观测到的衰减率拟合理论预言。另从观测路径构造适合与预言比较的量。说明两条路径各自和共同依赖哪些测量与理论假设。给出带符号的速率、比值和定量的符合程度。",
          "审查原文报告的精度。对两条路径分别估计刊印位数所造成的误差界，说明能重建哪些不确定度。作为对照，固定测量值，只改变一个有物理依据的建模选择。量化判断是否改变，并论证哪次计算检验了原文主张。",
          replication.zh
        ].join("\n\n")
      },
      sources: [
        { label: "Weisberg & Huang · 1606.02744v1", url: "https://arxiv.org/pdf/1606.02744v1" }
      ]
    }
  ];
  return { cases };
});
