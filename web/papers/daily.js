// Fetch only on request. No paper text or links from the feed enter a task.
(function (root) {
  "use strict";
  const {source,needsEdition} =
    typeof module !== "undefined" && module.exports ? require("./paper-reference.js") : root.PaperReference;
  const endpoint = "https://huggingface.co/api/daily_papers";
  const limit = 2 * 1024 * 1024;

  function parse(data) {
    if (!Array.isArray(data) || data.length > 200) throw Error("Invalid daily papers list");
    const ids = new Set();
    for (const row of data) {
      const paper = row && Object.hasOwn(row,"paper") && row.paper;
      if (!paper || !Object.hasOwn(paper,"id")) continue;
      const id = paper.id;
      const bare = source(id);
      if (bare?.kind !== "arxiv" || id !== bare.id || !needsEdition(bare)) continue;
      // Choose the first edition explicitly. Even the pinned ID must fit the shared parser.
      const first = source(id + "v1");
      if (first) ids.add(first.id);
    }
    return [...ids];
  }

  async function load(signal) {
    const response = await root.fetch(endpoint,{
      method:"GET", credentials:"omit", redirect:"error", cache:"no-store", referrerPolicy:"no-referrer", signal
    });
    if (!response.ok || response.redirected || !response.body) {
      await response.body?.cancel().catch(() => {});
      throw Error("Daily papers unavailable");
    }
    // Fetch exposes decompressed bytes. Content-Length may refer to a much smaller wire payload.
    const reader = response.body.getReader();
    const bytes = new Uint8Array(limit);
    let size = 0;
    try {
      for (;;) {
        const {done,value} = await reader.read();
        if (done) break;
        if (size + value.byteLength > limit) {
          await reader.cancel().catch(() => {});
          throw RangeError("Daily papers exceed 2 MiB");
        }
        bytes.set(value,size);
        size += value.byteLength;
      }
    } finally {
      reader.releaseLock();
    }
    const text = new TextDecoder("utf-8",{fatal:true}).decode(bytes.subarray(0,size));
    return parse(JSON.parse(text));
  }

  // Keep the selection separate from the source-only task. The feed can change
  // between two clicks, and its order is not a representative sample.
  function selection(ids) {
    if (ids.length < 3) return null;
    return {
      source:endpoint, retrieved_utc:new Date().toISOString(),
      rule:"first three distinct bare arXiv IDs in response order, assigned v1",
      eligible_v1:ids, selected:ids.slice(0,3)
    };
  }

  const api = {parse,load,selection};
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.DailyPapers = api;
})(globalThis);
