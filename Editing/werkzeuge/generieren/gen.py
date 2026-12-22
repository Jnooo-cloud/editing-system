#!/usr/bin/env python3
"""Generieren mit Gemini (Bilder, Video, Stimme, Musik), mit harter Kostensperre.

Jeder Aufruf schätzt vorher die Kosten (eher zu hoch als zu niedrig). Würde das Budget überschritten, bricht er ab,
bevor etwas an Google geht. Das Budget steht in `.generieren/budget.json` im Ordner `Editing System`.
Erhöhen geht nur im Terminal mit Bestätigung (`limit`), senken jederzeit.

  python3 gen.py stand
  python3 gen.py limit <usd>
  python3 gen.py bild   "<prompt>" out.png  [--ref a.png ...] [--format 9:16] [--groesse 1K]
  python3 gen.py video  "<prompt>" out.mp4  [--ref a.png ...] [--dauer 8] [--format 9:16] [--aufloesung 720p]
  python3 gen.py stimme "<text>"   out.wav  [--stimme Kore] [--stil "ruhig"]
  python3 gen.py musik  "<prompt>" out.mp3
  python3 gen.py fal-bild   "<prompt>" out.jpg [--groesse 1080x1920]          (fal.ai, Flux dev)
  python3 gen.py fal-avatar "<prompt>" out.mp4 --bild a.jpg --ton b.mp3     (fal.ai, Kling AI Avatar v2: Bild + Stimme)

Der API-Schlüssel kommt aus dem Schlüsselbund (GEMINI_API_KEY) und wird nie ausgegeben.
Preise: https://ai.google.dev/gemini-api/docs/pricing (Stand Dezember 2026). Ändern sich die Preise, PREISE anpassen.
"""
import base64, contextlib, datetime, fcntl, json, os, subprocess, sys, time, urllib.error, urllib.request

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
BUDGET = os.path.join(ROOT, ".generieren", "budget.json")
API = "https://generativelanguage.googleapis.com/v1beta/interactions"
MODELLE = {"bild": "gemini-3.1-flash-image", "video": "gemini-omni-1.2-flash", "stimme": "gemini-3.8-flash-tts",
           "musik": "lyria-3-clip-preview"}
# Schätzung je Aufruf in USD, mit Aufschlag auf die Preisliste (Bild 1K 0,067, 2K 0,101; Omni 720p 0,07/s,
# 360p 0,023/s, 1080p 0,104/s; Lyria Clip 0,04; TTS 0,00225 je 10 s)
PREISE = {"bild": {"1K": 0.08, "2K": 0.12, "4K": 0.18}, "video_s": {"360p": 0.03, "720p": 0.08, "1080p": 0.12},
          "stimme": 0.01, "musik": 0.05}


def fail(msg, code=1):
    print(msg, file=sys.stderr)
    sys.exit(code)


@contextlib.contextmanager
def budget():
    os.makedirs(os.path.dirname(BUDGET), exist_ok=True)
    with open(BUDGET + ".lock", "w") as lk:
        fcntl.flock(lk, fcntl.LOCK_EX)
        b = json.load(open(BUDGET)) if os.path.exists(BUDGET) else {"cap_usd": 0.0, "spent_usd": 0.0, "log": []}
        yield b
        json.dump(b, open(BUDGET, "w"), indent=1, ensure_ascii=False)


def reserve(kind, est, what):
    with budget() as b:
        if b["spent_usd"] + est > b["cap_usd"] + 1e-9:
            fail(f"BUDGET: {kind} kostet ca. {est:.2f} $, ausgegeben {b['spent_usd']:.2f} von {b['cap_usd']:.2f} $. "
                 f"Abgebrochen, nichts wurde gesendet. Erhöhen nur im Terminal: python3 gen.py limit <usd>", 3)
        b["spent_usd"] = round(b["spent_usd"] + est, 4)
        b["log"].append({"at": datetime.datetime.now().isoformat(timespec="seconds"), "art": kind, "usd": est,
                         "was": what[:120], "status": "läuft"})
        return len(b["log"]) - 1


def settle(i, ok, note=""):
    with budget() as b:
        e = b["log"][i]
        e["status"] = "ok" if ok else "fehler"
        if note:
            e["note"] = note[:200]
        if not ok and note.startswith("HTTP 4"):          # abgelehnt, bevor etwas generiert wurde: nicht berechnet
            b["spent_usd"] = round(b["spent_usd"] - e["usd"], 4)
            e["usd"] = 0.0


