"use strict";

(() => {
  const {t, lang, pageURL, root} = window.OSL;
  const $ = id => document.getElementById(id);
  const choices = Array.from($("choices").querySelectorAll("button"));
  const presets = Array.from(document.querySelectorAll("[data-shift]"));
  const unit = t(" mm/yr", " 毫米/年");
  const signed = (value, digits) => (value > 0 ? "+" : value < 0 ? "−" : "") + Math.abs(value).toFixed(digits);
  let selected = null;
  let prediction = "", settings = [];

  function recap(includePractice = true) {
    const expected = Dublin.experiment(238).step;
    const initial = [];
    if (prediction) initial.push({
      actor:"person",kind:"reading",finding:t("First guess · ","初判 · ") + prediction,
      evidence:t("1977 and 1978 practice readings, 2,137 and 2,336 mm.",
        "1977 和 1978 年练习读数分别为 2,137 和 2,336 毫米。"),
      remaining:t("Did both readings use the same zero?","两次读数用的是同一个零点吗？")
    });
    for (const shift of settings) {
      const {heights,step,slope} = Dublin.experiment(shift);
      initial.push({
        actor:"person",kind:"comparison",
        finding:t("Correction ","改正量 ") + shift + " mm · " + t("one year ","一年变化 ") +
          signed(step,0) + " mm · " + t("four-year slope ","四年斜率 ") + signed(slope,1) + unit,
        values:{expected:String(expected),observed:String(step),unit:"mm",tolerance:"0"},
        evidence:heights[2] + " − " + heights[1] + " = " + step + " mm" +
          t(". Reference from station 432, annual MTL, 6913 − 6952.","。参照值来自 432 站潮位年表，6913 − 6952。"),
        remaining:step === expected
          ? t("Why can a falling pair coexist with a rising four-year fit?","相邻两年下降，为什么四年拟合线仍上升？")
          : t("Which offset reconciles the pair with the annual table?","哪个零点差能让两年之差与年表吻合？")
      });
    }
    return {target:{id:"dublin",version:"PSMSL-432-MTL-2026-12-17"}, initial:includePractice ? initial : [],
      title:t("Dublin · Did the tide rise by 199 mm?","都柏林 · 潮位真的涨了 199 毫米吗？"),
      byline:t("Practice · @UknownPerson, PR #511","练习 · 原始投稿 @UknownPerson，PR #511"),
      description:t("Each replay adds up to six recent settings. Repeated readings appear once.",
        "每次复盘加入最近六个设置，已记录的读数只显示一次。"),
      url:"https://github.com/Ephemeral6/OpenSciLang/pull/511"};
  }
  if (window.OSL.review) {
    $("share-view").before(window.OSL.review.button(recap,t("Replay my checks →","复盘我的判断 →")));
    $("share-question").after(window.OSL.review.button(() => recap(false),t("Continue an earlier review","接着复核已有手记")));
  }

  function svg(name, attributes, content = "") {
    const el = document.createElementNS("http://www.w3.org/2000/svg", name);
    for (const [key, value] of Object.entries(attributes)) el.setAttribute(key, value);
    el.textContent = content;
    $("points").append(el);
  }

  function render(shift) {
    const {heights, step, slope, fit} = Dublin.experiment(shift);
    const x = i => 120 + 133*i;
    const y = value => 281 - (value-1800)*0.4;
    $("points").replaceChildren();
    for (let n=1800; n<=2400; n+=100) {
      svg("text",{x:48,y:y(n)+6,class:"tick","text-anchor":"end"},n);
      svg("line",{x1:60,x2:592,y1:y(n),y2:y(n),class:"grid-line"});
    }
    heights.forEach((h,i) => {
      const bar = {x:x(i)-49,y:y(h),width:98,height:281-y(h)};
      svg("rect",{...bar,fill:i<2 ? "#1d5167" : "#126278"});
      svg("rect",{...bar,fill:"url(#ripples)"});
      svg("line",{x1:x(i)-49,x2:x(i)+49,y1:y(h),y2:y(h),stroke:"#9de6ee","stroke-width":4});
      svg("text",{x:x(i),y:313,class:"year","text-anchor":"middle"},1976+i);
    });
    svg("line",{x1:x(0)-30,x2:x(3)+30,y1:y(fit[0]-30*slope/133),y2:y(fit[3]+30*slope/133),
      stroke:"#ffd590","stroke-width":3,"stroke-dasharray":"8 6"});
    heights.forEach((h,i) => {
      const top = Math.max(h, fit[i] + Math.abs(slope)*.24);
      svg("text",{x:x(i),y:y(top)-13,class:"reading","text-anchor":"middle"},h);
    });
    $("plot-title").textContent = t("1976 to 1979 in mm, ", "1976 至 1979 年的读数，单位为毫米，") + heights.join(t(", ", "、"));
    $("series").textContent = shift === 0 ? t("Practice readings · mm", "练习读数 · 毫米") :
      t("Last two years − ", "后两年各减 ") + shift + t(" mm", " 毫米");
    $("step").textContent = signed(step,0) + t(" mm", " 毫米");
    $("slope").textContent = signed(slope,1) + unit;
    $("adjustment").textContent = shift + " mm";
    $("shift").value = shift;
    for (const btn of presets) btn.setAttribute("aria-pressed",Number(btn.dataset.shift) === shift);
    const reverse = step < 0 && slope > 0;
    $("explain-shift").textContent = ({
      0:t("Two scales were joined. The second zero was lower, so direct subtraction exaggerates the change.",
          "两把标尺的零点不同。第二把零点较低，直接相减会夸大变化。"),
      230:t("The station note says 0.23 m. Check that result against the annual RLR table.",
            "站注写的是 0.23 米。请与 RLR 年表的差值核对。"),
      236:t("The paper gives 436 and 200 mm above Poolbeg. Their difference misses the table correction by 2 mm.",
            "论文中两个零点高出 Poolbeg 436 和 200 毫米。两者之差与年表改正量相差 2 毫米。"),
      238:t("4815 − 4577 = 238. All four heights now use the old zero. The middle pair falls, yet the line rises.",
            "4815 − 4577 = 238。现在四个数共用旧零点。中间两年下降，拟合线却上升。"),
      476:t("Applying the correction twice invents another 238 mm fall.",
            "重复改正会凭空多出 238 毫米的降幅。")
    })[shift] || (reverse
      ? t("The middle step is negative while the fitted slope is positive.", "中间两年之差为负，拟合斜率为正。")
      : t("Try to make the middle step negative while keeping the slope positive.", "试着让中间两年之差为负，同时保持拟合斜率为正。"));
  }

  function path(shift) {
    return "dublin.html" + (shift === null ? "" : "#lab/" + shift);
  }
  function update(shift, sync = true, record = true) {
    selected = shift;
    if (shift === null) {
      prediction = "";
      settings = [];
    } else if (record) {
      settings = settings.filter(s => s !== shift).slice(-5).concat(shift);
    }
    $("adjust").hidden = $("proof").hidden = shift === null;
    $("manual-url").hidden = true;
    $("copy-note").textContent = "";
    render(shift ?? 0);
    $("language").href = pageURL(path(shift), lang === "zh" ? "en" : "zh");
    if (sync && location.protocol !== "file:") {
      const url = new URL(location.href);
      url.hash = shift === null ? "" : "lab/" + shift;
      if (url.href !== location.href) history.replaceState(history.state, "", url);
    }
  }
  function route() {
    const s = Dublin.readShift(location.hash);
    prediction = "";
    settings = [];
    for (const btn of choices) btn.setAttribute("aria-pressed","false");
    $("verdict").textContent = s === null ? "" : t("Replay a setting. The reference changed in 1978.", "正在复算已分享的设置。1978 年标尺零点发生了变化。");
    // Opening a shared setting is not an observation by this reader.
    update(s,false,false);
    if (s !== null && matchMedia("(max-width:900px)").matches) {
      $("plot").scrollIntoView({block:"start",behavior:"instant"});
    }
  }
  for (const btn of choices) btn.onclick = () => {
    if (!prediction) prediction = btn.textContent;
    for (const other of choices) other.setAttribute("aria-pressed",btn === other);
    $("verdict").textContent = (btn.value === "unknown"
      ? t("Exactly. ", "判断正确。")
      : t("The pair alone cannot tell you. ", "仅凭两个数还无法判断。")) +
      t("The port changed its gauge zero in 1978. Try subtracting the difference on the station diagram.",
        "港口在 1978 年换了标尺零点。试试减去基准图上的零点差。");
    update(0);
  };
  // Do not record every intermediate pixel of one slider drag.
  $("shift").oninput = () => update(Number($("shift").value),true,false);
  $("shift").onchange = () => update(Number($("shift").value));
  for (const btn of presets) btn.onclick = () => update(Number(btn.dataset.shift));
  $("interval").onsubmit = event => {
    event.preventDefault();
    const ok = Dublin.interval($("left").value,$("low").value,$("high").value,$("right").value);
    $("feedback").textContent = ok ?
      t("The interval matches. Justify both strict inequalities and show why a common offset cancels.",
        "区间吻合。请证明两个严格不等式，并解释为什么整体平移会抵消。") :
      t("Check the zero of each expression, then check whether either endpoint qualifies.",
        "先求两个式子的零点，再检查端点能否取到。");
  };
  $("interval").oninput = () => { $("feedback").textContent = ""; };
  $("reset").onclick = () => {
    window.OSL.review?.forget("dublin");
    $("interval").reset();
    $("feedback").textContent = $("verdict").textContent = "";
    for (const btn of choices) btn.setAttribute("aria-pressed","false");
    for (const panel of document.querySelectorAll("main details")) panel.open = false;
    update(null);
    choices[0].focus();
  };
  async function share(shift) {
    const link = pageURL(path(shift));
    if (location.protocol === "file:") {
      const published = new URL(document.querySelector('link[rel="canonical"]').href);
      published.pathname = published.pathname.replace(/(zh\/)?dublin\.html$/, t("dublin.html", "zh/dublin.html"));
      published.hash = link.hash;
      published.search = link.search;
      return copy(published.href);
    }
    return copy(link.href);
  }
  async function copy(link) {
    $("manual-url").hidden = true;
    try {
      await navigator.clipboard.writeText(link);
      $("copy-note").textContent = t("Link copied", "链接已复制");
    } catch {
      $("copy-note").textContent = t("Select and copy the link below.", "请复制下面的链接。");
      $("manual-url").value = link;
      $("manual-url").hidden = false;
      $("manual-url").select();
    }
  }
  $("share-question").onclick = () => share(null);
  $("share-view").onclick = () => share(selected);
  $("blind").href = new URL("prompts/dublin-" + lang + ".txt", root);
  $("choices").hidden = $("share-question").hidden = false;
  window.addEventListener("hashchange", route);
  route();
})();
