"use strict";

// Only a known client ID or source may enter a copied shell command.
const SkillSetup = (() => {
  const clients = new Map([
    ["codex", "Codex"], ["claude-code", "Claude Code"], ["github-copilot", "GitHub Copilot"],
    ["cursor", "Cursor"], ["gemini-cli", "Gemini CLI"], ["opencode", "OpenCode"]
  ]);
  const tasks = new Set(["report", "figure9", "digits", "diffusion", "paper", "draw"]);
  const clientID = id => clients.has(id) ? id : "codex";
  // Prepare options before lang.js restores the project selection after a language switch.
  if (typeof document !== "undefined") for (const select of document.querySelectorAll("[data-skill-client]")) {
    const id = select.value;
    select.replaceChildren(...Array.from(clients, ([key, name]) => new Option(name, key)));
    select.value = clientID(id);
  }
  function command(id, source) {
    const from = source === "repo" ? "Ephemeral6/OpenSciLang" : "https://ephemeral6.github.io/OpenSciLang";
    return "npx skills add " + from + " --skill openscilang --agent " + clientID(id);
  }
  function verify(id) {
    const folder = id === "claude-code" ? ".claude" : ".agents";
    return "python -I " + folder + "/skills/openscilang/scripts/lab.py reconstruct --demo --json";
  }
  function setupPath(id, source, task) {
    const query = new URLSearchParams({task:tasks.has(task) ? task : "report", agent:clientID(id)});
    if (source === "repo") query.set("install", "repo");
    return "research.html?" + query + "#skill";
  }
  return {clientID, command, verify, setupPath};
})();
if (typeof module !== "undefined") module.exports = SkillSetup;
