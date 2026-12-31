# Shipped Wrapped

Your year in code as a 1080x1920, 60 fps animated video of under 40 seconds: a calendar of your active days, merged PRs or commits by month, your projects, your records for the year, your model eras, your languages, and a share card.

## Install (Claude Code)

    /plugin marketplace add sa1dasari/shipped-wrapped
    /plugin install shipped-wrapped@shipped-wrapped

Then ask: "make my wrapped". You need Python 3, Pillow, ffmpeg and `gh auth login`.

## What the numbers mean

- Your GitHub username and the names of your busiest public repos are shown. Private repo names are never saved or shown. Use `--hide-names` to hide public ones too.
- "Projects" are repos you committed to. "New" repos are ones you own, not forks, created that year.
- Your data is read on your machine; the scripts only call GitHub. Claude sees the summary it shows you.
- Claude commits are those crediting Claude in the message, on default branches, so it is a floor.
- Model history comes from local transcripts. Older days come from Claude Code's stats cache and are marked approximate.

Fonts: Bricolage Grotesque and Space Grotesk, under the SIL Open Font License (see skills/wrapped/assets).

Rendering takes a few minutes because every frame is drawn at double size.
