"use strict";
const assert = require("node:assert/strict");
const test = require("node:test");
const {candidates, resolvePython, runPython} = require("./python.cjs");

test("platform candidate ordering preserves Windows python preference and Linux python3", () => {
  assert.deepEqual(candidates("linux", {}), [["python3"], ["python"]]);
  assert.deepEqual(candidates("darwin", {}), [["python3"], ["python"]]);
  assert.deepEqual(candidates("win32", {}), [["python"], ["py", "-3"], ["python3"]]);
  assert.deepEqual(candidates("linux", {PYTHON: " /opt/py312/bin/python "}),
    [["/opt/py312/bin/python"], ["python3"], ["python"]]);
  assert.deepEqual(candidates("linux", {PYTHON: "python3"}), [["python3"], ["python"]]);
  assert.deepEqual(candidates("linux", {PYTHON: "python"}), [["python"], ["python3"]]);
  assert.deepEqual(candidates("win32", {PYTHON: "python3"}), [["python3"], ["python"], ["py", "-3"]]);
  assert.deepEqual(candidates("win32", {PYTHON: "   "}), [["python"], ["py", "-3"], ["python3"]]);
});

test("resolvePython falls back across ENOENT, Windows Store stubs and Python 2", () => {
  const seen = [];
  const winStub = resolvePython({
    platform: "win32",
    env: {},
    spawn(command, args) {
      seen.push([command, args[0]]);
      if (command === "python") {
        // Simulate a Windows Store App Execution Alias stub exiting 9009 with no stdout.
        return {status: 9009, stdout: "", stderr: "Python was not found"};
      }
      if (command === "py" && args[0] === "-3") {
        return {status: 0, stdout: "3\r\n", stderr: ""};
      }
      return {error: Object.assign(new Error("ENOENT"), {code: "ENOENT"}), status: null};
    },
  });
  assert.deepEqual(winStub, {command: "py", args: ["-3"]});
  assert.deepEqual(seen, [["python", "-B"], ["py", "-3"]]);

  const linuxFallback = resolvePython({
    platform: "linux",
    env: {PYTHON: "broken-python"},
    spawn(command) {
      if (command === "broken-python") {
        return {error: Object.assign(new Error("ENOENT"), {code: "ENOENT"}), status: null};
      }
      if (command === "python3") {
        return {status: 0, stdout: "2\n", stderr: ""};
      }
      if (command === "python") {
        return {status: 0, stdout: "3\n", stderr: ""};
      }
      return {status: 1, stdout: ""};
    },
  });
  assert.deepEqual(linuxFallback, {command: "python", args: []});
});

test("a Python below the project minimum does not mask a supported candidate", () => {
  const chosen = resolvePython({
    platform: "linux", env: {},
    spawn(command, args) {
      assert.ok(args.at(-1).includes("sys.version_info >= (3, 11)"));
      return {status: 0, stdout: command === "python3" ? "0" : "3"};
    },
  });
  assert.deepEqual(chosen, {command: "python", args: []});
});

test("resolvePython rejects non-numeric output and reports every attempted command", () => {
  assert.throws(() => resolvePython({
    platform: "win32",
    env: {},
    spawn(command) {
      if (command === "python") return {status: 0, stdout: "3.12\n"};
      if (command === "py") return {status: 0, stdout: "Python was not found\n"};
      return {error: Object.assign(new Error("ENOENT"), {code: "ENOENT"}), status: null};
    },
  }), /tried: python, py -3, python3/);
});

test("resolvePython and runPython execute Python 3 on the current host", () => {
  const chosen = resolvePython();
  assert.ok(typeof chosen.command === "string" && chosen.command.length > 0);
  assert.ok(Array.isArray(chosen.args));
  const result = runPython(["-B", "-c", "import sys; print(sys.version_info >= (3, 11))"], {encoding: "utf8"});
  assert.equal(result.status, 0, String(result.error || result.stderr));
  assert.equal(result.stdout.trim(), "True");
});
