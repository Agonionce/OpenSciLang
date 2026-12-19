(() => {
  "use strict";
  const {t,lang,root,pageURL} = window.OSL;
  const R = window.Research, A = window.Attempts;
  const $ = id => document.getElementById(id);
  function node(tag, text, css) {
    const n = document.createElement(tag);
    n.textContent = text;
    if (css) n.className = css;
    return n;
  }
  function save(name, data, type="application/json") {
    const url = URL.createObjectURL(new Blob([data], {type:type + ";charset=utf-8"}));
    const link = document.createElement("a");
    link.href = url;
    link.download = name;
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 30000);
  }

  // Both examples are authored controls. No pilot replies are loaded here.
  const cert = '{"rate":[81,100],"metric":[8,-3,3],"word":[41,55],"state":[9,19]}';
  $("cert").textContent = cert;
  const argumentsToCheck = [
    t("The state varies linearly, so the energy equals the endpoint average at k=48.",
      "由于状态线性变化，k=48 时的能量等于两端能量的平均值。"),
    t("The state at k=48 is (0, -30) by interpolation. V(0, -30) = 2700.",
      "线性插值得 k=48 时的状态为 (0, −30)，因此 V(0, −30) = 2700。")
  ];
  argumentsToCheck.forEach((text, i) => {
    const result = R.inspect("switched-oscillator",lang,cert,text);
    const key = i ? "b" : "a";
    $("control-" + key).textContent = key.toUpperCase() + "  ·  " + (result.status === "review" ?
      t("Certificate valid, argument pending", "证书通过，推导待审") : result.message);
  });
  const dial = $("dial");
  dial.value = "48";
  function draw() {
    // Tenths of k keep the energy (twentieths of a unit) exact on this slider.
    const n = Math.round(10 * dial.valueAsNumber);
    const x = 480 - n, v = 180 - n;
    const energy = (5*x*x + 3*(x-v)**2) / 100;
    const px = 60 + (n-410) * 400 / 140;
    const py = 201 - (energy-2700) * 165 / 245;
    $("readout").value = n / 10;
    $("label").textContent = "k = " + n / 10;
    $("state").replaceChildren(node("span","x = " + x/10),node("span","v = " + v/10),node("span","V = " + energy));
    $("marker").setAttribute("transform","translate(" + px + " " + py + ")");
    $("guide").setAttribute("d","M0 0V" + (220-py));
    $("invitation").textContent = t("Mean of endpoint energies minus V", "端点平均能量减去 V") + " = " + (294500 - Math.round(energy*100))/100;
  }
  dial.oninput = draw;
  for (const btn of $("vote").children) {
    btn.onclick = () => {
      for (const choice of $("vote").children) choice.setAttribute("aria-pressed", String(choice === btn));
      $("verdict").textContent = btn.dataset.choice === "state" ?
        t("B is right. The gap is 245.", "B 正确。两种算法相差 245。") :
        t("A overestimates by 245.", "A 高估了 245。");
      $("explain").hidden = false;
      $("target").setAttribute("visibility","hidden");
      for (const id of ["marker","curve"]) $(id).setAttribute("visibility","visible");
      dial.disabled = false;
      dial.value = "48";
      draw();
      if ($("verdict").getBoundingClientRect().bottom > innerHeight) {
        $("verdict").scrollIntoView({block:"center"});
      }
    };
  }

  let timeout;
  $("share").onclick = async () => {
    const url = new URL(t("replay.html?lang=en","zh/replay.html"), "https://ephemeral6.github.io/OpenSciLang/");
    try {
      await navigator.clipboard.writeText(url.href);
      clearTimeout(timeout);
      $("notice").textContent = t("Challenge link copied", "已复制挑战链接");
      timeout = setTimeout(() => { $("notice").textContent = ""; },1800);
    } catch {
      $("selection").value = url.href;
      $("manual").showModal();
      $("selection").select();
    }
  };

  const states = {
    review:t("Needs review","推导待审"), "missing-proof":t("Missing proof","缺少推导"),
    "packet-too-large":t("Packet too large","评审材料超限"),
    incorrect:t("Invalid certificate","证书不成立"), invalid:t("Invalid format","格式错误"),
    error:t("Run error","运行错误"), timeout:t("Timeout","超时"), missing:t("Missing","缺答")
  };
  const file = document.querySelector('input[name="batch"]');
  const language = document.querySelector('select[name="run-lang"]');
  language.value = lang;
  let revision = 0;
  function reset() {
    $("progress").textContent = "";
    $("replay").hidden = true;
    $("rows").replaceChildren();
    $("totals").replaceChildren();
    $("save").onclick = null;
    file.value = "";
    return ++revision;
  }
  $("forget").onclick = () => { reset(); $("pilot").focus(); };
  language.onchange = reset;
  $("tasks").onclick = () => save("openscilang-" + lang + ".jsonl",
    A.tasks(lang).map(q => JSON.stringify(q)).join("\n") + "\n","application/x-ndjson");

  function show(text, code, sample) {
    const run = A.replay(text,code);
    const {results, replies, certificates, awaitingReview, total} = run.summary;
    $("data-title").textContent = sample ? t("Published pilot · English","公开试验 · 英文") :
      t("Your file · ","本地文件 · ") + code.toUpperCase();
    for (const [number,label] of [
      [replies,t("Replies","收到作答")], [certificates,t("Valid certificates","证书通过")],
      [awaitingReview,t("Awaiting review","待人工复核")]
    ]) {
      const block = node("div","");
      block.append(node("strong",number + " / " + total),node("span",label));
      $("totals").append(block);
    }
    for (const row of results) {
      const question = R.cases.find(c => c.id === row.id);
      const details = node("details",""), title = node("summary","");
      title.append(node("b","L"+row.level),node("span",question.title[lang]),node("em",states[row.status]));
      details.append(title);
      if (row.message) {
        const message = node("p",row.message);
        message.lang = code;
        details.append(message);
      }
      if (run.reply(row.id) !== undefined) {
        const pre = node("pre",run.reply(row.id));
        pre.lang = code;
        pre.tabIndex = 0;
        details.append(pre);
      }
      const actions = node("div","","actions");
      const task = node("a",t("Open problem →","打开原题 →"),"jump");
      task.href = pageURL("research.html#" + row.id,code);
      task.target = "_blank";
      task.rel = "noopener";
      actions.append(task);
      if (row.status === "review") {
        const button = node("button",t("Save review packet ↓","下载评审材料 ↓"),"btn");
        button.onclick = () => save(row.id + "-packet.json", JSON.stringify(run.packet(row.id)));
        actions.append(button);
      }
      details.append(actions);
      $("rows").append(details);
    }
    $("save").onclick = () => save("checks-" + code + ".json", JSON.stringify(run.summary,null,2));
    $("progress").textContent = "";
    $("replay").hidden = false;
    $("data-title").focus();
    $("replay").scrollIntoView({block:"start"});
  }

  $("pilot").onclick = async () => {
    const turn = reset();
    $("progress").textContent = t("Checking six responses…","正在复核六份作答…");
    try {
      const response = await fetch(new URL("evals/first-answers.jsonl",root), {credentials:"omit"});
      if (!response.ok) throw Error("HTTP " + response.status);
      const text = await response.text();
      if (turn === revision) show(text,"en",true);
    } catch {
      if (turn === revision) $("progress").textContent = t("Cannot load pilot. Check the connection or open the file locally.",
        "无法加载试验数据，请检查网络或选择本地文件。");
    }
  };
  file.onchange = async () => {
    const source = file.files[0], code = language.value;
    const turn = reset();
    if (!source) return;
    try {
      if (source.size > A.fileLimit) throw Error(t("Maximum file size is 3 MiB.","文件上限为 3 MiB。"));
      const text = new TextDecoder("utf-8",{fatal:true}).decode(await source.arrayBuffer());
      if (turn === revision) show(text,code,false);
    } catch (error) {
      if (turn === revision) $("progress").textContent = error.message;
    }
  };
})();
