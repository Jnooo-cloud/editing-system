#!/usr/bin/env python3
"""Style check: does a finished video cut like the inspiration reels its style pack came from?

It measures the video exactly the way onboarding measured the reels (onboarding/refs.py) and compares only what the
edit controls: cuts per minute, median shot, jump cuts and pops per minute, motion, the longest pause and pauses over
0.5 s per minute, the music bed and the loudness. Each value is checked against the span of the reels (widened a
little); speech pace, colours and the speaker are left out (they're the creator's, not the edit's).

Run: PY pipeline/stylecheck.py <project> <video.mp4> [--refs DIR] [--rescore]   (--rescore: compare again, no new measuring)
     PY pipeline/stylecheck.py verdict <project>      after the judge: PASS, FIX (this video) or STOP
  refs: --refs, else the pack's "refs" (style.json), else <project>/style/refs, else $AUTOCUT_KIT_HOME/style/refs
  -> <project>/work/stylecheck/round-N/: mine/ref1/ (sheets and metrics of the video), check.json, report.md
The judge (agents/style-judge.md) reads report.md, the sheets of both, and the pack's STYLE.md.
"""
import glob
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.dirname(HERE)
HOME = os.path.expanduser(os.environ.get("AUTOCUT_KIT_HOME", "~/autocut-kit"))
PY = os.path.join(HOME, ".venv", "bin", "python")

# (key, label, how to read it from metrics.json); per-minute counts are normalised by the analysed length
METRICS = [
    ("cuts_per_min", "cuts per minute", lambda m: m["cuts"]["per_min"]),
    ("median_shot_s", "median shot (s)", lambda m: m["cuts"]["median_shot_s"]),
    ("jumps_per_min", "jump cuts + pops per minute", lambda m: m["jumps_or_pops"]["per_min"]),
    ("motion", "motion energy", lambda m: m["motion"]["energy"]),
    ("longest_pause_s", "longest pause (s)", lambda m: m["speech"]["longest_pause_s"]),
    ("pauses_per_min", "pauses over 0.5 s per minute",
     lambda m: m["speech"]["pauses_over_0_5s"] * 60.0 / max(1.0, m["video"].get("analysed_s") or m["video"]["duration_s"])),
    ("music_bed", "music bed", lambda m: bool(m["audio"]["music_bed"] in (True, "yes"))),
    ("lufs", "loudness (LUFS)", lambda m: m["audio"]["integrated_lufs"]),
]


def find_refs(project, given):
    if given:
        return given
    sj = os.path.join(project, "style", "style.json")
    if os.path.exists(sj):
        r = json.load(open(sj)).get("refs")
        if r and os.path.isdir(os.path.expanduser(r)):
            return os.path.expanduser(r)
    for d in (os.path.join(project, "style", "refs"), os.path.join(HOME, "style", "refs")):
        if glob.glob(os.path.join(d, "ref*", "metrics.json")):
            return d
    sys.exit("No reference analysis found: pass --refs <dir with ref1/, ref2/ ...> or set \"refs\" in style.json.")


def value(fn, m):
    try:
        return fn(m)
    except (KeyError, TypeError):
        return None


def judge_value(v, vals):
    """score 0-10 and in / low / high against the span of the reels, widened by 15% (and a small absolute margin)"""
    vals = [x for x in vals if x is not None]
    if v is None or not vals:
        return None, "n/a"
    if isinstance(v, bool):
        same = all(x == vals[0] for x in vals)
        return (10.0, "in") if (v in vals) else ((0.0, "off") if same else (5.0, "mixed"))
    lo, hi = min(vals), max(vals)
    lo2, hi2 = lo - max(0.15 * abs(lo), 0.05), hi + max(0.15 * abs(hi), 0.05)   # 15% around each end of the span
    if lo2 <= v <= hi2:
        return 10.0, "in"
    edge = lo2 if v < lo2 else hi2
    d = abs(v - edge) / max(abs(edge), 0.1)
    return round(max(0.0, 10 - 20 * d), 1), ("low" if v < lo2 else "high")


PASS, MAX_ROUNDS = 8, 3


