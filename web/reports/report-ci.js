"use strict";

// The workflow and README link only use a fixed set of policies.
const ReportCI = (() => {
  const common = `name: Check classification report
on:
  pull_request:
  merge_group:
  workflow_dispatch:

permissions:
  contents: read

jobs:
  check:
    name: OpenSciLang report precision
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
        with:
          persist-credentials: false
      - uses: Ephemeral6/OpenSciLang/actions/classification-report@7b40c3779b91b1012b8cbf90343be02d7de2168b
        id: audit
        with:
          report: evaluation/report.txt
`;
  function workflow(rule, matrix = false) {
    const yaml = common + (matrix ? "          matrix: evaluation/matrix.json\n" : "");
    switch (rule) {
      case "compatible": return yaml;
      case "total": return yaml + "          max-error-span: '0'\n";
      case "unique": return yaml + "          require-unique: 'true'\n";
      default: throw new RangeError("policy");
    }
  }

  function readRule(search) {
    const values = new URLSearchParams(search).getAll("check");
    if (values.length !== 1) return null;
    const match = /^(compatible|total|unique)(-matrix)?$/.exec(values[0]);
    return match && {rule:match[1], matrix:Boolean(match[2])};
  }

  function markdown(rule, matrix, lang) {
    const zh = lang === "zh";
    const base = "https://ephemeral6.github.io/OpenSciLang/" +
      (zh ? "zh/classification-report.html?" : "classification-report.html?lang=en&");
    let label;
    switch (rule) {
      case "compatible": label = zh ? "存在相容矩阵" : "at least one compatible matrix"; break;
      case "total": label = zh ? "错误总数唯一" : "an unambiguous error count"; break;
      case "unique": label = zh ? "相容矩阵唯一" : "a unique compatible matrix"; break;
      default: throw new RangeError("policy");
    }
    if (matrix) label += zh ? "，且与导出矩阵相符" : " and agreement with the exported counts";
    return "[" + (zh ? "OpenSciLang 报告检查要求为" : "OpenSciLang report check requires ") +
      label + "](" + base + "check=" + rule + (matrix ? "-matrix" : "") + "#ci)";
  }

  // Numeric replays of the three synthetic fixtures in actions/classification-report/examples.
  const examples = [
    "#r1/9999,1.00,1.00,1.00/9999,1.00,1.00,1.00/19998,1.00/19998,1.00,1.00,1.00/19998,1.00,1.00,1.00",
    "#r1/9999,1.0000,1.0000,1.0000/9999,1.0000,1.0000,1.0000/19998,1.0000/19998,1.0000,1.0000,1.0000/19998,1.0000,1.0000,1.0000",
    "#r1/123,0.95,0.98,0.96/128,0.98,0.95,0.96/251,0.96/251,0.96,0.96,0.96/251,0.96,0.96,0.96"
  ];

  function preview(rule, result, text, issue) {
    if (issue === "edited" || issue === "link") return {status:"pending"};
    if (new TextEncoder().encode(text).length > 16384) return {status:"oversize"};
    if (!result) return {status:issue === "budget" ? "unresolved" : "invalid"};
    if (!result.count) return {status:"incompatible"};
    const errors = m => m[0][1] + m[1][0];
    const low = errors(result.best), high = errors(result.worst);
    const pass = rule === "compatible" || (rule === "total" && low === high) ||
      (rule === "unique" && result.count === 1n);
    return {status:pass ? "passed" : "failed", count:result.count, low, high};
  }
  return {workflow, examples, preview, readRule, markdown};
})();
if (typeof module !== "undefined") module.exports = ReportCI;
