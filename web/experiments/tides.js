(() => {
  "use strict";
  const {t, pageURL} = window.OSL;
  const {pair, design, direction} = window.Tides;
  const $ = id => document.getElementById(id);
  $("tide-task").href = new URL("prompts/tides-" + window.OSL.lang + ".txt", window.OSL.root);
  const time = h => String(h).padStart(2,"0") + ":00";
  const fields = ["h1","h2","phase","theta"];
  const get = id => Number($(id).value);
  const params = new URLSearchParams(location.search);
  for (const key of fields) {
    const input = $(key), raw = params.get(key);
    if (raw && /^\d{1,3}(?:\.\d{1,18})?$/.test(raw) &&
        +raw >= +input.min && +raw <= +input.max &&
        (key === "phase" || Number.isInteger(+raw))) input.value = raw;
  }
  if (params.has("twice")) $("twice").checked = params.get("twice") === "1";

  const x = h => 74 + 544 * h / 24;
  const y = c => 132 - 1070 * (c - 25);
  function mark(tag, attrs) {
    const node = document.createElementNS("http://www.w3.org/2000/svg",tag);
    for (const [key,value] of Object.entries(attrs)) node.setAttribute(key,value);
    $("marks").append(node);
  }
  function plot(degrees) {
    const fast = [], slow = [];
    for (let i = 0; i <= 384; ++i) {
      const h = i / 16;
      const point = pair(h,degrees);
      const start = (i ? "L":"M") + x(h).toFixed(2) + " ";
      fast.push(start + y(point.fast).toFixed(2));
      slow.push(start + y(point.slow).toFixed(2));
    }
    $("fast-path").setAttribute("d",fast.join(""));
    $("slow-path").setAttribute("d",slow.join(""));
  }
  function draw() {
    $("copied").textContent = "";
    $("fallback").hidden = true;
    const h1 = get("h1"), h2 = $("twice").checked ? get("h2") : null;
    const phase = get("phase");
    $("second").hidden = h2 === null;
    $("out-h1").textContent = time(h1);
    $("out-h2").textContent = time(get("h2"));
    $("out-phase").textContent = Number(phase.toFixed(3)) + "°";
    const result = design(h1,h2);
    $("verdict").textContent = result.guaranteed ?
      t("Distinct at every phase","任意初相下都能区分") : t("A phase can hide the difference","存在无法区分的初相");
    $("margin").textContent = t("Worst-case gap","最坏情况下的最大温差") + "  " + result.gap.toFixed(6) + " K";
    $("verdict").parentElement.classList.toggle("passes", result.guaranteed);
    plot(phase);
    $("samples").replaceChildren();
    $("marks").replaceChildren();
    for (const h of [0,24]) mark("circle",{cx:x(h),cy:y(pair(h,phase).slow),r:6,class:"midnight"});
    for (const h of h2 === null ? [h1] : [h1,h2]) {
      const {fast,slow} = pair(h,phase);
      const row = $("samples").insertRow();
      for (const text of [time(h),fast.toFixed(4),slow.toFixed(4),Math.abs(fast-slow).toFixed(6)])
        row.insertCell().textContent = text;
      mark("line",{x1:x(h),x2:x(h),y1:20,y2:244,class:"reading"});
      mark("circle",{cx:x(h),cy:y(fast),r:7,class:"dot fast"});
      mark("rect",{x:x(h)-4.5,y:y(slow)-4.5,width:9,height:9,class:"dot slow"});
    }
    const theta = get("theta");
    const {mf,msf} = direction(theta);
    $("angle").textContent = theta + "°";
    $("mf").style.width = (100*mf/0.06) + "%";
    $("mf-out").textContent = mf.toFixed(5) + " K";
    $("order").textContent = mf > msf ? "Mf > MSf" : "Mf < MSf";
    $("rotate").textContent = theta === 60 ? t("Align currents","恢复平行") : t("Turn to 60°","转到 60°");
  }
  function link() {
    const url = pageURL("tides.html#plan");
    for (const key of fields) url.searchParams.set(key,$(key).value);
    url.searchParams.set("twice",$("twice").checked ? "1" : "0");
    return url;
  }
  function remember() {
    const url = link();
    // Keep the loaded page's base URL and explicit locale while editing a plan.
    url.searchParams.set("lang", window.OSL.lang);
    url.hash = location.hash;
    history.replaceState(null, "", url.search + url.hash);
  }
  const worst = () => {
    $("phase").value = design(get("h1"), $("twice").checked ? get("h2") : null).phase;
    draw();
    remember();
  };
  $("worst").onclick = worst;
  $("restart").onclick = () => {
    for (const key of ["h1","h2","phase"]) $(key).value = $(key).defaultValue;
    $("twice").checked = false;
    draw();
    remember();
  };
  $("example").onclick = () => {
    $("h1").value = 3;
    $("h2").value = 9;
    $("twice").checked = true;
    worst();
    $("h1").focus({preventScroll:true});
    $("plan").scrollIntoView({block:"start"});
  };
  $("rotate").onclick = () => {
    $("theta").value = get("theta") === 60 ? 0 : 60;
    draw();
    remember();
  };
  for (const key of [...fields, "twice"]) {
    $(key).oninput = draw;
    $(key).onchange = remember;
  }
  $("share").hidden = false;
  $("share").onclick = async () => {
    const url = link();
    try {
      await navigator.clipboard.writeText(url.href);
      $("copied").textContent = t("Link copied.","已复制链接。");
    } catch {
      $("fallback").hidden = false;
      $("fallback").value = url.href;
      $("fallback").select();
    }
  };
  draw();
})();
