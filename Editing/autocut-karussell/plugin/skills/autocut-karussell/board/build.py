"""Build the creator's carousel board.

  python build.py [--home ~/autocut-karussell] [--style ~/autocut-kit/style/style.json]

Reads <home>/carousels.json (every carousel, newest first) and the Autocut Kit style pack, writes
<home>/board/index.html next to <home>/board/img/. Publish that folder as the artifact, or serve it with serve.py.
"""
import argparse, json, os, re, shutil, sys, urllib.request
from urllib.parse import quote_plus

HERE = os.path.dirname(os.path.abspath(__file__))
HOME = os.path.expanduser(os.environ.get("AUTOCUT_KARUSSELL_HOME", "~/autocut-karussell"))
AUTOCUT_KIT = os.path.expanduser(os.environ.get("AUTOCUT_KIT_HOME", "~/autocut-kit"))
DEFAULT_STYLE = os.path.join(AUTOCUT_KIT, "style", "style.json")

DEFAULTS = {"dark": "#1E1E1E", "light": "#F4F1EA", "accent": "#C8A15A", "accent_on_light": "#8A6A2A",
            "display": "Instrument Serif", "text": "Inter", "mono": "JetBrains Mono"}
HAND = "Caveat"
ID = re.compile(r"^[A-Za-z0-9_]+$")
KINDS = ("photo", "solid", "shot", "notes", "tweet")
LAYOUT_ID = re.compile(r"^[a-z][a-z0-9-]{1,30}$")
ASSET = re.compile(r"\.(png|jpe?g|webp|svg)$", re.I)
# Safari's PNG export (the iPhone) drops these, so a layout that leans on them looks different once saved
CSS_RULES = [
    (re.compile(r"<|@import|url\(\s*['\"]?(https?:|//|data:text)", re.I), "no HTML, @import or remote url() in the CSS; put images in the layout folder and use url(img/layouts/<id>/file.png)"),
    (re.compile(r"border-(?:top-|bottom-)?(?:left-|right-)?radius", re.I), "border-radius disappears in iPhone exports: use clip-path: inset(0 round 3cqw) or clip-path: circle()"),
    (re.compile(r"mix-blend-mode|backdrop-filter", re.I), "blend modes and backdrop filters don't survive the export"),
    (re.compile(r"background(?:-image)?\s*:[^;{}]*gradient\([^;{}]*gradient\(", re.I), "one gradient per background: iPhone exports keep only the first; use a ::before or ::after for the second"),
    (re.compile(r"position\s*:\s*fixed", re.I), "position: fixed escapes the slide"),
]
CHROME_BAD = re.compile(r"<\s*(script|iframe|object|embed|link|style|meta|form)|\son\w+\s*=|javascript:", re.I)


def lint_layout(lay, folder=None):
    """Problems that keep a layout off the board (an empty list means it's fine)."""
    out = []
    lid = lay.get("id")
    if not isinstance(lid, str) or not LAYOUT_ID.match(lid):
        out.append(f"id {lid!r}: lowercase letters, digits and dashes, 2 to 31 characters, starting with a letter")
    elif lid in KINDS or lid == "diagram":
        out.append(f"id {lid!r} is a built-in layout; pick another name")
    elif folder and lid != folder:
        out.append(f"id {lid!r} must match its folder name {folder!r}")
    if not isinstance(lay.get("label"), str) or not 1 <= len(lay["label"]) <= 20:
        out.append("label: the button name on the board, 1 to 20 characters")
    if lay.get("image", "none") not in ("photo", "shot", "none"):
        out.append("image: photo, shot or none")
    css = lay.get("css", "")
    if not isinstance(css, str) or len(css) > 30000:
        out.append("css: a string under 30,000 characters")
    else:
        for rx, why in CSS_RULES:
            if rx.search(css):
                out.append("css: " + why)
        if css.count("{") != css.count("}"):
            out.append("css: unbalanced braces")
    chrome = lay.get("chrome", "")
    if not isinstance(chrome, str) or len(chrome) > 30000:
        out.append("chrome: a string under 30,000 characters")
    elif CHROME_BAD.search(chrome):
        out.append("chrome: plain HTML and inline SVG only (no scripts, event handlers, iframes, links or styles)")
    if not set(lay.get("hide", [])) <= {"eb", "sb", "nt"}:
        out.append("hide: any of eb, sb, nt")
    return out


