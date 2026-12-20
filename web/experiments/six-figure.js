// Draw the same experiment that the reader is looking at. The SVG is generated
// from the model, with no HTML, external resources or user-supplied markup.
(() => {
  "use strict";
  const paper = "#faf8ee", ink = "#123c33", accent = "#a63c21", mint = "#95ebcb", gold = "#ffd199";
  const serif = 'Georgia, "Songti SC", SimSun, serif';
  const sans = 'system-ui, "Microsoft YaHei", sans-serif';
  const mono = 'Consolas, "Liberation Mono", monospace';

  async function draw(data,scale=2) {
    const {lang,slug,value,url,question,setting,limit,heading,report,doi,credit} = data;
    const t = (en,zh) => lang==="zh" ? zh : en;
    const canvas = document.createElement("canvas");
    canvas.width = 1280*scale;
    canvas.height = 640*scale;
    const ctx = canvas.getContext("2d");
    ctx.scale(scale,scale);
    function box(x,y,w,h,c) {
      ctx.fillStyle = c;
      ctx.fillRect(x,y,w,h);
    }
    function label(s,x,y,font,color,width) {
      ctx.fillStyle = color;
      ctx.font = font;
      ctx.fillText(s,x,y,width);
    }
    function lines(s,x,y,style,color,width,step) {
      ctx.font = style;
      let pending = "";
      const tokens = lang==="zh" ? s.match(/.[，。、？]*/gu) : s.split(/( +)/);
      for (const token of tokens) {
        if (ctx.measureText(pending+token).width>width) {
          label(pending.trim(),x,y,style,color,width);
          y+=step;
          pending="";
        }
        pending+=token;
      }
      label(pending.trim(),x,y,style,color,width);
    }
    const paths = window.SixPlots.render(slug,value,lang);
    const svg = '<svg xmlns="http://www.w3.org/2000/svg" width="1144" height="546" viewBox="0 0 520 248" font-family="monospace">'+paths+'</svg>';
    const image = new Image();
    image.src = "data:image/svg+xml;charset=utf-8,"+encodeURIComponent(svg);
    await image.decode();
    box(0,0,640,640,paper);
    box(640,0,640,640,ink);
    label("OpenSciLang",47,65,"bold 33px "+serif,ink,260);
    label(t("COMMUNITY  /  EXPERIMENTS","社区复算实验"),320,63,"bold 18px "+sans,accent,273);
    box(48,90,540,1,ink);
    const titleRows = lang==="zh" && question.length>10 ? question.match(/[^，]+，?/g) : [question];
    titleRows.forEach((part,i)=>lines(part,46,t(162,181)+i*67,t("bold 49px ","bold 55px ")+serif,ink,544,62));
    label(setting,48,325,"bold 24px "+sans,accent,548);
    lines(limit,48,364,"21px "+sans,ink,540,29);
    const qr = window.qrcodegen.QrCode.encodeText(url,window.qrcodegen.QrCode.Ecc.MEDIUM);
    const pitch = Math.floor(154*scale/(qr.size+8))/scale;
    const offset = Math.floor((154-pitch*qr.size)*scale/2)/scale;
    box(46,459,154,154,"#fff");
    for(let y=0; y<qr.size; y++) for(let x=0; x<qr.size; x++) {
      if (qr.getModule(x,y)) box(46+offset+x*pitch,459+offset+y*pitch,pitch,pitch,"#000");
    }
    label(t("Scan to replay","扫码复算"),222,504,"bold 25px "+sans,ink,365);
    label("ephemeral6.github.io/OpenSciLang/",222,543,"19px "+mono,ink,372);
    label("six-checks.html#"+slug+"/"+value,222,574,"19px "+mono,accent,372);
    label(heading,685,64,"600 23px "+sans,paper,548);
    ctx.drawImage(image,674,98,572,273);
    box(686,395,546,1,"#80a596");
    [0,2].forEach(i=>{
      const x = i===0?686:973;
      label(report[i],x,436,"19px "+sans,paper,256);
      label(report[i+1],x,484,"bold 34px "+mono,i===0?mint:gold,256);
    });
    label(report[5] || report[4],686,521,"18px "+sans,paper,543);
    box(686,545,546,1,"#80a596");
    label(doi,686,579,"20px "+mono,paper,545);
    label(credit,686,611,"18px "+sans,paper,545);
    return canvas;
  }
  window.SixFigure = {draw};
})();
