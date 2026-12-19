// Read filenames only. A single merged tree covers every task on this page,
// including new single-file submissions that did not change the catalog.
const repo = "https://github.com/Ephemeral6/OpenSciLang";
const record = /^contributions\/([a-z0-9][a-z0-9_-]{0,79})\/([a-z0-9][a-z0-9-]{0,63}\.json)$/;
let pending;

export function indexRecords(snapshot) {
  if (snapshot?.truncated !== false || !Array.isArray(snapshot.tree)) return null;
  const records = new Map();
  for (const item of snapshot.tree) {
    if (item?.type !== "blob" || !["100644", "100755"].includes(item.mode)) continue;
    const match = record.exec(item.path);
    if (!match) continue;
    const [, id, file] = match;
    if (!records.has(id)) records.set(id, new Set());
    records.get(id).add(file);
  }
  return records;
}

async function loadRecords() {
  const response = await fetch("https://api.github.com/repos/Ephemeral6/OpenSciLang/git/trees/main?recursive=1", {
    credentials: "omit", referrerPolicy: "no-referrer", signal: AbortSignal.timeout(7000)
  });
  return response.ok ? indexRecords(await response.json()) : null;
}

export async function showRecords(slot, id, tr) {
  pending ??= loadRecords().catch(() => null);
  const records = await pending;
  if (!records) {
    // Keep the GitHub directory link during outages or anonymous rate limits.
    const command = document.createElement("code");
    command.textContent = "python swarm.py brief " + id;
    slot.append(tr(" · Index unavailable. Check locally with ", " · 索引暂不可用。本地可运行 "), command);
    return;
  }
  const files = records.get(id);
  if (!files) {
    slot.hidden = true;
    return;
  }
  slot.replaceChildren(tr("Submitted records · ", "已有投稿 · "));
  for (const name of [...files].sort()) {
    const link = document.createElement("a");
    link.href = repo + "/blob/main/contributions/" + id + "/" + name;
    link.target = "_blank";
    link.rel = "noopener noreferrer";
    link.textContent = name + " ↗";
    if (slot.childElementCount) slot.append(" · ");
    slot.append(link);
  }
}
