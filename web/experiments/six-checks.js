(() => {
  "use strict";
  const {t,lang,pageURL} = window.OSL;
  const {ranges,calculate} = window.SixModel;
  const {render,fixed,signed} = window.SixPlots;
  const get = id => document.getElementById(id);
  const checks = {
    frames: {
      name:t("Helium offset","氦气偏移量"), title:t("Nearest valley · wavelength offset","最近波谷 · 波长偏移量"),
      presets:[[410,"410 pm"],[780,"780 pm"],[850,"850 pm"],[900,"900 pm"]],
      label:v=>signed(v)+" pm",
      report:({via,direct,sameOrder,match})=>{
        const distances = list => list.map(n=>signed(n)).join(" / ")+" pm";
        const reference = signed(sameOrder)+" pm";
        return [t("Via nitrogen","经氮气"),distances(via),t("Skipped frame","跳过中间帧"),distances(direct),
          match==="tie" ? t("A half-spacing step has two equally close matches.","这一步正好跨过半个间距，有两个同样近的谷。")
          : match==="different" ? t("The two tracks differ by one valley. Their signs are opposite.","两条路径相差一个谷间距，位移符号相反。")
          : match==="both-shifted" ? t("Both tracks agree on the neighboring valley, one spacing short of the original. The original moves "+reference+".",
              "两条路径都选中了短波侧的相邻波谷。原来那条谷的位移是 "+reference+"。")
          : t("Both paths follow the original valley.","两条路径都跟住了原来那条谷。"),
          match==="both-shifted" ? t("Both pick a neighbor. Original shift "+reference,"两路都选了邻谷，原谷位移 "+reference) : ""];
      }
    },
    axes: {
      name:t("Station or control","测站或对照"), title:t("Axis directions · 180° period","主轴方向 · 周期 180°"),
      choices:["ESI21 L","ESI50 L",t("Swap 17° for 197°","把 17° 换成 197°"),t("Symmetric control","对称对照")],
      report:({radius,pair})=>[t("Farthest from mean","离均轴最远"),radius===null?"—":fixed(radius,2)+"°",
        t("Widest pair","最大两轴夹角"),fixed(pair,2)+"°",radius===null
          ? t("The doubled vectors cancel. Only the pairwise test has a value.","倍角向量相互抵消，只能计算两两夹角。")
          : t("All axes are within 30° of the mean, yet a pair exceeds 30°.","各轴与均轴的夹角都小于 30°，但有一对轴的夹角超过了 30°。")]
    },
    drag: {
      name:t("Bend b","弯曲参数 b"), title:t("Drag coefficient · tangent at 7.95 m/s","阻力系数 · 7.95 m/s 处的切线"),
      presets:[[-15,"−0.15"],[0,"0"],[15,"+0.15"]],
      label:v=>signed(v/100,2),
      report:({full,increment,bend})=>[t("Full slope ÷ speed","总量斜率 ÷ 风速"),fixed(full,4),
        t("Increment slope ÷ speed","增量斜率 ÷ 风速"),fixed(increment,4),
        bend===0 ? t("The flat curve gives the same scaled slope in both models.","系数曲线水平时，两种模型的归一化斜率相同。")
          : t("The endpoint values stay fixed while the full model’s slope changes.","两个端点的系数不变，总阻力模型的斜率却变了。")]
    },
    soil: {
      name:t("HP real component","HP 实部"), title:t("Reflectance difference · HP − OECP","功率反射率之差 · HP − OECP"),
      presets:[[200,"20.0"],[217,"21.7"],[228,"22.8"]],
      label:v=>fixed(v/10,1),
      report:({lossy,lossless})=>[t("With loss","计入损耗"),signed(lossy,6),t("No loss","忽略损耗"),signed(lossless,6),
        lossy*lossless===0 ? t("The lossless model puts both probes level.","忽略损耗时，两种探头的结果相同。")
        : lossy*lossless<0 ? t("Including loss puts HP ahead. Removing it puts OECP ahead.","计入损耗时 HP 较大，忽略损耗时 OECP 较大。")
        : (lossy>0?"HP":"OECP")+t(" gives the higher reflectance in both models."," 在两种模型中的反射率都更大。")]
    },
    season: {
      name:t("Three-month window","三个月窗口"), title:t("Niño 3 − Niño 4 · 14 event years","Niño 3 − Niño 4 · 14 个事件年"),
      choices:t(["Jul–Sep","Aug–Oct","Sep–Nov","Oct–Dec"],["7–9 月","8–10 月","9–11 月","10–12 月"]),
      report:({gap})=>[t("Min EPW − max CPW","EPW 最小 − CPW 最大"),signed(gap,4)+" °C",
        t("Separated?","严格分开？"),gap>0?t("Yes","是"):t("No","否"),
        t("Watch the limiting pair, EPW 1987 and CPW 1963.","注意决定间隔的两个年份，EPW 组的 1987 年和 CPW 组的 1963 年。")]
    },
    energy: {
      name:t("Variance inputs","方差输入"), title:t("Three-component hypothesis","三分量假设"),
      choices:[t("Point 85","测点 85"),t("Equal W and V · control","W = V · 合成对照")],
      report:({u,v,w,stored,estimate,gap})=>[t("Stored","存档值"),fixed(stored,6),t("Using W = V","取 W = V"),fixed(estimate,6),
        "U = "+fixed(u,6)+" · V = "+fixed(v,6)+" · "+t("inferred W","反推 W")+" = "+fixed(w,6)+" m²/s². "+
        t("Relative change ","相对变化 ")+signed(gap*100,1)+"%",
        t("Relative change ","相对变化 ")+signed(gap*100,1)+"%"]
    }
  };
  const tabs = [...document.querySelectorAll(".chips a")];
  const blocks = tabs.map(tab=>get(tab.hash.slice(1)));
  const input = get("value"), choices = get("choices");
  const frameHeading = get("frames-title");
  const originalQuestion = frameHeading.textContent;
  let active, value;

  function address() {
    const prefix = t("six-checks.html?lang=en","zh/six-checks.html");
    return "https://ephemeral6.github.io/OpenSciLang/"+prefix+"#"+active.id+"/"+value;
  }
  function describe() {
    const c = checks[active.id];
    return c.choices ? c.choices[value-ranges[active.id].min] : c.label(value);
  }
  function update(n, share=false) {
    value = n;
    const key = active.id, spec = checks[key], range = ranges[key];
    if (!spec.choices) {
      input.value = n;
      get("reading").textContent = describe();
      input.setAttribute("aria-valuetext",describe());
      input.style.setProperty("--position",100*(n-range.min)/(range.max-range.min)+"%");
    }
    for(const button of choices.children) button.setAttribute("aria-pressed",String(n===Number(button.value)));
    get("notice").textContent = get("manual").value = "";
    get("manual").hidden = true;
    const result = calculate(key,n);
    if (key==="frames") {
      frameHeading.textContent = result.match==="both-shifted" ?
        t("Both tracks agree. Is the valley right?", "两路一致，跟对波谷了吗？") : originalQuestion;
    }
    const [a,b,c,d,note] = spec.report(result);
    get("numbers").replaceChildren(...[[a,b],[c,d]].map(([label,result])=>{
      const div = document.createElement("div"), strong = document.createElement("strong");
      strong.textContent = result;
      div.append(label,strong);
      return div;
    }));
    get("interpretation").textContent = note;
    get("chart").innerHTML = render(key,n,lang);
    const path = "six-checks.html#"+key+"/"+n;
    if (share) history.replaceState(null,"",pageURL(path));
    get("language").href = pageURL(path,lang==="en"?"zh":"en");
  }

  function load() {
    const match = (location.hash || "#frames").match(/^#([a-z]+)(?:\/(0|-?[1-9]\d{0,3}))?$/);
    const key = match?.[1];
    const range = Object.hasOwn(ranges,key) && ranges[key];
    const n = match?.[2] === undefined ? range.initial : Number(match[2]);
    const valid = range && n>=range.min && n<=range.max && (n-range.min)%range.step===0;
    active = valid ? get(key) : null;
    get("invalid").hidden = !!valid;
    for (const [i,article] of blocks.entries()) {
      article.hidden = article!==active;
      article.querySelector("details").open = false;
      if (article===active) tabs[i].setAttribute("aria-current","page");
      else tabs[i].removeAttribute("aria-current");
    }
    if (!active) return;
    active.querySelector(".intro").append(get("adjust"));
    active.insertBefore(get("display"),active.querySelector(".evidence"));
    active.insertBefore(get("share-row"),active.querySelector(".evidence"));
    for(const id of ["adjust","display","share-row"]) get(id).hidden = false;
    const spec = checks[key];
    get("variable").textContent = spec.name;
    get("chart-key").textContent = spec.title;
    get("slider").hidden = !!spec.choices;
    input.min = range.min;
    input.max = range.max;
    input.step = range.step;
    const options = spec.presets || spec.choices.map((label,i)=>[i+range.min,label]);
    choices.replaceChildren(...options.map(([number,label])=>{
      const button = document.createElement("button");
      button.type = "button";
      button.textContent = label;
      button.value = number;
      button.onclick = () => update(number,true);
      return button;
    }));
    const next = tabs[(blocks.indexOf(active)+1)%blocks.length];
    get("next").href = next.hash;
    get("next").textContent = t("Next · ","下一题 · ")+next.querySelector("span").textContent+" →";
    update(n);
  }

  function citation() {
    const outcome = [...get("numbers").children].map(el=>el.firstChild.textContent+" "+el.lastChild.textContent);
    return [
      active.querySelector("h2").textContent,
      checks[active.id].name+" "+describe(),
      ...outcome,
      get("interpretation").textContent,
      active.querySelector(".limit").textContent,
      "OpenSciLang · "+address(),
      ...[...active.querySelectorAll(".sources a")].slice(0,-1).map(a=>a.textContent+" "+a.href)
    ].join("\n");
  }
  async function copy(result) {
    const state = address();
    const value = result ? citation() : state;
    const manual = get("manual"), notice = get("notice");
    manual.hidden = true;
    try {
      await navigator.clipboard.writeText(value);
      if (active && address()===state) notice.textContent = result
        ? t("Result, conditions and sources copied.","已复制结果、条件与出处。")
        : t("Link copied with this setting.","已复制含当前设置的链接。");
    } catch {
      if (!active || address()!==state) return;
      notice.textContent = t("Copy the selected text.","请手动复制选中的文字。");
      manual.hidden = false;
      manual.value = value;
      manual.select();
    }
  }
  input.oninput = () => update(input.valueAsNumber,true);
  get("link").onclick = () => copy(false);
  get("cite").onclick = () => copy(true);
  get("image").onclick = async () => {
    const url = address(), slug = active.id;
    const sources = active.querySelector(".sources");
    const data = {
      lang, slug, value, url,
      question: active.querySelector("h2").textContent,
      setting: checks[slug].name+" · "+describe(),
      limit: active.querySelector(".limit").textContent,
      heading: checks[slug].title,
      report: checks[slug].report(calculate(slug,value)),
      doi: sources.querySelector(".paper").href,
      credit: sources.querySelector('a[href*="#pr-"]').textContent.replace(" →","") +
        (slug==="frames" ? " · #479" : "") +
        (slug==="energy" ? " · Schottler et al. CC BY-NC 4.0" : "")
    };
    get("image").disabled = true;
    try {
      if (!window.qrcodegen) await new Promise((resolve,reject)=>{
        const script = document.createElement("script");
        script.src = new URL("vendor/qrcodegen.js",window.OSL.root);
        script.onload = resolve;
        script.onerror = reject;
        document.head.appendChild(script);
      });
      const canvas = await window.SixFigure.draw(data);
      const blob = await new Promise(resolve=>canvas.toBlob(resolve));
      if (!active || address()!==url) return;
      const link = document.createElement("a");
      link.download = "openscilang-"+slug+"-"+value+"-"+lang+".png";
      link.href = URL.createObjectURL(blob);
      link.click();
      setTimeout(()=>URL.revokeObjectURL(link.href),30000);
    } catch {
      if (active && address()===url) get("notice").textContent =
        t("Image unavailable. Copy the experiment link instead.","图片生成失败，可复制实验链接。");
    } finally {
      get("image").disabled = false;
    }
  };
  get("reset").onclick = () => update(ranges[active.id].initial,true);
  window.addEventListener("hashchange",load);
  load();
})();
