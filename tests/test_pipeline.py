"""Run with: python3 tests/test_pipeline.py"""
import json, sys, tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent / "skills/wrapped/scripts"))
import collect, render

with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    (root / "projects/p").mkdir(parents=True)
    def row(mid, out):
        return json.dumps({"timestamp": "2026-12-10T12:00:00Z", "message": {
            "id": mid, "model": "claude-opus-5-6", "usage": {"input_tokens": 10, "output_tokens": out}}})
    (root / "projects/p/a.jsonl").write_text("\n".join([row("m1", 5), row("m1", 20), "junk", row("m2", 1)]))
    (root / "stats-cache.json").write_text(json.dumps({"dailyModelTokens": [
        {"date": "2026-03-01", "tokensByModel": {"claude-sonnet-5": 100}},
        {"date": "2026-12-10", "tokensByModel": {"claude-opus-5-6": 9999}}]}))
    m = collect.models(tmp, 2026)
    assert m[11] == {"tokens": {"claude-opus-5-6": 41}, "approximate": False}, m[11]
    assert m[2]["approximate"]

assert collect.longest_streak({"a": 1, "b": 2, "c": 0, "d": 1}) == 2
assert collect.default_year(collect.date(2026, 12, 31)) == 2026
assert collect.default_year(collect.date(2027, 3, 1)) == 2026
assert render.pretty("claude-opus-5-6") == "Opus 5.6"
assert render.pretty("claude-sonnet-4-20250514") == "Sonnet 4"
rec = render.records({"days": {"2026-03-07": 9, "2026-03-09": 1}, "totals": {"reviews": 0, "issues": 2}})
assert rec[0] == ("Mar 7", "biggest day, 9 contributions") and rec[2][0] == "90%", rec
assert [v for v, label in rec if "review" in label] == []

def fake(query, **v):
    if "repositories(" in query:
        repo = lambda n, private, made: {"name": n, "isPrivate": private, "createdAt": made, "stargazerCount": 1}
        return {"viewer": {"repositories": {"pageInfo": {"hasNextPage": False, "endCursor": None}, "nodes": [
            repo("open", False, "2026-05-01"), repo("secret", True, "2026-04-01"), repo("old", False, "2025-01-01")]}}}
    node = {"repository": {"nameWithOwner": "me/secret", "name": "secret", "isPrivate": True, "primaryLanguage": None},
            "contributions": {"nodes": [{"commitCount": 3}]}}
    return {"search": {"issueCount": 1}, "viewer": {"contributionsCollection": {
        "totalCommitContributions": 3, "totalPullRequestContributions": 1, "totalPullRequestReviewContributions": 0,
        "totalIssueContributions": 0, "contributionCalendar": {"weeks": []},
        "commitContributionsByRepository": [node]}}}

collect.graphql, collect.gh, collect.claude_commits = fake, lambda *a: {"login": "me"}, lambda *a: None
g = collect.github(2026, collect.date(2026, 2, 1))
assert g["projects"] == [{"name": None, "commits": 6, "months": [1, 2]}], g["projects"]
assert [r["name"] for r in g["created"]] == ["open", None]
assert "secret" not in json.dumps(g)
print("ok")
