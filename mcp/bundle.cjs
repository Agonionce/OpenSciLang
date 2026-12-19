"use strict";

// Build from a locked install. No native code or host configuration ships.
const {buildSync} = require("esbuild");
const {outputFiles} = buildSync({
  absWorkingDir:__dirname,
  entryPoints:["server.cjs"],platform:"node",target:"node20",format:"cjs",
  bundle:true,write:false,charset:"utf8",legalComments:"inline"
});
process.stdout.write(outputFiles[0].contents);
