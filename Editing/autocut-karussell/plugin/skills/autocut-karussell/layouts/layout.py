"""The creator's own layouts: one folder each in <home>/layouts/<id>/, outside the kit, so updates never touch them.

  python layout.py new <id> <reference image>   start a draft: copies the reference in, writes layout.json
  python layout.py check <id>                   what keeps it off the board (prints OK when nothing)
  python layout.py review <id>                  builds the review board (their slide first, then the test slides)
  python layout.py shot <id>                    screenshots the review board to <id>/review.png for you to look at
  python layout.py keep <id>                    on the board for good; rebuilds the board
  python layout.py drop <id> [note]             off the table; logged so it isn't offered again
  python layout.py list

Steps and rules: LAYOUT.md next to this file.
"""
import glob, json, os, shutil, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "board"))
import build  # noqa: E402

HOME = build.HOME
ROOT = os.path.join(HOME, "layouts")
IMG = (".png", ".jpg", ".jpeg", ".webp")


def die(msg):
    sys.exit("layout: " + msg)


def folder(lid):
    return os.path.join(ROOT, lid)


def read(lid):
    f = os.path.join(folder(lid), "layout.json")
    if not os.path.isfile(f):
        die(f"no layout {lid!r} (expected {f})")
    try:
        return json.load(open(f, encoding="utf-8"))
    except ValueError as e:
        die(f"layouts/{lid}/layout.json isn't valid JSON: {e}")


