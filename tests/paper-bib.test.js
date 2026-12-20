"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const P = require("../web/papers/paper-source.js");

test("BibTeX keeps the first spelling, original order and punctuation from literal DOIs", () => {
  const lines = [
    "\uFEFF @article{2012, title={Neutrinos, {CNGS}}, DOI={10.1007/JHEP10(2012)093}, month=Mar, year=2012}",
    '@article(other,doi = "https://doi.org/10.1007/jhep10%282012%29093")',
    '@misc{third, title = "A {quoted \\"word\\"} with a , comma", journal = prefix # " ©",',
    '   DoI % local note',
    '   = {',
    '     doi:10.1016/A(B)/C;D:7',
    '   }, % another note',
    '}@inproceedings{第四,doi="10.3390/axioms12040348"}'
  ];
  for (const sep of ["\r\n", "\r", "\n"]) {
    assert.deepEqual(P.readBibTeX(lines.join(sep)), {
      ids:["10.1007/JHEP10(2012)093", "10.1016/A(B)/C;D:7", P.example], duplicates:1, skipped:0
    });
  }
});

test("explicit arXiv records retain editions, with DOI preferred when both are present", () => {
  const result = P.readBibTeX([
    '@misc{a, eprint={astro-ph/0206228v1},archivePrefix={arXiv}}',
    '@misc{b, eprinttype="arxiv",eprint="1510.07674v2"}',
    '@misc{c, DOI={https://doi.org/10.1086/346105}, archivePrefix={arXiv},eprint={astro-ph/0206228}}',
    '@article{d, DOI={10.1086/346105}}',
    '@online{e,eprinttype={arXiv},eprint={1510.07674v3}}',
    '@online{f,eprinttype={arXiv},eprint={1510.07674v2}}'
  ].join("\n"));
  assert.deepEqual(result,{ids:["astro-ph/0206228v1","1510.07674v2","10.1086/346105","1510.07674v3"],
    skipped:0, duplicates:2});
  for (const lang of ["en","zh"]) {
    const url = P.listLink(P.listOf(result.ids),lang);
    assert.deepEqual(P.readList(new URL(url).hash).items.map(item => item.id),result.ids);
  }
});

test("a BibTeX URL identifies a preprint only with an unambiguous edition", () => {
  const url = "https://arxiv.org/abs/1109.4897v2";
  const u = "url={" + url + "}";
  const invalid = [
    'url={https://arxiv.org/abs/1109.4897}', 'url={https://arxiv.org/abs/1109.4897v0}',
    'url={https://arxiv.org/abs/1113.4897v2}', 'url={https://arxiv.org.unrelated.example/abs/1109.4897v2}',
    'url={https://arxiv.org/pdf/1109.4897v2}', 'url={http://arxiv.org/abs/1109.4897v2}',
    'url={' + url + '?note=1}', 'url={' + url + '#part}', 'url={1109.4897v2}',
    'note={' + u + '}', 'title={' + url + '}', 'note={arXiv: 1109.4897v2}',
    'url=' + url, 'url=prefix # "' + url + '"', u + ' # suffix', u + ', URL={' + url + '}',
    u + ',doi={bad}', u + ',eprint={1109.4897v3}', u + ',eprinttype={other}', u + ',archivePrefix={arXiv}'
  ];
  for (const fields of invalid) {
    assert.deepEqual(P.quickCopy('@misc{a,'+fields+'}'),{ids:[],skipped:1,duplicates:0},fields);
  }
  assert.deepEqual(P.readBibTeX([
    '@misc{a,'+u+',doi={10.1234/paper},url={another}}',
    '@misc{b,'+u+',eprinttype={arxiv},eprint={1109.4897v3}}',
    '@misc{c,'+u+'}', '@misc{d,'+u+'}'
  ].join("\n")), {ids:["10.1234/paper","1109.4897v3","1109.4897v2"],skipped:0,duplicates:1});
});

test("comments, directives, arbitrary prose and nested fields never supply identifiers", () => {
  const hidden = "@article{fake, doi={10.1234/private}}";
  const text = [
    "% " + hidden, "An example " + hidden,
    "@CoMMeNT{", hidden, "}",
    "@comment(ignore (also ignore) \\) {stray )} ", hidden, ")",
    '@string(private = " ) ' + hidden + '")',
    '@string{private = " } ' + hidden + '"}',
    '@preamble{ "a string" # {' + hidden + '}}',
    '@article{key,title={{Nested} and \\"accented\\"},',
    '  note={a "quote", doi={10.1234/private}, \\{literal\\}',
    hidden, '  },',
    '  url="https://doi.org/10.1234/private",',
    '  % doi={10.1234/private}',
    '  abstract="Test {quoted, doi={10.1234/private}}"}',
    '@misc{ok,doi={10.1234/visible}}'
  ].join("\n");
  assert.deepEqual(P.readBibTeX(text),{ids:["10.1234/visible"], skipped:1, duplicates:0});
});

test("ignore malformed, ambiguous and computed fields without evaluating macros", () => {
  const invalid = [
    'doi = someValue', 'doi = 10.1234/plain', 'doi = "10.1234/a" # suffix',
    'doi = "https://doi.org/10.1234/a?query" # "x"',
    'doi = {10.1234/a}, DOI={10.1234/b}', 'doi = {javascript:alert(1)}',
    'doi={https://doi.org.unrelated.example/10.1234/x}', 'doi={10.1234/../private}',
    'doi={arXiv:1510.07674}', 'eprint={1510.07674}', 'eprinttype={arXiv}, eprint={10.1234/a}',
    'eprint={1510.07674}, archivePrefix={other}', 'eprinttype=arxiv, eprint={1510.07674}',
    'archivePrefix={arXiv}, eprinttype={other}, eprint={1510.07674}',
    'eprinttype={arxiv}, eprint={1510.07674} # {v1}',
    'title=,doi={10.1234/x}', 'title "oops", doi={10.1234/x}',
    'doi={10.1234/x}, note = "broken" #', 'doi={10.1234/x}, note = {a}{b}',
    'doi={10.1234/x}, note = broken = {bad}'
  ];
  const text = invalid.map(field => "@article{key, " + field + "}").join("\n");
  assert.deepEqual(P.readBibTeX(text + "\n@article{ok, doi={10.1234/ok}}\n@article{t, doi={10.1234/t}"),
    {ids:["10.1234/ok"], skipped:invalid.length+1, duplicates:0});
});

test("respect UTF-8 size, truncation and deeply nested input without recursive descent", () => {
  const valid = "@article{x,doi={10.1234/ok}}";
  for (const value of [null,{},valid + "\0","a".repeat(P.risBytes+1),"字".repeat(Math.ceil(P.risBytes/3))])
    assert.equal(P.readBibTeX(value),null);
  assert.deepEqual(P.readBibTeX(valid.padEnd(P.risBytes)),{ids:["10.1234/ok"],skipped:0,duplicates:0});
  const prefix = "@misc{k, note=" + "{".repeat(40000) + valid;
  assert.deepEqual(P.readBibTeX(prefix),{ids:[],skipped:1,duplicates:0});
  assert.deepEqual(P.readBibTeX(prefix + "}".repeat(40000) + "}\n" + valid),
    {ids:["10.1234/ok"],skipped:1,duplicates:0});
});
