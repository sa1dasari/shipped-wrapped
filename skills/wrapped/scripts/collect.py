#!/usr/bin/env python3
"""Collect one year of GitHub and Claude Code numbers into stats.json."""
import argparse, calendar, json, os, subprocess, sys
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path

def gh(*args):
    r = subprocess.run(["gh", "api", *args], capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError(r.stderr.strip() or "gh api failed")
    return json.loads(r.stdout)

def graphql(query, **v):
    args = ["graphql", "-f", f"query={query}"]
    for k, val in v.items():
        args += ["-f", f"{k}={val}"]
    return gh(*args)["data"]

MONTH_QUERY = """query($from:DateTime!,$to:DateTime!,$q:String!){
 viewer{contributionsCollection(from:$from,to:$to){
   totalCommitContributions
   contributionCalendar{weeks{contributionDays{date contributionCount}}}
   commitContributionsByRepository(maxRepositories:100){
     repository{primaryLanguage{name}} contributions(first:100){nodes{commitCount}}}}}
 search(query:$q,type:ISSUE){issueCount}}"""

def longest_streak(days):
    best = run = 0
    for d in sorted(days):
        run = run + 1 if days[d] else 0
        best = max(best, run)
    return best

def github(year, today):
    login = gh("user")["login"]
    months, days = [], {}
    for m in range(1, 13):
        start = date(year, m, 1)
        if start > today:
            months.append({"commits": 0, "prs": 0, "languages": {}})
            continue
        end = date(year, m, calendar.monthrange(year, m)[1])
        d = graphql(MONTH_QUERY, **{"from": f"{start}T00:00:00Z", "to": f"{end}T23:59:59Z",
                    "q": f"author:{login} is:pr is:merged merged:{start}..{end}"})
        c = d["viewer"]["contributionsCollection"]
        langs = Counter()
        for r in c["commitContributionsByRepository"]:
            lang = (r["repository"]["primaryLanguage"] or {}).get("name")
            if lang:
                langs[lang] += sum(n["commitCount"] for n in r["contributions"]["nodes"])
        for w in c["contributionCalendar"]["weeks"]:
            for x in w["contributionDays"]:
                if start.isoformat() <= x["date"] <= end.isoformat():
                    days[x["date"]] = x["contributionCount"]
        months.append({"commits": c["totalCommitContributions"],
                       "prs": d["search"]["issueCount"], "languages": dict(langs)})
    return {"login": login, "months": months, "streak": longest_streak(days), "days": days,
            "claude_commits": claude_commits(login, year)}

def claude_commits(login, year):
    """Commits whose message credits Claude. A floor: default branches only."""
    q = f'author:{login} author-date:{year}-01-01..{year}-12-31 "noreply@anthropic.com"'
    try:
        r = gh("-X", "GET", "search/commits", "-f", f"q={q}", "-f", "sort=author-date",
               "-f", "order=asc", "-f", "per_page=1")
    except RuntimeError as e:
        print(f"warning: commit search failed: {e}", file=sys.stderr)
        return None
    first = r["items"][0]["commit"]["author"]["date"][:10] if r["items"] else None
    return {"count": r["total_count"], "first": first}

FIELDS = ("input_tokens", "output_tokens")

def transcripts(root, year):
    """Input + output tokens per (day, model), counting each reply once."""
    seen = {}
    for f in Path(root, "projects").rglob("*.jsonl"):
        with open(f, errors="ignore") as fh:
            for n, line in enumerate(fh):
                try:
                    row = json.loads(line)
                    msg = row["message"]
                    usage, model = msg["usage"], msg["model"]
                    day = datetime.fromisoformat(row["timestamp"].replace("Z", "+00:00")).astimezone().date()
                except (ValueError, KeyError, TypeError, AttributeError):
                    continue
                if day.year != year or not model.startswith("claude"):
                    continue
                key = msg.get("id") or f"{f}:{n}"
                tokens = sum(usage.get(k) or 0 for k in FIELDS)
                if key not in seen or tokens > seen[key][2]:
                    seen[key] = (day.isoformat(), model, tokens)
    out = defaultdict(Counter)
    for day, model, tokens in seen.values():
        out[day][model] += tokens
    return out

def cached(root, year):
    try:
        data = json.loads(Path(root, "stats-cache.json").read_text())
        return {d["date"]: d["tokensByModel"] for d in data.get("dailyModelTokens", [])
                if d["date"].startswith(str(year))}
    except (OSError, ValueError, KeyError):
        return {}

def models(root, year):
    """Monthly model share. Transcripts win; the cache only fills missing days."""
    exact, old = transcripts(root, year), cached(root, year)
    months = [Counter() for _ in range(12)]
    approx = [False] * 12
    for day in sorted(set(exact) | set(old)):
        i = int(day[5:7]) - 1
        if day in exact:
            months[i].update(exact[day])
        else:
            months[i].update(old[day])
            approx[i] = True
    return [{"tokens": dict(c), "approximate": a} for c, a in zip(months, approx)]

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--year", type=int, default=2026)
    p.add_argument("--claude-dir", default=os.environ.get("CLAUDE_CONFIG_DIR", str(Path.home() / ".claude")))
    p.add_argument("--out", default="stats.json")
    a = p.parse_args()
    try:
        g = github(a.year, date.today())
    except (RuntimeError, FileNotFoundError) as e:
        sys.exit(f"Could not read GitHub. Run `gh auth login` first.\n{e}")
    stats = {"year": a.year, "as_of": date.today().isoformat(), **g,
             "models": models(a.claude_dir, a.year)}
    Path(a.out).write_text(json.dumps(stats, indent=2))
    print(f"Wrote {a.out}")

if __name__ == "__main__":
    main()
