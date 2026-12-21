---
name: caption-safezone-qa
description: Lint an SRT caption file for 9:16 vertical video — safe-zone safe box (1080×1920, margins L120 R300 V672), reading speed (CPS per language), line length and estimated pixel width, cue duration, overlaps, orphan words and weak line breaks. Optionally audit an ASS style file for safe margins. Use when the user asks whether captions will survive TikTok, Reels or Shorts, or before burning subtitles into a vertical edit.
---

# Caption safe-zone QA (9:16)

## What this skill does

Checks an SRT file against the numbers that decide whether captions are readable inside the platform interface on a 1080×1920 frame:

| Rule | Value |
|---|---|
| Strict common safe box | x 120–780, y 288–1248 → left margin 120, right margin 300, top 288, bottom 672 |
| Usable text width | 1080 − 120 − 300 = **660 px** |
| Centre of the box | x 450 (90 px left of frame centre — the action rail lives on the right) |
| Reading speed (CPS) | en 17 · es 17 · pt 15 · ja 8 full-width · ko 9 syllables |
| Line budget | en 32 · es 32 · pt 30 · ja 14 · ko 16 |
| Rendered width estimate | glyph-width model at `--font-size` (default 46 px) must fit 660 px |
| Cue duration | 0.6 s ≤ duration ≤ 7.0 s (short = error, long = warning) |
| Line count | max 2 lines |
| ASS style audit (`--ass`) | PlayRes 1080×1920, bottom MarginV ≥ 672, MarginL ≥ 120, MarginR ≥ 300, Fontsize 34–64 |

Rule codes: `E101` inverted cue · `E102` overlap · `E103` CPS over · `E104` cue too short · `E110` line over budget · `E111` >2 lines · `E120` rendered line wider than usable width · `E121` empty cue · `E201` ASS PlayRes wrong · `E202/E203/E204` ASS margins too small · `E206` ASS usable width < 420 · `W112` orphan last line · `W113` weak line break · `W115` cue too long · `W116` cues almost touching · `W205/W206` extreme ASS font size.

## When to use it

- "Will these captions be covered by the TikTok UI?"
- "Check this SRT before I burn it into my Shorts."
- "Why does my caption look off-centre on Reels?"
- "Is my ASS caption style inside the safe zone?"

## Requirements

- Python 3.8+ (standard library only, no FFmpeg needed)

## Helper script

```bash
python3 ~/.claude/skills/caption-safezone-qa/caption_qa.py subs.srt --lang en

# vertical strict profile + ASS style audit + JSON report
python3 ~/.claude/skills/caption-safezone-qa/caption_qa.py subs.srt --lang en --ass style.ass --json report.json

# Japanese / Korean files with language detection
python3 ~/.claude/skills/caption-safezone-qa/caption_qa.py subs-ja.srt --lang auto
```

Windows: `python %USERPROFILE%\.claude\skills\caption-safezone-qa\caption_qa.py …`.

## Options

| Flag | Default | Meaning |
|---|---|---|
| `--lang` | `en` | `en`, `es`, `pt`, `ja`, `ko` or `auto` |
| `--frame` | `1080x1920` | frame size WxH |
| `--font-size` | `46` | caption font size in px used for the width estimate |
| `--margin-l` / `--margin-r` / `--margin-v` | 120 / 300 / 672 | safe margins in px |
| `--max-lines` | `2` | line limit |
| `--min-dur` / `--max-dur` | 0.6 / 7.0 | cue duration limits (s) |
| `--cps-cap` / `--line-budget` | language profile | override caps |
| `--ass` | none | also audit an ASS style file |
| `--json` / `--csv` | none | machine-readable reports |
| `--strict` | off | warnings also fail the run |

## Exit codes

`0` pass · `1` lint errors (or warnings with `--strict`) · `2` unreadable input (bad SRT, no cues).

## Example output

```text
caption-safezone-qa v1.0
file   : broken-vertical.srt
profile: 1080x1920 · usable 660 px (margins L120 R300 V672) · font 46 px · lang en
rules  : CPS <= 17 (characters) · line <= 32 or 660 px · lines <= 2 · cue 0.6-7.0 s
cues   : 6   errors: 9   warnings: 4

  ERROR E103  cue 1   00:00:00,200  CPS 27.3 > 17 (characters 60 units in 2.20s)
  ERROR E120  cue 1   00:00:00,200  line 1 ~1508 px wide at 46px font > 660 px usable width
  ERROR E102  cue 2   00:00:02,000  overlaps previous cue by 0.400s
  ERROR E111  cue 3   00:00:02,800  3 lines > 2 allowed
  WARN  W113  cue 4   00:00:05,900  line 1 ends on weak word 'to' — move it down

RESULT: FAIL — 9 error(s), 4 warning(s).
```

## Guardrails

- Pixel widths are an **estimate** from a glyph-width model, not a font rasteriser. Treat `E120` as a strong warning and confirm the final look with the Subtitle Kit's `safezone_preview` or a rendered frame.
- The safe box is the strict **common** box across TikTok, Instagram Reels and YouTube Shorts. Platform interfaces change; the numbers are a working standard (December 2026).
- Reading-speed caps and line budgets are craft rules, not law.
- When auditing ASS, only bullet/point styles are checked for top vs bottom alignment (`1/2/3` bottom, `7/8/9` top); middle-aligned styles (`4/5/6`) are skipped for margin checks.
- Show the rule code and the cue number when reporting failures; do not "fix" a file silently.

## Pairs well with

- **multilang-caption-qa** — run the same checks across EN/ES/PT/JA/KO files and verify timing sync.
- **The Short-Form Subtitle & Localization Kit** — ASS presets (`clean-safe`, `bold-hook`, `karaoke-pop`), `srt_to_ass`, `safezone_preview` and `batch_burn`.
- **FFmpeg Creator Toolkit** — recipes 31/32 (burn subtitles) and 40 (contact sheet).
