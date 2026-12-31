# Shipped Wrapped

Your year in code as a short vertical video (1080x1920, 60 fps) you can post anywhere. It shows a calendar of your active days, merged PRs or commits by month, your projects, your records, your model eras, your languages, and a share card.

Works for this year or any past year.

## What you need

- [Claude Code](https://claude.com/claude-code)
- Python 3 and Pillow: `pip install pillow`
- [ffmpeg](https://ffmpeg.org/download.html)
- [GitHub CLI](https://cli.github.com), signed in with `gh auth login`

## Use it as a plugin

In Claude Code:

    /plugin marketplace add sa1dasari/shipped-wrapped
    /plugin install shipped-wrapped@shipped-wrapped

Restart Claude Code if the skill does not show up, then ask "make my wrapped" or "make my wrapped for 2025". Claude shows you what will be on screen before it renders.

## Use it as a plain skill

    git clone https://github.com/sa1dasari/shipped-wrapped
    mkdir -p ~/.claude/skills
    cp -r shipped-wrapped/skills/wrapped ~/.claude/skills/wrapped

## Use it without Claude

From the cloned folder (use `python` instead of `python3` on Windows if needed):

    python3 skills/wrapped/scripts/collect.py --year 2025
    python3 skills/wrapped/scripts/render.py stats.json

You get `wrapped.mp4` and `wrapped-card.png` in the current folder. Rendering takes a few minutes.

## Privacy

- Your GitHub username and the names of your busiest public repos are shown. Private repo names are never saved or shown. Add `--hide-names` to hide public ones too.
- The scripts read local files and call only GitHub. If Claude runs them, it sees the summary it shows you.
- Nothing is posted for you.

## What the numbers mean

- "Projects" are repos you committed to. "New" repos are ones you own, not forks, created that year.
- Languages are each repo's main language as it is today.
- Claude commits are those crediting Claude in the message, on default branches, so it is a floor.
- Model history comes from local transcripts, which Claude Code deletes after 30 days by default. Older days come from its stats cache (run `/stats` to update it) and are marked approximate. Years with no local history skip the model scene.

## License

MIT. Fonts are Bricolage Grotesque and Space Grotesk under the SIL Open Font License (see `skills/wrapped/assets`).
