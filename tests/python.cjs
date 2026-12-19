"use strict";
const {spawnSync} = require("node:child_process");

const PROBE = ["-B", "-c", "import sys; print(sys.version_info[0] if sys.version_info >= (3, 11) else 0)"];
let cached;

function candidates(platform = process.platform, env = process.env) {
  const list = platform === "win32"
    ? [["python"], ["py", "-3"], ["python3"]]
    : [["python3"], ["python"]];
  const override = env && typeof env.PYTHON === "string" ? env.PYTHON.trim() : "";
  if (override) {
    return [[override], ...list.filter(item => !(item.length === 1 && item[0] === override))];
  }
  return list;
}

function resolvePython({platform = process.platform, env = process.env, spawn = spawnSync} = {}) {
  const tried = candidates(platform, env);
  for (const [command, ...prefix] of tried) {
    const probe = spawn(command, [...prefix, ...PROBE],
      {encoding: "utf8", timeout: 5000, windowsHide: true});
    if (probe && !probe.error && probe.status === 0 &&
        /^[3-9]\d*$/.test(String(probe.stdout || "").trim())) {
      return {command, args: prefix};
    }
  }
  throw new Error("No working Python 3.11+ executable found (tried: " +
    tried.map(item => item.join(" ")).join(", ") + ")");
}

function runPython(args, options) {
  if (!cached) cached = resolvePython();
  return spawnSync(cached.command, [...cached.args, ...args], options);
}

module.exports = {candidates, resolvePython, runPython};
