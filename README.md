# Shipped Wrapped

Your year in code as an animated vertical video of about 30 seconds: a calendar of your active days, merged PRs or commits by month, your model eras, your languages, and a share card.

## Install (Claude Code)

    /plugin marketplace add sa1dasari/shipped-wrapped
    /plugin install shipped-wrapped@shipped-wrapped

Then ask: "make my wrapped". You need Python 3, Pillow, ffmpeg and `gh auth login`.

## What the numbers mean

- No repository or project names are shown. Your GitHub username is.
- Your data is read on your machine; the scripts only call GitHub. Claude sees the summary it shows you.
- Claude commits are those crediting Claude in the message, on default branches, so it is a floor.
- Model history comes from local transcripts. Older days come from Claude Code's stats cache and are marked approximate.

Fonts: Bricolage Grotesque and Space Grotesk, under the SIL Open Font License (see skills/wrapped/assets).
