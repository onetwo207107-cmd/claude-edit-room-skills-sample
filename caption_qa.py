#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
caption_qa.py — 9:16 caption safe-zone, reading-speed (CPS) and line-length linter.

Checks an SRT subtitle file against the numbers that decide whether captions
survive a vertical feed:

  safe box on 1080x1920 : x 120..780, y 288..1248  (left 120, right 300, top 288,
                          bottom margin 672) -> usable text width 660 px
  reading speed (CPS)   : en 17, es 17, pt 15, ja 8 (full-width), ko 9 (syllables)
  line budget           : en 32, es 32, pt 30, ja 14, ko 16
  rendered width check  : estimated glyph width at --font-size must fit 660 px
  cue timing            : 0.6 s <= duration <= 7.0 s, no overlap, no inverted cue

Optionally audit an ASS style file as well (--ass style.ass): PlayRes 1080x1920,
bottom MarginV >= 672, MarginL >= 120, MarginR >= 300, Fontsize <= 64.

Exit codes: 0 pass, 1 lint errors (or warnings with --strict), 2 unreadable input.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys

VERSION = "1.0"

# language profiles ---------------------------------------------------------
PROFILES = {
    "en": {"cps": 17.0, "line": 32, "label": "characters"},
    "es": {"cps": 17.0, "line": 32, "label": "characters"},
    "pt": {"cps": 15.0, "line": 30, "label": "characters"},
    "ja": {"cps": 8.0, "line": 14, "label": "full-width characters"},
    "ko": {"cps": 9.0, "line": 16, "label": "syllables"},
}

# 1080x1920 strict common safe box (TikTok / Reels / Shorts)
SAFE = {"frame_w": 1080, "frame_h": 1920, "left": 120, "right": 300,
        "top": 288, "bottom": 672}

WEAK_ENDINGS = {
    "en": {"a", "an", "the", "to", "of", "in", "on", "for", "with", "and", "or",
           "but", "at", "by", "from", "as", "is", "are", "was", "were", "that",
           "which", "so", "if", "my", "your", "his", "her", "its", "our", "their"},
    "es": {"el", "la", "los", "las", "un", "una", "de", "del", "a", "al", "en",
           "con", "y", "o", "para", "por", "que", "se", "su", "sus", "lo"},
    "pt": {"o", "a", "os", "as", "um", "uma", "de", "do", "da", "em", "no", "na",
           "com", "e", "ou", "para", "por", "que", "se", "seu", "sua"},
    "ja": set(),
    "ko": set(),
}

SRT_TC = re.compile(
    r"^\s*(\d{1,2}):(\d{2}):(\d{2})[,.](\d{1,3})\s*-->\s*(\d{1,2}):(\d{2}):(\d{2})[,.](\d{1,3})"
)


def to_sec(h, m, s, ms):
    return int(h) * 3600 + int(m) * 60 + int(s) + int((ms + "000")[:3]) / 1000.0


def fmt_tc(sec):
    ms = int(round(sec * 1000))
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return "%02d:%02d:%02d,%03d" % (h, m, s, ms)


def parse_srt(path):
    with open(path, "r", encoding="utf-8-sig", errors="replace") as fh:
        raw = fh.read().replace("\r\n", "\n").replace("\r", "\n")
    blocks = re.split(r"\n\s*\n", raw.strip())
    cues = []
    for block in blocks:
        lines = [l.rstrip() for l in block.split("\n")]
        lines = [l for l in lines if l.strip() != ""]
        if not lines:
            continue
        idx = len(cues) + 1
        tc_i = None
        for i, l in enumerate(lines):
            if "-->" in l:
                tc_i = i
                break
        if tc_i is None:
            raise ValueError("cue block without a timecode line: '%s'" % lines[0][:50])
        m = SRT_TC.match(lines[tc_i])
        if not m:
            raise ValueError("bad timecode line: '%s'" % lines[tc_i][:60])
        g = m.groups()
        start = to_sec(g[0], g[1], g[2], g[3])
        end = to_sec(g[4], g[5], g[6], g[7])
        text_lines = [l.strip() for l in lines[tc_i + 1:] if l.strip() != ""]
        cues.append({"n": idx, "start": start, "end": end, "lines": text_lines})
    if not cues:
        raise ValueError("no cues found")
    return cues


def is_cjk(ch):
    o = ord(ch)
    return (0x3040 <= o <= 0x30FF or 0x3400 <= o <= 0x4DBF or 0x4E00 <= o <= 0x9FFF
            or 0xAC00 <= o <= 0xD7AF or 0x1100 <= o <= 0x11FF or 0x3130 <= o <= 0x318F
            or 0xFF00 <= o <= 0xFFEF)


