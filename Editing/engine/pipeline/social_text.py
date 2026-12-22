"""Social-Text „Classic“ (TikTok / Edits) als transparente PNGs, app-genau vermessen.
Beide Apps setzen TikTok Sans OHNE Kerning; dazu die Caption-Stile cinematic/gelb/zweizeilig. Schriften: motion/assets/fonts (SIL OFL). Werte in motion/social-text/presets.json.
Varianten: white, black, outline, outline-inv, box-white, box-black (+ caption = Helvetica-Caption mit weichem Schatten).
Das PNG kommt in Resolve auf eine eigene Spur (Hook-Text V5 / Captions V4), ohne Engine-Render: Textänderung = ein PNG neu (< 1 s).

Als Modul: render([{id, preset, variant, text, cx, cy|baseline, scale, nowrap}], ausgabeordner, dpr) -> {id: pfad}
Direkt:   zsh pipeline/run social_text.py items.json ausgabeordner [--dpr 2]"""
import hashlib, json, os, subprocess, sys, uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ST = ROOT / 'motion' / 'social-text'; NODE = Path(__import__('plattform').node())


def render(items, out, dpr=2):
    """Rendert nur, was fehlt (Dateiname = Hash aus Eintrag + dpr). Liefert {id: Pfad}."""
    out = Path(out); out.mkdir(parents=True, exist_ok=True); paths, todo = {}, []
    for it in items:
        key = hashlib.sha1(json.dumps([it, dpr, (ST / 'presets.json').read_text()], sort_keys=True).encode()).hexdigest()[:10]
        p = out / f"{it['id']}-{key}.png"; paths[it['id']] = p
        if not p.exists():
            todo.append(dict(it, id=p.stem))
    if todo:
        if not NODE.exists():
            raise SystemExit('Text-Renderer fehlt (Node/Chromium): zsh pipeline/setup.sh --motion-only')
        spec = out / f'_items-{os.getpid()}-{uuid.uuid4().hex[:6]}.json'  # eigener Name: die App rendert mehrere Vorschauen gleichzeitig
        spec.write_text(json.dumps(todo, ensure_ascii=False))
        r = subprocess.run([str(NODE), str(ST / 'render.mjs'), str(spec), str(out), '--dpr', str(dpr)], cwd=ST, capture_output=True, text=True)
        spec.unlink()
        if r.returncode:
            raise SystemExit(f'Text-Renderer fehlgeschlagen: {r.stderr[-800:]}')
    missing = [str(p) for p in paths.values() if not p.exists()]
    if missing:
        raise SystemExit(f'Text-PNG fehlt: {missing}')
    return paths


if __name__ == '__main__':
    a = [x for i, x in enumerate(sys.argv[1:]) if not x.startswith('--') and sys.argv[i] != '--dpr']
    d = int(sys.argv[sys.argv.index('--dpr') + 1]) if '--dpr' in sys.argv else 2
    for k, v in render(json.loads(Path(a[0]).read_text()), a[1], d).items():
        print(k, v)
