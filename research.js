(() => {
  "use strict";
  const {t, lang, pageURL} = window.OSL;
  const R = window.Research;
  const $ = id => document.getElementById(id);
  const make = (tag, content, cls) => {
    const node = document.createElement(tag);
    node.textContent = content;
    if (cls) node.className = cls;
    return node;
  };
  const layer = window.LayerAudit.item;
  const papers = window.LayerAudit.discovery(R.cases.filter(c => c.level === 5));
  const allTasks = [...R.cases, layer, ...papers];
  const auditDrafts = new Map();
  const standalone = c => c === layer || c.openAudit;
  const find = id => allTasks.find(c => c.id === id);
  const prompt = () => standalone(item) ? item.prompt[lang] : R.prompt(item.id,lang);
  const drafts = new Map();
  let item, incoming, readNumber = 0, timer;

  function save(name, text, type = "application/json") {
    const link = document.createElement("a");
    link.href = URL.createObjectURL(new Blob([text], {type: type + ";charset=utf-8"}));
    link.download = "osl-" + name;
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 30000);
  }
  async function copy(text) {
    try {
      await navigator.clipboard.writeText(text);
      clearTimeout(timer);
      $("notice").textContent = t("Copied", "已复制");
      timer = setTimeout(() => { $("notice").textContent = ""; }, 1800);
    } catch {
      $("selection").value = text;
      $("manual").showModal();
      $("selection").select();
    }
  }
  // Use a pinned package, never a command from a URL parameter or user input.
  const codex = $("mcp-command").textContent;
  const [command,...args] = codex.split(" -- ")[1].split(" ");
  const setup = {
    codex, claude:codex.replace("codex mcp add","claude mcp add --scope local --transport stdio"),
    json:JSON.stringify({mcpServers:{openscilang:{command,args}}},null,2)
  };
  const first = $("mcp-example").textContent;
  function showSetup() {
    const target = $("mcp-client").value;
    $("mcp-desktop").hidden = target !== "desktop";
    $("mcp-cli").hidden = target === "desktop";
    $("mcp-command").textContent = setup[target] || codex;
    $("mcp-example").textContent = $("mcp-task").value === "challenge" ? first :
      t("Use OpenSciLang’s audit_source with no id. Show the citation. If you can access the original text, choose a claim independently, test one assumption and report a control. If you cannot, state what is missing. Do not consult existing submissions.",
        "请调用 OpenSciLang 的 audit_source，语言选 zh，不指定 id。先给出来源。能查到原文时，自选关键命题、检验一条假设并给出对照。无法查阅时说明缺失材料。不要查已有投稿。");
  }
  $("mcp-client").onchange = $("mcp-task").onchange = showSetup;
  $("copy-command").onclick = () => copy($("mcp-command").textContent);
  $("copy-example").onclick = () => copy($("mcp-example").textContent);
  showSetup();
  $("copy").onclick = () => copy(prompt());
  $("save-audit").onclick = () => {
    const response = $("audit-response").value;
    if (!item.openAudit || !response.trim()) return;
    save(item.id + "-" + lang + "-response.txt", prompt() + "\n\n---\n\n" + response, "text/plain");
  };
  $("audit-response").oninput = () => {
    $("save-audit").disabled = !$("audit-response").value.trim();
  };
  $("copy-template").onclick = () => copy(R.template(item, lang));
  $("download").onclick = () => save(item.id + "-" + lang + ".txt", prompt(), "text/plain");
  $("share").onclick = () => {
    const url = pageURL("research.html#" + item.id);
    if (url.protocol === "file:") {
      const published = new URL(document.querySelector('link[rel="canonical"]').href);
      published.pathname = published.pathname.replace(/(zh\/)?research\.html$/, t("research.html", "zh/research.html"));
      if (lang === "en") published.searchParams.set("lang", "en");
      published.hash = item.id;
      return copy(published.href);
    }
    return copy(url.href);
  };

  function invalidate() {
    $("export").hidden = true;
    $("result").replaceChildren();
    delete $("result").dataset.state;
  }
  for (const node of [$("reply"), $("proof")]) node.oninput = invalidate;
  $("clear").onclick = () => {
    $("reply").value = $("proof").value = "";
    invalidate();
    $("reply").focus();
  };
  function report() {
    invalidate();
    try {
      const check = R.inspect(item.id, lang, $("reply").value, $("proof").value);
      $("result").dataset.state = check.status;
      $("result").append(make("strong", check.message));
      if (check.evidence.length) {
        const list = make("ul", "");
        for (const line of check.evidence) list.append(make("li", line));
        $("result").append(list);
      }
      $("export").hidden = check.status !== "review";
    } catch (err) {
      $("result").textContent = err.message;
    }
  }
  $("check").onclick = report;
  $("export").onclick = () => {
    try {
      const packet = R.packet(item.id, lang, $("reply").value, $("proof").value);
      save(item.id + "-packet.json", JSON.stringify(packet));
    } catch { report(); }
  };

  function mode(review) {
    $("author").setAttribute("aria-pressed", String(!review));
    $("reviewer").setAttribute("aria-pressed", String(review));
    $("respond").hidden = review;
    $("review").hidden = !review;
  }
  $("author").onclick = () => mode(false);
  $("reviewer").onclick = () => mode(true);

  const file = document.querySelector('input[name="packet"]');
  function render(next, reviewing = false) {
    if (item?.openAudit) auditDrafts.set(item.id, $("audit-response").value);
    else if (item && item !== layer) drafts.set(item.id, [$("reply").value, $("proof").value]);
    item = next;
    const {id, level} = item, paper = level === 5, starter = level === 1;
    const group = item.openAudit ? papers : allTasks.filter(c => !c.openAudit && c.level === level);
    for (const link of $("levels").children) {
      if (Number(link.dataset.level) === level) {
        link.setAttribute("aria-current", "step");
        link.href = "#" + id;
      } else link.removeAttribute("aria-current");
    }
    $("choices").replaceChildren();
    group.forEach((c, i) => {
      const link = make("a", "");
      link.append(make("b", "0" + (i+1)), make("span", c.title[lang]));
      link.href = "#" + c.id;
      if (c.id === id) link.setAttribute("aria-current", "page");
      $("choices").append(link);
    });
    if (paper) {
      const link = make("a", item.openAudit ? t("All L5 tasks →", "全部 L5 题目 →") : t("Source only →", "只给论文 →"));
      link.href = item.openAudit ? "#transit" : "#discovery";
      $("choices").append(link);
    }
    $("language").href = pageURL("research.html#" + id, lang === "zh" ? "en" : "zh");
    $("kind").textContent = "L" + level + "   /   " + [
      "", t("Finite grid", "有限网格"), t("Discrete constraints", "离散约束"),
      t("Model composition", "组合模型"), t("Universal proof", "全域证明"),
      t("Primary literature", "原始文献")][level] + "   /   " + id;
    $("case-title").textContent = item.title[lang];
    $("abstract").textContent = item.summary[lang];
    $("question").textContent = standalone(item) ?
      item.prompt[lang].split("\n\n").slice(2).join("\n\n") : item.prompt[lang];
    $("sources").replaceChildren();
    for (const source of item.sources || []) {
      const a = make("a", source.label);
      a.href = source.url;
      a.target = "_blank";
      a.rel = "noopener noreferrer";
      $("sources").append(a);
    }
    $("layer-lab").hidden = item !== layer;
    $("discovery-lab").hidden = !item.openAudit;
    $("ordinary-lab").hidden = !!standalone(item);
    $("criteria").hidden = starter || !!standalone(item);
    $("criteria").open = false;
    $("starter-practice").hidden = !starter;
    if (standalone(item)) {
      if (item.openAudit) {
        $("audit-response").value = auditDrafts.get(id) || "";
        $("audit-response").oninput();
      }
      ++readNumber;
      file.value = "";
      incoming = undefined;
      $("desk").hidden = false;
      return;
    }
    $("rubric").replaceChildren(...R.rubric(id, lang).map(d => make("li", d.question)));
    $("reply-title").textContent = paper ? t("Research report", "研究报告") :
      starter ? t("Agent reply", "Agent 作答") : t("Proof certificate", "数学证书");
    $("scope").textContent = paper ?
      t("Paste one JSON report. Use the full task for the required fields. Only an independent reader can assess the evidence.",
        "粘贴一份 JSON 报告。完整题目中附有字段要求。证据是否成立需要独立评审。") :
      starter ? t("Paste all three answers in one JSON object. The checker tests every input.", "将三题答案放进一个 JSON 对象。程序会穷举输入。") :
        t("Paste the certificate and derivation separately. The automatic check covers only the certificate.",
          "请分开粘贴 JSON 证书和文字推导。程序只核验证书。");
    $("proof-section").hidden = paper || starter;
    $("example").textContent = R.template(item, lang);
    $("syntax").open = false;
    $("check").textContent = paper ? t("Check format", "检查报告格式") :
      starter ? t("Check answers", "检查答案") : t("Check certificate", "核验证书");
    [$("reply").value, $("proof").value] = drafts.get(id) || ["", ""];
    invalidate();
    if (!reviewing) {
      ++readNumber;
      file.value = "";
      incoming = undefined;
      $("file-error").textContent = "";
      $("review-form").hidden = true;
    }
    mode(reviewing);
    $("desk").hidden = false;
  }

  function worksheet(id) {
    const sheet = window.Replication[id];
    $("replicate").hidden = !sheet;
    $("replicate").open = false;
    if (!sheet) return;
    const form = $("calculator");
    const note = make("p", sheet.note[lang], "small");
    form.replaceChildren(note);
    const inputs = [];
    const calculate = () => {
      const values = inputs.map(el => el.valueAsNumber);
      const result = values.every(Number.isFinite) && sheet.run(...values);
      $("numbers").textContent = result && Object.values(result).every(Number.isFinite) ?
        Object.entries(result).map(([name, value]) => name + " = " + Number(value.toPrecision(11))).join("\n") :
        t("Check the input domain.", "请检查输入范围。");
    };
    for (const [name, value] of Object.entries(sheet.inputs)) {
      const label = make("label", name);
      const input = document.createElement("input");
      input.type = "number";
      input.step = "any";
      input.value = value;
      input.oninput = calculate;
      inputs.push(input);
      label.append(input);
      form.append(label);
    }
    calculate();
  }

  function review(packet) {
    history.replaceState(null, "", "#" + packet.id);
    render(find(packet.id), true);
    incoming = packet;
    $("packet-label").textContent = packet.id + " / " + packet.lang.toUpperCase() + " / " + R.version;
    $("submitted").replaceChildren();
    if (packet.lang !== lang) {
      $("submitted").append(make("strong", t("Original task", "原始题目")), make("p", packet.task, "prose"));
    }
    if (item.level === 5) {
      for (const [k, v] of Object.entries(packet.answer)) {
        $("submitted").append(make("strong", k), make("p", v, "prose"));
      }
    } else {
      $("submitted").append(make("pre", JSON.stringify(packet.answer, null, 2)), make("p", packet.derivation, "prose"));
    }
    worksheet(packet.id);
    $("dimensions").replaceChildren();
    for (const {key, title, question} of R.rubric(packet.id, lang)) {
      const label = make("label", title + " · " + question);
      const select = document.createElement("select");
      select.name = key;
      select.required = true;
      select.append(new Option(t("Choose…", "选择判断…"), ""), new Option(t("Supported", "证据充分"), "supported"),
        new Option(t("Partial", "部分成立"), "partial"), new Option(t("Unsupported", "证据不足"), "unsupported"));
      label.append(select);
      const notes = document.createElement("textarea");
      notes.name = key + "Note";
      notes.rows = 2;
      notes.maxLength = 3000;
      notes.required = true;
      notes.placeholder = t("Cite evidence or give the specific gap…", "写明证据或具体缺口…");
      notes.setAttribute("aria-label", title + t(" evidence", "的依据"));
      notes.oninput = () => notes.setCustomValidity(R.hasText(notes.value) ? "" : notes.placeholder);
      $("dimensions").append(label, notes);
    }
    $("assessment").reset();
    $("review-form").hidden = false;
  }

  file.onchange = async () => {
    const turn = ++readNumber;
    const input = file.files[0];
    $("file-error").textContent = "";
    $("review-form").hidden = true;
    incoming = undefined;
    if (!input) return;
    try {
      if (input.size > R.packetLimit) throw Error(t("File exceeds 256 KiB.", "文件超过 256 KiB。"));
      const text = new TextDecoder("utf-8", {fatal:true}).decode(await input.arrayBuffer());
      if (turn === readNumber) review(R.open(text, lang));
    } catch (err) {
      if (turn === readNumber) $("file-error").textContent = err.message;
    }
  };
  $("assessment").onsubmit = event => {
    event.preventDefault();
    if (!incoming) return;
    const fields = new FormData(event.currentTarget);
    const review = R.rubric(incoming.id, lang).map(({key}) => ({
      key, finding: fields.get(key), note: fields.get(key + "Note").trim()
    }));
    const record = JSON.stringify({packet:incoming, independentCheckDeclared:true, review});
    R.readReview(record);
    save(incoming.id + "-review.json", record);
  };

  const dial = $("frequency"), constantZ = $("control");
  function drawPower() {
    const f = dial.valueAsNumber;
    const ppm = x => window.LayerAudit.power(x,constantZ.checked)*1e6;
    const y = x => 146 - 165*ppm(x);
    const data = Array.from({length:401}, (_, i) =>
      (i === 0 ? "M" : "L") + (42 + 306*i/400) + " " + y(99.5 + i/400));
    $("spectrum").setAttribute("d",data.join(""));
    $("probe").setAttribute("cx",42 + 306*(f-99.5));
    $("probe").setAttribute("cy",y(f));
    $("cycles").value = f.toFixed(3);
    $("fraction").value = ppm(f).toFixed(7) + " ppm";
  }
  dial.oninput = constantZ.onchange = drawPower;
  $("restore-layer").onclick = () => {
    dial.value = 100;
    constantZ.checked = false;
    drawPower();
  };
  [...$("predict").children].forEach((btn,i) => {
    btn.onclick = () => {
      for (const other of $("predict").children) other.setAttribute("aria-pressed",String(btn === other));
      $("finding").textContent = [
        t("Even a tiny reflection matters here.", "这里需要区分极小反射与严格为零。"),
        t("Correct. Reflection is always positive.", "正确。反射功率占比始终为正。"),
        t("There is no exact match.", "没有严格零反射的频率。")][i];
      $("layer-solution").hidden = false;
      $("restore-layer").click();
    };
  });

  function route() {
    if (location.hash === "#mcp") $("mcp").open = true;
    const next = find(location.hash.slice(1)) || find("transit");
    if (next !== item) render(next);
  }
  window.addEventListener("hashchange", route);
  route();
})();
