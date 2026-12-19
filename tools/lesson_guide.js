const copy = document.getElementById("copy");
copy.hidden = false;
copy.onclick = async () => {
  const link = document.getElementById("student");
  const note = document.getElementById("note");
  const zh = document.documentElement.lang === "zh-CN";
  try {
    await navigator.clipboard.writeText(link.href);
    note.textContent = zh ? "已复制学生链接。" : "Student link copied.";
  } catch {
    note.textContent = (zh ? "请复制 " : "Copy this link ") + link.href;
  }
};
