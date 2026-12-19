(() => {
  "use strict";
  const {lang, t, locale} = window.OSL;
  const {model, aluminium} = window.RodModel;
  const $ = id => document.getElementById(id);
  const fmt = new Intl.NumberFormat(locale);
  const question = new URL("rods.html", location.href);
  question.searchParams.set("lang",lang);
  const embedded = new URL(location.href).searchParams.get("embed") === "1";
  if (embedded) {
    document.body.classList.add("embedded");
    for(const a of document.links) {
      a.target="_blank";
      a.rel="noopener";
    }
  }

  function density() {
    const rho = $("density").valueAsNumber;
    const gpa = model(rho), a = model(2500);
    $("rho-b").textContent=fmt.format(rho);
    $("e-b").textContent=gpa;
    $("density").setAttribute("aria-valuetext",fmt.format(rho)+" kg/m³");
    const result=gpa===a ? "E(B) = E(A)" : gpa>a ? "E(B) > E(A)" : "E(B) < E(A)";
    $("compare").textContent=result+t(" · Both still vibrate at 1,000 Hz."," · 两根杆仍为 1,000 Hz。");
  }

  function rounding() {
    const nu = $("nu").valueAsNumber / 100000;
    const gpa = aluminium(nu);
    $("nu").setAttribute("aria-valuetext",nu.toFixed(5));
    $("poisson").textContent="ν = "+nu.toFixed(5);
    $("gpa").textContent=gpa.toFixed(5)+" GPa";
    const value=gpa.toFixed(2);
    $("rounded").textContent=value==="75.12"
      ? t("75.12 GPa matches the printed value.","75.12 GPa，与表列值相同。")
      : t("Rounded to two decimals, ","保留两位小数为 ")+value+" GPa";
  }

  function predict(choice, focus) {
    const answered = ["a","b","equal","unknown"].includes(choice);
    $("choice").value=answered ? choice : "";
    $("predict").hidden=answered;
    $("reveal").hidden=$("evidence").hidden=!answered;
    if (answered) {
      $("verdict").textContent=choice==="unknown"
        ? t("Exactly. Density is missing.","答对了，还缺密度。")
        : t("We need one more fact.","还缺一个条件。");
      density();
      rounding();
    }
    if (focus) (answered ? $("verdict") : document.querySelector("#choices button")).focus();
  }

  for(const button of $("choices").children) button.onclick=()=>predict(button.value,true);
  $("density").oninput=density;
  $("nu").oninput=rounding;
  $("match").onclick=()=>{ $("density").value=2500; density(); };
  $("double").onclick=()=>{ $("density").value=5000; density(); };
  $("reset").onclick=()=>{
    $("density").value=5000;
    $("nu").value=43400;
    predict("",true);
  };
  // lang.js restores the prediction only when the reader switches languages.
  predict($("choice").value,false);

  let timer;
  async function copy(value, message) {
    clearTimeout(timer);
    const field=$("copy-text");
    field.hidden=true;
    try {
      await navigator.clipboard.writeText(value);
      $("notice").textContent=message;
    } catch {
      field.value=value;
      field.hidden=false;
      field.focus();
      field.select();
      $("notice").textContent=t("Select and copy the text below.","请手动复制文本。");
    }
    timer=setTimeout(()=>{ $("notice").textContent=""; },2600);
  }
  $("invite").onclick=()=>copy(question.href,t("Question copied without the answer.","已复制题目链接，不含答案。"));
  $("embed").onclick=()=>{
    const url=new URL(question);
    url.searchParams.set("embed","1");
    const title=t("Two rods, one frequency · OpenSciLang","两根圆杆，同一频率 · OpenSciLang");
    const html='<iframe src="'+url.href.replaceAll("&","&amp;")+'" title="'+title+
      '" width="100%" height="820" style="border:0" loading="lazy" referrerpolicy="no-referrer"></iframe>';
    copy(html,t("Lesson embed code copied.","已复制课堂嵌入代码。"));
  };
})();
