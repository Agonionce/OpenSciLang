(() => {
  "use strict";
  const {t, lang} = window.OSL;
  const core = window.PrecisionRecall;
  const get = id => document.getElementById(id);
  const fmt = n => n.toLocaleString("en-US");
  const demo = {n:"100", precision:"0.80", recall:"0.80", mode:"rounded", actual:"", accuracy:""};
  const fields = Object.keys(demo);
  const send = ["copy-card", "csv", "replay"];
  let current, timer;

  function mark(result) {
    const svg = get("strip"), n = result.n;
    svg.replaceChildren();
    const bins = Math.min(n, 200), occupied = new Uint8Array(bins+1);
    for (let k = 0; k <= n; k++) if (result.correct[k]) occupied[Math.round(k*bins/n)] = 1;
    for (let i = 0; i <= bins; i++) {
      const line = document.createElementNS(svg.namespaceURI, "path");
      const x = 5+i*500/bins;
      line.setAttribute("d","M"+x+" 29 V"+(occupied[i] ? 1 : 20));
      line.setAttribute("stroke-width", Math.min(6, 350/bins));
      line.setAttribute("stroke",occupied[i] ? "#ffcd90" : "#649387");
      svg.append(line);
    }
    get("scale-note").textContent = n <= bins ? t("Each tall mark is possible","高线表示可达") :
      t("Tall marks group nearby values","相近的可达值合并显示");
  }

  function example(result, id, heading) {
    const m = result[id], panel = get(id);
    panel.classList.toggle("wide",result.n >= 100000);
    const n = result.n, correct = m.tp + m.tn;
    panel.querySelector(".which").textContent = heading;
    panel.querySelector("caption").textContent = heading+t(" confusion matrix","的混淆矩阵");
    panel.querySelector("strong").textContent = correct+" / "+n;
    panel.querySelectorAll("b").forEach((node,i) => { node.textContent = [m.tp,m.fn,m.fp,m.tn][i]; });
    panel.querySelector(".check").textContent = "P = " + (m.tp+m.fp ? m.tp+"/"+(m.tp+m.fp) : "0") +
      "   R = "+m.tp+"/"+(m.tp+m.fn);
  }

  function show(r) {
    current = r;
    const has = !!r.count;
    get("error").hidden = true;
    get("sharing").hidden = false;
    get("graphic").hidden = !has;
    get("copy-card").hidden = !has;
    get("csv").hidden = !has || r.count > 10000n;
    get("output").classList.toggle("empty", !has);
    if (!has) {
      get("bounds").textContent = t("No matching table","没有相容矩阵");
      get("count").textContent = t("Check the printed digits, class sizes and assumptions. Try removing a constraint.",
        "请核对小数位、样本数和统计假设。试着去掉一个附加条件。");
      return;
    }
    const pct = m => (100*(m.tp+m.tn)/r.n).toLocaleString("en-US",{maximumFractionDigits:5})+"%";
    const matrixCount = fmt(r.count)+t(r.count === 1n ? " confusion matrix" : " confusion matrices"," 张混淆矩阵");
    get("count").textContent = matrixCount + " · " + fmt(r.distinct) +
      t(r.distinct === 1 ? " accuracy" : " distinct accuracies"," 种准确率");
    const fixed = r.distinct === 1, single = r.count === 1n;
    get("bounds").textContent = fixed ? pct(r.best) : pct(r.worst) + " – " + pct(r.best);
    get("bounds").classList.toggle("long",get("bounds").textContent.length > 13);
    mark(r);
    get("best").hidden = single;
    example(r,"worst",single ? t("Only table","唯一解") : fixed ? t("Example A","示例 A") : t("Lowest","最低"));
    if (!single) example(r,"best",fixed ? t("Example B","示例 B") : t("Highest","最高"));
  }

  function invalid(field) {
    get("manual").hidden = true;
    get("manual").value = get("notice").textContent = "";
    const messages = {
      n:t("Enter a whole test size from 2 to 1,000,000.","样本总数应为 2 到 1,000,000 的整数。"),
      actual:t("Use a positive integer below the total test size.","正类数应为小于总样本数的正整数。"),
      link:t("Invalid replay link. Reset the example to start again.","复算链接无效，请重置示例。")
    };
    const message = messages[field] || t("Use 0 to 1 or 0% to 100%, up to six decimal places.","分数应在 0 到 1 或 0% 到 100% 之间，最多六位小数。");
    if (fields.includes(field)) get(field).setAttribute("aria-invalid","true");
    get("error").hidden = false;
    get("error").textContent = message;
    get("output").classList.add("empty");
    get("bounds").textContent = t("Check your input","请检查输入");
    get("count").textContent = message;
    get("sharing").hidden = get("graphic").hidden = true;
    current = null;
  }

  function refresh() {
    clearTimeout(timer);
    const notes = {
      rounded:t("0.80 and 80% use the same rounding interval. The interval for 0.8 is wider.",
        "0.80 和 80% 的舍入区间相同。0.8 的区间更宽。"),
      exact:t("Use this when the supplied values are exact ratios, without rounding.",
        "只在所给分数为未经舍入的精确比值时使用。"),
      python:t("Match Python float formatting at the displayed digits. A percent sign uses Python’s % format.",
        "按显示位数匹配 Python 浮点格式。带百分号时使用 Python 的 % 格式。")
    };
    get("unit-note").textContent = notes[get("mode").value];
    get("manual").hidden = true;
    get("manual").value = get("notice").textContent = "";
    for (const key of fields) get(key).removeAttribute("aria-invalid");
    let r;
    try {
      r = core.solve(Object.fromEntries(fields.map(k => [k,get(k).value])));
    } catch (e) {
      if (!(e instanceof RangeError)) throw e;
      invalid(e.message);
      return;
    }
    show(r);
    for (const id of send) get(id).disabled = false;
  }

  function clearLink() {
    if (location.hash.startsWith("#pr1/")) history.replaceState(null,"",location.pathname+location.search);
    get("language").href = get("language").href.split("#")[0];
  }
  function fill(values) {
    for (const key of fields) get(key).value = values[key];
    refresh();
  }
  function load() {
    if (location.hash.startsWith("#pr1/")) {
      clearTimeout(timer);
      const values = core.fromHash(location.hash);
      if (!values) return invalid("link");
      get("language").href = core.link(values, lang === "zh" ? "en" : "zh");
      fill(values);
    } else refresh();
  }
  get("inputs").onsubmit = e => { e.preventDefault(); refresh(); };
  get("inputs").oninput = () => {
    clearLink();
    clearTimeout(timer);
    current = null;
    for (const id of send) get(id).disabled = true;
    get("notice").textContent = "";
    get("manual").hidden = true;
    timer = setTimeout(refresh, 110);
  };
  for (const btn of document.querySelectorAll("[data-example]")) btn.onclick = () => {
    const digit = {n:"899",precision:"0.94",recall:"0.92"};
    const variants = {start:{}, support:{actual:"50"}, known:{accuracy:"80%"}, possible:{accuracy:"67%"}, gap:{accuracy:"69%"},
      digit, digitScore:{...digit, accuracy:"0.99"}, digitCount:{...digit, actual:"88"}};
    clearLink();
    const key = btn.dataset.example;
    const mode = key.startsWith("digit") && get("mode").value === "python" ? "python" : "rounded";
    fill({...demo, mode, ...variants[key]});
    const box = get("output").getBoundingClientRect();
    if (box.top > innerHeight*.68 || box.top < 0) get("output").scrollIntoView();
  };

  async function copy(line) {
    const saved = current;
    get("manual").hidden = true;
    try {
      await navigator.clipboard.writeText(line);
      if (saved === current) get("notice").textContent = t("Copied.","已复制。");
    } catch {
      if (saved !== current) return;
      const box = get("manual");
      box.hidden = false;
      box.value = line;
      box.select();
      get("notice").textContent = t("Copy the selected text.","请手动复制选中的内容。");
    }
  }
  get("replay").onclick = () => current && copy(core.link(current.labels,lang));
  get("copy-card").onclick = () => current && copy(core.modelCard(current,lang));
  get("csv").onclick = () => {
    if (!current) return;
    const url = URL.createObjectURL(new Blob([core.csv(current.labels)],{type:"text/csv;charset=utf-8"}));
    const a = document.createElement("a");
    a.href = url;
    a.download = "openscilang-confusion-matrices.csv";
    a.click();
    setTimeout(() => URL.revokeObjectURL(url),10000);
  };
  addEventListener("hashchange",load);
  load();
})();
