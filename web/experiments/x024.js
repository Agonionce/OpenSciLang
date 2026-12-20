"use strict";
(() => {
  const {t} = window.OSL;
  const byId = id => document.getElementById(id);
  const slider = byId("q");
  const presets = document.querySelectorAll("[data-k]");

  function fraction(n, d) {
    // Both denominators used here are powers of two.
    while (d > 1 && n % 2 === 0) {
      n /= 2;
      d /= 2;
    }
    return d === 1 ? String(n) : n + "/" + d;
  }

  function update() {
    const k = slider.valueAsNumber;
    const q = fraction(k, 256);
    const position = k * 100 / 256 + "%";
    slider.style.setProperty("--position", position);
    slider.setAttribute("aria-valuetext", q);
    byId("q-value").value = q;
    for (const button of presets) {
      button.setAttribute("aria-pressed", Number(button.dataset.k) === k);
    }

    // Measure both allocations in exact units of 1/512.
    const difference = 128 - k;
    const matches = difference === 0;
    byId("split").style.setProperty("--share", position);
    byId("z7").textContent = fraction(k, 512);
    byId("z8").textContent = fraction(256 - k, 512);
    byId("match").textContent = matches ? t("Pass here", "此处通过") : t("Fail", "未通过");
    byId("match").classList.toggle("same", matches);
    byId("comparison").textContent = "1/4 " + (matches ? "=" : "≠") + " 1/2 × " + q;
    byId("verdict").textContent = matches ? t("Hidden at the midpoint", "中点漏检") : t("Counterexample found", "找到反例");
    byId("detail").textContent = matches
      ? t("The required split is exactly even here. Move one step in either direction to expose the error.", "这里恰好需要平分。把滑杆向任一侧移动一格，就能发现问题。")
      : t("The old value of z₇ is ", "旧程序给 z₇ ") + (difference > 0 ? t("too high", "多") : t("too low", "少")) + t(" by ", "分了 ") +
        fraction(Math.abs(difference), 512) + t(". Try 1/2 to hide the error.", "。试试 1/2，看看错误何时会隐藏起来。");
  }

  for (const button of presets) {
    button.addEventListener("click", () => {
      slider.value = button.dataset.k;
      update();
    });
  }
  slider.addEventListener("input", update);
  update();
})();