def visible_units(text, lang):
    """Reading-speed units: non-space chars for Latin, full-width units for ja, syllables for ko."""
    if lang == "ja":
        u = 0.0
        for ch in text:
            if ch.isspace():
                continue
            u += 1.0 if is_cjk(ch) else 0.5
        return u
    if lang == "ko":
        u = 0.0
        for ch in text:
            if ch.isspace():
                continue
            o = ord(ch)
            u += 1.0 if (0xAC00 <= o <= 0xD7AF or 0x1100 <= o <= 0x11FF or 0x3130 <= o <= 0x318F) else 0.5
        return u
    return float(len(re.sub(r"\s", "", text)))


CHAR_EM = {}
for ch in "ilI1.,'!:;|":
    CHAR_EM[ch] = 0.30
for ch in "ftrj()[]-/:\\\"*":
    CHAR_EM[ch] = 0.40
for ch in "mwMW@%":
    CHAR_EM[ch] = 0.86


def text_width_px(text, font_size):
    """Estimate the rendered width of one subtitle line in pixels (bold sans)."""
    total = 0.0
    for ch in text:
        if ch.isspace():
            total += 0.30
        elif is_cjk(ch):
            total += 1.0
        elif ch in CHAR_EM:
            total += CHAR_EM[ch]
        elif ch.isupper():
            total += 0.68
        elif ch.isdigit():
            total += 0.58
        else:
            total += 0.55
    return total * font_size


def detect_lang(cues):
    sample = " ".join(" ".join(c["lines"]) for c in cues)
    if re.search(r"[\u3040-\u30ff]", sample):
        return "ja"
    if re.search(r"[\uac00-\ud7af]", sample):
        return "ko"
    return "en"


def lint_cues(cues, lang, args):
    prof = PROFILES[lang]
    cps_cap = args.cps_cap if args.cps_cap else prof["cps"]
    line_budget = args.line_budget if args.line_budget else prof["line"]
    usable_w = args.frame_w - args.margin_l - args.margin_r
    issues = []

    def add(sev, code, cue, msg):
        issues.append({"severity": sev, "code": code, "cue": cue["n"] if cue else 0,
                       "timecode": fmt_tc(cue["start"]) if cue else "",
                       "message": msg})

    prev = None
    for cue in cues:
        dur = cue["end"] - cue["start"]
        text = " ".join(cue["lines"]).strip()
        if not text:
            add("ERROR", "E121", cue, "cue has no text")
            continue
        if dur <= 0:
            add("ERROR", "E101", cue, "end time %.3fs is not after start time %.3fs" % (cue["end"], cue["start"]))
            continue
        if prev is not None and cue["start"] < prev["end"] - 0.001:
            add("ERROR", "E102", cue, "overlaps previous cue by %.3fs (previous ends %s)" % (
                prev["end"] - cue["start"], fmt_tc(prev["end"])))
        if prev is not None and 0.0 <= cue["start"] - prev["end"] < 0.04:
            add("WARN", "W116", cue, "gap to previous cue is %.3fs (cues nearly touch)" % (cue["start"] - prev["end"]))
        if dur < args.min_dur:
            add("ERROR", "E104", cue, "duration %.2fs is shorter than %.2fs" % (dur, args.min_dur))
        if dur > args.max_dur:
            add("WARN", "W115", cue, "duration %.2fs is longer than %.2fs — consider splitting" % (dur, args.max_dur))
        units = visible_units(text, lang)
        cps = units / dur
        if cps > cps_cap + 1e-6:
            add("ERROR", "E103", cue, "CPS %.1f > %.0f (%s %.0f units in %.2fs)" % (cps, cps_cap, prof["label"], units, dur))
        if len(cue["lines"]) > args.max_lines:
            add("ERROR", "E111", cue, "%d lines > %d allowed" % (len(cue["lines"]), args.max_lines))
        for li, line in enumerate(cue["lines"], 1):
            lu = visible_units(line, lang)
            if lu > line_budget + 1e-6:
                add("ERROR", "E110", cue, "line %d is %.0f %s > budget %d ('%s')" % (
                    li, lu, prof["label"], line_budget, line[:44]))
            wpx = text_width_px(line, args.font_size)
            if wpx > usable_w + 0.5:
                add("ERROR", "E120", cue, "line %d ~%.0f px wide at %dpx font > %d px usable width ('%s')" % (
                    li, wpx, args.font_size, usable_w, line[:44]))
        if len(cue["lines"]) >= 2:
            last_words = cue["lines"][-1].split()
            if len(last_words) == 1 and len(last_words[0]) <= 4:
                add("WARN", "W112", cue, "orphan last line ('%s') — rebalance the break" % cue["lines"][-1])
            weak = WEAK_ENDINGS.get(lang, set())
            for li, line in enumerate(cue["lines"][:-1], 1):
                words = re.findall(r"[A-Za-zÀ-ÿ']+", line)
                if words and words[-1].lower() in weak:
                    add("WARN", "W113", cue, "line %d ends on weak word '%s' — move it down" % (li, words[-1]))
        prev = cue
    return issues, {"cps_cap": cps_cap, "line_budget": line_budget, "usable_width_px": usable_w,
                    "frame_w": args.frame_w, "frame_h": args.frame_h,
                    "font_size": args.font_size, "lang": lang}


