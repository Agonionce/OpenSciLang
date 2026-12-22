(() => {
  "use strict";
  const {lang,t,pageURL} = window.OSL;
  const get = id => document.getElementById(id);
  const format = n => n.toLocaleString("en-US");
  const total = values => values.reduce((a,b) => a+b,0);
  const real = row => [total(row.slice(0,4)),2*row[4],2*row[5],row[6]];
  const labels = [t("Scalar potential","标量势"), t("Fermion mass","费米子质量"),
    t("Yukawa","汤川耦合"), t("Gauge","规范项")];
  const buttons = document.querySelectorAll("[data-kind]");
  const parity = get("parity"), generations = get("generations");
  let kind, record;

  function draw(writeURL = true) {
    const g = Number(generations.value), even = parity.checked, a = kind === "doublet";
    const data = window.BSM.count(kind,g);
    const all = real(data.all), restricted = real(data.even);
    const sm = total(real(window.BSM.count("sm",g).all));
    const N = total(all), E = total(restricted);
    const active = even ? restricted : all;
    const n = total(active), reference = a ? 2*sm : N;
    const name = a ? "Z₂" : t("R-parity","R 宇称");
    const difference = n - reference;
    const delta = (difference > 0 ? "+" : difference < 0 ? "−" : "") + format(Math.abs(difference));
    const hash = "#b1/" + kind + "/" + g + "/" + Number(even);
    const path = "bsm.html" + hash;
    if (writeURL) history.replaceState(null,"",hash);
    get("language").href = pageURL(path, lang === "en" ? "zh" : "en");
    const url = new URL(path, "https://ephemeral6.github.io/OpenSciLang/" + (lang === "zh" ? "zh/" : ""));
    if (lang === "en") url.searchParams.set("lang","en");
    record = {
      paper:"https://arxiv.org/abs/2612.27739v1", experiment:url.href, inventory:kind,
      generations:g, synthetic_generations:g !== 3,
      added_symmetry:even ? (a ? "only H2 odd under exact Z2" : "R-parity alone") : null,
      convention:"Real coefficients before field redefinitions",
      columns:["V1","V2","V3","V4","M_complex","Y_complex","gauge_real"],
      all:data.all, even:data.even, base_total:N, even_total:E, selected_total:n, sm_total:sm
    };
    get("feedback").textContent = "";
    get("manual").hidden = true;
    for (const button of buttons) button.setAttribute("aria-pressed",String(button.dataset.kind === kind));
    get("restriction").textContent = a ? t("Flip only H₂ under Z₂","只让 H₂ 在 Z₂ 下变号") :
      t("Require R-parity alone","仅增加 R 宇称守恒要求");
    get("scope").textContent = g !== 3 ? t("Hypothetical","假想代数") :
      even ? t("Added symmetry","额外对称性") : t("Paper setting","论文条件");
    get("total").textContent = format(n);
    get("sum").textContent = active.map(format).join(" + ") + " = " + format(n);
    get("change").textContent = a ? t(delta + " vs twice the SM count",
      "比标准模型的两倍" + (difference > 0 ? "多 " : "少 ") + format(Math.abs(difference)) + " 项") :
      t(format(N-n) + " removed", "排除 " + format(N-n) + " 项");
    get("baseline").textContent = a ? t("Twice the Standard Model","标准模型的两倍") + " (2 × " + format(sm) + ")" :
      t("MSSM fields · base","MSSM 组成场 · 原条件");
    get("model").textContent = (a ? t("Two doublets","两个双重态") : t("MSSM fields","MSSM 组成场")) +
      (even ? " + " + name : t(" · base"," · 原条件"));
    get("base-total").textContent = format(reference);
    get("model-total").textContent = format(n);
    get("base-bar").style.width = (100*reference/N) + "%";
    get("current-bar").style.width = (100*n/N) + "%";
    get("explain").textContent = even ?
      t("With the same fields, " + name + " reduces the count from " + format(N) + " to " + format(E) + ".",
        "场清单保持不变。增加 " + name + " 约束后，计数从 " + format(N) + " 变为 " + format(E) + "。") :
      a ? t("Try the symmetry. Does the count stay above twice the Standard Model value?",
        "加上对称性要求，系数个数还超过标准模型的两倍吗？") :
        t("Both bars start with the same fields. Turn on R-parity to exclude odd interactions.",
          "两栏从相同的场出发。勾选 R 宇称，排除奇宇称相互作用。");
    get("rule").textContent = a ?
      t("Only H₂ changes sign. Every term with an odd number of H₂ or conjugate H₂ factors vanishes, including all Yukawa interactions with H₂.",
        "只有 H₂ 变号。H₂ 及其共轭因子总数为奇数的项都被排除，包括所有涉及 H₂ 的汤川耦合。") :
      t("Squarks, sleptons, higgsinos and gauginos are odd. A product containing an odd number of these fields cannot conserve R-parity. No supersymmetric coupling relations are imposed.",
        "夸克、轻子、希格斯场和规范场的超对称伙伴为奇。含奇数个这样的场因子的乘积不能保持 R 宇称。这里没有施加超对称耦合关系。");
    get("caption").textContent = (a ? t("Two doublets","两个双重态") : t("MSSM fields","MSSM 组成场")) +
      " · " + t(g === 1 ? "1 generation" : g + " generations",g + " 代") +
      (g === 3 ? "" : t(" · hypothetical"," · 假想"));
    get("even-head").textContent = "+ " + name;
    get("ledger").classList.toggle("restricted",even);
    get("rows").replaceChildren(...labels.map((label,i) => {
      const row = document.createElement("tr");
      const header = document.createElement("th");
      header.scope = "row";
      header.textContent = label;
      row.append(header);
      for (const count of [all[i],restricted[i]]) row.insertCell().textContent = format(count);
      return row;
    }));
    get("all-count").textContent = format(N);
    get("even-count").textContent = format(E);
    get("command").textContent = "python check.py --generations " + g;
  }

  function restore() {
    const match = /^#b1\/(doublet|mssm)\/([1-4])\/([01])$/.exec(location.hash);
    kind = match?.[1] || "doublet";
    generations.value = match?.[2] || "3";
    parity.checked = match?.[3] === "1";
    draw(false);
  }
  for (const button of buttons) button.onclick = () => {
    if (button.dataset.kind === kind) return;
    kind = button.dataset.kind;
    parity.checked = false;
    draw();
  };
  generations.onchange = parity.onchange = () => draw();
  get("reset").onclick = () => {
    kind = "doublet";
    generations.value = "3";
    parity.checked = false;
    draw();
  };
  get("copy-state").onclick = async () => {
    const selection = record;
    get("manual").hidden = true;
    try {
      await navigator.clipboard.writeText(selection.experiment);
      if (record === selection) get("feedback").textContent = t("Experiment link copied.","已复制实验链接。");
    } catch {
      if (record !== selection) return;
      get("feedback").textContent = t("Copy the selected link below.","请手动复制下方选中的链接。");
      const link = get("manual");
      link.value = selection.experiment;
      link.hidden = false;
      link.focus();
      link.select();
    }
  };
  get("save-result").onclick = () => {
    const link = document.createElement("a");
    link.download = "openscilang-bsm-" + kind + "-" + generations.value + (parity.checked ? "-even" : "") + ".json";
    link.href = URL.createObjectURL(new Blob([JSON.stringify(record,null,2) + "\n"],{type:"application/json"}));
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href),30000);
  };
  restore();
  addEventListener("hashchange",restore);
  for (const name of ["controls","results","ledger"]) get(name).hidden = false;
})();
