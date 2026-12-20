"use strict";

// The controls are synthetic reconstructions, independent of the Figure 9 lab.
function testLoss(correctPermille) {
  if (!Number.isInteger(correctPermille) || correctPermille < 900 || correctPermille > 999)
    throw new RangeError("Expected 900 to 999");
  const q = correctPermille / 1000;
  return -(297060 * Math.log(q) + 2940 * Math.log(0.4)) / 300000;
}

// M and R are in nominal solar units, P in days. See IAU 2015 Resolution B3.
function orbitScale(mass, coefficient, period = 9.12, radius = 1) {
  const mu = 1.3271244e20 * mass;
  return Math.cbrt(mu * (period * 86400) ** 2 / coefficient) / (6.957e8 * radius);
}

if (typeof module !== "undefined") module.exports = {testLoss, orbitScale};
if (typeof window !== "undefined") {
  const get = id => document.getElementById(id);
  const {t} = window.OSL;
  const show = (id, value, hit) => {
    get(id).textContent = value + (hit ? t(" · Matches"," · 相符") : t(" · Misses target"," · 不符"));
    get(id).classList.toggle("hit", hit);
  };
  function refreshPaper() {
    const q = Number(get("probability").value);
    const mass = Number(get("solar-mass").value) / 1000;
    const loss = testLoss(q);
    const standard = orbitScale(mass, 4 * Math.PI ** 2);
    get("probability-display").textContent = (q / 1000).toFixed(3);
    get("solar-display").textContent = mass.toFixed(3);
    get("printed-scale").textContent = orbitScale(mass, 4 * Math.PI).toFixed(5);
    show("trial-loss", loss.toFixed(6), loss.toFixed(2) === "0.03");
    show("orbit-scale", standard.toFixed(5), standard.toFixed(2) === "27.09");
  }
  for (const id of ["probability","solar-mass"]) get(id).addEventListener("input",refreshPaper);
  refreshPaper();
  for (const el of document.querySelectorAll(".trial-knob")) el.hidden = false;
}
