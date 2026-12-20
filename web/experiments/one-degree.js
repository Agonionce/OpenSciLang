"use strict";

// Temperatures are in hundredths of a degree. Energies are integer joules
// for the entire 2 kg sample. Zero enthalpy is arbitrary and cancels.
function enthalpy(t, start, latent) {
  const melted = Math.min(200, Math.max(0,t-start));
  return 38 * (Math.min(t,start)-4000) + (39+10*latent)*melted + 40*Math.max(0,t-start-200);
}
function heat(t, start, latent=210, width=100) {
  return enthalpy(t+width,start,latent) - enthalpy(t,start,latent);
}
function interval(t, start, bias) {
  // The bias shifts both endpoints together. For any fixed temperature
  // the reading increases weakly with L. For fixed L it is piecewise affine.
  const points = [t-bias,t+bias];
  for (const p of [start-100,start,start+100,start+200]) {
    if (p>t-bias && p<t+bias) points.push(p);
  }
  return [Math.min(...points.map(x=>heat(x,start,210))),
          Math.max(...points.map(x=>heat(x,start,213)))];
}
function design(t,bias) {
  if (!Number.isInteger(t) || t<4400 || t>4900 ||
      !Number.isInteger(bias) || bias<0 || bias>60) throw new RangeError("Design outside lab");
  const a = interval(t,4500,bias), b = interval(t,4600,bias);
  const gap = Math.max(0,a[0]-b[1],b[0]-a[1]);
  const bound = 2101*Math.max(0,100-2*bias);
  return {a,b,gap,bound};
}
if (typeof module !== "undefined") module.exports = {heat,interval,design};

if (typeof document !== "undefined") {
  const {t} = window.OSL;
  const el = id => document.getElementById(id);
  const kj = joules => String(joules/1000);
  const span = values => (values[0]===values[1] ? kj(values[0]) : values.map(kj).join("–"))+" kJ";
  const temp = x => (x/100).toFixed(2);
  const probe = el("probe"), tolerance = el("tolerance");
  const preset = /^#try=(\d{4}),(\d{1,2})$/.exec(location.hash);
  if (preset && +preset[1]>=4400 && +preset[1]<=4900 && +preset[2]<=60 &&
      +preset[1]%5===0 && +preset[2]%5===0) {
    probe.value = preset[1];
    tolerance.value = preset[2];
  }
  const x = a => 50+(a-4300)*0.86;
  const y = a => 242-a/1000;
  for (const [name,s] of [["a",4500],["b",4600]]) {
    const line = [4300,s-100,s,s+100,s+200,5000].map(r=>x(r)+","+y(heat(r,s)));
    el("curve-"+name).setAttribute("points",line.join(" "));
  }
  function render() {
    const u = +probe.value, d = +tolerance.value;
    el("share-state").textContent = "";
    el("share-url").hidden = true;
    for (const input of [probe,tolerance]) {
      const position = (input.value-input.min)/(input.max-input.min);
      input.style.setProperty("--position",100*position+"%");
    }
    const {a,b,gap,bound} = design(u,d);
    el("from").textContent = temp(u)+" → "+temp(u+100)+" °C";
    el("offset").textContent = "±"+temp(d)+" °C";
    probe.setAttribute("aria-valuetext",el("from").textContent);
    tolerance.setAttribute("aria-valuetext",el("offset").textContent);
    el("range-a").textContent=span(a);
    el("range-b").textContent=span(b);
    el("gap").textContent=kj(gap);
    el("outcome").textContent = !bound
      ? t("Every setting permits an ambiguous reading. Can you prove why?", "任何起点都可能产生歧义。你能证明原因吗？")
      : gap===bound ? t("Best possible separation. Can you prove it?", "已达到最大间距。你能证明吗？")
      : gap>0 ? t("The predictions separate. Can you widen the gap?", "预测区间已分开。还能拉得更远吗？")
      : t("The ranges overlap. Move the start temperature.", "预测区间有重叠，试着移动起点。");
    el("band").setAttribute("x",x(u-d));
    el("band").setAttribute("width",x(u+d)-x(u-d));
    el("marker").setAttribute("transform","translate("+x(u)+",0)");
    el("dot-a").setAttribute("cy",y(heat(u,4500)));
    el("dot-b").setAttribute("cy",y(heat(u,4600)));
    el("chart-desc").textContent = t("At the selected starting temperature and nominal parameters, a 1 °C rise requires ",
      "在选定的起始温度和标称参数下，升温 1 °C 时，模型 A 的吸热量为 ") +
      kj(heat(u,4500)) + t(" kJ in model A and ", " kJ，模型 B 为 ") + kj(heat(u,4600)) + t(" kJ in model B.", " kJ。");
  }
  function link() {
    const url = window.OSL.pageURL("one-degree.html");
    url.hash = "try="+probe.value+","+tolerance.value;
    return url;
  }
  function change() {
    render();
    if (location.hash.startsWith("#try=") && location.protocol.startsWith("http")) {
      history.replaceState(null,"",location.href.split("#")[0]);
    }
  }
  for (const input of [probe,tolerance]) input.addEventListener("input",change);
  el("reset-lab").onclick=()=>{probe.value=4600;tolerance.value=20;change()};
  el("copy-window").onclick=async()=>{
    const href=link().href;
    try {
      await navigator.clipboard.writeText(href);
      el("share-state").textContent=t("Link copied with both settings.","已复制链接，含两个滑块的设置。");
    } catch {
      el("share-url").hidden=false;
      el("share-url").value=href;
      el("share-url").select();
    }
  };
  el("copy-proof").onclick=async()=>{
    const prompt = el("problem").innerText;
    try {
      await navigator.clipboard.writeText(prompt);
      el("copy-state").textContent=t("Copied without the solution.","已复制，未含解答。");
    } catch {
      const range=document.createRange();
      range.selectNodeContents(el("problem"));
      const selection=window.getSelection();
      selection.removeAllRanges();
      selection.addRange(range);
      el("copy-state").textContent=t("Prompt selected. Copy the text.","题面已选中，请复制。");
    }
  };
  render();
}