def parse_ass(path):
    """Return list of style dicts from a V4+ Styles section."""
    with open(path, "r", encoding="utf-8-sig", errors="replace") as fh:
        lines = [l.rstrip("\n") for l in fh]
    section, info, fmt, styles = "", {}, None, []
    for line in lines:
        s = line.strip()
        if s.startswith("[") and s.endswith("]"):
            section = s.lower()
            continue
        if section == "[script info]":
            if ":" in s:
                k, v = s.split(":", 1)
                info[k.strip().lower()] = v.strip()
        if section == "[v4+ styles]" or section == "[v4 styles]":
            if s.lower().startswith("format:"):
                fmt = [x.strip().lower() for x in s.split(":", 1)[1].split(",")]
            elif s.lower().startswith("style:") and fmt:
                vals = [x.strip() for x in s.split(":", 1)[1].split(",")]
                row = dict(zip(fmt, vals))
                styles.append(row)
    play_x = info.get("playresx", "384")
    play_y = info.get("playresy", "288")
    try:
        play_x, play_y = int(play_x), int(play_y)
    except ValueError:
        play_x, play_y = 0, 0
    return play_x, play_y, styles


def lint_ass(path, args):
    issues = []

    def add(sev, code, msg):
        issues.append({"severity": sev, "code": code, "cue": 0, "timecode": "ASS style", "message": msg})

    try:
        px, py, styles = parse_ass(path)
    except OSError as exc:
        return [{"severity": "ERROR", "code": "E200", "cue": 0, "timecode": "ASS style",
                 "message": "cannot read ASS file: %s" % exc}]
    if (px, py) != (args.frame_w, args.frame_h):
        add("ERROR", "E201", "PlayRes is %dx%d, expected %dx%d" % (px, py, args.frame_w, args.frame_h))
        return issues
    if not styles:
        add("ERROR", "E207", "no styles found in [V4+ Styles]")
        return issues
    for st in styles:
        name = st.get("name", "?")
        try:
            fontsize = float(st.get("fontsize", 0))
            align = int(float(st.get("alignment", 2)))
            ml = int(float(st.get("marginl", 0)))
            mr = int(float(st.get("marginr", 0)))
            mv = int(float(st.get("marginv", 0)))
        except ValueError:
            add("ERROR", "E208", "style '%s' has non-numeric size/margins/alignment" % name)
            continue
        bottom_aligned = align in (1, 2, 3)
        top_aligned = align in (7, 8, 9)
        if bottom_aligned and mv < args.margin_v:
            add("ERROR", "E202", "style '%s' bottom MarginV %d < %d — text enters the bottom UI band" % (
                name, mv, args.margin_v))
        if top_aligned and mv < args.margin_top:
            add("ERROR", "E202", "style '%s' top MarginV %d < %d — text enters the top UI band" % (
                name, mv, args.margin_top))
        if ml < args.margin_l:
            add("ERROR", "E203", "style '%s' MarginL %d < %d" % (name, ml, args.margin_l))
        if mr < args.margin_r:
            add("ERROR", "E204", "style '%s' MarginR %d < %d — action rail covers the right rail" % (
                name, mr, args.margin_r))
        usable = args.frame_w - ml - mr
        if usable < 420:
            add("ERROR", "E206", "style '%s' usable width %d px < 420 px" % (name, usable))
        if fontsize > 64:
            add("WARN", "W205", "style '%s' Fontsize %.0f > 64 px on 1080-wide frame" % (name, fontsize))
        if fontsize < 34:
            add("WARN", "W206", "style '%s' Fontsize %.0f < 34 px may be hard to read on phones" % (name, fontsize))
    return issues


