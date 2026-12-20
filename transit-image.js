// Draw the current Figure 9 calculation locally. The link is constructed from
// validated table inputs by metrics.js, never copied from the address bar.
(function (root) {
  "use strict";
  const paper = "#fffdf4", forest = "#103831", ink = "#123631", muted = "#476158";
  const mint = "#a9e9ce", gold = "#ffd59b", rust = "#a63b21";
  const serif = 'Georgia, "Songti SC", "Noto Serif CJK SC", SimSun, serif';
  const sans = 'system-ui, "PingFang SC", "Microsoft YaHei", sans-serif';
  const mono = 'Consolas, "Liberation Mono", monospace';

  function render(canvas, row, zh, link, score, QrCode) {
    const t = (en, cn) => zh ? cn : en;
    const qr = QrCode.encodeText(link, QrCode.Ecc.MEDIUM);
    const {tn, fp, fn, tp} = row.counts;
    const rule = {
      nearest: t("Nearest · either tie allowed", "最近舍入 · 两个中点均允许"),
      "half-up": t("Nearest · ties up", "最近舍入 · 中点向上"),
      "half-even": t("Nearest · ties to even", "最近舍入 · 中点取偶"),
      truncate: t("Truncate · two decimals", "直接截断 · 保留两位小数")
    }[row.rule];
    const verdict = row.accOK
      ? row.tssOK ? t("Both scores match.", "两项指标都相符。") : t("Only accuracy matches.", "只有准确率相符。")
      : row.tssOK ? t("Only TSS matches.", "只有 TSS 相符。") : t("Neither score matches.", "两项指标都不相符。");
    canvas.width = 1200;
    canvas.height = 1400;
    const ctx = canvas.getContext("2d");
    function rect(x,y,w,h,fill) {
      ctx.fillStyle = fill;
      ctx.fillRect(x,y,w,h);
    }
    function label(text,x,y,font,color=ink,align="left",width=1072) {
      ctx.font = font;
      ctx.fillStyle = color;
      ctx.textAlign = align;
      ctx.fillText(text,x,y,width);
    }
    rect(0,0,1200,1400,paper);
    rect(0,0,1200,295,forest);
    label("OpenSciLang",64,77,"bold 41px " + serif,paper);
    label(row.published ? t("FIGURE 9  /  PUBLISHED COUNTS","图 9  /  论文原始计数")
      : t("SYNTHETIC TABLE  /  NOT PAPER DATA","合成对照  /  非论文原表"),
      1136,75,"bold 26px " + sans,row.published ? mint : gold,"right",690);
    rect(64,107,1072,2,"#577a6d");
    label(verdict,62,201,"bold 76px " + serif,paper);
    label(t("Transit detection   ·   300,000 simulated light curves", "凌日识别   ·   30 万条模拟光变曲线"),
      65,258,"32px " + sans,mint);

    const center = (str,x,y) => label(str,x,y,"600 28px " + sans,muted,"center",340);
    center(t("Predicted absent","预测无凌日"),587,365);
    center(t("Predicted present","预测有凌日"),954,365);
    label(t("No transit","实际无凌日"),64,476,"600 34px " + sans);
    label(t("Transit","实际有凌日"),64,626,"600 34px " + sans);
    function cell(key,value,x,y,wrong) {
      rect(x,y,359,142,wrong ? "#f8e4d5" : "#e1eee4");
      label(key,x+22,y+42,"bold 26px " + mono,wrong ? rust : muted);
      label(value.toLocaleString("en-US"),x+335,y+112,"bold 58px " + mono,wrong ? rust : ink,"right",314);
    }
    cell("TN",tn,408,390,false);
    cell("FP",fp,777,390,true);
    cell("FN",fn,408,542,true);
    cell("TP",tp,777,542,false);

    rect(64,728,1072,2,"#c8d4c8");
    function metric(name,value,target,ok,x) {
      label(name,x,800,"bold 34px " + sans);
      label(value,x,868,"bold 49px " + mono,ink,"left",497);
      label(t("Target ","目标 ") + target + "   ·   " +
        (ok ? t("Matches","相符") : t("Misses target","不符")),x,923,
        "600 28px " + sans,ok ? "#166344" : rust,"left",500);
    }
    metric(t("Accuracy","准确率"),row.accuracy.toFixed(6)+"%","99.02%",row.accOK,64);
    metric("TSS",score,"0.97",row.tssOK,640);
    rect(64,968,1072,2,"#c8d4c8");
    label(t("One threshold, equal weights","同一阈值、样本等权") + "   /   " + rule,64,1030,"600 30px " + sans);
    label(t("TSS = hit rate − false alarm rate. Tests use exact ratios.",
      "TSS = 命中率 − 误报率。用精确比值判定。"),64,1080,"29px " + sans,muted);

    rect(0,1130,1200,270,forest);
    label(t("Scan to replay this table →","扫码复算这张表 →"),64,1204,"bold 43px " + serif,gold,"left",840);
    label(t("Targets from Iglesias Álvarez et al. (2023)","指标来自 Iglesias Álvarez 等（2023）"),64,1265,"29px " + sans,paper,"left",840);
    label(t("Axioms 12, 348   ·   Fig. 9 and Eq. (12)","Axioms 12, 348   ·   图 9 与式（12）"),64,1309,"29px " + sans,paper);
    label("doi.org/10.3390/axioms12040348",64,1353,"27px " + mono,mint);

    // Integer pixels per module and a four-module quiet zone on every side.
    const unit = Math.floor(232 / (qr.size + 8));
    const size = unit * (qr.size + 8);
    const left = 1136 - size, top = 1265 - Math.floor(size / 2);
    rect(left,top,size,size,"#ffffff");
    for (let y = 0; y < qr.size; y++) {
      for (let x = 0; x < qr.size; x++) {
        if (qr.getModule(x,y)) rect(left+(x+4)*unit,top+(y+4)*unit,unit,unit,"#000000");
      }
    }
  }

  async function download(row, zh, link, score) {
    if (!root.qrcodegen) {
      await new Promise((resolve,reject) => {
        const script = document.createElement("script");
        script.src = new URL("vendor/qrcodegen.js", root.OSL.root);
        script.onload = resolve;
        script.onerror = reject;
        document.head.appendChild(script);
      });
    }
    const canvas = document.createElement("canvas");
    render(canvas, row, zh, link, score, root.qrcodegen.QrCode);
    const png = await new Promise(resolve => canvas.toBlob(resolve,"image/png"));
    if (!png) throw Error("PNG unavailable");
    const a = document.createElement("a");
    const url = URL.createObjectURL(png);
    a.href = url;
    a.download = ["OpenSciLang",row.published ? "Figure9" : "synthetic",row.rule,zh ? "zh" : "en"].join("-") + ".png";
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 60000);
  }
  root.TransitImage = {render, download};
})(typeof window === "undefined" ? module.exports : window);
