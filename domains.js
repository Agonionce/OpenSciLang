"use strict";
(() => {
  const $ = id => document.getElementById(id);
  const presets = document.querySelectorAll("[data-pair]");
  function add(svg, name, attrs, text = "") {
    const node = document.createElementNS("http://www.w3.org/2000/svg", name);
    for (const [key,value] of Object.entries(attrs)) node.setAttribute(key, value);
    node.textContent = text;
    svg.append(node);
    return node;
  }
  function chart(id, limit) {
    const svg = $(id), scale = 196 / limit;
    const x = p => 34 + scale*p;
    const y = q => 214 - scale*q;
    for (let i=0; i<=4; i++) {
      const n = Math.round(i*limit/4);
      const style = {fill:"#c7dcd4","font-family":"monospace","font-size":12};
      add(svg,"path",{d:"M34 "+y(n)+"H230M"+x(n)+" 18V214",stroke:"#b9ddd3","stroke-opacity":i?0.23:0.65});
      add(svg,"text",{...style,x:x(n),y:232,"text-anchor":"middle"},n);
      add(svg,"text",{...style,x:27,y:y(n)+4,"text-anchor":"end"},n);
    }
    // The smooth contour is for display only. Clicks snap to integer inputs.
    const bound = 65536/1000;
    const start = bound/limit;
    const path = [];
    for (let i=0; i<=192; i++) {
      const p = start * (limit/start)**(i/192);
      path.push(x(p)+","+y(bound/p));
    }
    add(svg,"path",{d:"M34 214V18L"+path.join(" ")+"V214Z",fill:"#458d7b",opacity:0.78});
    add(svg,"polyline",{points:path.join(" "),fill:"none",stroke:"#ffcd8d","stroke-width":1.6});
    if (id==="full") add(svg,"rect",{x:34,y:y(16),width:16*scale,height:16*scale,
      fill:"none",stroke:"#e9f6ec","stroke-dasharray":"3 2"});
    const marker = add(svg,"circle",{r:4.8,fill:"#fff",stroke:"#122e2b","stroke-width":1.7});
    svg.addEventListener("click",event=>{
      const point = new DOMPoint(event.clientX,event.clientY).matrixTransform(svg.getScreenCTM().inverse());
      const snap = v=>Math.max(0,Math.min(limit,Math.round(v/scale)));
      set(snap(point.x-34),snap(214-point.y));
    });
    return (p,q)=>{
      const inside = p<=limit && q<=limit;
      marker.setAttribute("visibility",inside?"visible":"hidden");
      marker.setAttribute("cx",x(p));
      marker.setAttribute("cy",y(q));
      svg.setAttribute("aria-label","误差边界图，坐标轴从 0 到 "+limit+"。"+
        (inside ? "当前输入点为 "+p+"，"+q : "当前输入点在图外"));
      if (id==="zoom") $("zoom-label").textContent = "原点放大 · 0–16" + (inside ? "" : "（当前点在图外）");
    };
  }
  const drawFull = chart("full",255), drawZoom = chart("zoom",16);
  function update() {
    const p = $("p").valueAsNumber, q = $("q").valueAsNumber;
    const sum = p + q, product = p * q;
    const pass = product <= 65;
    for (const name of ["p","q"]) {
      const input = $(name);
      $(name+"v").value = input.value;
      input.style.setProperty("--position",100*input.valueAsNumber/255+"%");
      input.setAttribute("aria-valuetext",input.value+" / 256 倍光速");
    }
    for (const choice of presets) choice.setAttribute("aria-pressed",choice.dataset.pair === p+","+q);
    $("classical").textContent = (sum/256).toFixed(6)+" c";
    $("einstein").textContent = (sum*256/(65536+product)).toFixed(6)+" c";
    $("error").textContent = sum===0 ? "未定义" : (product*100/65536).toFixed(5)+"%";
    $("decision").textContent = pass ? "满足千分之一条件" : "超出千分之一";
    $("decision").parentElement.classList.toggle("over",!pass);
    $("comparison").textContent = "pq = "+product+(pass?" ≤ 65":" > 65");
    $("why").textContent = sum===0 ? "原点处两种结果均为零，绝对误差为零。相对误差的分母为零，不能相除。"
      : product===66 ? "66 是越过边界的最小整数乘积。两种结果都低于光速，误差仍会超限。"
      : sum>=256 ? "经典加法已经达到或超过光速。相对论合成结果仍小于光速。"
      : "相对误差为 "+product+" / 65,536。判定使用整数，显示值经过四舍五入。";
    drawFull(p,q);
    drawZoom(p,q);
  }
  function set(p,q) {
    $("p").value = p;
    $("q").value = q;
    update();
  }
  for (const button of presets) button.addEventListener("click",()=>set(...button.dataset.pair.split(",")));
  for (const name of ["p","q"]) $(name).addEventListener("input",update);
  update();
})();
