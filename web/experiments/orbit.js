(() => {
  "use strict";
  const {t, pageURL} = window.OSL;
  const $ = id => document.getElementById(id);
  const buttons = [...document.querySelectorAll(".steps button")];
  const plot = $("plot");
  const tolerance = $("tolerance");
  const pretty = (v, digits) => v.toFixed(digits).replace("-", "−");
  let count, fit;
  const url = () => {
    const link = pageURL("orbit.html");
    link.hash = "n=" + count + "&r=" + tolerance.value;
    return link.href;
  };

  function draw() {
    const width = Math.max(245, Math.round(plot.getBoundingClientRect().width));
    const height = width < 440 ? 234 : 298;
    const left = 45, bottom = height - 43, right = width - 21;
    const span = fit.rows[count-1].day;
    const min = count === 4 ? -320 : -500;
    const max = count === 4 ? -270 : 450;
    const x = day => left + day / span * (right - left);
    const y = v => bottom - (v - min) / (max - min) * (bottom - 27);
    const ticks = count === 4 ? [-320,-310,-300,-290,-280,-270] : [-400,-200,0,200,400];
    const elements = [];
    const label = (u,v,anchor,str) => elements.push(
      '<text x="' + u + '" y="' + v + '" text-anchor="' + anchor + '">' + str + '</text>');
    const line = (x1,y1,x2,y2,cls) => elements.push(
      '<line x1="' + x1 + '" x2="' + x2 + '" y1="' + y1 + '" y2="' + y2 + '" class="' + cls + '"/>');
    label(left, 12, "start", t("Radial velocity · m/s", "径向速度 · m/s"));
    for (const v of ticks) {
      label(left - 8, y(v)+4, "end", pretty(v,0));
      line(left,y(v),right,y(v),v === 0 ? "zero" : "grid");
    }
    const step = Math.ceil(span / (width < 440 ? 5 : 8));
    for (let d = 0; d <= span; d += step) {
      line(x(d),27,x(d),bottom,"grid");
      label(x(d),bottom + 18,"middle",d);
    }
    label((left + right)/2,height-3,"middle",t("Days since first reading", "距首次观测的天数"));
    const points = Array.from({length:241}, (_, i) => {
      const day = span * i / 240;
      return x(day).toFixed(2) + "," + y(fit.predict(day)).toFixed(2);
    });
    elements.push('<polyline points="' + points.join(" ") + '"/>');
    fit.rows.forEach(({day,rv}, i) => {
      const u = x(day), v = y(rv);
      line(u,v,u,y(fit.values[i]),"residual");
      if (i === count - 1) elements.push('<circle class="ring" cx="' + u + '" cy="' + v + '" r="10"/>');
      elements.push('<circle cx="' + u + '" cy="' + v + '" r="4.7"><title>' +
        (i+1) + ' · ' + pretty(day,3) + ' d · ' + pretty(rv,2) + ' m/s</title></circle>');
    });
    plot.setAttribute("viewBox", "0 0 " + width + " " + height);
    plot.setAttribute("aria-label", t("Days and radial velocities in m/s", "天数与径向速度（m/s）") +
      " · " + fit.rows.map(row => row.day + " / " + row.rv).join(", "));
    plot.innerHTML = elements.join("");
  }

  function updateBudget() {
    const allowed = Number(tolerance.value);
    $("budget").textContent = "±" + allowed + " m/s";
    const ok = fit.radius <= allowed;
    $("verdict").classList.toggle("outside", !ok);
    $("verdict").textContent = ok
      ? t("Fits within ±", "可以拟合，绝对误差不超过 ") + allowed + " m/s"
      : t("No fit within ±", "无法将绝对误差控制在 ") + allowed + " m/s" + t("", " 以内");
  }

  function display(n) {
    count = n;
    fit = window.Orbit.fit(n);
    buttons.forEach(btn => btn.setAttribute("aria-pressed", Number(btn.textContent) === n));
    $("radius").textContent = pretty(fit.radius, 2);
    const last = fit.rows[n-1];
    $("last-point").textContent = t("Latest", "最新观测") + "  #" + n + "  ·  " +
      pretty(last.day,3) + " d  ·  " + pretty(last.rv,2) + " m/s";
    $("next").textContent = n < 7 ? t("Add reading ", "加入第 ") + (n+1) + t(" →"," 次观测 →")
      : t("Start again with four ↺","回到前四次观测 ↺");
    $("rows").replaceChildren();
    fit.rows.forEach(({day,rv,sigma}, i) => {
      const tr = $("rows").insertRow();
      for (const cell of [228+i, pretty(day,3), pretty(rv,2), pretty(sigma,2),
        pretty(fit.values[i],3), pretty(rv - fit.values[i],3), pretty(fit.weights[i],8)]) {
        tr.insertCell().textContent = cell;
      }
    });
    $("matched").textContent = t("Lower bound and largest fitted residual in absolute value",
      "下界与拟合的最大绝对残差") + " ≈ " + pretty(fit.radius,6) + " m/s";
    updateBudget();
    draw();
  }

  function reset() {
    const match = /^#n=([4-7])&r=(\d{1,3})$/.exec(location.hash);
    const valid = match && Number(match[2]) <= 250;
    tolerance.value = valid ? match[2] : 5;
    display(valid ? Number(match[1]) : 4);
  }

  function sync() {
    $("notice").textContent = "";
    $("link-text").hidden = true;
    history.replaceState(null, "", new URL(url()).hash);
  }
  buttons.forEach(btn => btn.addEventListener("click", () => { display(Number(btn.textContent)); sync(); }));
  $("next").addEventListener("click", () => { display(count === 7 ? 4 : count + 1); sync(); });
  tolerance.addEventListener("input", () => { updateBudget(); sync(); });
  $("share").addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(url());
      $("notice").textContent = t("Link copied", "链接已复制");
    } catch {
      const field = $("link-text");
      field.hidden = false;
      field.value = url();
      field.select();
    }
  });
  $("lab").hidden = $("share").hidden = false;
  reset();
  window.addEventListener("hashchange", reset);
  new ResizeObserver(draw).observe(plot);
})();
