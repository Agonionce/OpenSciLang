(() => {
  "use strict";
  const {root, t, pageURL} = window.OSL;
  const $ = id => document.getElementById(id);
  const node = (tag, text) => {
    const el = document.createElement(tag);
    el.textContent = text;
    return el;
  };
  const cases = {
    scan: {
      title: t("Can a second measurement settle the claim?", "再测一次，就能确定中间扬声器的贡献吗？"),
      focus: t("Three speakers give a perfect phase scan. Check whether the proposed test handles both orders of the outer speakers, including worst-case measurement error.",
        "三个扬声器给出一条精确的相位扫描曲线。判断中间扬声器单独工作时的均方声压是否占三者总和的一半以上。检查新方案能否处理两侧扬声器互换以及最坏测量误差。"),
      checks: [t("All positive triples, with proof", "证明全部正实数解"), t("Opposite conclusions from the same scan", "同一扫描曲线下的相反结论"),
        t("One robust decision rule for both orders", "两种排列下均可靠的判决规则"), t("Sharp error limit and the phase-flip control", "最优误差界与反相对照")],
      answer: t("The error must be strictly below 18 mPa².", "误差上限必须严格小于 18 mPa²。"),
      reason: t("Four triples survive. At θ = φ = 90°, a majority gives 36 or 64, and a minority gives 0 or 100. At error 18, a reported 18 fits two opposite verdicts. No angle can separate the closest pair by more than 36.",
        "原扫描允许四组幅值。θ = φ = 90° 时，占多数的两组读数为 36 和 64，另两组为 0 和 100。允许误差 18 时，报告值 18 对应两种相反结论。任何角度下两类读数的最近距离至多为 36。"),
      max:180, start:90,
      test(x) {
        const s = x === 180 ? 0 : Math.sin(x*Math.PI/180);
        const pair = k => [50-k*s,50+k*s].map(v => Number(v.toFixed(2))).join(" / ");
        return ["θ = 90°   ·   φ = " + x + "°",
          t("Majority   ","占多数　") + pair(14) + "\n" + t("Minority   ","占少数　") + pair(50),
          t("Closest gap","最小间距") + "  " + Number((36*s).toFixed(2)) + " mPa². " +
          t("Move to 180° to try a phase flip.", "调到 180° 试试反相。")];
      }
    },
    switch: {
      title:t("Can you recover the work of two switches?", "两份功的分布，能确定总自由能差吗？"),
      focus:t("The archive keeps two histograms but loses the pairings. Check how the second switch was prepared. The analyst’s inference is hypothetical.",
        "档案只保留两次瞬时切换各自的功分布，丢失了配对。第二次切换前，系统是否处于平衡？请区分论文的适用条件与虚构分析员的推断。"),
      checks:[t("Initial equilibrium and dependence", "初态平衡与相关性"), t("Discrete family with the correct sign", "完整离散解与正确符号"),
        t("A realizable construction for each value", "每个可能值都能实现"),t("Reset and original endpoint difference", "重新平衡与原端点自由能差")],
      answer:t("Even the sign is ambiguous before the reset.", "重新平衡前的数据连正负号都无法确定。"),
      reason:t("Let k count labels with negative work twice. The partition function ratio is (3m + k)/(4m), where k runs from 0 to 3m. Only k = m gives zero free energy change. Equilibration makes the second negative probability (m + k)/(6m). A reading of ½ fixes k = 2m.",
        "设两次功均为负的标签有 k 个，k 可取 0 到 3m 的任意整数。配分函数比为 (3m + k)/(4m)，只有 k = m 时自由能差为零。重新平衡后第二次功为负的概率是 (m + k)/(6m)，测得 ½ 就能确定 k = 2m。"),
      max:9,start:6,
      test(k) {
        return ["m = 3   ·   k = " + k, "ΔF = " + Number((-Math.log2((9+k)/12)).toFixed(5)) +
          " k_B T ln 2\nP = " + (3+k) + "/18", t("Change the overlap while both original histograms stay fixed. P is the probability after the reset.",
          "改变重叠数，两份原始分布保持不变。P 是重新平衡后第二次功为负的概率。")];
      }
    },
    decay: {
      title:t("Do five measurements fix every future reading?", "五个观测值能确定以后每一次读数吗？"),
      focus:t("A glow may mix any number of nonnegative exponential decays, even a continuum. Decide whether fitting a few components is enough. Then remove the last measurement.",
        "余辉可由任意多个指数衰减分量非负叠加，甚至允许连续分布。检查证明是否覆盖全部可能性，再删去最后一次观测。"),
      checks:[t("Five values reproduced and a prediction", "复现五个读数并预测"), t("Uniqueness for all positive measures", "对所有非负测度证明唯一性"),
        t("Rates, weights, future curve and scope", "衰减因子、权重、未来曲线与适用范围"),t("Two verified four-reading counterexamples", "前四个读数相同的两组已验证样本")],
      answer:t("Five exact readings suffice. Four leave a choice.", "五个精确读数足够，四个仍有歧义。"),
      reason:t("The measured moments give zero for the weighted integral of (8q² − 6q + 1)². Its nonnegativity forces q = ¼ or ½ with brightness 256 each. A second mixture with weights 64, 384, 64 at ⅛, ⅜, ⅝ matches only the first four.",
        "由五个矩算得 (8q² − 6q + 1)² 的加权积分为零。非负性迫使 q 只能为 ¼ 或 ½，初始亮度各 256。另一组在 ⅛、⅜、⅝ 处的初始亮度分别为 64、384、64，只匹配前四个读数。"),
      max:7,start:5,
      test(n) {
        const first = 256*(.5**n+.25**n), other = 64*(.125**n+.625**n)+384*.375**n;
        return ["t = " + n + " s",t("Sample 1   ","样本一　")+first+"\n"+t("Sample 2   ","样本二　")+other,
          t("Move from 3 to 4 seconds to see where the samples diverge.", "从第 3 秒调到第 4 秒，观察两种样本从何时开始分离。")];
      }
    }
  };
  const observations = {
    scan:t("Phi treats the minimum of the combined signal as evidence about one speaker. Qwen gets two harmonic constraints but changes 62 to 2.",
      "Phi 用合成信号的最小值推断单个扬声器的贡献。Qwen 列出了两条正确的谐波约束，却把常数 62 改成了 2。"),
    switch:t("Qwen infers a cycle from a fixed microstate, although C may assign different energies. Phi returned no visible answer.",
      "Qwen 从微观状态没变推断出一次循环，但 C 的能量可以改变。Phi 没有返回可见回答。"),
    decay:t("Phi copies the measurements correctly, then replaces exponential decay with cumulative sums. Qwen changes the reading at 3 s from 36 to 32.",
      "Phi 抄对了数据，却把指数衰减写成了逐项累加。Qwen 把第 3 秒的读数从 36 改成了 32。")
  };
  const followup = {
    scan:t("Qwen now starts with the correct constant 62. Phi proposes zero pressure for one speaker, violating positivity and the nonzero second harmonic.",
      "Qwen 这次从正确的常数 62 出发。Phi 提出一个扬声器的声压为零，既违反正值条件，也无法产生非零二次谐波。"),
    switch:t("Phi now returns a response but assigns different free energy changes to the same endpoints. The reset changes the distribution of work.",
      "Phi 这次给出了回答，却为相同端点算出了不同的自由能差。重新平衡改变的是功的分布。"),
    decay:t("Qwen now fits the five readings but reaches the limit before proving uniqueness. Phi claims ambiguity without supplying a second sample that fits all five.",
      "Qwen 这次拟合了全部五个读数，但在证明唯一性前达到长度上限。Phi 断言有歧义，却没有给出匹配全部五个读数的第二个样本。")
  };
  const models = {local:t("Local submission","本地作答"),qwen:"Qwen3-4B-Instruct-2507", phi:"Phi-4-mini-instruct"};
  const menu = $("pair-menu").querySelectorAll("button");
  // The portable viewer embeds the same three public files as inert data URLs.
  const dataURL = name => window.pairedArchive?.[name] || new URL("evals/paired/" + name,root);
  const rounds = {original:new Map(), followup:new Map()};
  const run = document.querySelector('select[name="paired-run"]');
  let notes = rounds.original;
  const suffix = () => run.value === "followup" ? "-followup" : "";
  const dial = $("pair-dial");
  let records, focus, attempt = 0, reading = 0;
  const reference = document.querySelector('select[name="reference"]');
  const file = document.querySelector('input[name="paired-file"]');
  const taskURL = id => location.protocol==="file:" ?
    new URL(t("replay.html?lang=en","zh/replay.html")+"#pair-"+id+suffix(),"https://ephemeral6.github.io/OpenSciLang/") :
    pageURL("replay.html#pair-" + id + suffix());
  function readDial() {
    const [label, value, hint] = cases[focus].test(dial.valueAsNumber);
    $("pair-label").textContent = label;
    $("pair-reading").textContent = value;
    $("pair-change").textContent = hint;
  }
  dial.oninput = readDial;

  async function lines(file) {
    const r = await fetch(dataURL(file), {credentials:"omit"});
    if (!r.ok) throw Error("Dataset unavailable");
    const data = (await r.text()).trim().split("\n").map(s => JSON.parse(s));
    if (data.length !== 3 || data.some((row,i)=>row.id !== Object.keys(cases)[i])) {
      throw Error("Invalid task order");
    }
    return data;
  }

  function answers() {
    const {order, checked, shown} = notes.get(focus);
    const prompts = cases[focus].checks;
    $("pair-answers").replaceChildren(...order.map((model,i) => {
      const row = records[model==="local" ? "local" : model+suffix()].find(r => r.id === focus);
      const card = document.createElement("article");
      const head = node("h3","");
      head.append(node("b",i ? "B" : "A"),node("span", shown ? models[model] : t("First response","首次作答")));
      if (row.status !== "complete") {
        const status = {truncated:t("Token limit","达到长度上限"),missing:t("Missing","缺答"),
          error:t("Error","出错"),timeout:t("Timeout","超时"),other:t("Other stop","其他停止原因")};
        head.append(node("small",status[row.status]));
      }
      const pre = node("pre",row.reply || t("No visible response.","没有可见回答。"));
      pre.lang = "en";
      pre.tabIndex = 0;
      if (row.reply) {
        const expand = node("button", t("Expand","展开全文"));
        expand.type = "button";
        expand.className = "jump";
        expand.setAttribute("aria-expanded","false");
        expand.onclick = () => {
          const full = pre.classList.toggle("full");
          expand.textContent = full ? t("Collapse","收起") : t("Expand","展开全文");
          expand.setAttribute("aria-expanded", String(full));
          if (!full) pre.scrollTop = 0;
        };
        head.append(expand);
      }
      card.append(head,pre);
      prompts.forEach((check,index)=>{
        const label = document.createElement("label");
        const box = document.createElement("input");
        box.type = "checkbox";
        box.checked = checked[model][index];
        box.disabled = shown;
        box.onchange = () => { checked[model][index] = box.checked; };
        label.append(box,node("span",check));
        card.append(label);
      });
      return card;
    }));
  }

  function render() {
    const cfg = cases[focus];
    const {shown} = notes.get(focus);
    for (const b of menu) b.setAttribute("aria-pressed",String(b.dataset.case===focus));
    $("pair-question").textContent = cfg.title;
    $("pair-focus").textContent = cfg.focus;
    $("pair-prompt").textContent = records.prompts.find(r => r.id===focus).input;
    $("pair-prompt").closest("details").open=false;
    $("comparison").hidden = false;
    $("pair-reveal").hidden = shown;
    $("pair-export").hidden = !shown;
    $("pair-names").hidden = !shown;
    const [left,right] = notes.get(focus).order;
    $("pair-names").textContent = shown ? "A  ·  " + models[left] + "     /     B  ·  " + models[right] : "";
    $("pair-result").hidden = !shown;
    $("pair-swap").hidden = shown;
    $("pair-answer").textContent = cfg.answer;
    $("pair-reason").textContent = cfg.reason;
    $("pair-observed").textContent = records.local ? "" : (suffix() ? followup : observations)[focus];
    dial.max = cfg.max;
    dial.value = cfg.start;
    readDial();
    answers();
  }

  async function choose(id) {
    const turn = ++attempt;
    if (!records) {
      $("pair-status").textContent = t("Opening three tasks and two runs…","正在读取三道题与两次试验记录…");
      try {
        const keys = ["prompts","qwen","phi","qwen-followup","phi-followup"];
        const loaded = await Promise.all(keys.map(k=>lines(k+".jsonl")));
        if (turn!==attempt) return;
        if (loaded.slice(2).some(rows=>rows.some((r,i)=>r.input_sha256!==loaded[1][i].input_sha256))) {
          throw Error("Different prompts");
        }
        records = Object.fromEntries(keys.map((key,i)=>[key,loaded[i]]));
      } catch {
        if (turn===attempt) $("pair-status").textContent = t("Could not open this dataset. Retry or read the trial record below.","读取失败。请重试，或查看下方试验记录。");
        return;
      }
    }
    focus=id;
    notes=rounds[run.value];
    if (!notes.has(id)) {
      const names = records.local ? ["local",reference.value] : ["qwen","phi"];
      notes.set(id,{
        order: Math.random()<0.5 ? names : names.reverse(),
        checked: Object.fromEntries(names.map(k=>[k,Array(4).fill(false)])), shown:false
      });
    }
    $("pair-status").textContent = "";
    render();
  }
  function resetComparison() {
    for (const group of Object.values(rounds)) group.clear();
    choose(focus || "scan");
  }
  reference.onchange = () => { if (records?.local) resetComparison(); };
  file.onchange = async () => {
    const turn = ++reading;
    const doc = file.files[0];
    if (!doc) return;
    file.value = "";
    try {
      if (!records) await choose("scan");
      if (doc.size > 512*1024) throw Error("size");
      const text = new TextDecoder("utf-8",{fatal:true}).decode(await doc.arrayBuffer());
      if (turn !== reading) return;
      const rows = text.trim().split(/\r?\n/).map(line=>JSON.parse(line));
      const states = ["complete","truncated","other","timeout","missing","error"];
      if (rows.length !== 3 || rows.some((row,i)=>{
        const ref = records.phi[i];
        return row.id !== ref.id || row.input_sha256 !== ref.input_sha256 ||
          !states.includes(row.status) || (states.indexOf(row.status)<3 ?
            (typeof row.reply!=="string" || !row.reply.trim()) : row.reply!==undefined);
      })) throw Error("mismatch");
      records.local = rows.map(({id,status,reply})=>({id,status,reply}));
      $("pair-reset").hidden = false;
      $("import-note").textContent = t("Local results loaded. Only the checkmarks enter the review download.",
        "已载入本地作答。下载的评审记录不包含作答原文。");
      resetComparison();
    } catch {
      if (turn === reading) $("import-note").textContent = t(
        "File rejected. Use three matching records from collect.py in order, UTF-8, up to 512 KiB. Previous selection unchanged.",
        "无法载入。请使用 collect.py 生成、顺序和题面一致的三条 UTF-8 记录，最大 512 KiB。原选择不变。");
    }
  };
  $("pair-reset").onclick = () => {
    ++reading;
    delete records.local;
    $("import-note").textContent = "";
    $("pair-reset").hidden = true;
    resetComparison();
  };
  $("pair-swap").onclick = () => {
    notes.get(focus).order.reverse();
    answers();
  };
  $("pair-reveal").onclick = () => {
    notes.get(focus).shown = true;
    render();
    $("pair-names").scrollIntoView({block:"start"});
  };
  $("pair-export").onclick = () => {
    const {order,checked,shown} = notes.get(focus);
    const review = {trial:"paired-01",run:run.value,id:focus,revealed:shown,checks:cases[focus].checks,
      answers:order.map((model,i)=>({side:i?"B":"A",model:models[model],supported:checked[model]}))};
    const url = URL.createObjectURL(new Blob([JSON.stringify(review,null,2)],{type:"application/json"}));
    const a = document.createElement("a");
    a.href = url;
    a.download = "paired-"+focus+suffix()+"-review.json";
    a.click();
    setTimeout(()=>URL.revokeObjectURL(url),30000);
    $("pair-status").textContent = t("Review saved with model names.","已保存含模型名称的复核记录。");
  };
  $("pair-download").onclick = async event => {
    event.preventDefault();
    try {
      const r = await fetch(dataURL("prompts.jsonl"),{credentials:"omit"});
      if (!r.ok) throw Error("Failed to open prompts");
      const url = URL.createObjectURL(await r.blob());
      const link = document.createElement("a");
      link.href=url;
      link.download="openscilang-paired-prompts.jsonl";
      link.click();
      setTimeout(()=>URL.revokeObjectURL(url),30000);
    } catch {location.href=$("pair-download").href;}
  };
  $("pair-link").onclick = async () => {
    const link = taskURL(focus).href;
    try {
      await navigator.clipboard.writeText(link);
      $("pair-status").textContent = t("Task link copied.","题目链接已复制。");
    } catch { $("pair-status").textContent = link; }
  };
  for (const btn of menu) btn.onclick = () => {
    history.replaceState(null,"","#pair-"+btn.dataset.case+suffix());
    choose(btn.dataset.case);
  };
  run.onchange = () => {
    history.replaceState(null,"","#pair-"+(focus||"scan")+suffix());
    choose(focus || "scan");
  };
  function route() {
    const match = /^#pair(?:-(scan|switch|decay))?(-followup)?$/.exec(location.hash);
    if (!match) return;
    run.value = match[2] ? "followup" : "original";
    $("pair").scrollIntoView();
    choose(match[1] || "scan");
  }
  window.addEventListener("hashchange",route);
  route();
})();
