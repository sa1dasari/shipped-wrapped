// Run with: node tests/test_web.mjs
import assert from "node:assert";
import { parseRepo, sample } from "../docs/data.js";

assert.deepEqual(parseRepo("https://github.com/a/b.git"), { owner: "a", repo: "b" });
assert.deepEqual(parseRepo("github.com/a/b.js/tree/main"), { owner: "a", repo: "b.js" });
assert.deepEqual(parseRepo("a/b"), { owner: "a", repo: "b" });
assert.equal(parseRepo("https://evil.com/a/b"), null);
assert.equal(parseRepo("not a repo"), null);

const d = sample(2025);
assert.equal(d.total, 320);
assert.equal(d.months.reduce((a, b) => a + b), 320);
assert.equal(d.claude, 80);
assert.equal(d.people[0][0], "ada");
console.log("ok");
