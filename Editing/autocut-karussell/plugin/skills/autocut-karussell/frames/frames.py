"""Pick carousel background frames from the RAW take behind a Autocut Kit project (or any clip).

  python frames.py <autocut-kit project> <out dir> [--n 8] [--ratio 34|45] [--sheet FILE]
  python frames.py --video <clip> <out dir> [--n 8] [--ratio 34|45] [--sheet FILE]

Copy comes from the finished edit; photos come from the raw footage, which still has the pauses between lines.
Candidates sit between words (mouth closed, face still) and just before each kept line starts. Each is scored for
sharpness on the face area; blurry ones are dropped; the sharpest are kept at least 1.5 s apart.
Writes f-<seconds>.jpg (1080 wide) into <out dir> and a numbered contact sheet (--sheet), prints JSON
[{src: "<prefix><file>", label, t, sharp}] for carousels.json.
"""
import argparse, concurrent.futures as cf, json, os, re, shutil, subprocess, sys

import numpy as np

AUTOCUT_KIT = os.path.expanduser(os.environ.get("AUTOCUT_KIT_HOME", "~/autocut-kit"))
SMALL = 216          # scoring width
MIN_GAP = 0.06       # shortest pause between words worth a frame
SPACING = 1.5        # picked frames at least this far apart (seconds)
CAP = 140            # most candidates scored


def tool(name):
    for p in (os.path.join(AUTOCUT_KIT, "tools", "bin", name), shutil.which(name)):
        if p and os.path.exists(p):
            return p
    sys.exit(f"frames: {name} not found. Run Autocut Kit setup first (/autocut-kit:autocut-kit-setup).")


FFMPEG, FFPROBE = tool("ffmpeg"), tool("ffprobe")


def die(msg):
    print("frames: " + msg, file=sys.stderr)
    sys.exit(2)


def probe(path):
    r = subprocess.run([FFPROBE, "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height:format=duration",
                        "-of", "json", path], capture_output=True, text=True)
    if r.returncode:
        die(f"can't read the video {path}")
    j = json.loads(r.stdout)
    s = j["streams"][0]
    return int(s["width"]), int(s["height"]), float(j["format"]["duration"])


def read_project(proj):
    ed = os.path.join(proj, "edit.py")
    if not os.path.exists(ed):
        die(f"{proj} isn't a Autocut Kit project (no edit.py). Use --video with the raw clip instead.")
    text = open(ed, encoding="utf-8").read()
    m = re.search(r"^SRC\s*=\s*([\"'])(.*?)\1", text, re.M)
    if not m:
        die(f"{ed} has no SRC line, so the raw take is unknown. Use --video with the raw clip.")
    src = m.group(2)
    if not os.path.exists(src):
        die(f"the raw take isn't where the project says: {src}. Ask for the raw clip and use --video.")
    boxes = {k: tuple(map(int, v)) for k, *v in re.findall(r"\"(CLOSE|WIDE)\"\s*:\s*\((\d+),\s*(\d+),\s*(\d+),\s*(\d+)\)", text)}
    keep = []
    km = re.search(r"^KEEP\s*=\s*\[(.*?)\]", text, re.M | re.S)
    if km:
        keep = [(float(a), float(b)) for a, b in re.findall(r"\(\s*([\d.]+)\s*,\s*([\d.]+)\s*\)", km.group(1))]
    words = []
    wp = os.path.join(proj, "words.json")
    if os.path.exists(wp):
        for w in json.load(open(wp, encoding="utf-8")):
            if isinstance(w.get("src"), (int, float)):
                words.append((float(w["src"]), float(w["src"]) + max(0.0, float(w["end"]) - float(w["start"]))))
    words.sort()
    return src, boxes.get("CLOSE") or boxes.get("WIDE"), keep, words


def candidates(words, keep, duration):
    """Times worth scoring. Only pauses inside a kept line count: the stretches between kept lines are the cut
    retakes and walk-offs, where the creator may be mid-word or out of frame."""
    def line(t):
        return next((i for i, (a, b) in enumerate(keep) if a - 0.05 <= t <= b + 0.05), None) if keep else 0
    ts = []
    for (s0, e0), (s1, _) in zip(words, words[1:]):
        if s1 - e0 < MIN_GAP or line(e0) is None or line(e0) != line(s1):
            continue
        ts.append((e0 + s1) / 2)
        t = e0 + 0.1
        while t < s1 - 0.1:
            ts.append(t)
            t += 0.2
    for a, _ in keep:
        ts += [a - 0.25, a - 0.5]
    if not ts:  # no transcript: even spread over the clip
        ts = [x * 0.5 for x in range(1, int(duration / 0.5))]
    ts = sorted({round(t, 2) for t in ts if 0.05 < t < duration - 0.1})
    if len(ts) > CAP:
        step = len(ts) / CAP
        ts = [ts[int(i * step)] for i in range(CAP)]
    return ts


