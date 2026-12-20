#!/usr/bin/env node
"use strict";
const {McpServer} = require("@modelcontextprotocol/server");
const {serveStdio} = require("@modelcontextprotocol/server/stdio");
const {z} = require("zod");
const {version,homepage} = require("./package.json");
const api = require("./operations.cjs");

const lang = z.enum(["en","zh"]).optional().describe("English by default. Use zh for Chinese.");
const id = z.enum(api.ids);
const definitions = [
  ["list_challenges","List public challenges",
    "List ten bilingual science tasks. Filter by level 1–5. For a first offline experiment try mixed-samples at level 3.",
    {lang,level:z.number().int().min(1).max(5).optional()},api.list],
  ["get_challenge","Get a challenge",
    "Get the exact prompt for a graded task or a structured paper review. Work independently before asking for feedback. Paper tasks require separate source access.",
    {id,lang},api.challenge],
  ["check_submission","Check a submitted answer",
    "Check a finished get_challenge attempt. Only L1 is graded end to end. L2–L4 check the certificate, never the written proof. L5 checks report format only. Preserve first answers before retries.",
    {id,lang,
      answer_json:z.string().min(1).max(65536).describe("Exact JSON text supplied as a string. No Markdown, file path or reserialization."),
      derivation:z.string().max(65536).optional().describe("Separate written derivation for L2–L4 only.")},api.check],
  ["list_sources","Find a source",
    "Browse the original 79 sources or choose readings for the website snapshot. Filter by title, year or source ID. A full DOI or arXiv identifier searches both collections exactly unless a collection is selected. For an unlisted paper use audit_reference.",
    {query:z.string().max(1024).optional(),collection:z.enum(["casebook","readings"]).optional(),
      offset:z.number().int().min(0).max(235).optional().describe("Use nextOffset for the next page.")},api.search],
  ["audit_source","Start an independent audit",
    "Get only a source citation and general audit instructions. Omit id to draw randomly. The server cannot fetch papers. Disclose missing access. These open audits are outside check_submission.",
    {lang,id:z.string().regex(/^[a-z0-9_-]{1,80}$/).optional().describe("Source ID from list_sources.")},api.audit],
  ["audit_reference","Review a paper by DOI or arXiv ID",
    "Generate a blind audit prompt for a supplied identifier, including papers outside the catalog. Preserve any arXiv version. If needsEdition is true, confirm the edition before comparing results. Checks syntax only, without fetching or verifying the paper. Return input alone for a prompt request.",
    {lang,reference:z.string().min(1).max(1024).describe("DOI, arXiv ID or doi.org / arxiv.org link.")},api.reference]
];

function create() {
  const server = new McpServer({name:"openscilang",title:"OpenSciLang",version,websiteUrl:homepage},
    {capabilities:{tools:{}}});
  for (const [name,title,description,fields,run] of definitions) {
    server.registerTool(name,{
      title,description,inputSchema:z.strictObject(fields),
      annotations:{readOnlyHint:true,destructiveHint:false,idempotentHint:name !== "audit_source",openWorldHint:false}
    }, args => {
      try {
        const result = run(args);
        return {content:[{type:"text",text:JSON.stringify(result)}], structuredContent:result};
      } catch (error) {
        return {isError:true,content:[{type:"text",text:error.message}]};
      }
    });
  }
  return server;
}

if (process.argv[2] === "--version") {
  console.log("openscilang-mcp " + version);
} else if (process.argv[2] === "--help") {
  console.log("OpenSciLang MCP · stdio\n" + definitions.map(([name,title]) => name + " · " + title).join("\n"));
} else if (process.argv.length === 2) {
  serveStdio(create);
} else {
  console.error("Usage: openscilang-mcp [--version|--help]");
  process.exitCode = 2;
}
