---
name: wrapped
description: Make a short shareable video of the user's year from their GitHub activity and Claude Code model usage. Use when the user asks for their wrapped, year in code, or year in review, for this year or any past year.
---

# Shipped Wrapped

Needs Python 3, Pillow (`pip install pillow`), ffmpeg and a signed-in GitHub CLI (`gh auth login`).

1. Run `python3 "<this skill's folder>/scripts/collect.py" --year YEAR`, where YEAR is the one the user asked for. Leave `--year` out if they named none: it picks the current year in December and last year otherwise. It reads GitHub through `gh` and local Claude Code files. It writes `stats.json` in the current folder.
2. Show the user what will appear on screen: username, totals, project names, model names and languages. Private repo names are never stored. Add `--hide-names` to step 1 to hide public names too. Ask before rendering.
3. Run `python3 "<this skill's folder>/scripts/render.py" stats.json`. Rendering takes several minutes, so run it in the background or allow a long timeout.
4. Give them `wrapped.mp4` and `wrapped-card.png`. Do not post anything for them.

Never change the numbers. Say that the Claude commit count is a floor and that months marked approx. come from a local cache that may be inaccurate.
