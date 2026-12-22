"use strict";
const fs = require("node:fs");
const path = require("node:path");
const {parse, solve, encode, compareMatrix} = require("../../web/reports/report-core.js");

const limit = 16 * 1024;
const input = key => (process.env["INPUT_" + key.toUpperCase()] || "").trim();
function flag(key) {
  const value = input(key);
  if (!["", "true", "false"].includes(value)) throw new Error("flag");
  return value === "true";
}

// Accept a regular file in this checkout. Do not follow links out of a PR.
function readInput(root, file) {
  if (!root || !file || path.isAbsolute(file) || path.win32.isAbsolute(file) ||
      /[\x00-\x1f:]/.test(file) || /[\\/]$/.test(file)) throw new Error("path");
  const parts = file.split(/[\\/]/);
  if (parts.includes("..")) throw new Error("path");
  const workspace = fs.realpathSync(root);
  let target = workspace;
  for (const part of parts) {
    target = path.join(target, part);
    if (fs.lstatSync(target).isSymbolicLink()) throw new Error("link");
  }
  const actual = fs.realpathSync(target);
  const rel = path.relative(workspace, actual);
  if (path.isAbsolute(rel) || rel.split(path.sep)[0] === "..") throw new Error("path");
  const stat = fs.statSync(actual);
  if (!stat.isFile() || stat.size > limit) throw new Error("file");
  const fd = fs.openSync(actual, "r");
  try {
    const bytes = Buffer.alloc(limit + 1);
    let used = 0;
    while (used <= limit) {
      const n = fs.readSync(fd, bytes, used, bytes.length - used, null);
      if (!n) break;
      used += n;
    }
    if (used > limit) throw new Error("size");
    return new TextDecoder("utf-8", {fatal:true}).decode(bytes.subarray(0, used));
  } finally { fs.closeSync(fd); }
}

function evaluate() {
  const matrix = input("matrix");
  const out = {status:"invalid", policy:"not-evaluated", count:"",
               "matrix-status":matrix ? "not-evaluated" : "not-requested", conflicts:"",
               "min-errors":"", "max-errors":"", "error-span":"", "replay-url":""};
  const result = (code, detail) => ({out, code, detail});
  let maxSpan, unique, replay;
  try {
    maxSpan = input("max-error-span");
    if (maxSpan && (!/^(0|[1-9][0-9]{0,9})$/.test(maxSpan) || Number(maxSpan) > 2000000000))
      throw new Error("limit");
    unique = flag("require-unique");
    replay = flag("include-replay");
  } catch {
    return result(2, "Use true or false for flags and an integer from 0 to 2000000000 for max-error-span.");
  }

  let text, report;
  try {
    text = readInput(process.env.GITHUB_WORKSPACE, input("report"));
  } catch {
    return result(2, "Check the workspace-relative report path, UTF-8 encoding and 16 KiB file limit. Links are unsupported.");
  }
  try {
    report = parse(text);
  } catch {
    return result(2, "Expected a binary classification report with two classes, decimal scores and positive integer supports.");
  }
  if (matrix) {
    try {
      const conflicts = compareMatrix(report, readInput(process.env.GITHUB_WORKSPACE, matrix));
      out["matrix-status"] = conflicts.length ? "mismatch" : "matched";
      out.conflicts = conflicts.map(c => c.field).join(",");
    } catch {
      out["matrix-status"] = "invalid";
      return result(2, "Check the matrix path and format. Supply a 2x2 JSON array of nonnegative integer counts in a UTF-8 file up to 16 KiB.");
    }
  }
  if (replay) out["replay-url"] = "https://ephemeral6.github.io/OpenSciLang/classification-report.html?lang=en" + encode(report);
  let solved;
  try {
    solved = solve(report);
  } catch (e) {
    if (!(e instanceof RangeError && e.message === "budget")) throw e;
    out.status = "unresolved";
    return result(3, "Search limit reached. Compatibility is unknown. Regenerate the report at higher precision if possible.");
  }
  out.count = solved.count.toString();
  if (solved.count === 0n) {
    out.status = "incompatible";
    return result(1, "No integer table fits these scores. Check transcription, averaging, weights and rounding assumptions.");
  }
  const errors = table => table[0][1] + table[1][0];
  const low = errors(solved.best), high = errors(solved.worst);
  out.status = "compatible";
  out["min-errors"] = String(low);
  out["max-errors"] = String(high);
  out["error-span"] = String(high - low);

  const gaps = [];
  if (maxSpan && high - low > Number(maxSpan)) gaps.push("Error span exceeds " + maxSpan + ".");
  if (unique && solved.count !== 1n) gaps.push("More than one matrix fits.");
  if (gaps.length || out.conflicts) {
    out.policy = "failed";
    if (gaps.length) gaps.push("Generate the report again with more digits or publish the counts.");
    if (out.conflicts) gaps.push("Matrix disagrees on " + out.conflicts + ". Check class order and the evaluation run.");
    return result(1, gaps.join(" "));
  }
  out.policy = "passed";
  if (solved.count === 1n) return result(0, "Exactly one matrix fits the displayed scores.");
  if (low === high) return result(0, "The total error count is fixed. The way errors split between classes is ambiguous.");
  return result(0, "The report admits different error counts. Increase digits to narrow the range.");
}

function run() {
  const {out, code, detail} = evaluate();
  const summary = ["### OpenSciLang · Binary classification report", "",
    "**" + out.status + "** · Policy " + out.policy, ""];
  if (out["matrix-status"] !== "not-requested")
    summary.push("Supplied matrix · " + out["matrix-status"] +
      (out.conflicts ? " (" + out.conflicts + ")" : ""), "");
  if (out.status === "compatible") summary.push(
    "| Possible matrices | Minimum errors | Maximum errors | Error span |",
    "| ---: | ---: | ---: | ---: |",
    "| " + [out.count, out["min-errors"], out["max-errors"], out["error-span"]].join(" | ") + " |", "");
  summary.push(detail, "", "Assumes one unweighted binary test set. Either rounding midpoint is allowed.");
  if (out["replay-url"]) summary.push("", "[Replay the numbers](" + out["replay-url"] + ")");
  // All output values are constants or normalized numbers, never labels or paths.
  const lines = Object.entries(out).map(([k,v]) => k + "=" + v + "\n").join("");
  fs.appendFileSync(process.env.GITHUB_OUTPUT, lines, "utf8");
  if (process.env.GITHUB_STEP_SUMMARY)
    fs.appendFileSync(process.env.GITHUB_STEP_SUMMARY, summary.join("\n") + "\n", "utf8");
  console.log(out.status + " · " + detail);
  process.exitCode = code;
}

if (require.main === module) {
  try { run(); } catch {
    console.error("OpenSciLang could not complete the action or write runner outputs.");
    process.exitCode = 2;
  }
}
