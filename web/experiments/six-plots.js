// All geometry uses numeric inputs from six-model.js. Labels are fixed translations.
(function (root) {
  "use strict";
  const M = typeof module !== "undefined" && module.exports ? require("./six-model.js") : root.SixModel;
  const mint = "#93ebcc", sand = "#ffd199", chalk = "#f2f5df", faint = "#a6c6b9";
  const line = (x,y,u,v,c=faint,width=1,dash="") =>
    `<line x1="${x}" y1="${y}" x2="${u}" y2="${v}" stroke="${c}" stroke-width="${width}" stroke-dasharray="${dash || "none"}"/>`;
  const point = (x,y,c,r=5) =>
    `<circle cx="${x}" cy="${y}" r="${r}" fill="${c}" stroke="#143c35" stroke-width="2"/>`;
  const text = (x,y,label,color=chalk,anchor="middle",size=16) =>
    `<text x="${x}" y="${y}" fill="${color}" text-anchor="${anchor}" font-size="${size}">${label}</text>`;
  const poly = (xy,c,width=3) => `<polyline points="${xy.join(" ")}" stroke="${c}" stroke-width="${width}" fill="none"/>`;
  const fixed = (v,places=0) => v.toFixed(places).replace("-","−");
  const signed = (v,places=0) => (v > 0 ? "+" : "") + fixed(v,places);

  function frames(r,v,t) {
    const X = w => 305 + w * .104;
    let svg = "";
    // Each dip marks a valley. Only the horizontal position represents data.
    for (const [offset,y,label] of [[-440,45,"CH₄"], [0,119,"N₂"], [v,193,"He"]]) {
      svg += text(9,y-6,label,chalk,"start",19) + text(9,y+21,signed(offset)+" pm",faint,"start",15);
      const points = [];
      for (let w=-2000; w<=2000; w+=10) {
        const nearest = w - offset - Math.round((w-offset)/1700)*1700;
        points.push([X(w),y-20*Math.min(1, (nearest/145)**2)]);
      }
      svg += poly(points,faint,1.5);
    }
    svg += line(X(-440),45,X(0),119,mint,3.5);
    for (const pos of r.last) svg += line(X(0),119,X(pos),193,mint,3.5);
    for (const d of r.direct) {
      const x = X(d-440);
      svg += line(X(-440),45,x,193,sand,3,"6 5") + point(x,193,sand,9);
    }
    for (const pos of r.last) svg += point(X(pos),193,mint,5);
    if (r.match==="both-shifted") {
      // Both estimated endpoints coincide. Mark the known synthetic valley separately.
      const x = X(v);
      svg += text(x,152,t("Original","原谷"),chalk,"middle",17)
        + line(x,158,x,184,chalk,2) + line(x-5,178,x,185,chalk,2) + line(x+5,178,x,185,chalk,2);
    }
    svg += point(X(-440),45,chalk) + point(X(0),119,mint,6);
    svg += line(100,230,131,230,mint,3) + text(140,236,t("via N₂","经氮气"),mint,"start");
    svg += line(302,230,333,230,sand,3,"6 4") + text(342,236,t("skip N₂","跳过氮气"),sand,"start");
    return svg;
  }

  function axes(r,v,t) {
    const ray = (a,len) => [137 + len*Math.cos(a*Math.PI/180),124 - len*Math.sin(a*Math.PI/180)];
    const axis = (a,c,w,d) => line(...ray(a+180,100),...ray(a,100),c,w,d);
    let svg = '<circle cx="137" cy="124" r="100" stroke="#8eb3a8" fill="none"/>';
    for (let i=0;i<360;i+=10) svg += line(...ray(i,95),...ray(i,100),faint);
    svg += line(37,124,237,124,faint,1,"2 4") + text(252,130,"0°",faint);
    for (const a of r.angles) svg += axis(a,mint,2.5,"");
    if (r.axis !== null) svg += axis(r.axis,sand,4,"7 5");
    svg += point(137,124,chalk);
    svg += text(287,63,t("Input axes","输入主轴"),mint,"start");
    svg += text(287,95,r.angles.map(a=>a+"°").join("  "),chalk,"start",19);
    svg += text(287,146,t("Mean axis","均轴"),sand,"start");
    return svg + text(287,184,r.axis===null?t("Undefined","无唯一均轴"):fixed(r.axis,2)+"°",chalk,"start",23);
  }

  function drag(r,v,t) {
    const y = c => 117 - (c-.7)*1030;
    let svg = text(72,21,"C",faint,"start");
    for(const c of [.62,.7,.78]) svg += text(55,y(c)+5,fixed(c,2),faint,"end") + line(68,y(c),498,y(c),faint,1,"3 5");
    const curve = Array.from({length:101},(_,i)=>[72+4.14*i,y(M.coefficient(7.95+5.11*i/100,r.bend))]);
    svg += poly(curve,mint,4) + line(72,117,160,y(.7+r.bend*88/414),sand,3,"7 4");
    return svg + point(72,117,sand,7) + point(486,117,sand,7) +
      text(72,230,"7.95") + text(278,230,t("Speed (m/s)","风速 (m/s)"),faint) + text(486,230,"13.06");
  }

  function soil(r,v,t) {
    const X = n => 300+n*5800;
    let svg = "";
    for(const tick of [-.02,0,.02]) svg+= line(X(tick),26,X(tick),190,faint,1,tick?"2 6":"") +
      text(X(tick),19,tick?signed(tick,2):"0",faint);
    for(const [diff,y,label,c] of [[r.lossy,77,t("With loss","有损耗"),mint],[r.lossless,149,t("No loss","无损耗"),sand]]) {
      svg += text(8,y+6,label,c,"start",17) + line(X(0),y,X(diff),y,c,12) + point(X(diff),y,c,7);
    }
    return svg + text(8,226,t("← OECP larger","← OECP 较大"),faint,"start") +
      text(512,226,t("HP larger →","HP 较大 →"),faint,"end");
  }

  function season(r,v,t) {
    const X = n => 206 + n*122;
    let svg = "";
    for (const tick of [-1,0,1,2]) svg += line(X(tick),35,X(tick),211,faint,1,"2 5") + text(X(tick),22,tick+"°C",faint);
    for (const [rows,y,label,c,bound] of [[r.epw,78,"EPW",mint,Math.min], [r.cpw,170,"CPW",sand,Math.max]]) {
      svg += text(8,y+5,label,c,"start",19);
      const edge = bound(...rows.map(d=>d.value));
      for (const [i,row] of rows.entries()) {
        const x = X(row.value), h = y+(i-3)*10;
        svg += line(x,y,x,h,c,1) + point(x,h,c,5);
        if (row.value===edge) {
          svg += line(x,33,x,210,c,2,"6 4") + point(x,h,c,7);
          svg += text(x+(label==="EPW"?8:-8),label==="EPW"?47:201,row.year,c,label==="EPW"?"start":"end");
        }
      }
    }
    return svg + text(268,239,t("Three-month mean · one dot per year","三个月平均值 · 每点代表一年"),faint);
  }

  function energy(r,v,t) {
    // Leave the label column clear at the larger mobile type size.
    const X = n => 130 + n*458;
    let svg = text(94,25,t("Components of energy (m²/s²)","能量分量 (m²/s²)"),faint,"start");
    for(const [label,y,w,k] of [[t("Stored","存档"),80,r.w,"W"],[t("Estimate","估算"),166,r.v,"V"]]) {
      svg += text(8,y+5,label,chalk,"start");
      let i=0;
      for(const [val,name,c] of [[r.u,"U",mint],[r.v,"V",sand],[w,k,chalk]]) {
        svg += line(X(i),y,X(i+val/2)-3,y,c,42);
        svg += text(X(i+val/4),y+6,name+"⁄2","#142f28");
        i += val/2;
      }
    }
    return svg + text(94,229,t("Last segment uses W or V","末段分别取 W 或 V"),faint,"start");
  }

  const plots = {frames,axes,drag,soil,season,energy};
  function render(slug,value,lang) {
    const row = M.calculate(slug,value);
    const t = (en,zh) => lang==="zh" ? zh : en;
    return plots[slug](row,value,t);
  }
  const api = {render,fixed,signed};
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.SixPlots = api;
})(globalThis);
