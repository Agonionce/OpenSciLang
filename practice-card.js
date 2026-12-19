// The only variable data on the PNG is the language and aggregate practice score.
// Do not pass the URL, session or any challenge inputs to the renderer.
(function (root) {
  "use strict";
  function render(canvas, lang, firstTry, completed, total) {
    const zh = lang === "zh";
    const paper = "#fffbec", mint = "#9ce2ca", gold = "#ffc28c";
    const serif = 'Georgia, "Songti SC", "Noto Serif CJK SC", SimSun, serif';
    const sans = 'system-ui, "PingFang SC", "Microsoft YaHei", sans-serif';
    canvas.width = 1200;
    canvas.height = 630;
    const ctx = canvas.getContext("2d");
    const label = (text, x, y, font, color, align = "left") => {
      ctx.fillStyle = color;
      ctx.font = font;
      ctx.textAlign = align;
      ctx.fillText(text, x, y);
    };
    ctx.fillStyle = "#103d35";
    ctx.fillRect(0, 0, 1200, 630);
    ctx.fillStyle = "#668d7f";
    for (const y of [111, 521]) ctx.fillRect(58, y, 1084, 1);

    // Use the same book mark as the masthead, drawn locally for offline export.
    ctx.save();
    ctx.translate(58, 33);
    ctx.scale(1.25, 1.25);
    ctx.strokeStyle = gold;
    ctx.lineWidth = 2.3;
    ctx.stroke(new Path2D("M22 38C20 25 14 21 3 21v11c8 0 13 2 19 6 6-4 11-6 19-6V21c-11 0-17 4-19 17Z M22 37C22 23 16 16 7 12v6m30 0v-6c-9 4-15 11-15 25M22 6v10m-9-9 4 6m14-6-4 6"));
    ctx.restore();
    label("OpenSciLang", 126, 76, "bold 43px " + serif, paper);
    label(zh ? "练习成绩" : "Practice results", 1142, 73, "600 31px " + sans, gold, "right");
    label(zh ? "科学反例挑战" : "Counterexample Lab", 58, 202, "bold 54px " + serif, paper);
    label(firstTry + " / " + total, 54, 390, "bold 165px " + sans, gold);
    label(zh ? "首次答对" : "Correct on first try", 62, 464, "500 32px " + sans, paper);
    label(zh ? "已完成 " + completed + "/" + total + " 题" : completed + "/" + total + " completed",
      1142, 464, "500 32px " + sans, mint, "right");
    label("ephemeral6.github.io/OpenSciLang", 58, 591, "600 31px " + sans, paper);
    label(zh ? "你也来挑战" : "Your turn", 1142, 591, "600 31px " + sans, gold, "right");

    // A family of three-lobed curves. The motif is independent of the solutions.
    ctx.translate(910, 287);
    ctx.fillStyle = "#386056";
    for (let i = -13; i <= 13; i++) {
      for (let j = -8; j <= 7; j++) ctx.fillRect(i * 18, j * 18, 2, 2);
    }
    const ink = ctx.createLinearGradient(-170, -120, 170, 100);
    ink.addColorStop(0, mint);
    ink.addColorStop(0.55, paper);
    ink.addColorStop(1, gold);
    ctx.strokeStyle = ink;
    ctx.lineWidth = 1.6;
    for (let i = 0; i < 34; i++) {
      ctx.beginPath();
      for (let j = 0; j <= 240; j++) {
        const theta = 2 * Math.PI * j / 240;
        const radius = 66 + 2 * i + 43 * Math.cos(3 * theta + i * 0.105);
        ctx.lineTo(1.43 * radius * Math.cos(theta), 0.84 * radius * Math.sin(theta));
      }
      ctx.stroke();
    }
    return canvas.toDataURL("image/png");
  }
  root.renderPracticeCard = render;
})(globalThis);
