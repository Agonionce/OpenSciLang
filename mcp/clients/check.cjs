"use strict";

// Run beside the extracted OpenSciLang MCPB files. No SDK, editor or model needed.
const {spawn} = require("node:child_process");
const {createHash} = require("node:crypto");
const fs = require("node:fs");
const path = require("node:path");
const {createInterface} = require("node:readline");
const {isDeepStrictEqual} = require("node:util");

const lang = process.argv[2] ?? "en";
const t = (en,zh) => lang === "zh" ? zh : en;
const version = "0.2.0";
const protocolVersion = "2025-11-25";
const tools = ["audit_reference","audit_source","check_submission","get_challenge","list_challenges","list_sources"];
const reference = "1109.4897v2";
const entry = "server/index.cjs";
const files = {
  [entry]: "3da4c573be98311001646379473795cfcd1cf9759600489e0ebbc4861588f0d7",
  "casebook/sources-en.jsonl": "0120d6f7cd52f6571182804e55231e7b3cf49d88479716693ded2d51ee6de5ff",
  "casebook/sources-zh.jsonl": "ab1777fb50a944981ecc0e7b912423b1fe6d81d3b7e26528c5c34e11edfb0be9"
};

function checkFiles() {
  for (const [name,expected] of Object.entries(files)) {
    const file = path.join(__dirname,name);
    let digest;
    try {
      if (fs.lstatSync(file).isFile()) digest = createHash("sha256").update(fs.readFileSync(file)).digest("hex");
    } catch {
      // Only report the public filename, never a user's local path.
    }
    if (!digest) throw Error(t("Missing or unreadable file. Extract the complete ZIP again.",
      "文件缺失或无法读取。请重新完整解压 ZIP。") + " " + name);
    if (digest !== expected) throw Error(t("SHA-256 mismatch. Use a fresh copy of the 0.2.0 kit.",
      "SHA-256 不一致。请重新获取 0.2.0 离线包。") + " " + name);
  }
}

async function verify() {
  let child;
  try {
    child = spawn(process.execPath,[path.join(__dirname,entry)],{
      cwd:__dirname, env:{}, shell:false, windowsHide:true, stdio:["pipe","pipe","ignore"]
    });
  } catch {
    throw Error(t("Could not start the local server. Check whether Node.js may launch a child process here.",
      "无法启动本地服务。请确认当前环境允许 Node.js 启动子进程。"));
  }
  const lines = createInterface({input:child.stdout,crlfDelay:Infinity});
  const responses = lines[Symbol.asyncIterator]();
  const closed = new Promise(resolve => child.once("close",resolve));
  let stage = "initialize", timeout = false;
  function stop() {
    lines.close();
    if (child.pid && !child.killed && child.exitCode === null && child.signalCode === null) child.kill("SIGKILL");
  }
  const timer = setTimeout(() => { timeout = true; stop(); },15000);
  child.on("error",stop);
  child.stdin.on("error",stop);
  lines.on("error",stop);

  function send(id,method,params) {
    child.stdin.write(JSON.stringify({jsonrpc:"2.0",id,method,params}) + "\n");
  }
  async function request(id,method,params) {
    stage = params.name || method;
    send(id,method,params);
    const msg = JSON.parse((await responses.next()).value);
    if (msg.jsonrpc !== "2.0" || msg.id !== id || "error" in msg || !msg.result) throw Error();
    return msg.result;
  }
  async function call(id,name,args) {
    const result = await request(id,"tools/call",{name,arguments:args});
    if (result.isError || !isDeepStrictEqual(result.structuredContent,JSON.parse(result.content[0].text))) throw Error();
    return result.structuredContent;
  }

  try {
    const hello = await request(1,"initialize",{protocolVersion,capabilities:{},
      clientInfo:{name:"openscilang-local-check",version}});
    if (hello.protocolVersion !== protocolVersion || hello.serverInfo.name !== "openscilang" ||
        hello.serverInfo.version !== version || !hello.capabilities.tools) throw Error();
    send(undefined,"notifications/initialized",{});
    const listed = (await request(2,"tools/list",{})).tools;
    if (!isDeepStrictEqual(listed.map(tool => tool.name).sort(),tools) ||
        !listed.every(tool => tool.annotations.readOnlyHint === true)) throw Error();
    const {challenges} = await call(3,"list_challenges",{level:3,lang});
    const ids = challenges.map(c => c.id);
    if (!isDeepStrictEqual(ids,["mixed-samples","tank-order"]) || !challenges.every(c => c.level === 3)) throw Error();
    const paper = await call(4,"audit_reference",{reference,lang});
    if (paper.id !== reference || paper.url !== "https://arxiv.org/abs/" + reference ||
        paper.needsEdition !== false || paper.input.split("\n")[0] !== paper.url) throw Error();
    stage = "stdio";
    child.stdin.end();
    if (await closed !== 0 || timeout) throw Error();
    console.log("OpenSciLang MCP " + hello.serverInfo.version + t(" OK · "," 通过 · ") +
      listed.length + t(" tools"," 个工具"));
    console.log("L3 · " + ids.join(", "));
    console.log("audit_reference · " + paper.url);
    console.log(t("Local server only. Editor connections were not tested.","仅检查了本地服务。编辑器连接需要另行验证。"));
  } catch {
    stop();
    throw Error((timeout ? t("Timed out after 15 seconds at ","等待 15 秒超时，步骤为 ") :
      t("Local MCP check failed at ","本地 MCP 检查失败，步骤为 ")) + stage +
      t(". Check that Node.js 20+ can start a local process here.","。请确认 Node.js 20 及以上版本能在此处启动本地进程。"));
  } finally {
    clearTimeout(timer);
  }
}

async function main() {
  if (process.argv.length > 3 || !["en","zh"].includes(lang)) {
    console.error("node check.cjs [en|zh]");
    process.exitCode = 2;
    return;
  }
  if (Number(process.versions.node.split(".")[0]) < 20)
    throw Error(t("Use Node.js 20 or later.","请使用 Node.js 20 或更高版本。"));
  checkFiles();
  await verify();
}
main().catch(error => {
  console.error(error.message);
  process.exitCode = 1;
});
