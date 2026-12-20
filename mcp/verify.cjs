"use strict";
// Use the checkout, an unpacked entry point or the documented Docker configuration.
const {Client} = require("@modelcontextprotocol/client");
const {StdioClientTransport} = require("@modelcontextprotocol/client/stdio");
const assert = require("node:assert/strict");
const path = require("node:path");
const os = require("node:os");
const manifest = require("./manifest.json");
const api = require("./operations.cjs");

async function verify() {
  const client = new Client({name:"openscilang-check",version:manifest.version});
  const entry = process.argv[2] ? path.resolve(process.argv[2]) : path.join(__dirname,"server.cjs");
  const server = process.argv[2] === "--docker"
    ? require("./clients/docker.json").mcpServers.openscilang
    : {command:process.execPath,args:[entry]};
  const transport = new StdioClientTransport({...server,cwd:os.tmpdir()});
  try {
    await client.connect(transport);
    assert.equal(client.getServerVersion().version,manifest.version);
    const {tools} = await client.listTools();
    assert.deepEqual(tools.map(t=>t.name).sort(),manifest.tools.map(t=>t.name).sort());
    for (const tool of tools) {
      assert.equal(tool.annotations.readOnlyHint,true);
      assert.equal(tool.inputSchema.additionalProperties,false);
    }
    async function call(name,args={},failure=false) {
      const result = await client.callTool({name,arguments:args});
      assert.equal(Boolean(result.isError),failure,result.content[0].text);
      if (failure) return;
      assert.deepEqual(result.structuredContent,JSON.parse(result.content[0].text));
      return result.structuredContent;
    }
    for (const lang of ["en","zh"]) {
      const {challenges} = await call("list_challenges",{lang});
      assert.equal(challenges.length,10);
      for (const {id} of challenges) {
        assert.deepEqual(await call("get_challenge",{id,lang}),api.challenge({id,lang}));
      }
      let offset = 0;
      const seen = new Set();
      do {
        const page = await call("list_sources",{offset});
        assert.deepEqual(page,api.search({offset}));
        for (const {id} of page.sources) {
          assert.ok(!seen.has(id));
          seen.add(id);
          assert.deepEqual(await call("audit_source",{id,lang}),api.audit({id,lang}));
        }
        offset = page.nextOffset;
      } while (offset!==null);
      assert.equal(seen.size,79);
      const reading = await call("list_sources",{query:"1109.4897v2"});
      assert.equal(reading.total,1);
      const paper = await call("audit_reference",{lang,reference:"https://arxiv.org/pdf/1109.4897v2.pdf"});
      assert.equal(paper.url,"https://arxiv.org/abs/1109.4897v2");
      assert.equal(paper.needsEdition,false);
      assert.equal((await call("audit_source",{id:reading.sources[0].id,lang})).input,paper.input);
      assert.equal((await call("list_sources",{collection:"readings"})).total,235);
      const own = {lang,reference:"10.3847/1538-3881/ac8dee"};
      assert.deepEqual(await call("audit_reference",own),api.reference(own));
    }
    const answer_json = '{"x024":[0],"velocity":[1,66],"threshold":null}';
    assert.equal((await call("check_submission",{id:"starter",answer_json})).status,"correct");
    await call("check_submission",{id:"starter",answer_json:JSON.parse(answer_json)},true);
    await call("check_submission",{id:"starter",answer_json:answer_json.replace("{",'{"x024":[1],')},true);
    await call("get_challenge",{id:"unknown"},true);
    await call("list_challenges",{lang:"es"},true);
    await call("audit_source",{id:"../file"},true);
    await call("list_sources",{file:"input.json"},true);
    await call("audit_reference",{reference:"../file"},true);
    await call("audit_reference",{reference:"1109.4897v2",path:"input.json"},true);
    console.log("MCP stdio OK · 6 tools · 10 tasks, 79 original sources, 235 readings and custom references");
  } finally { await client.close(); }
}
verify().catch(error=>{console.error(error);process.exitCode=1;});
