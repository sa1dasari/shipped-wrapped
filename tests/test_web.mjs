// Run with: node tests/test_web.mjs
import assert from "node:assert";
import { parseRepo, parseProfile, sample, summarizeProfile } from "../docs/data.js";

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
assert.deepEqual(parseProfile("https://github.com/sa1dasari/"), { user: "sa1dasari" });
assert.deepEqual(parseProfile("@octo-cat"), { user: "octo-cat" });
assert.equal(parseRepo("https://github.com/sa1dasari"), null);
assert.equal(parseRepo("github.com/sa1dasari"), null);
assert.equal(parseProfile("github.com/a/b"), null);
assert.equal(parseProfile("https://evil.com/a"), null);
assert.equal(parseProfile("not a user"), null);

const commit = (repo, date, type = "User") => ({ sha: date + repo, author: { login: "me", type }, repository: { name: repo, full_name: `me/${repo}` },
  commit: { committer: { date }, author: { name: "me" }, message: `work on ${repo}` } });
const repos = [{ full_name: "me/a", language: "Go", stargazers_count: 2, forks_count: 1, fork: false }, { full_name: "me/b", language: null, stargazers_count: 3, forks_count: 0, fork: false }];
const p = summarizeProfile("me", repos, [commit("a", "2025-01-02T10:00:00+05:30"), commit("b", "2025-03-01T10:00:00Z"), commit("a", "2025-02-01T10:00:00Z"), commit("a", "2025-02-02T10:00:00Z", "Bot")], 1, 2025, false);
assert.equal(p.total, 3);
assert.deepEqual(p.repos, [["a", 2], ["b", 1]]);
assert.deepEqual(p.languages, [["Go", 2]]);
assert.equal(p.stars, 5);
assert.equal(p.firstMessage, "work on a");
console.log("ok");
