(() => {
  "use strict";
  const {t, pageURL} = window.OSL;
  const $ = id => document.getElementById(id);
  const {panels, reports} = JSON.parse($("plot-data").textContent);
  const format = n => n.toLocaleString("en-US");
  const modes = [...$("precision").querySelectorAll("button")];
  const bars = Array.from({length: 13}, (_, i) => {
    const button = document.createElement("button");
    button.type = "button";
    button.append(document.createElement("span"));
    button.firstChild.textContent = i;
    button.onclick = () => select(digits, i);
    $("chart").append(button);
    return button;
  });
  let digits, errors;
  const copyText = t("Copy this view", "复制此视图链接");
  const percent = b => (100 * b.shared / b.total).toFixed(1) + "%";

  function matrix(values) {
    const table = document.createElement("table");
    table.setAttribute("aria-label", t("Actual rows, predicted columns in A, B, C order",
      "A、B、C 顺序，行是真实类别，列是预测类别"));
    values.forEach((row, i) => {
      const tr = table.insertRow();
      row.forEach((value, j) => {
        const cell = tr.insertCell();
        cell.textContent = value;
        if (i !== j && value) cell.className = "miss";
      });
    });
    return table;
  }

  function show(mode, index) {
    digits = mode;
    errors = index;
    $("mistakes").value = index;
    const panel = panels[mode];
    modes.forEach(b => b.setAttribute("aria-pressed", b.dataset.mode === mode));
    const total = panel.reduce((n, b) => n + b.shared, 0);
    $("all-count").textContent = format(total) + " / 3,375";
    bars.forEach((button, i) => {
      const b = panel[i];
      button.style.setProperty("--value", percent(b));
      button.setAttribute("aria-pressed", index === i);
      button.title = t("Mistakes", "错误次数") + " " + i + " · " + b.shared + "/" + b.total + " (" + percent(b) + ")";
      button.setAttribute("aria-label", button.title);
    });
    const b = panel[index];
    $("subset").textContent = t("Mistakes", "错误次数") + "  " + index + " / 12";
    const matches = b.total === 1
      ? (b.shared ? "The only matrix has a match" : "The only matrix has no match")
      : b.shared + " of " + b.total + " matrices have a match";
    $("ratio").textContent = t(
      matches + " (" + percent(b) + ").",
      b.total + " 张中有 " + b.shared + " 张与其他矩阵的报告相同（" + percent(b) + "）。");
    $("witness").replaceChildren(matrix(b.first));
    if (b.second) $("witness").append(matrix(b.second));
    $("reading").textContent = b.second ?
      t("One matching pair. This report fits " + b.count + " matrices. Rows are actual and columns predicted, in A, B, C order.",
        "这两张只是其中一对。共有 " + b.count + " 张矩阵给出这份报告。按 A、B、C 排列，行是真实类别，列是预测类别。") :
      t("One example. Its report identifies all nine cells at this precision.", "其中一例。此精度下，报告能唯一确定九个格子。");
    const target = pageURL("./three-classes.html");
    target.hash = ThreeAudit.encode(ThreeAudit.parse(reports[b.report]));
    $("replay-report").href = target.href;
    $("replay-report").textContent = mode === "exact" ?
      t("Replay at four decimals →", "按四位小数复算 →") :
      t("Replay allowing both ties →", "允许两个中点，重新复算 →");
    $("copy-state").textContent = copyText;
    $("manual-link").hidden = true;
  }

  function select(mode, index) {
    show(mode, index);
    const hash = "#p/" + mode + "/" + index;
    history.replaceState(null, "", hash);
    const alternate = new URL($("language").href);
    alternate.hash = hash;
    $("language").href = alternate.href;
  }
  $("mistakes").oninput = event => select(digits, event.target.valueAsNumber);
  modes.forEach(b => b.onclick = () => select(b.dataset.mode, errors));
  $("copy-state").onclick = async () => {
    const link = pageURL("./rounding.html");
    link.hash = "#p/" + digits + "/" + errors;
    try {
      await navigator.clipboard.writeText(link.href);
      $("copy-state").textContent = t("Copied", "已复制");
    } catch {
      $("manual-link").value = link.href;
      $("manual-link").hidden = false;
      $("manual-link").select();
    }
  };
  function restore() {
    const p = /^#p\/(exact|0|1|2|4)\/(\d|1[012])$/.exec(location.hash);
    if (p) {
      show(p[1], Number(p[2]));
      $("study").scrollIntoView({behavior:"instant"});
    } else if (!digits) show("exact", 3);
  }
  $("interactive").hidden = false;
  restore();
  window.addEventListener("hashchange", restore);
})();
