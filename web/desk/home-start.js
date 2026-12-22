// Use the generated casebook input only. The worked example stays on this page.
(() => {
  const { lang, t, root } = window.OSL;
  const get = id => document.getElementById(id);
  const atom = document.querySelector('link[type="application/atom+xml"]');
  const feed = get("feed-url");
  const copyFeed = get("copy-feed");
  const feedStatus = get("feed-status");
  // The visible links work on mirrors. Copy the public URL even on a local preview.
  const directory = new URL(lang === "zh" ? "zh/" : "./", root);
  feed.href = new URL("feed.xml", directory);
  get("feed-opml").href = new URL("experiments.opml", directory);
  copyFeed.hidden = false;
  copyFeed.addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(atom.href);
      feedStatus.textContent = t("Feed URL copied.", "已复制订阅地址。");
    } catch {
      feedStatus.textContent = t("Copy this URL ", "请复制地址 ") + atom.href;
    }
  });

  const cite = get("copy-citation");
  cite.hidden = false;
  cite.addEventListener("click", async () => {
    const line = get("software-release");
    try {
      await navigator.clipboard.writeText(line.textContent);
      get("citation-status").textContent = t("Citation copied.", "已复制软件引用。");
    } catch {
      window.getSelection().selectAllChildren(line);
      get("citation-status").textContent = t("Copy the selected citation above.", "请手动复制上方选中的引用。");
    }
  });

  const prompt = get("paper-" + lang).textContent;
  const link = get("paper-text");
  link.href = new URL("prompts/paper-" + lang + ".txt", root).href;
  function enable(id, text, success) {
    const button = get(id);
    const prefix = button.closest("dialog") ? "paper-dialog-" : "paper-";
    const fallback = get(prefix + "fallback");
    const note = get(prefix + "note");
    button.hidden = false;
    button.addEventListener("click", async () => {
      fallback.hidden = true;
      try {
        await navigator.clipboard.writeText(text);
        note.textContent = success;
      } catch {
        note.textContent = t("Copy the selected text below.", "请手动复制下方已选中的内容。");
        fallback.value = text;
        fallback.hidden = false;
        fallback.focus();
        fallback.select();
      }
    });
  }

  for (const id of ["copy-paper", "copy-paper-dialog"]) {
    enable(id, prompt, t("Task copied. Paste it into a fresh chat with an agent that can read the paper.",
      "已复制题面。请新开对话，粘贴给能访问论文的 Agent。"));
  }
  if (link.protocol === "https:" || link.protocol === "http:") {
    enable("share-paper", window.OSL.pageURL("paper.html#p/10.3390%2Faxioms12040348").href, t("Link copied. The recipient can try the paper without seeing a solution.",
      "已复制挑战链接。收件人可先独立作答，随后再查看对照。"));
  }
})();
