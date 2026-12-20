"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const {createHash} = require("node:crypto");
const {config} = require("../web/research/mcp-setup.js");
const root = path.join(__dirname,"..");
const folder = "plugins/openscilang/";
const text = file => fs.readFileSync(path.join(root,file),"utf8").replaceAll("\r\n","\n");
const json = file => JSON.parse(text(file));

test("both catalogs describe one opt-in package with the same local server", () => {
  const cx = json(".agents/plugins/marketplace.json");
  const cc = json(".claude-plugin/marketplace.json");
  const plugin = json(folder+"plugin.json");
  const claude = json(folder+".claude-plugin/plugin.json");
  for (const catalog of [cx,cc]) {
    assert.equal(catalog.name,"ephemeral6");
    assert.deepEqual(catalog.plugins.map(row=>row.name),["openscilang"]);
  }
  assert.deepEqual(cx.plugins[0].source,{source:"local",path:"./plugins/openscilang"});
  assert.equal(cc.plugins[0].source,cx.plugins[0].source.path);
  assert.equal(cx.plugins[0].policy.installation,"AVAILABLE");
  assert.match(plugin.version,/^\d+\.\d+\.\d+$/);
  for (const key of ["name","version","license","description","author","repository","homepage","keywords"])
    assert.deepEqual(plugin[key],claude[key]);
  assert.equal(plugin.name,"openscilang");
  assert.equal(plugin.$schema,"https://agent-plugins.org/schemas/1.0.0/plugin.schema.json");
  const portable = json(folder+"mcp.json");
  assert.equal(portable.$schema,"https://agent-plugins.org/schemas/1.0.0/mcp.schema.json");
  assert.deepEqual(portable.mcpServers,{openscilang:{
    type:"stdio",command:"node",args:["${PLUGIN_ROOT}/server/index.cjs"]
  }});
  assert.deepEqual(claude.mcpServers,{openscilang:{
    command:"node",args:["${CLAUDE_PLUGIN_ROOT}/server/index.cjs"]
  }});
  assert.equal(text(folder+"assets/icon.svg"),text("art/mark.svg"));
  const ui = plugin.extensions["com.openai"].interface;
  assert.equal(ui.logo,"./assets/icon.svg");
  assert.equal(ui.composerIcon,ui.logo);
  for (const m of [claude,plugin,plugin.extensions["com.openai"]]) assert.ok(!m.hooks);
});

test("packaged MCP bytes, inputs and licenses are pinned without executing the bundle", () => {
  const digest = createHash("sha256").update(fs.readFileSync(path.join(root,folder,"server/index.cjs"))).digest("hex");
  assert.equal(digest,"3da4c573be98311001646379473795cfcd1cf9759600489e0ebbc4861588f0d7");
  for (const lang of ["en","zh"]) {
    const file = "casebook/sources-"+lang+".jsonl";
    assert.equal(text(folder+file),text(file));
  }
  assert.equal(text(folder+"LICENSE"),text("LICENSE"));
  const licenses = fs.readdirSync(path.join(root,folder,"licenses"));
  assert.deepEqual(licenses.sort(),["@modelcontextprotocol-core-2.6.0.txt",
    "@modelcontextprotocol-server-2.6.0.txt","@opentelemetry-api-1.9.1.txt","zod-4.6.7.txt"]);
  for (const name of licenses) assert.ok(text(folder+"licenses/"+name).length>1000);
  for (const [name,tools] of [["paper-referee",["list_sources","audit_source","audit_reference"]],
    ["science-challenge",["list_challenges","get_challenge","check_submission"]]]) {
    const skill = text(folder+"skills/"+name+"/SKILL.md");
    assert.ok(skill.startsWith("---\nname: "+name+"\n"));
    assert.ok(skill.includes('  internal: "true"'));
    for (const tool of tools) assert.ok(skill.includes(tool));
  }
});

