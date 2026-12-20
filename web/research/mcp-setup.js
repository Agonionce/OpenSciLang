"use strict";

// Launch data is fixed to the release and the reviewed Docker build. Links can choose a
// preset but never supply arbitrary commands, package URLs or arguments.
const MCPSetup = (() => {
  const name = "openscilang";
  const command = "npx";
  const args = ["-y", "--ignore-scripts",
    "--package=https://github.com/Ephemeral6/OpenSciLang/releases/download/mcp-0.2.0/openscilang-mcp-0.2.0.tgz",
    "openscilang-mcp"];
  const cli = [command, ...args].join(" ");
  const local = {command, args};
  const stdio = {type:"stdio", ...local};
  const json = (key, server) => JSON.stringify({[key]:{[name]:server}}, null, 2);
  const modes = {
    "codex-plugin": {plugin:true, text:"codex plugin marketplace add Ephemeral6/OpenSciLang\ncodex plugin add openscilang@ephemeral6"},
    "claude-plugin": {plugin:true, text:"claude plugin install openscilang --marketplace Ephemeral6/OpenSciLang"},
    codex: {text:"codex mcp add openscilang -- " + cli},
    claude: {text:"claude mcp add --scope local --transport stdio openscilang -- " + cli},
    desktop: {},
    copilot: {path:".mcp.json", text:json("mcpServers", stdio)},
    vscode: {path:".vscode/mcp.json", text:json("servers", stdio),
      url:"vscode:mcp/install?" + encodeURIComponent(JSON.stringify({name, ...stdio}))},
    cursor: {path:".cursor/mcp.json", text:json("mcpServers", local),
      url:"cursor://anysphere.cursor-deeplink/mcp/install?name=" + name +
        "&config=" + encodeURIComponent(btoa(JSON.stringify(local)))},
    docker: {
      build:"docker build --network=none -t openscilang-mcp:0.2.0 https://github.com/Ephemeral6/OpenSciLang.git#a6180d67e61d2a2a0526ba3ed90681bdb627842a",
      text:json("mcpServers", {command:"docker", args:["run","--rm","-i","--pull=never",
        "--network=none","--read-only","--cap-drop=ALL","--security-opt=no-new-privileges=true",
        "openscilang-mcp:0.2.0"]})
    },
    json: {text:json("mcpServers", local)}
  };
  function preset(client) {
    return typeof client === "string" && Object.hasOwn(modes, client) ? client : "codex";
  }
  function config(client, source) {
    const setup = {...modes[preset(client)]};
    if (setup.plugin && source === "zip") {
      setup.text = setup.text.replace("Ephemeral6/OpenSciLang", "./openscilang-plugin-0.3.0");
    }
    return setup;
  }
  function setupPath(client, source, example, check) {
    const target = preset(client);
    const task = ["challenge","probe","proof","reference","paper"].includes(example) ? example : "challenge";
    const fields = new URLSearchParams({client:target, example:task});
    if (modes[target].plugin && source === "zip") fields.set("source","zip");
    if (check === true) fields.set("check","local");
    return "research.html?" + fields + "#mcp";
  }
  return {preset,config,setupPath};
})();
if (typeof module !== "undefined") module.exports = MCPSetup;
