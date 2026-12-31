#!/usr/bin/env python3
"""Collect one year of GitHub and Claude Code numbers into stats.json."""
import argparse, calendar, json, os, subprocess, sys, urllib.error, urllib.parse, urllib.request
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path

ADMIN_API_VERSION = "2026-10-21"

def gh(*args):
    r = subprocess.run(["gh", "api", *args], capture_output=True, text=True, encoding="utf-8")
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
   totalCommitContributions totalPullRequestContributions
   totalPullRequestReviewContributions totalIssueContributions
   contributionCalendar{weeks{contributionDays{date contributionCount}}}
   commitContributionsByRepository(maxRepositories:100){
     repository{nameWithOwner name isPrivate primaryLanguage{name}} contributions(first:100){nodes{commitCount}}}}}
 search(query:$q,type:ISSUE){issueCount}}"""

CREATED_QUERY = """query($after:String){viewer{repositories(first:100,after:$after,ownerAffiliations:OWNER,
 isFork:false,orderBy:{field:CREATED_AT,direction:DESC}){
   pageInfo{hasNextPage endCursor} nodes{name isPrivate createdAt stargazerCount}}}}"""

def created_repos(year):
    """Repos you own (not forks) that were created in the year. Private names are dropped."""
    found, after = [], None
    while True:
        page = graphql(CREATED_QUERY, **({"after": after} if after else {}))["viewer"]["repositories"]
        for r in page["nodes"]:
            if r["createdAt"].startswith(str(year)):
                found.append({"name": None if r["isPrivate"] else r["name"], "stars": r["stargazerCount"]})
        older = any(r["createdAt"] < str(year) for r in page["nodes"])
        if older or not page["pageInfo"]["hasNextPage"]:
            return found
        after = page["pageInfo"]["endCursor"]

def longest_streak(days):
    best = run = 0
    for d in sorted(days):
        run = run + 1 if days[d] else 0
        best = max(best, run)
    return best

def github(year, today):
    login = gh("user")["login"]
    months, days, projects = [], {}, {}
    totals = Counter()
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
            repo = r["repository"]
            commits = sum(n["commitCount"] for n in r["contributions"]["nodes"])
            project = projects.setdefault(repo["nameWithOwner"], {
                "name": None if repo["isPrivate"] else repo["name"], "commits": 0, "months": []})
            project["commits"] += commits
            project["months"].append(m)
            lang = (repo["primaryLanguage"] or {}).get("name")
            if lang:
                langs[lang] += commits
        totals.update(prs_opened=c["totalPullRequestContributions"],
                      reviews=c["totalPullRequestReviewContributions"],
                      issues=c["totalIssueContributions"])
        for w in c["contributionCalendar"]["weeks"]:
            for x in w["contributionDays"]:
                if start.isoformat() <= x["date"] <= end.isoformat():
                    days[x["date"]] = x["contributionCount"]
        months.append({"commits": c["totalCommitContributions"],
                       "prs": d["search"]["issueCount"], "languages": dict(langs)})
    return {"login": login, "totals": dict(totals), "created": created_repos(year),
            "projects": sorted(projects.values(), key=lambda p: -p["commits"]), "months": months, "streak": longest_streak(days), "days": days,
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

def admin_usage(api_key, year, today, account_id=None):
    """Monthly token totals by model from the Anthropic Admin Usage API.

    Authoritative where local transcripts are missing or incomplete, but
    organization-wide unless account_id narrows it to one person.
    """
    start = f"{year}-01-01T00:00:00Z"
    end = f"{min(today, date(year, 12, 31)) + timedelta(days=1)}T00:00:00Z"
    months = [Counter() for _ in range(12)]
    page = None
    while True:
        params = [("starting_at", start), ("ending_at", end),
                  ("bucket_width", "1d"), ("limit", "31"), ("group_by[]", "model")]
        if account_id:
            params.append(("account_ids[]", account_id))
        if page:
            params.append(("page", page))
        url = f"https://api.anthropic.com/v1/organizations/usage_report/messages?{urllib.parse.urlencode(params)}"
        req = urllib.request.Request(url, headers={
            "anthropic-version": ADMIN_API_VERSION, "x-api-key": api_key})
        with urllib.request.urlopen(req, timeout=30) as r:
            body = json.load(r)
        for bucket in body["data"]:
            day = bucket["starting_at"][:10]
            if not (f"{year}-01-01" <= day <= f"{year}-12-31"):
                continue
            m = int(day[5:7]) - 1
            for item in bucket["results"]:
                cache = item["cache_creation"]
                tokens = (item["uncached_input_tokens"] + item["cache_read_input_tokens"]
                          + cache["ephemeral_1h_input_tokens"] + cache["ephemeral_5m_input_tokens"]
                          + item["output_tokens"])
                months[m][item["model"]] += tokens
        page = body.get("next_page")
        if not body.get("has_more") or not page:
            break
    return [{"tokens": dict(c), "approximate": False} for c in months]

def default_year(today):
    """In December, wrap the current year. Otherwise wrap the one that just ended."""
    return today.year if today.month == 12 else today.year - 1

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--year", type=int, default=default_year(date.today()),
                   help="any past year, or the current one (default: %(default)s)")
    p.add_argument("--claude-dir", default=os.environ.get("CLAUDE_CONFIG_DIR", str(Path.home() / ".claude")))
    p.add_argument("--out", default="stats.json")
    p.add_argument("--hide-names", action="store_true", help="hide public repo names too")
    p.add_argument("--admin-api-key", default=os.environ.get("ANTHROPIC_ADMIN_KEY"),
                   help="Admin API key (sk-ant-admin...); pulls authoritative token-by-model "
                        "totals from the Anthropic Usage API instead of the local cache")
    p.add_argument("--account-id", default=os.environ.get("ANTHROPIC_ACCOUNT_ID"),
                   help="restrict --admin-api-key usage to one account; omit for the whole org")
    a = p.parse_args()
    if not 2008 <= a.year <= date.today().year:
        p.error(f"--year must be between 2008 (when GitHub launched) and {date.today().year}")
    try:
        g = github(a.year, date.today())
    except (RuntimeError, FileNotFoundError) as e:
        sys.exit(f"Could not read GitHub. Run `gh auth login` first.\n{e}")
    model_stats = None
    if a.admin_api_key:
        try:
            model_stats = admin_usage(a.admin_api_key, a.year, date.today(), a.account_id)
        except (urllib.error.URLError, KeyError, ValueError) as e:
            print(f"warning: admin usage API failed, falling back to local cache: {e}", file=sys.stderr)
    if model_stats is None:
        model_stats = models(a.claude_dir, a.year)
    stats = {"year": a.year, "as_of": date.today().isoformat(), **g,
             "models": model_stats}
    if a.hide_names:
        for r in stats["projects"] + stats["created"]:
            r["name"] = None
    Path(a.out).write_text(json.dumps(stats, indent=2), encoding="utf-8")
    print(f"Wrote {a.out}")

if __name__ == "__main__":
    main()
