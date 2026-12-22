"""Keyword-Stacks: Schreibweise im EDIT-PLAN und Render als transparente PNG-Sequenz.

Caption-Eintrag im Beat:  [wort_index, {"stack": "Aber meine Antwort|an sie wird dir *nicht [gefallen]", "align": "R"}]
  - Wörter in Sprechreihenfolge ab wort_index (wie normale Captions), | = neue Zeile, *wort = mittelgroß, [KEYWORD] = das große Wort
  - Text nach dem Keyword steht darunter (z. B. "[500] Dollar"). align: L / R / C (Ausrichtung der kleinen Wörter am Keyword)
  - Die Schreibweise darf vom Transkript abweichen („Claude-Pläne“ statt „Klotpläne“); gezählt wird Wort für Wort.
Nur 4–6× pro Reel, bei den interessantesten Aussagen. Normale Captions bleiben statisch (docs/03).
Render: motion/templates/keyword-stack/stack.html über motion/render.mjs (frames, Alpha), Cache nach Inhalt."""
import hashlib, json, re, shutil, subprocess
from pathlib import Path
from common import ROOT, log

TEMPLATE = ROOT / 'motion' / 'templates' / 'keyword-stack' / 'stack.html'
NODE = Path(__import__('plattform').node())


def parse(text):
    """-> (pre_rows, key, post_rows); Zeilen = Listen von Wörtern (mit * für mittelgroß)."""
    m = re.fullmatch(r'\s*(.*?)\s*\[(.+?)\]\s*(.*?)\s*', text)
    if not m:
        raise SystemExit(f'Keyword-Stack ohne [KEYWORD]: {text!r}')
    rows = lambda t: [r.split() for r in t.split('|') if r.strip()]
    return rows(m[1]), m[2].strip(), rows(m[3])


def count(text):
    pre, key, post = parse(text)
    return sum(len(r) for r in pre) + len(key.split()) + sum(len(r) for r in post)


def spec(text, align, layout, fps, frames, word_frame):
    """word_frame(k) = Frame (relativ zum Clip-Start) des k-ten Wortes des Stacks."""
    pre, key, post = parse(text); k = 0; out = {}
    def take(r):
        nonlocal k
        res = []
        for w in r:
            res.append({'t': w, 'f': max(0, word_frame(k))}); k += 1
        return res
    out['pre'] = [take(r) for r in pre]
    kw = key.split(); kf = max(0, word_frame(k)); k += len(kw)   # mehrteiliges Keyword („500 Dollar“ besser als [500] Dollar)
    out['key'] = {'t': key, 'f': kf}
    out['post'] = [take(r) for r in post]
    out.update(fps=fps, frames=frames, layout=layout, align=align or 'C')
    return out


def render(sp, base_dir, dpr):
    """-> Pfad des ersten Frames (f-0000.png). Gleicher Inhalt = gleicher Ordner (kein neuer Render)."""
    key = hashlib.sha1(json.dumps([sp, dpr, TEMPLATE.read_text()], sort_keys=True).encode()).hexdigest()[:12]
    d = Path(base_dir) / f'stack-{key}'; first = d / 'frames' / 'f-0000.png'; last = d / 'frames' / f"f-{sp['frames'] - 1:04d}.png"
    if last.exists():
        return first
    if not NODE.exists():
        raise SystemExit('Engine fehlt (Node/Chromium): zsh pipeline/setup.sh --motion-only')
    d.mkdir(parents=True, exist_ok=True); shutil.copy(TEMPLATE, d / 'stack.html'); (d / 'spec.json').write_text(json.dumps(sp, ensure_ascii=False))
    r = subprocess.run([str(NODE), str(ROOT / 'motion' / 'render.mjs'), str(d / 'stack.html'), 'frames', str(d / 'frames'), '--dpr', str(dpr)]
                       + (['--w', str(sp['w']), '--h', str(sp['h'])] if sp.get('w') else []),
                       cwd=ROOT / 'motion', capture_output=True, text=True)
    if r.returncode or not last.exists():
        raise SystemExit(f'Keyword-Stack-Render fehlgeschlagen: {(r.stdout + r.stderr)[-800:]}')
    log(f"Keyword-Stack „{sp['key']['t']}“: {sp['frames']} Frames")
    return first