def crop_box(box, vw, vh, ratio):
    """(w, h, x, y) of the slide-shaped crop: the project's 9:16 framing cut to 4:5 or 3:4, face kept high."""
    x, y, w, h = (box[2], box[3], box[0], box[1]) if box else (0, 0, vw, vh)
    want = 5 / 4 if ratio == "45" else 4 / 3
    if h / w >= want:   # tall: trim height, keep the top-ish (faces sit high)
        ch = round(w * want)
        return w, ch, x, y + round((h - ch) * 0.35)
    cw = round(h / want)  # wide: trim width, centred
    return cw, h, x + (w - cw) // 2, y


def grab(src, t, crop, width, gray=True):
    w, h, x, y = crop
    vf = f"crop={w}:{h}:{x}:{y},scale={width}:-2" + (",format=gray" if gray else "")
    cmd = [FFMPEG, "-v", "error", "-ss", f"{t:.3f}", "-i", src, "-frames:v", "1", "-vf", vf]
    if gray:
        r = subprocess.run(cmd + ["-f", "rawvideo", "-"], capture_output=True)
        if r.returncode or not r.stdout:
            return None
        hh = len(r.stdout) // width
        return np.frombuffer(r.stdout[: hh * width], np.uint8).reshape(hh, width).astype(np.float32)
    return cmd


def sharpness(img):
    if img is None:
        return 0.0
    h, w = img.shape
    face = img[int(h * .12):int(h * .62), int(w * .2):int(w * .8)]  # where the face usually is
    lap = face[1:-1, 1:-1] * -4 + face[:-2, 1:-1] + face[2:, 1:-1] + face[1:-1, :-2] + face[1:-1, 2:]
    return float(lap.var())


def pick(scored, n):
    if not scored:
        return []
    med = float(np.median([s for _, s in scored]))
    ok = sorted([(t, s) for t, s in scored if s >= med * 0.4], key=lambda x: -x[1])
    chosen = []
    for spacing in (SPACING, 1.0, 0.5):
        for t, s in ok:
            if len(chosen) >= n:
                break
            if all(abs(t - c) >= spacing for c, _ in chosen):
                chosen.append((t, s))
        if len(chosen) >= n or spacing == 0.5:
            break
    return sorted(chosen)


def sheet(out, files, dest):
    from PIL import Image, ImageDraw
    tw, cols = 270, 4
    thumbs = [Image.open(os.path.join(out, f)).convert("RGB") for f in files]
    th = round(tw * thumbs[0].height / thumbs[0].width)
    rows = (len(thumbs) + cols - 1) // cols
    canvas = Image.new("RGB", (cols * tw, rows * th), "white")
    d = ImageDraw.Draw(canvas)
    for i, im in enumerate(thumbs):
        x, y = (i % cols) * tw, (i // cols) * th
        canvas.paste(im.resize((tw, th)), (x, y))
        d.rectangle([x + 6, y + 6, x + 34, y + 30], fill="black")
        d.text((x + 12, y + 10), str(i), fill="white")
    os.makedirs(os.path.dirname(os.path.abspath(dest)), exist_ok=True)
    canvas.save(dest, quality=82)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("project", nargs="?")
    ap.add_argument("out")
    ap.add_argument("--video")
    ap.add_argument("--n", type=int, default=8)
    ap.add_argument("--ratio", choices=("45", "34"), default="34", help="34 = 1080x1440, the board's default; 45 = 1080x1350")
    ap.add_argument("--sheet", help="where to write the numbered contact sheet (default <out>/sheet.jpg); keep it out of the board's img/ folder")
    ap.add_argument("--prefix", default="img/", help="path the board uses for these files, e.g. img/<carousel id>/")
    a = ap.parse_args()
    if a.video:
        if not os.path.exists(a.video):
            die(f"no video at {a.video}")
        src, box, keep, words = a.video, None, [], []
    elif a.project:
        src, box, keep, words = read_project(os.path.expanduser(a.project))
    else:
        die("give a Autocut Kit project folder or --video <clip>")
    vw, vh, dur = probe(src)
    crop = crop_box(box, vw, vh, a.ratio)
    ts = candidates(words, keep, dur)
    with cf.ThreadPoolExecutor(6) as ex:
        scores = list(ex.map(lambda t: (t, sharpness(grab(src, t, crop, SMALL))), ts))
    chosen = pick(scores, a.n)
    if not chosen:
        die("couldn't read any frames from the video")
    os.makedirs(a.out, exist_ok=True)
    height = 1350 if a.ratio == "45" else 1440
    res = []
    for t, s in chosen:
        name = f"f-{t:.2f}.jpg"
        cmd = grab(src, t, crop, 1080, gray=False)
        cmd[cmd.index("-vf") + 1] = cmd[cmd.index("-vf") + 1].replace("scale=1080:-2", f"scale=1080:{height}")
        subprocess.run(cmd + ["-q:v", "3", "-y", os.path.join(a.out, name)], check=True)
        res.append({"src": a.prefix.rstrip("/") + "/" + name, "label": f"{int(t // 60)}:{t % 60:04.1f}", "t": t, "sharp": round(s, 1)})
    sheet(a.out, [os.path.basename(r["src"]) for r in res], a.sheet or os.path.join(a.out, "sheet.jpg"))
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