test("paper-referee ships all handout editions verbatim, outside the MCP casebook", () => {
  const skill = folder + "skills/paper-referee/";
  const index = text(skill + "SKILL.md");
  const {readList} = require("../web/papers/paper-source.js");
  const {items} = readList("#practice");
  assert.equal(items.length,9);
  const files = [];
  for (const [i,paper] of items.entries()) {
    const id = String(i+1).padStart(2,"0");
    const row = index.split("\n").find(line => line.startsWith("| " + id + " |"));
    assert.ok(row?.includes("| " + paper.id + " |"),id);
    for (const lang of ["en","zh"]) {
      const name = id + "-" + lang + ".txt";
      files.push(name);
      assert.ok(row.includes("](references/"+name+")"));
      const prompt = fs.readFileSync(path.join(root,skill,"references",name));
      assert.ok(prompt.equals(fs.readFileSync(path.join(root,"prompts/discovery",name))),name);
    }
  }
  assert.deepEqual(fs.readdirSync(path.join(root,skill,"references")).sort(),files.sort());
  for (const prefix of ["","zh/"]) {
    const html = text(prefix+"paper-audits.html");
    for (const id of ["plugin-task","plugin-request","copy-plugin","plugin-status"]) {
      assert.ok(html.includes('id="'+id+'"'));
    }
    for (const client of ["codex-plugin","claude-plugin"]) {
      assert.ok(html.includes('./research.html?client='+client+'&amp;example=probe#mcp'));
    }
  }
});

test("both localized installers show the exact CLI commands and keep editor modes separate", () => {
  const commands = {
    "codex-plugin":"codex plugin marketplace add Ephemeral6/OpenSciLang\ncodex plugin add openscilang@ephemeral6",
    "claude-plugin":"claude plugin install openscilang --marketplace Ephemeral6/OpenSciLang"
  };
  for (const [key,cmd] of Object.entries(commands)) {
    assert.deepEqual(config(key),{plugin:true,text:cmd});
    for (const file of ["README.md","README.zh-CN.md","plugins/README.md"]) {
      assert.ok(text(file).includes(cmd));
      assert.ok(text(file).includes("client="+key+"&example="));
    }
    for (const prefix of ["","zh/"]) {
      const html = text(prefix+"research.html");
      assert.ok(html.includes('value="'+key+'"'));
      for (const id of ["native-guide","native-skills","mcp-fetch"]) assert.ok(html.includes('id="'+id+'"'));
    }
  }
  assert.equal(config("codex-plugin; echo bad").plugin,undefined);
  assert.equal(config("claude").plugin,undefined);
});

test("the ZIP installer uses only the published local directory and leaves other clients alone", () => {
  const version = json(folder+"plugin.json").version;
  const name = "openscilang-plugin-"+version;
  const download = "https://github.com/Ephemeral6/OpenSciLang/releases/download/plugin-"+version+"/"+name+".zip";
  const commands = {
    "codex-plugin":"codex plugin marketplace add ./"+name+"\ncodex plugin add openscilang@ephemeral6",
    "claude-plugin":"claude plugin install openscilang --marketplace ./"+name
  };
  for (const [client,command] of Object.entries(commands)) {
    const git = config(client);
    assert.equal(config(client,"zip").text,command);
    assert.ok(text("plugins/README.md").includes(command));
    assert.ok(text("plugins/README.md").includes("client="+client+"&source=zip&example=probe"));
    assert.deepEqual(config(client),git);
    for (const source of ["zip; echo x","../other","https://example.org",["zip"]])
      assert.deepEqual(config(client,source),git);
  }
  for (const client of ["codex","claude","desktop","copilot","vscode","cursor","json","unknown"])
    assert.deepEqual(config(client,"zip"),config(client));
  for (const file of ["research.html","zh/research.html","plugins/README.md","README.md","README.zh-CN.md"]) {
    const doc = text(file);
    assert.ok(doc.includes(download),file);
    if (file.endsWith(".html")) {
      assert.ok(doc.includes('href="'+download+'.sha256"'));
      assert.ok(doc.includes('value="zip"') && doc.split('value="zip"')[1].split("</option>")[0].includes(version));
      assert.ok(doc.includes('id="native-zip" hidden'));
      assert.ok(doc.includes('id="native-source"'));
    }
  }
});
