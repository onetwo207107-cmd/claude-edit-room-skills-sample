# caption-safezone-qa — free Claude Code skill for 9:16 captions

One free skill from **[The Claude Code Edit-Room Skill Pack: 12 Tested Skills for Solo Video Editors](https://junsailab.gumroad.com/l/claude-code-edit-room-skill-pack)** — the paid pack of 12 tested skills ([full store](https://junsailab.gumroad.com/)). This sample is MIT licensed.

It lints an SRT caption file for vertical video (1080×1920): the strict common safe box across TikTok, Instagram Reels and YouTube Shorts, reading speed (CPS) per language, line length, estimated pixel width, cue duration, overlaps, orphan words and weak line breaks.

## The numbers

| Rule | Value |
|---|---|
| Strict common safe box | x 120–780, y 288–1248 on 1080×1920 |
| Margins | left 120 px · right 300 px (action rail) · top 288 px · bottom 672 px |
| Usable text width | **660 px** (centre x 450 — 90 px left of frame centre) |
| Reading speed (CPS) | en 17 · es 17 · pt 15 · ja 8 full-width · ko 9 syllables |
| Line budget | en 32 · es 32 · pt 30 · ja 14 · ko 16 |
| Cue duration | 0.6 s – 7.0 s · max 2 lines |

## Install (30 seconds)

```bash
# macOS / Linux
mkdir -p ~/.claude/skills
cp -r caption-safezone-qa ~/.claude/skills/
# then in Claude Code: "Run caption-safezone-qa on subs.srt --lang en"
```

Windows (PowerShell):

```powershell
New-Item -ItemType Directory -Force "$env:USERPROFILE\.claude\skills" | Out-Null
Copy-Item -Recurse .\caption-safezone-qa "$env:USERPROFILE\.claude\skills\"
```

No dependencies — Python 3.8+ standard library only, no FFmpeg needed.

## Run it directly

```bash
python3 caption-safezone-qa/caption_qa.py examples/clean-vertical.srt --lang en
python3 caption-safezone-qa/caption_qa.py examples/broken-vertical.srt --lang en --json report.json
```

Example output on the broken fixture:

```text
caption-safezone-qa v1.0
file   : examples/broken-vertical.srt
profile: 1080x1920 · usable 660 px (margins L120 R300 V672) · font 46 px · lang en
rules  : CPS <= 17 (characters) · line <= 32 or 660 px · lines <= 2 · cue 0.6-7.0 s
cues   : 6   errors: 9   warnings: 4

  ERROR E103  cue 1   00:00:00,200  CPS 27.3 > 17 (characters 60 units in 2.20s)
  ERROR E110  cue 1   00:00:00,200  line 1 is 60 characters > budget 32
  ERROR E120  cue 1   00:00:00,200  line 1 ~1508 px wide at 46px font > 660 px usable width
  ERROR E102  cue 2   00:00:02,000  overlaps previous cue by 0.400s
  ERROR E111  cue 3   00:00:02,800  3 lines > 2 allowed
  WARN  W113  cue 4   00:00:05,900  line 1 ends on weak word 'to' — move it down
  ...

RESULT: FAIL — 9 error(s), 4 warning(s).
```

Exit codes: `0` pass · `1` lint errors (or warnings with `--strict`) · `2` unreadable input.

## Options

| Flag | Default | Meaning |
|---|---|---|
| `--lang` | `en` | `en`, `es`, `pt`, `ja`, `ko` or `auto` |
| `--frame` | `1080x1920` | frame size WxH |
| `--font-size` | `46` | caption font size px used for width estimate |
| `--margin-l` / `--margin-r` / `--margin-v` | 120 / 300 / 672 | safe margins px |
| `--max-lines` | `2` | line limit |
| `--min-dur` / `--max-dur` | 0.6 / 7.0 | cue duration limits (seconds) |
| `--ass style.ass` | — | also audit an ASS style file for safe margins |
| `--json` / `--csv` | — | machine-readable reports |
| `--strict` | off | warnings also fail |

## Run the tests

```bash
python3 -m unittest discover -s tests -p "test_*.py" -v
```

## What is in the full pack

**[Get the full pack on Gumroad →](https://junsailab.gumroad.com/l/claude-code-edit-room-skill-pack)** · [All JINKKO / Jun's AI Lab toolkits](https://junsailab.gumroad.com/)

12 tested skills for Claude Code / Claude Cowork covering the whole solo editing day:

`roughcut-from-transcript` · `bpm-beat-cutplan` · `caption-safezone-qa` · `delivery-spec-linter` · `proxy-batch-gen` · `script-to-shotlist` · `youtube-packaging-brief` · `chapter-timestamp-gen` · `project-folder-scaffold` · `multilang-caption-qa` · `shorts-reframe-plan` · `edit-changelog-log`

Each skill is a `SKILL.md` plus a working Python helper (stdlib only) that calls FFmpeg when it needs to — one-click `install.sh` / `install.ps1`, a 24-page English guide, and a full test suite with a recorded test log.

## Licence

MIT for this sample skill (see `LICENSE`). The full pack is sold separately as a single-user licence at https://junsailab.gumroad.com/l/claude-code-edit-room-skill-pack.