def key():
    k = subprocess.run(["security", "find-generic-password", "-a", os.environ.get("USER", ""), "-s", "GEMINI_API_KEY",
                        "-w"], capture_output=True, text=True).stdout.strip()
    if not k:
        fail("Kein GEMINI_API_KEY im Schlüsselbund. Anleitung: Editing/GENERIEREN.md, Abschnitt „So bindest du an“.")
    return k


def call(body, timeout=900):
    req = urllib.request.Request(API, data=json.dumps(body).encode(), method="POST",
                                 headers={"x-goog-api-key": key(), "Content-Type": "application/json",
                                          "Api-Revision": "2026-05-20"})
    try:
        r = json.load(urllib.request.urlopen(req, timeout=timeout))
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"HTTP {e.code}: {e.read().decode(errors='replace')[:400]}")
    t0 = time.time()
    while r.get("status") not in (None, "completed") and time.time() - t0 < timeout:   # lange Läufe: nachfragen
        if r.get("status") in ("failed", "cancelled"):
            raise RuntimeError(f"Status {r.get('status')}: {json.dumps(r)[:400]}")
        time.sleep(8)
        g = urllib.request.Request(f"{API}/{r['id']}", headers={"x-goog-api-key": key(), "Api-Revision": "2026-05-20"})
        r = json.load(urllib.request.urlopen(g, timeout=60))
    return r


def output(r, typ):
    for s in reversed(r.get("steps", [])):
        if s.get("type") == "model_output":
            for c in s.get("content", []):
                if c.get("type") == typ and c.get("data"):
                    return base64.b64decode(c["data"])
    raise RuntimeError(f"Keine {typ}-Ausgabe in der Antwort: {json.dumps(r)[:400]}")


def refs(paths):
    out = []
    for p in paths:
        mime = "image/png" if p.lower().endswith(".png") else "image/jpeg"
        out.append({"type": "image", "data": base64.b64encode(open(p, "rb").read()).decode(), "mime_type": mime})
    return out


def opt(a, name, default=None, many=False):
    vals = [a[i + 1] for i, x in enumerate(a[:-1]) if x == name]
    return vals if many else (vals[-1] if vals else default)


def run(kind, est, what, body, typ, out):
    i = reserve(kind, est, what)
    try:
        data = output(call(body), typ)
    except Exception as e:                                   # noqa: BLE001
        settle(i, False, str(e))
        fail(f"FEHLER {kind}: {e}")
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    open(out, "wb").write(data)
    settle(i, True)
    print(f"{out}  (ca. {est:.2f} $)")