def main(argv=None):
    ap = argparse.ArgumentParser(description="9:16 caption safe-zone / CPS / line-length linter")
    ap.add_argument("srt", help="SRT subtitle file")
    ap.add_argument("--lang", choices=["en", "es", "pt", "ja", "ko", "auto"], default="en")
    ap.add_argument("--frame", default="1080x1920", help="frame size WxH (default 1080x1920)")
    ap.add_argument("--font-size", type=float, default=46.0, help="caption font size in px at 1080 wide (default 46)")
    ap.add_argument("--margin-l", type=int, default=SAFE["left"], help="left margin px (default 120)")
    ap.add_argument("--margin-r", type=int, default=SAFE["right"], help="right margin px (default 300)")
    ap.add_argument("--margin-v", type=int, default=SAFE["bottom"], help="bottom MarginV px (default 672)")
    ap.add_argument("--margin-top", type=int, default=SAFE["top"], help="top MarginV px (default 288)")
    ap.add_argument("--max-lines", type=int, default=2)
    ap.add_argument("--min-dur", type=float, default=0.6, help="minimum cue duration in seconds (default 0.6)")
    ap.add_argument("--max-dur", type=float, default=7.0, help="maximum cue duration in seconds (default 7.0)")
    ap.add_argument("--cps-cap", type=float, default=0, help="override the language CPS cap")
    ap.add_argument("--line-budget", type=int, default=0, help="override the language line-length budget")
    ap.add_argument("--ass", default="", help="also audit an ASS style file for safe-zone margins")
    ap.add_argument("--json", default="", help="write the report as JSON to this path")
    ap.add_argument("--csv", default="", help="write issues as CSV to this path")
    ap.add_argument("--strict", action="store_true", help="treat warnings as failures")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    m = re.match(r"^(\d+)x(\d+)$", args.frame)
    if not m:
        print("error: --frame must look like 1080x1920", file=sys.stderr)
        return 2
    args.frame_w, args.frame_h = int(m.group(1)), int(m.group(2))

    try:
        cues = parse_srt(args.srt)
    except (OSError, ValueError) as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 2
    lang = args.lang
    if lang == "auto":
        lang = detect_lang(cues)
    issues, meta = lint_cues(cues, lang, args)
    if args.ass:
        issues += lint_ass(args.ass, args)

    n_err = sum(1 for i in issues if i["severity"] == "ERROR")
    n_warn = sum(1 for i in issues if i["severity"] == "WARN")
    failed = n_err > 0 or (args.strict and n_warn > 0)
    result = "FAIL" if failed else "PASS"

    if not args.quiet:
        print("caption-safezone-qa v%s" % VERSION)
        print("file   : %s" % args.srt)
        print("profile: %dx%d · usable %d px (margins L%d R%d V%d) · font %g px · lang %s" % (
            args.frame_w, args.frame_h, meta["usable_width_px"], args.margin_l, args.margin_r,
            args.margin_v, args.font_size, lang))
        print("rules  : CPS <= %.0f (%s) · line <= %d or %d px · lines <= %d · cue %.1f-%.1f s" % (
            meta["cps_cap"], PROFILES[lang]["label"], meta["line_budget"], meta["usable_width_px"],
            args.max_lines, args.min_dur, args.max_dur))
        print("cues   : %d   errors: %d   warnings: %d" % (len(cues), n_err, n_warn))
        if issues:
            print("")
            for i in sorted(issues, key=lambda x: (x["cue"], x["code"])):
                where = ("cue %-3d %s" % (i["cue"], i["timecode"])) if i["cue"] else i["timecode"]
                print("  %-5s %-5s %s  %s" % (i["severity"], i["code"], where, i["message"]))
        print("")
        if failed:
            print("RESULT: FAIL — %d error(s), %d warning(s)." % (n_err, n_warn))
        else:
            print("RESULT: PASS — %d cues within the 9:16 safe-zone, CPS and line-length rules%s." % (
                len(cues), (" (%d warning(s))" % n_warn) if n_warn else ""))

    if args.json:
        with open(args.json, "w", encoding="utf-8") as fh:
            json.dump({"version": VERSION, "file": args.srt, "lang": lang, "profile": meta,
                       "summary": {"cues": len(cues), "errors": n_err, "warnings": n_warn},
                       "result": result, "issues": issues}, fh, ensure_ascii=False, indent=2)
    if args.csv:
        with open(args.csv, "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(["severity", "code", "cue", "timecode", "message"])
            for i in issues:
                w.writerow([i["severity"], i["code"], i["cue"], i["timecode"], i["message"]])

    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
