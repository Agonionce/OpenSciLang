// Use the generated casebook input only. The worked example stays on this page.
(() => {
  const { lang, t, root } = window.OSL;
  const get = id => document.getElementById(id);
  const prompt = get("paper-" + lang).textContent;
  const link = get("paper-text");
  link.href = new URL("prompts/paper-" + lang + ".txt", root).href;
  const fallback = get("paper-fallback");
  const note = get("paper-note");

  function enable(id, text, success) {
    const button = get(id);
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

  enable("copy-paper", prompt, t("Task copied. Paste it into a fresh chat with an agent that can read the paper.",
    "已复制题面。请新开对话，粘贴给能访问论文的 Agent。"));
  if (link.protocol === "https:" || link.protocol === "http:") {
    enable("share-paper", link.href, t("Link copied. It opens the task without the worked example.",
      "已复制链接。打开后只显示题面，不含示例和答案。"));
  }
})();
