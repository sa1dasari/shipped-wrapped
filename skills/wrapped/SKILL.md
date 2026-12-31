---
name: wrapped
description: Make a short shareable video of the user's year from their GitHub activity and Claude Code model usage. Use when the user asks for their wrapped, year in code, or year in review, for this year or any past year.
---

# Shipped Wrapped

Needs Python 3, Pillow (`pip install pillow`), ffmpeg and a signed-in GitHub CLI (`gh auth login`).

1. Run `python3 "<this skill's folder>/scripts/collect.py" --year YEAR`, where YEAR is the one the user asked for. Leave `--year` out if they named none: it picks the current year in December and last year otherwise. It reads GitHub through `gh` and local Claude Code files. It writes `stats.json` in the current folder.
   - If the user has an Anthropic **Admin API key** (`sk-ant-admin...`, from an org on the Claude Console — not available on claude.ai Team plans), pass `--admin-api-key sk-ant-admin...` (or set `ANTHROPIC_ADMIN_KEY`) to pull authoritative per-model token totals from the Anthropic Usage API instead of the local cache. This covers all API usage (any client, not just Claude Code) but is **organization-wide** — add `--account-id ACCOUNT_ID` (or `ANTHROPIC_ACCOUNT_ID`) to scope it to one person if the org has more than one member. It does not see claude.ai web-chat usage, which has no usage-history API. Only use a key the user gave you directly for this session; never store it.
2. Show the user what will appear on screen: username, totals, project names, model names and languages. Private repo names are never stored. Add `--hide-names` to step 1 to hide public names too. Ask before rendering.
3. Run `python3 "<this skill's folder>/scripts/render.py" stats.json`. Rendering takes several minutes, so run it in the background or allow a long timeout.
4. Give them `wrapped.mp4` and `wrapped-card.png`. Do not post anything for them.

Never change the numbers. Say that the Claude commit count is a floor, that months marked approx. come from a local cache that may be inaccurate, and — when `--admin-api-key` wasn't used — that model usage only covers Claude Code sessions found locally on this machine, not the full year's usage.