def main():
    a = sys.argv[1:]
    if not a:
        fail(__doc__)
    cmd = a[0]
    if cmd == "stand":
        with budget() as b:
            print(f"ausgegeben ca. {b['spent_usd']:.2f} $ von {b['cap_usd']:.2f} $ "
                  f"({sum(1 for e in b['log'] if e['status'] == 'ok')} Aufrufe ok)")
        return
    if cmd == "limit":
        new = float(a[1])
        with budget() as b:
            if new > b["cap_usd"]:
                if not sys.stdin.isatty():
                    fail("Erhöhen geht nur von Hand im Terminal.", 3)
                if input(f"Budget von {b['cap_usd']:.2f} auf {new:.2f} $ erhöhen? Tippe ja: ").strip().lower() != "ja":
                    fail("Nicht geändert.", 3)
            b["cap_usd"] = new
        print(f"Budget: {new:.2f} $")
        return
    if len(a) < 3:
        fail(__doc__)
    text, out = a[1], a[2]
    if cmd == "bild":
        size = opt(a, "--groesse", "1K")
        body = {"model": MODELLE["bild"], "input": refs(opt(a, "--ref", many=True)) + [{"type": "text", "text": text}],
                "response_format": {"type": "image", "mime_type": "image/png", "aspect_ratio": opt(a, "--format", "9:16"),
                                    "image_size": size}}
        run("bild", PREISE["bild"][size], text, body, "image", out)
    elif cmd == "video":
        dur, res = int(opt(a, "--dauer", "8")), opt(a, "--aufloesung", "720p")
        if not 3 <= dur <= 15:
            fail("--dauer: 3 bis 15 Sekunden")
        body = {"model": MODELLE["video"], "input": refs(opt(a, "--ref", many=True)) + [{"type": "text", "text": text}],
                "response_format": {"type": "video", "aspect_ratio": opt(a, "--format", "9:16"), "resolution": res,
                                    "duration": f"{dur}s"}}
        run("video", round(dur * PREISE["video_s"][res], 4), text, body, "video", out)
    elif cmd == "stimme":
        part = {"type": "text", "text": text}
        if opt(a, "--stil"):
            part["annotations"] = [{"type": "speech_metadata", "style": opt(a, "--stil")}]
        body = {"model": MODELLE["stimme"], "input": [{"type": "user_input", "content": [part]}],
                "response_format": {"type": "audio"}, "generation_config": {"speech_config": [{"voice": opt(a, "--stimme", "Kore")}]}}
        run("stimme", PREISE["stimme"], text, body, "audio", out)
    elif cmd == "musik":
        run("musik", PREISE["musik"], text, {"model": MODELLE["musik"], "input": text}, "audio", out)
    elif cmd == "fal-bild":
        w, h = (int(x) for x in opt(a, "--groesse", "1080x1920").split("x"))
        est = round(w * h / 1e6 * FAL["bild_mp"], 4)
        fal_run("fal-bild", est, text, "fal-ai/flux/dev",
                {"prompt": text, "image_size": {"width": w, "height": h}, "num_images": 1}, out)
    elif cmd == "fal-avatar":
        bild, ton = opt(a, "--bild"), opt(a, "--ton")
        if not (bild and ton):
            fail("fal-avatar braucht --bild <bild> und --ton <audio>")
        secs = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                                     ton], capture_output=True, text=True).stdout.strip())
        fal_run("fal-avatar", round((secs + 1) * FAL["avatar_s"], 4), text, "fal-ai/kling-video/ai-avatar/v2/standard",
                {"image_url": data_uri(bild), "audio_url": data_uri(ton), "prompt": text or "."}, out)
    else:
        fail(__doc__)


# ---- fal.ai (Schlüssel FAL_KEY im Schlüsselbund). Preise: Flux dev 0,025 $/Megapixel, Kling AI Avatar v2 Standard
# 0,0562 $/s (fal.ai/models/<modell>/llms.txt, Stand Dezember 2026), hier mit Aufschlag.
FAL = {"bild_mp": 0.03, "avatar_s": 0.065}


def data_uri(path):
    ext = os.path.splitext(path)[1].lower().lstrip(".")
    mime = {"png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg", "wav": "audio/wav", "mp3": "audio/mpeg"}[ext]
    return f"data:{mime};base64," + base64.b64encode(open(path, "rb").read()).decode()


def fal_run(kind, est, what, model, payload, out):
    k = subprocess.run(["security", "find-generic-password", "-s", "FAL_KEY", "-w"], capture_output=True,
                       text=True).stdout.strip()
    if not k:
        fail("Kein FAL_KEY im Schlüsselbund. Anleitung: Editing/GENERIEREN.md, Abschnitt „So bindest du an“.")
    i = reserve(kind, est, what)
    try:
        req = urllib.request.Request(f"https://fal.run/{model}", data=json.dumps(payload).encode(), method="POST",
                                     headers={"Authorization": f"Key {k}", "Content-Type": "application/json"})
        try:
            r = json.load(urllib.request.urlopen(req, timeout=1200))
        except urllib.error.HTTPError as e:
            raise RuntimeError(f"HTTP {e.code}: {e.read().decode(errors='replace')[:400]}")
        url = (r.get("video") or {}).get("url") or ((r.get("images") or [{}])[0]).get("url")
        if not url:
            raise RuntimeError(f"Keine Datei in der Antwort: {json.dumps(r)[:300]}")
        data = base64.b64decode(url.split(",", 1)[1]) if url.startswith("data:") else urllib.request.urlopen(url, timeout=300).read()
    except Exception as e:                                   # noqa: BLE001
        settle(i, False, str(e))
        fail(f"FEHLER {kind}: {e}")
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    open(out, "wb").write(data)
    settle(i, True)
    print(f"{out}  (ca. {est:.2f} $)")


if __name__ == "__main__":
    main()