def verdict(project):
    """read the latest judge.json: PASS, FIX (this video's fixes) or STOP; profile fixes go to the creator"""
    rounds = sorted(glob.glob(os.path.join(project, "work", "stylecheck", "round-*")), key=lambda d: int(d.rsplit("-", 1)[1]))
    if not rounds:
        sys.exit("run the style check first")
    mins = []
    for d in rounds:
        jp = os.path.join(d, "judge.json")
        if os.path.exists(jp):
            sc = [v for v in json.load(open(jp)).get("scores", {}).values() if isinstance(v, (int, float))]
            mins.append(min(sc) if sc else 0)
    jp = os.path.join(rounds[-1], "judge.json")
    if not os.path.exists(jp):
        sys.exit(f"no judge.json yet: {jp}")
    J = json.load(open(jp))
    low, n = mins[-1], len(rounds)
    for f in J.get("fix_profile", []):
        print(f"FOR THE CREATOR (style pack, only on their yes): {f}")
    if low >= PASS:
        print(f"PASS round {n}: lowest {low}. Deliver.")
    elif n >= MAX_ROUNDS or (len(mins) >= 3 and max(mins[-2:]) <= mins[-3]):
        print(f"STOP round {n}: lowest {low} ({J.get('weakest')}). Deliver and tell the creator plainly what still "
              f"differs from the reels and why.")
    else:
        print(f"FIX round {n}: lowest {low} ({J.get('weakest')}). In edit.py, then render the next version and check again:")
        for f in J.get("fix_video", []):
            print(f"  - {f}")


def main():
    a = sys.argv[1:]
    if a[:1] == ["verdict"] and len(a) == 2:
        return verdict(os.path.abspath(a[1]))
    if len(a) < 2:
        sys.exit(__doc__)
    project, video = os.path.abspath(a[0]), os.path.abspath(a[1])
    refs = find_refs(project, a[a.index("--refs") + 1] if "--refs" in a else None)
    base = os.path.join(project, "work", "stylecheck")
    n = len(glob.glob(os.path.join(base, "round-*"))) + 1
    out = os.path.join(base, f"round-{n}")
    if "--rescore" in a:                                                  # same video, new comparison: reuse the last measurement
        n -= 1
        out = os.path.join(base, f"round-{n}")
    os.makedirs(out, exist_ok=True)
    if "--rescore" not in a or not os.path.exists(os.path.join(out, "mine", "ref1", "metrics.json")):
        subprocess.run([PY, os.path.join(KIT, "onboarding", "refs.py"), os.path.join(out, "mine"), video], check=True,
                       stdout=subprocess.DEVNULL)
    mine = json.load(open(os.path.join(out, "mine", "ref1", "metrics.json")))
    if "--rescore" in a and os.path.exists(os.path.join(out, "check.json")):   # keep the video it was measured on
        video = json.load(open(os.path.join(out, "check.json"))).get("video", video)
    ref_m = [json.load(open(p)) for p in sorted(glob.glob(os.path.join(refs, "ref*", "metrics.json")))]
    skip = set()
    sj = os.path.join(project, "style", "style.json")
    if os.path.exists(sj):                                                # the pack's deliberate differences from its reels
        skip = set((json.load(open(sj)).get("style_check") or {}).get("skip", []))
    rows, scores = [], []
    for key, label, fn in METRICS:
        v, vals = value(fn, mine), [value(fn, m) for m in ref_m]
        sc, st = judge_value(v, vals)
        if key in skip:
            sc, st = None, "skipped (the pack chose this)"
        span = "-" if not [x for x in vals if x is not None] else (
            "/".join(str(x) for x in vals) if isinstance(v, bool) else f"{min(x for x in vals if x is not None):g} to {max(x for x in vals if x is not None):g}")
        rows.append(dict(key=key, label=label, video=v, refs=vals, span=span, status=st, score=sc))
        if sc is not None:
            scores.append(sc)
    overall = round(sum(scores) / len(scores), 1) if scores else None
    C = dict(round=n, video=video, refs=refs, overall=overall, metrics=rows,
             sheets=dict(mine=sorted(glob.glob(os.path.join(out, "mine", "ref1", "sheet-*.jpg"))),
                         mine_captions=sorted(glob.glob(os.path.join(out, "mine", "ref1", "captions-*.jpg"))),
                         refs=sorted(glob.glob(os.path.join(refs, "ref*", "sheet-*.jpg"))),
                         refs_captions=sorted(glob.glob(os.path.join(refs, "ref*", "captions-*.jpg")))))
    json.dump(C, open(os.path.join(out, "check.json"), "w"), indent=1, default=str)
    md = [f"# Style check, round {n}", "", f"video: {video}", f"reels: {refs}", "",
          "| measure | this video | reels | status | score |", "|---|---|---|---|---|"]
    for r in rows:
        md.append(f"| {r['label']} | {r['video']} | {r['span']} | {r['status']} | {r['score'] if r['score'] is not None else '-'} |")
    md += ["", f"overall (measured): {overall}", "",
           f"sheets of this video: {os.path.join(out, 'mine', 'ref1')} (sheet-*.jpg, captions-*.jpg)",
           f"sheets of the reels: {refs}/ref*/ (sheet-*.jpg, captions-*.jpg), summary.md"]
    open(os.path.join(out, "report.md"), "w").write("\n".join(md) + "\n")
    print("\n".join(md[5:7 + len(rows)]))
    print(f"overall {overall}  ->  {out}")


if __name__ == "__main__":
    main()
