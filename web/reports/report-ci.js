"use strict";

// Keep the workflow independent of report contents, paths and URL parameters.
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
      - uses: Ephemeral6/OpenSciLang/actions/classification-report@f3b43812122bd5b481d383762fc40144b683d128
        id: audit
        with:
          report: evaluation/report.txt
`;
  function workflow(rule) {
    switch (rule) {
      case "compatible": return common;
      case "total": return common + "          max-error-span: '0'\n";
      case "unique": return common + "          require-unique: 'true'\n";
      default: throw new RangeError("policy");
    }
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
  return {workflow, examples, preview};
})();
if (typeof module !== "undefined") module.exports = ReportCI;