def load_layouts(home, status=("kept",), only=None, out_dir=None):
    """The creator's layouts in <home>/layouts/<id>/layout.json. Broken ones are skipped with a note, never fatal.
    Images in a layout's folder that its CSS or chrome uses (img/layouts/<id>/<file>) are copied to <out_dir>/img/layouts/<id>/."""
    root, got = os.path.join(home, "layouts"), []
    if not os.path.isdir(root):
        return got
    for name in sorted(os.listdir(root)):
        if only and name != only:
            continue
        f = os.path.join(root, name, "layout.json")
        if not os.path.isfile(f):
            continue
        try:
            lay = json.load(open(f, encoding="utf-8"))
        except ValueError:
            print(f"build: layouts/{name}/layout.json isn't valid JSON, left off the board", file=sys.stderr)
            continue
        if lay.get("status", "draft") not in status:
            continue
        bad = lint_layout(lay, name)
        if bad:
            print(f"build: layout {name!r} left off the board: " + "; ".join(bad), file=sys.stderr)
            continue
        if out_dir:
            used = (lay.get("css") or "") + (lay.get("chrome") or "")
            for a in os.listdir(os.path.join(root, name)):
                if ASSET.search(a) and f"img/layouts/{name}/{a}" in used:
                    dest = os.path.join(out_dir, "img", "layouts", name)
                    os.makedirs(dest, exist_ok=True)
                    shutil.copyfile(os.path.join(root, name, a), os.path.join(dest, a))
        got.append({k: lay.get(k, d) for k, d in (("id", name), ("label", name), ("image", "none"), ("css", ""), ("chrome", ""),
                                                   ("hide", []), ("align", True), ("y", False), ("flow", False), ("use_for", ""))})
    return got


def hexrgb(h):
    h = h.strip().lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    if not re.fullmatch(r"[0-9A-Fa-f]{6}", h):
        raise ValueError(h)
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def mix(a, b, t):
    """t of colour a, the rest b, as #RRGGBB."""
    return "#%02X%02X%02X" % tuple(round(x * t + y * (1 - t)) for x, y in zip(hexrgb(a), hexrgb(b)))


def color(colors, key):
    v = colors.get(key)
    try:
        hexrgb(v)
        return "#" + v.strip().lstrip("#").upper()
    except (ValueError, AttributeError):
        return DEFAULTS[key]


def family(fonts, key):
    f = (fonts.get(key) or {}).get("family") if isinstance(fonts.get(key), dict) else None
    return f if isinstance(f, str) and re.fullmatch(r"[A-Za-z0-9 ]{2,60}", f) else DEFAULTS[key]


def load_style(path):
    if path and os.path.exists(path):
        try:
            return json.load(open(path, encoding="utf-8"))
        except ValueError:
            print(f"build: {path} isn't valid JSON, using the neutral look", file=sys.stderr)
    return {}


AXES = ("ital,wght@0,400;0,500;0,600;0,700;1,400;1,700", "wght@400;500;600;700", "ital@0;1", "")


def font_spec(fam):
    """The richest weight/italic request Google Fonts accepts for this family (a bad axis fails the whole link)."""
    base = "family=" + quote_plus(fam)
    if os.environ.get("CK_OFFLINE"):
        return base
    for ax in AXES:
        spec = base + (":" + ax if ax else "")
        try:
            req = urllib.request.Request("https://fonts.googleapis.com/css2?" + spec, headers={"User-Agent": "Mozilla/5.0"})
            if urllib.request.urlopen(req, timeout=8).status == 200:
                return spec
        except Exception:
            continue
    return base


def fonts_link(fams):
    links = "\n".join(f'<link rel="stylesheet" crossorigin="anonymous" href="https://fonts.googleapis.com/css2?{font_spec(f)}&display=swap">'
                      for f in fams)
    return '<link rel="preconnect" href="https://fonts.googleapis.com">\n' + links


def check(cars, kinds=KINDS):
    if not isinstance(cars, list):
        sys.exit("build: carousels.json must be a list of carousels")
    seen = set()
    for c in cars:
        cid = c.get("id", "")
        if not ID.match(cid):
            sys.exit(f"build: carousel id {cid!r} must be letters, digits or _ only (it keys the saved edits)")
        if cid in seen:
            sys.exit(f"build: carousel id {cid!r} is used twice")
        seen.add(cid)
        if not c.get("images"):
            c["images"] = [{"src": "", "label": "No photo"}]
        if not c.get("slides"):
            sys.exit(f"build: carousel {cid!r} has no slides")
        for i, sl in enumerate(c["slides"]):
            kind = (sl.get("d") or {}).get("kind", "photo")
            if kind not in kinds:
                sys.exit(f"build: carousel {cid!r} slide {i + 1} has layout {kind!r}; use one of {', '.join(kinds)}")
            img = (sl.get("d") or {}).get("img", 0)
            if not isinstance(img, int) or not 0 <= img < len(c["images"]):
                sys.exit(f"build: carousel {cid!r} slide {i + 1} uses photo {img!r} but it has {len(c['images'])} photos "
                         "(indexes start at 0). Fix the img index.")


