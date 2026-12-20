// Oblique projection of a cylindrical surface. The free–free fundamental
// rotates in proportion to cos(π x/L), with a stationary section at L/2.
(() => {
  "use strict";
  const canvas = document.getElementById("rods");
  const button = document.getElementById("motion");
  const {t} = window.OSL;
  const ctx = canvas.getContext("2d");
  if (!ctx) { button.hidden = true; return; }
  const pi = Math.PI, rx = 18, ry = 43;
  ctx.scale(2,2);

  function line(x, y, X, Y, color, width=1) {
    ctx.strokeStyle = color;
    ctx.lineWidth = width;
    ctx.beginPath(); ctx.moveTo(x,y); ctx.lineTo(X,Y); ctx.stroke();
  }
  function circle(x,y,r,color) {
    ctx.fillStyle = color;
    ctx.beginPath(); ctx.arc(x,y,r,0,2*pi); ctx.fill();
  }
  function ellipse(x,y,fill,stroke,start=0,end=2*pi) {
    ctx.beginPath(); ctx.ellipse(x,y,rx,ry,0,start,end);
    if (fill) { ctx.fillStyle=fill; ctx.fill(); }
    ctx.strokeStyle=stroke; ctx.lineWidth=1; ctx.stroke();
  }
  function rod(label, y, angle, accent, tint) {
    const x=98, length=410, end=x+length, ink="#173b35";
    ctx.fillStyle=accent; ctx.font="bold 30px Georgia"; ctx.fillText(label,24,y+10);
    ctx.font="23px Consolas, monospace"; ctx.fillStyle=ink; ctx.fillText("1,000 Hz",542,y+7);
    const grad=ctx.createLinearGradient(0,y-ry,0,y+ry);
    grad.addColorStop(0,tint); grad.addColorStop(.31,"#fffef6"); grad.addColorStop(1,tint);
    ellipse(x,y,grad,ink);
    ctx.fillStyle=grad; ctx.fillRect(x,y-ry,length,ry*2);
    for(let i=1;i<20;i++){
      ellipse(x+length*i/20,y,null,i===10?accent:"#8a9d9299",pi/2,1.5*pi);
    }
    for(let i=-12;i<=12;i++){
      const theta = pi*i/16;
      ctx.beginPath();
      for(let step=0;step<=80;step++){
        const s=step/80, a=theta+angle*Math.cos(pi*s);
        if(Math.abs(a)>pi/2) continue;
        ctx.lineTo(x+length*s-rx*Math.cos(a),y+ry*Math.sin(a));
      }
      ctx.strokeStyle=i===0?accent:"#263f399a"; ctx.lineWidth=i===0?4:.85; ctx.stroke();
    }
    line(x,y-ry,end,y-ry,ink,1.25); line(x,y+ry,end,y+ry,ink,1.25);
    ellipse(end,y,"#fffef7",ink);
    for(let i=0;i<12;i++){
      const a=pi*i/6-angle, X=rx*Math.cos(a), Y=ry*Math.sin(a);
      line(end-X*.72,y+Y*.72,end-X*.92,y+Y*.92,ink);
    }
    line(end,y,end-rx*Math.cos(angle),y-ry*Math.sin(angle),accent,4);
    circle(end,y,3,ink);
    circle(x-rx*Math.cos(angle),y+ry*Math.sin(angle),3.5,accent);
  }
  function render(phase) {
    ctx.clearRect(0,0,660,331);
    const angle=.78*Math.cos(phase);
    for(let x=16;x<656;x+=16) for(let y=8;y<331;y+=16) circle(x,y,.9,"#bfcec2");
    ctx.save(); ctx.setLineDash([4,5]);
    line(303,28,303,315,"#789089"); ctx.restore();
    line(98,18,508,18,"#80968d");
    for(const x of [98,508]) line(x,11,x,25,"#80968d");
    ctx.fillStyle="#f8f7f0"; ctx.fillRect(272,2,62,30);
    ctx.fillStyle="#284a41"; ctx.font="23px Georgia"; ctx.fillText("1 m",285,24);
    rod("A",100,angle,"#0b6861","#9bcac2");
    rod("B",252,angle,"#ba421f","#f2c3ab");
  }

  const motion=matchMedia("(prefers-reduced-motion: reduce)");
  let playing=!motion.matches, phase=.6, frame, previous;
  function tick(time) {
    if(time-previous>=1000/30 || !previous) {
      if(previous) phase+=Math.min(100,time-previous)*2*pi/3000;
      previous=time;
      render(phase);
    }
    frame=requestAnimationFrame(tick);
  }
  function update() {
    cancelAnimationFrame(frame);
    button.textContent=playing?t("Pause","暂停"):t("Play","播放");
    previous=0;
    if(playing && !document.hidden) frame=requestAnimationFrame(tick);
    else render(phase);
  }
  button.onclick=()=>{ playing=!playing; update(); };
  motion.addEventListener("change",()=>{ playing=!motion.matches; update(); });
  document.addEventListener("visibilitychange",update);
  update();
})();
