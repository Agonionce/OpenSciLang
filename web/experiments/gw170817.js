"use strict";
(async () => {
  const {t,root,locale,pageURL}=window.OSL;
  const $=id=>document.getElementById("gw-"+id);
  const loading=$("loading"), lab=$("lab");
  const choose=name=>lab.querySelector('input[name="'+name+'"]:checked').value;
  const power=x=>x.toExponential(5).replace("e-","e−");
  const seconds=x=>x>0?"+"+x:String(x).replace("-","−");
  const fraction=p=>(Math.log10(p)+48)/9*100;
  const share=t("Copy experiment link","复制实验链接");
  function showError() {
    lab.hidden=true;
    loading.textContent=t("Couldn’t load the samples. Reload the page or follow the Python replay below.",
      "样本未能加载。请刷新页面，也可用下方 Python 程序复算。");
    loading.hidden=false;
  }
  loading.hidden=false;
  try {
    const response=await fetch(new URL("audits/gw170817/slices.json",root));
    if (!response.ok) throw Error("Missing data");
    const data=await response.json();
    const gate=GW170817.gate(data);
    if (gate.count!==819 || gate.nonzero!==819) throw Error("Unexpected gate samples");
    function draw(site,taper,bridge) {
      const {offsets,values,control,ratio}=GW170817.examine(data,site,taper,bridge);
      const winner=seconds(offsets[values.indexOf(control)]);
      $("ratio").textContent=ratio.toLocaleString(locale,{maximumSignificantDigits:ratio>=1000?6:4})+"×";
      $("outcome").textContent=ratio>1?
        t("The center beats all six controls. The strongest control is at "+winner+" s.",
        "中心窗超过六个对照。最强对照在 "+winner+" 秒。"):
        t("The "+winner+" s control beats the center. Try a different edge weight.",
        winner+" 秒的对照超过中心窗。换一个窗函数试试。");
      const plot=$("plot"), table=$("table");
      plot.replaceChildren();
      table.replaceChildren();
      for (const [i,tick] of ["10⁻⁴⁸","10⁻⁴⁵","10⁻⁴²","10⁻³⁹"].entries()) {
        const line=document.createElement("div");
        line.className="gw-tick";
        line.style.bottom=i/3*100+"%";
        line.textContent=tick;
        plot.append(line);
      }
      values.forEach((value,j)=>{
        const col=document.createElement("div"), dot=document.createElement("i"), label=document.createElement("span");
        if (j===3) col.className="gw-center";
        dot.style.height=fraction(value)+"%";
        label.textContent=seconds(offsets[j]);
        col.title=label.textContent+" s · "+power(value);
        col.append(dot,label);
        plot.append(col);
        const row=table.insertRow();
        if (j===3) row.className="gw-center";
        for (const v of [label.textContent,power(value),data[site].v1.mask[j],data[site].v2.mask[j]]) {
          row.insertCell().textContent=v;
        }
      });
      $("share").textContent=share;
      $("url").hidden=true;
    }
    function render(update) {
      try {
        const site=choose("site"), taper=Number(choose("taper")), bridge=$("bridge").checked;
        const hash="#"+site+"/"+taper+"/"+Number(bridge);
        if (update) history.replaceState(null,"",hash);
        draw(site,taper,bridge);
        const url=pageURL("gw170817.html");
        url.hash=hash;
        $("url").value=url.href;
        loading.hidden=true;
        lab.hidden=false;
      } catch {
        showError();
      }
    }
    function restore() {
      const [,site="L1",p="0",line="0"]=location.hash.match(/^#(L1|H1)\/([024])\/([01])$/)||[];
      for (const input of lab.querySelectorAll('input[type="radio"]'))
        input.checked=input.value===(input.name==="site"?site:p);
      $("bridge").checked=line==="1";
      render(false);
    }
    lab.addEventListener("change",()=>render(true));
    window.addEventListener("hashchange",restore);
    $("reset").onclick=()=>{history.replaceState(null,"",location.pathname+location.search);restore();};
    $("share").onclick=async()=>{
      try {
        await navigator.clipboard.writeText($("url").value);
        $("share").textContent=t("Link copied","链接已复制");
      } catch {
        $("url").hidden=false;
        $("url").select();
      }
    };
    restore();
  } catch {
    showError();
  }
})();