def write(lid, lay):
    f = os.path.join(folder(lid), "layout.json")
    tmp = f + ".tmp"
    json.dump(lay, open(tmp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    os.replace(tmp, f)


def log(lid, verdict, note=""):
    os.makedirs(ROOT, exist_ok=True)
    f = os.path.join(ROOT, "LOG.md")
    new = not os.path.exists(f)
    with open(f, "a", encoding="utf-8") as fh:
        if new:
            fh.write("| date | layout | verdict | note |\n|---|---|---|---|\n")
        fh.write(f"| {time.strftime('%Y-%m-%d')} | {lid} | {verdict} | {note.replace('|', '/')} |\n")


def cmd_new(lid, ref):
    if not build.LAYOUT_ID.match(lid) or lid in build.KINDS or lid == "diagram":
        die(f"{lid!r}: lowercase letters, digits and dashes, starting with a letter, not a built-in layout name")
    if not os.path.isfile(ref) or not ref.lower().endswith(IMG):
        die(f"the reference must be an image file (png, jpg, webp): {ref}")
    d = folder(lid)
    if os.path.exists(os.path.join(d, "layout.json")) and read(lid).get("status") == "kept":
        die(f"{lid!r} is already one of their layouts; pick another name")
    os.makedirs(d, exist_ok=True)
    ext = os.path.splitext(ref)[1].lower().replace(".jpeg", ".jpg")
    for old in glob.glob(os.path.join(d, "ref.*")):
        os.remove(old)
    shutil.copyfile(ref, os.path.join(d, "ref" + ext))
    write(lid, {"id": lid, "label": lid.replace("-", " ").capitalize()[:20], "image": "none", "css": "", "chrome": "",
                "hide": [], "align": True, "y": False, "use_for": "", "status": "draft", "source": os.path.basename(ref)})
    print(d)


def cmd_check(lid):
    bad = build.lint_layout(read(lid), lid)
    print("OK" if not bad else "\n".join("- " + b for b in bad))
    return not bad


def review_home(lid):
    return os.path.join(folder(lid), "review")


def cmd_review(lid, style=build.DEFAULT_STYLE):
    lay = read(lid)
    bad = build.lint_layout(lay, lid)
    if bad:
        die("fix these first:\n" + "\n".join("- " + b for b in bad))
    tf = os.path.join(folder(lid), "test.json")
    if not os.path.isfile(tf):
        die(f"write {tf} first: {{\"images\": [<frame paths>], \"slides\": [<slide d>, ...]}} (LAYOUT.md, step 4)")
    test = json.load(open(tf, encoding="utf-8"))
    rh = review_home(lid)
    shutil.rmtree(rh, ignore_errors=True)
    img_dir = os.path.join(rh, "board", "img", "review")
    os.makedirs(img_dir)
    refs = glob.glob(os.path.join(folder(lid), "ref.*"))
    images = []
    if refs:
        shutil.copyfile(refs[0], os.path.join(img_dir, "ref" + os.path.splitext(refs[0])[1]))
        images.append({"src": "img/review/ref" + os.path.splitext(refs[0])[1], "label": "Their slide"})
    for j, p in enumerate(test.get("images") or []):
        p = os.path.expanduser(p)
        if not os.path.isfile(p):
            die(f"test image not found: {p}")
        name = f"t{j}{os.path.splitext(p)[1].lower()}"
        shutil.copyfile(p, os.path.join(img_dir, name))
        images.append({"src": "img/review/" + name, "label": f"Photo {j + 1}"})
    off = 1 if refs else 0
    slides = []
    if refs:
        slides.append({"role": "Body", "why": "The slide you sent, for comparison.",
                       "d": {"kind": "shot", "img": 0, "tone": "dark", "nf": True, "sp": "above", "hd": "Their slide", "fs": 5}})
    for j, d in enumerate(test.get("slides") or []):
        d = dict(d, kind=lid)
        d.setdefault("tone", "dark" if j % 2 == 0 else "light")
        if "img" in d:
            d["img"] = d["img"] + off
        slides.append({"role": "Hook 1" if j == 0 else "Body", "why": f"Your {lay.get('label', lid)} layout, {d['tone']}.", "d": d})
    if len(slides) < 2:
        die("test.json needs at least one slide")
    json.dump([{"id": "review", "reel": f"{lay.get('label', lid)} layout", "angle": "Your test", "from": lay.get("source", ""),
                "images": images, "slides": slides}], open(os.path.join(rh, "carousels.json"), "w", encoding="utf-8"), ensure_ascii=False)
    lays = build.load_layouts(HOME, status=("draft", "kept"), only=lid, out_dir=os.path.join(rh, "board"))
    out = build.build(rh, style, layouts=lays)
    print(os.path.join(out, "index.html"))


def find_browser():
    cands = [os.environ.get("CK_BROWSER", "")]
    bf = os.path.join(build.AUTOCUT_KIT, "vendor", "browser-path.txt")
    if os.path.isfile(bf):
        cands.append(open(bf).read().strip())
    cands += ["/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", "/Applications/Chromium.app/Contents/MacOS/Chromium",
              "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge"]
    for exe in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "microsoft-edge"):
        p = shutil.which(exe)
        if p:
            cands.append(p)
    home = os.path.expanduser("~")
    for pat in (".cache/puppeteer/chrome-headless-shell/*/*/chrome-headless-shell", ".cache/puppeteer/chrome/*/*/chrome",
                ".cache/ms-playwright/chromium_headless_shell-*/*/headless_shell", ".cache/ms-playwright/chromium-*/*/chrome",
                os.path.join(build.AUTOCUT_KIT, "browsers", "chromium_headless_shell-*", "*", "headless_shell")):
        cands += sorted(glob.glob(pat if os.path.isabs(pat) else os.path.join(home, pat)))
    return next((c for c in cands if c and os.path.isfile(c) and os.access(c, os.X_OK)), None)


def cmd_shot(lid):
    page = os.path.join(review_home(lid), "board", "index.html")
    if not os.path.isfile(page):
        die(f"run: layout.py review {lid}")
    exe = find_browser()
    if not exe:
        print("NO_BROWSER: no Chrome or Chromium found. Open the review board and look at every slide yourself.")
        return
    out = os.path.join(folder(lid), "review.png")
    if os.path.exists(out):
        os.remove(out)
    args = [exe, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--no-first-run", "--force-device-scale-factor=2",
            "--window-size=1500,1250", "--virtual-time-budget=8000", f"--screenshot={out}", "file://" + page]
    r = subprocess.run(args, capture_output=True, text=True, timeout=120)
    if not os.path.isfile(out):
        print("SHOT_FAILED: " + (r.stderr or r.stdout)[-600:])
        return
    print(out)


def cmd_keep(lid):
    lay = read(lid)
    bad = build.lint_layout(lay, lid)
    if bad:
        die("fix these first:\n" + "\n".join("- " + b for b in bad))
    lay["status"] = "kept"
    lay["kept"] = time.strftime("%Y-%m-%d")
    write(lid, lay)
    shutil.rmtree(review_home(lid), ignore_errors=True)
    for f in ("review.png",):
        if os.path.exists(os.path.join(folder(lid), f)):
            os.remove(os.path.join(folder(lid), f))
    log(lid, "keep")
    if os.path.isfile(os.path.join(HOME, "carousels.json")):
        out = build.build(HOME)
        assets = sorted(os.path.relpath(p, out) for p in glob.glob(os.path.join(out, "img", "layouts", lid, "*")))
        print(os.path.join(out, "index.html"))
        if assets:
            print("publish these too: " + ", ".join(assets))
    else:
        print("kept; it shows on the board from the next carousel")


def cmd_drop(lid, note=""):
    read(lid)
    log(lid, "drop", note)
    dest = os.path.join(ROOT, ".dropped", f"{lid}-{time.strftime('%Y%m%d-%H%M%S')}")
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    shutil.move(folder(lid), dest)
    print(f"dropped (kept a copy in {dest})")


def cmd_list():
    if not os.path.isdir(ROOT):
        print("no layouts yet")
        return
    for name in sorted(os.listdir(ROOT)):
        f = os.path.join(ROOT, name, "layout.json")
        if os.path.isfile(f):
            try:
                lay = json.load(open(f, encoding="utf-8"))
            except ValueError:
                print(f"{name}: broken layout.json")
                continue
            print(f"{name}: {lay.get('label', name)} ({lay.get('status', 'draft')}) {lay.get('use_for', '')}".rstrip())


if __name__ == "__main__":
    a = sys.argv[1:]
    if not a or a[0] not in ("new", "check", "review", "shot", "keep", "drop", "list"):
        print(__doc__)
        sys.exit(1)
    if a[0] == "list":
        cmd_list()
    elif len(a) < 2:
        die(f"{a[0]} needs a layout id")
    elif a[0] == "new":
        if len(a) < 3:
            die("new needs an id and the reference image")
        cmd_new(a[1], os.path.expanduser(a[2]))
    elif a[0] == "check":
        sys.exit(0 if cmd_check(a[1]) else 1)
    elif a[0] == "review":
        cmd_review(a[1])
    elif a[0] == "shot":
        cmd_shot(a[1])
    elif a[0] == "keep":
        cmd_keep(a[1])
    else:
        cmd_drop(a[1], " ".join(a[2:]))
