"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");
const {spawnSync} = require("node:child_process");
const {config, preset} = require("../web/research/mcp-setup.js");
const api = require("../mcp/operations.cjs");
const read = p => fs.readFileSync(path.join(__dirname,"..",p),"utf8");
const version = JSON.parse(read("mcp/package.json")).version;
const release = "https://github.com/Ephemeral6/OpenSciLang/releases/download/mcp-" + version;
const command = "npx";
const args = ["-y","--ignore-scripts","--package=" + release + "/openscilang-mcp-" + version + ".tgz","openscilang-mcp"];
const editors = {vscode:".vscode/mcp.json",cursor:".cursor/mcp.json",copilot:".mcp.json"};

test("each setup format names the same pinned local server", () => {
  const cli = [command, ...args].join(" ");
  assert.equal(config("codex").text,"codex mcp add openscilang -- " + cli);
  assert.equal(config("claude").text,"claude mcp add --scope local --transport stdio openscilang -- " + cli);
  assert.deepEqual(JSON.parse(config("json").text),{mcpServers:{openscilang:{command,args}}});
  for (const [client,file] of Object.entries(editors)) {
    const setup = config(client);
    const entry = client === "cursor" ? {command,args} : {type:"stdio",command,args};
    assert.equal(setup.path,file);
    assert.deepEqual(JSON.parse(setup.text),{[client === "vscode"?"servers":"mcpServers"]:{openscilang:entry}});
    assert.deepEqual(JSON.parse(read("mcp/clients/"+client+".json")),JSON.parse(setup.text));
    assert.ok(read("mcp/README.md").includes("clients/"+client+".json"));
  }
});

test("Docker setup builds a pinned commit and reuses the exact restricted stdio client tested in CI", () => {
  const setup = config("docker");
  const flags = ["run","--rm","-i","--pull=never","--network=none","--read-only",
    "--cap-drop=ALL","--security-opt=no-new-privileges=true","openscilang-mcp:" + version];
  assert.deepEqual(JSON.parse(setup.text),{mcpServers:{openscilang:{command:"docker",args:flags}}});
  assert.deepEqual(JSON.parse(read("mcp/clients/docker.json")),JSON.parse(setup.text));
  const prefix = "docker build --network=none -t openscilang-mcp:" + version + " https://github.com/Ephemeral6/OpenSciLang.git#";
  assert.ok(setup.build.startsWith(prefix));
  const revision = setup.build.slice(prefix.length);
  assert.match(revision,/^[a-f0-9]{40}$/);
  assert.ok(read(".github/workflows/mcp-container.yml").includes(setup.build));
  assert.equal(read("mcp/README.md").split(setup.build).length,3);
  for (const dir of ["","zh/"]) {
    const html = read(dir+"research.html");
    assert.ok(html.includes('value="docker"') && html.includes('/blob/'+revision+'/Dockerfile'));
  }
  assert.equal(setup.url,undefined);
  assert.deepEqual(config("docker","zip"),setup);
});

test("editor URLs carry just the server, with a fixed handler and no automatically supplied arguments", () => {
  const vs = config("vscode").url;
  assert.ok(vs.startsWith("vscode:mcp/install?"));
  assert.deepEqual(JSON.parse(decodeURIComponent(vs.split("?")[1])),{name:"openscilang",type:"stdio",command,args});
  const cursor = new URL(config("cursor").url);
  assert.equal(cursor.protocol,"cursor:");
  assert.equal(cursor.host,"anysphere.cursor-deeplink");
  assert.equal(cursor.pathname,"/mcp/install");
  assert.deepEqual([...cursor.searchParams.keys()],["name","config"]);
  assert.equal(cursor.searchParams.get("name"),"openscilang");
  assert.deepEqual(JSON.parse(Buffer.from(cursor.searchParams.get("config"),"base64").toString()),{command,args});
  for (const unknown of ["__proto__","constructor","toString","vscode?command=other",[],null]) {
    assert.equal(preset(unknown),"codex");
    assert.deepEqual(config(unknown),config("codex"));
  }
  for (const client of ["copilot","codex","claude","desktop","json"]) assert.equal(config(client).url, undefined);
});

test("local helper prints configuration with absolute paths and leaves existing files untouched", t => {
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(),"osl editor 测试 "));
  t.after(() => fs.rmSync(tmp,{recursive:true,force:true}));
  const setup = path.join(tmp,"setup.cjs");
  const call = arg => spawnSync(process.execPath,[setup,arg],{cwd:os.tmpdir(),encoding:"utf8"});
  fs.copyFileSync(path.join(__dirname,"../mcp/clients/setup.cjs"),setup);
  assert.notEqual(call("cursor").status,0);
  for (const name of ["server/index.cjs","casebook/sources-en.jsonl","casebook/sources-zh.jsonl",...Object.values(editors)]) {
    const file = path.join(tmp,name);
    fs.mkdirSync(path.dirname(file),{recursive:true});
    fs.writeFileSync(file,"unchanged");
  }
  for (const [client,file] of Object.entries(editors)) {
    const result = call(client);
    assert.equal(result.status,0,result.stderr);
    const expected = JSON.parse(config(client).text);
    const server = (expected.servers || expected.mcpServers).openscilang;
    server.command = process.execPath;
    server.args = [path.join(fs.realpathSync(tmp),"server/index.cjs")];
    assert.deepEqual(JSON.parse(result.stdout),expected);
    assert.equal(fs.readFileSync(path.join(tmp,file),"utf8"),"unchanged");
  }
  assert.equal(call("unknown").status,2);
});

test("setup, live probe and proof task are present in both languages", () => {
  for (const [lang,prefix,doc] of [["en","","README.md"],["zh","zh/","README.zh-CN.md"]]) {
    const html = read(prefix+"research.html");
    assert.ok(html.includes("web/research/mcp-setup.js") && html.indexOf("web/research/mcp-setup.js")<html.indexOf('src="'+(prefix?"../":"./")+'web/research/research.js"'));
    assert.ok(html.includes('id="mcp-command">'+config("codex").text+"</pre>"));
    assert.ok(html.includes(release+"/openscilang-editors-"+version+".zip"));
    assert.ok(html.includes('id="open-editor" hidden></a>'));
    for (const id of [...Object.keys(editors),"probe","proof"]) assert.ok(html.includes('value="'+id+'"'));
    for (const code of ["copilot","cursor"])
      assert.ok(read(doc).includes("client="+code+"&example=probe#mcp"));
    assert.deepEqual(api.list({lang,level:3}).challenges.map(c=>c.id),["mixed-samples","tank-order"]);
    assert.match(api.challenge({lang,id:"entropy-flux"}).input,/L4/);
  }
});
