// For merged records, read filenames only. One tree covers the entire page,
// including new single-file submissions that did not change the catalog.
const repo = "https://github.com/Ephemeral6/OpenSciLang";
const record = /^contributions\/([a-z0-9][a-z0-9_-]{0,79})\/([a-z0-9][a-z0-9-]{0,63}\.json)$/;
let pending;

// The issues endpoint includes PRs without their full head/base repositories.
// Read one page only, shared by all expanded Atlas rows. Never load PR files.
let recent;
const atlasID = /^[a-z]{1,67}-[0-9a-f]{12}$/;
async function recentPulls() {
  const response = await fetch("https://api.github.com/repos/Ephemeral6/OpenSciLang/issues?state=open&sort=created&direction=desc&per_page=100", {
    credentials: "omit", referrerPolicy: "no-referrer", signal: AbortSignal.timeout(7000)
  });
  if (!response.ok) return null;
  const rows = await response.json();
  if (!Array.isArray(rows)) return null;
  const matches = new Map();
  for (const row of rows) {
    if (row?.state !== "open" || !Number.isSafeInteger(row.number) || row.number < 1 ||
        row.pull_request?.html_url !== repo + "/pull/" + row.number || typeof row.title !== "string") continue;
    for (const token of row.title.split(/[^\p{L}\p{M}\p{N}_-]+/u)) {
      if (!atlasID.test(token)) continue;
      if (!matches.has(token)) matches.set(token, new Set());
      matches.get(token).add(row.number);
    }
  }
  return matches;
}

export async function showReviews(slot, id, tr) {
  if (typeof id !== "string" || !atlasID.test(id)) return;
  recent ??= recentPulls().catch(() => null);
  const matches = await recent;
  const pulls = matches?.get(id);
  if (!pulls) {
    slot.textContent = matches ? tr("No recent title match. ", "近期标题中未找到这个编号。")
      : tr("Recent PRs unavailable. ", "暂时无法读取近期 PR。");
    return;
  }
  slot.append(tr("Open PRs to review", "待复核的 PR"));
  for (const number of pulls) {
    const link = document.createElement("a");
    link.href = repo + "/pull/" + number;
    link.rel = "noopener noreferrer";
    link.target = "_blank";
    link.textContent = "#" + number + " ↗";
    slot.append(" · ", link);
  }
  slot.append(tr(". Matched by task ID in recent titles. This list can be incomplete. An open PR does not verify the claim. ",
    "。仅按近期标题中的任务编号匹配，可能遗漏。结论仍需独立复核。"));
}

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

async function liveRecords() {
  const response = await fetch("https://api.github.com/repos/Ephemeral6/OpenSciLang/git/trees/main?recursive=1", {
    credentials: "omit", referrerPolicy: "no-referrer", signal: AbortSignal.timeout(7000)
  });
  return response.ok ? indexRecords(await response.json()) : null;
}

async function loadRecords() {
  const live = await liveRecords().catch(() => null);
  if (live) return {records: live, cached: false};
  // Resolve against this module so both / and /zh/ use the same snapshot.
  const response = await fetch(new URL("../../record-index.json", import.meta.url), {
    credentials: "omit", referrerPolicy: "no-referrer"
  });
  if (!response.ok) return null;
  const paths = await response.json();
  if (!Array.isArray(paths)) return null;
  const tree = paths.filter(path => typeof path === "string").map(path => ({path, type:"blob", mode:"100644"}));
  return {records: indexRecords({tree, truncated: false}), cached: true};
}

export async function showRecords(slot, id, tr, briefCommand) {
  pending ??= loadRecords().catch(() => null);
  const index = await pending;
  const files = index?.records.get(id);
  if (!files && (!index || index.cached)) {
    // Keep the GitHub directory link during outages or anonymous rate limits.
    const command = document.createElement("code");
    command.textContent = briefCommand(id);
    slot.append(tr(" · Index unavailable. Check locally with ", " · 索引暂不可用。本地可运行 "), command);
    return;
  }
  if (!files) {
    slot.hidden = true;
    return;
  }
  slot.replaceChildren(index.cached ? tr("Saved index · ", "站内索引 · ") : tr("Submitted records · ", "已有投稿 · "));
  for (const name of [...files].sort()) {
    const link = document.createElement("a");
    link.href = repo + "/blob/main/contributions/" + id + "/" + name;
    link.target = "_blank";
    link.rel = "noopener noreferrer";
    link.textContent = name + " ↗";
    if (slot.childElementCount) slot.append(" · ");
    slot.append(link);
  }
  if (index.cached) {
    const latest = document.createElement("a");
    latest.href = repo + "/tree/main/contributions/" + id;
    latest.textContent = tr("Check for newer records ↗", "查看最新记录 ↗");
    slot.append(" · ", latest);
  }
}
