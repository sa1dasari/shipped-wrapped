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
assert render.pretty("claude-opus-5-6") == "Opus 5.6"
assert render.pretty("claude-sonnet-4-20250514") == "Sonnet 4"
print("ok")
