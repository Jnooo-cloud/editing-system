"""What the creator changed on the board, slide by slide, against what Claude first wrote.

  python edits.py [--home ~/autocut-karussell] [--edits FILE] [--format text|json]

Saved edits come from <home>/edits.json (local board) or --edits PATH: the folder ArtifactData list wrote with
out_dir (<dir>/slides/*.json, <dir>/settings/*.json), or a {"slides": {...}, "settings": {...}} JSON file. Turn what it prints into rules in <home>/LEARNED.md.
"""
import argparse, json, os, sys

HOME = os.path.expanduser(os.environ.get("AUTOCUT_KARUSSELL_HOME", "~/autocut-karussell"))
BASE_FS = {"Hook 1": 7.6, "Hook 2": 7.6, "Body": 6.2, "CTA": 8}
TEXT = ("eb", "hd", "sb", "nt")
LOOK = ("kind", "tone", "tex", "align", "bw", "y", "fs")
NAMES = {"eb": "eyebrow", "hd": "headline", "sb": "sub line", "nt": "handwritten note", "kind": "slide type", "tone": "tone",
         "tex": "texture", "align": "alignment", "bw": "black and white", "y": "text height", "fs": "text size", "img": "photo"}


def original(slide):
    """The slide as first built, with the board's defaults (same as S() in the board)."""
    d = dict(slide.get("d") or {})
    o = {"kind": d.get("kind", "photo"), "img": d.get("img", 0), "bw": d.get("bw", False), "y": d.get("y", 76),
         "tone": d.get("tone", "dark"), "fs": d.get("fs", BASE_FS.get(slide.get("role"), 6.2))}
    o["tex"] = d.get("tex") or ("grain" if o["kind"] == "solid" else "none")
    o["align"] = d.get("align") or ("c" if d.get("center") else "l")
    for k in TEXT:
        o[k] = d.get(k)
    return o


def same(a, b):
    if isinstance(a, (int, float)) and isinstance(b, (int, float)) and not isinstance(a, bool):
        return abs(a - b) < 0.05
    return (a or None) == (b or None)


def diff(cars, saved):
    slides, settings = saved.get("slides") or {}, saved.get("settings") or {}
    out = {}
    for c in cars:
        cid, imgs = c["id"], c.get("images") or []
        label = lambda i: imgs[i]["label"] if isinstance(i, int) and 0 <= i < len(imgs) else f"photo {i}"  # noqa: E731
        changes = []
        n = len(c["slides"])
        for i, s in enumerate(c["slides"]):
            v = slides.get(f"{cid}-{i}")
            if not v:
                continue
            o = original(s)
            for k in TEXT + LOOK:
                if k in v and not same(v[k], o[k]):
                    changes.append({"slide": i, "role": s.get("role"), "field": k, "before": o[k], "after": v[k]})
            if v.get("up"):
                changes.append({"slide": i, "role": s.get("role"), "field": "img", "before": label(o["img"]), "after": "their own upload"})
            elif "img" in v and v["img"] != o["img"]:
                changes.append({"slide": i, "role": s.get("role"), "field": "img", "before": label(o["img"]), "after": v.get("imgLabel") or label(v["img"])})
        added = sorted(int(k.rsplit("-", 1)[1]) for k in slides if k.rsplit("-", 1)[0] == cid and int(k.rsplit("-", 1)[1]) >= n)
        st = settings.get(cid) or {}
        order = st.get("order")
        removed = sorted(set(range(n)) - set(order)) if isinstance(order, list) else []
        moved = isinstance(order, list) and [i for i in order if i < n] != sorted(i for i in order if i < n)
        if changes or added or removed or moved or st.get("ratio") == "45":
            out[cid] = {"reel": c.get("reel"), "angle": c.get("angle"), "changes": changes, "added": added, "removed": removed,
                        "order": order if moved else None, "ratio": st.get("ratio")}
    return out


def text(d, cars):
    if not d:
        return "No edits on the board yet."
    roles = {c["id"]: [s.get("role") for s in c["slides"]] for c in cars}
    lines = []
    for cid, e in d.items():
        lines.append(f"{e['reel']} ({e['angle']}):")
        for ch in e["changes"]:
            lines.append(f"  slide {ch['slide'] + 1} ({ch['role']}), {NAMES.get(ch['field'], ch['field'])}: {ch['before']!r} -> {ch['after']!r}")
        for i in e["removed"]:
            lines.append(f"  removed slide {i + 1} ({roles[cid][i]})")
        for i in e["added"]:
            lines.append(f"  added a slide (new slide {i + 1})")
        if e["order"]:
            lines.append(f"  reordered slides to {[i + 1 for i in e['order']]}")
        if e["ratio"] == "45":
            lines.append("  switched from 3:4 to 4:5")
    return "\n".join(lines)


def load(path):
    """edits.json, a {"slides": {...}, "settings": {...}} dump, or an ArtifactData out_dir tree
    (<dir>/slides/<doc>.json, <dir>/settings/<doc>.json)."""
    if os.path.isdir(path):
        out = {}
        for col in ("slides", "settings"):
            d = os.path.join(path, col)
            for f in sorted(os.listdir(d)) if os.path.isdir(d) else []:
                if f.endswith(".json"):
                    v = json.load(open(os.path.join(d, f), encoding="utf-8"))
                    out.setdefault(col, {})[f[:-5]] = v.get("data", v) if isinstance(v.get("data"), dict) else v
        return out
    return json.load(open(path, encoding="utf-8")) if os.path.exists(path) else {}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--home", default=HOME)
    ap.add_argument("--edits")
    ap.add_argument("--format", choices=("text", "json"), default="text")
    a = ap.parse_args()
    home = os.path.expanduser(a.home)
    cars = json.load(open(os.path.join(home, "carousels.json"), encoding="utf-8"))
    path = a.edits or os.path.join(home, "edits.json")
    saved = load(path)
    d = diff(cars, saved)
    print(json.dumps(d, indent=1, ensure_ascii=False) if a.format == "json" else text(d, cars))


if __name__ == "__main__":
    main()