def build(home=HOME, style_path=DEFAULT_STYLE, layouts=None):
    """layouts: the creator layouts to put on the board; None means every kept one in <home>/layouts/."""
    style = load_style(style_path)
    colors, fonts = style.get("colors") or {}, style.get("fonts") or {}
    dark, light, accent = color(colors, "dark"), color(colors, "light"), color(colors, "accent")
    on_light = color(colors, "accent_on_light")
    disp, text, mono = family(fonts, "display"), family(fonts, "text"), family(fonts, "mono")
    creator = style.get("creator") or {}
    handle = creator.get("handle") if isinstance(creator.get("handle"), str) else ""
    name = creator.get("name") if isinstance(creator.get("name"), str) else ""

    cars = json.load(open(os.path.join(home, "carousels.json"), encoding="utf-8"))
    out = os.path.join(home, "board")
    os.makedirs(os.path.join(out, "img"), exist_ok=True)
    if layouts is None:
        layouts = load_layouts(home, out_dir=out)
    check(cars, KINDS + tuple(l["id"] for l in layouts))
    # the tweet layout shows their headshot from the style pack (an initial in a circle when there isn't one)
    avatar = ""
    head = os.path.join(os.path.dirname(style_path), "headshot.jpg") if style_path else ""
    if head and os.path.isfile(head):
        shutil.copyfile(head, os.path.join(out, "img", "avatar.jpg"))
        avatar = "img/avatar.jpg"
    data = {"carousels": cars, "handle": handle, "name": name, "avatar": avatar, "layouts": layouts}

    h = open(os.path.join(HERE, "template.html"), encoding="utf-8").read()
    fams = list(dict.fromkeys([disp, text, mono, HAND]))
    rgb = lambda c: ",".join(map(str, hexrgb(c)))  # noqa: E731
    reps = {
        "<!--CK_FONTS-->": fonts_link(fams),
        "/*CK_FONTVARS*/": (f"--serif: '{disp}', Georgia, serif;\n  --display: '{disp}', Georgia, serif;\n"
                            f"  --sans: '{text}', -apple-system, 'Segoe UI', Helvetica, Arial, sans-serif;\n"
                            f"  --mono: '{mono}', ui-monospace, 'SF Mono', Menlo, monospace;\n"
                            f"  --hand: '{HAND}', 'Bradley Hand', cursive;"),
        "/*CK_SLIDEVARS*/": f"--s-dark: {dark}; --s-light: {light}; --s-gold: {accent};",
        "/*CK_DATA*/": "const CK = " + json.dumps(data, ensure_ascii=False).replace("</", "<\\/") + ";",
        "__UI_BRAND__": dark, "__UI_ACCENT__": on_light,
        "__DARK_RGB__": rgb(dark), "__LIGHT_RGB__": rgb(light), "__ACCENT_RGB__": rgb(accent),
        "__DARK_DEEP__": mix(dark, "#000000", .55), "__LIGHT_DEEP__": mix(light, dark, .88),
        "__ACCENT_HEX__": accent[1:], "__ACCENT_ON_LIGHT_HEX__": on_light[1:],
        "__DARK__": dark, "__LIGHT__": light, "__ACCENT__": accent,
    }
    for k, v in reps.items():  # longest keys first matters: __DARK_RGB__ before __DARK__ (dict order above)
        if k not in h:
            sys.exit(f"build: template is missing {k}")
        h = h.replace(k, v)
    left = re.findall(r"__[A-Z_]+__|/\*CK_[A-Z]+\*/", h)
    if left:
        sys.exit(f"build: unfilled placeholders {sorted(set(left))}")

    tmp = os.path.join(out, "index.html.tmp")
    open(tmp, "w", encoding="utf-8").write(h)
    os.replace(tmp, os.path.join(out, "index.html"))
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--home", default=HOME)
    ap.add_argument("--style", default=DEFAULT_STYLE)
    a = ap.parse_args()
    d = build(os.path.expanduser(a.home), os.path.expanduser(a.style))
    print(os.path.join(d, "index.html"))
