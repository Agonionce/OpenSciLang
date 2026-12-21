// Independent, adjustable numerical checks for readers. Never used for grading.
// See docs/research-l5.md for versions, units, assumptions and limitations.
(function (root) {
  "use strict";
  const pi = Math.PI;
  const finite = (...xs) => xs.every(Number.isFinite);
  const worksheets = {
    transit: {
      note: {
        en: "Circular, dark planet of negligible mass. Uniform stellar brightness. Enter independent masses and radii in solar units. The forward calculation imposes no mass–radius law.",
        zh: "圆轨道，行星不发光、质量可忽略，恒星亮度均匀。用太阳单位独立输入质量与半径。正向计算未强加质量半径关系。"
      },
      inputs: {"M★ / M☉": 0.75181561910703, "R★ / R☉": 0.795956026334058, "Rp / R☉": 0.0795956026334058,
        "a / R☉": 7.95956026334058, "i (°)": 87.1340160174012},
      run(m, r, rp, a, i) {
        if (!finite(m, r, rp, a, i) || !(m > 0 && r > rp && rp > 0 && a > r + rp && i > 0 && i <= 90)) return;
        const k = rp / r, A = a / r, b = i === 90 ? 0 : A * Math.cos(i * pi / 180);
        if (b >= 1 - k) return;
        const period = 2 * pi * Math.sqrt((a * 6.957e8) ** 3 / (1.3271244e20 * m));
        const duration = s => period / pi * Math.asin(Math.sqrt(((1 + s * k)**2 - b*b) / (A*A - b*b)));
        const tT = duration(1), tF = duration(-1);
        if (!(k*k > 0 && tF > 0 && tF < tT && tT < period / 2 && finite(period, k*k, tT, tF, b))) return;
        return {"P (s)": period, "ΔF": k*k, "tT (s)": tT, "tF (s)": tF, "b": b};
      }
    },
    opera: {
      note: {
        en: "Independent group errors. δt = light time − neutrino time. Vary the event time within the 0.6 s cycle. The endpoint is the limit before reset. The event correction alone cannot refit the sample.",
        zh: "假设两组误差独立。δt 为光的飞行时间减去中微子的飞行时间。可在 0.6 秒周期内改变事件时刻。0.6 秒取复位前的左极限。单事件修正不能重拟合整组数据。"
      },
      inputs: {"A (ns)": 595, "σA (ns)": 8, "B (ns)": 668, "σB (ns)": 4,
        "Δfiber (ns)": 73.2, "Δf/f (ppm)": 0.124, "t (s)": 0.3},
      run(a, sa, b, sb, delay, ppm, time) {
        if (!finite(a, sa, b, sb, delay, ppm, time) || sa < 0 || sb < 0 || time < 0 || time > 0.6) return;
        const diff = a - b, sigma = Math.hypot(sa, sb), shift = -delay + ppm * (1000 * time);
        if (!finite(diff, sigma, shift)) return;
        return {"A − B (ns)": diff, "σ(A − B) (ns)": sigma, "Δδt (ns)": shift};
      }
    },
    pulsar: {
      note: {
        en: "Use the published rounded masses and T☉ = 4.925490947 μs. Rates in 10⁻¹² s/s. Compare the ratio with and without the Galactic correction.",
        zh: "使用刊印精度的质量和 T☉ = 4.925490947 μs。速率单位为 10⁻¹² s/s。比较加入与去除银河系修正时的比值。"
      },
      inputs: {"m₁ / M☉": 1.438, "m₂ / M☉": 1.390, "P (d)": 0.322997448918,
        "e": 0.617134, "Ṗobs": -2.423, "Ṗgal": -0.025},
      run(m1, m2, p, e, obs, gal) {
        if (!finite(m1, m2, p, e, obs, gal) || m1 <= 0 || m2 <= 0 || p <= 0 || e < 0 || e >= 1) return;
        const rate = -192 * pi / 5 * (2 * pi * 4.925490947e-6 / (p * 86400)) ** (5 / 3)
          * (1 + 73 * e**2 / 24 + 37 * e**4 / 96) / (1 - e**2) ** 3.5
          * m1 * m2 / Math.cbrt(m1 + m2) * 1e12;
        const intrinsic = obs - gal, ratio = intrinsic / rate;
        if (!(rate < 0 && finite(rate, intrinsic, ratio))) return;
        return {"ṖGR": rate, "Ṗobs − Ṗgal": intrinsic, "(Ṗobs − Ṗgal) / ṖGR": ratio};
      }
    }
  };
  if (typeof module !== "undefined") module.exports = worksheets;
  else root.Replication = worksheets;
})(globalThis);
