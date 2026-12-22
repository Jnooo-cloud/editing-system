"""Zwei Bild-Prüfungen für die Abnahme (Schritt 17), auch einzeln aufrufbar:
- Erstes Bild schwarz: Frame 1 muss ein fertiges Bild sein (Instagram zeigt es als Vorschau, ein Aufblenden aus Schwarz kostet den Hook).
- Standbild: Stellen, an denen sich das Bild länger als 0,5 s gar nicht bewegt (hängender Clip, Motion-Render ohne Frames).
  Ein Screenshot im Vollbild steht absichtlich still, deshalb ist das ein Prüfpunkt und kein Fehler.
Schwellen: fixed-rules.json -> qa.first_frame_min_luma / qa.freeze_min_s / qa.freeze_noise (fehlen sie, gelten die Standardwerte unten).
Vorbild für die Idee: `review` aus bennetts-ai-editor (MIT, github.com/Bennettxai/bennetts-ai-editor), Code ist eigener.
Aufruf einzeln: zsh pipeline/run qa_bild.py "<Datei.mp4>" """
import re, subprocess, sys
import numpy as np

LUMA_MIN = 20      # mittlere Helligkeit 0–255; reines Schwarz liegt bei 16 (Videopegel)
FREEZE_S = 0.5
FREEZE_NOISE = 0.003   # wie stark sich zwei Bilder unterscheiden dürfen und trotzdem als gleich gelten (Kompressionsrauschen)


def first_frame_luma(path):
    """Mittlere Helligkeit des ersten Bildes (0–255)."""
    g = np.frombuffer(subprocess.check_output(['ffmpeg', '-v', 'error', '-i', str(path), '-vf', 'scale=160:-2,format=gray', '-frames:v', '1', '-f', 'rawvideo', '-']), np.uint8)
    return float(g.mean()) if g.size else 0.0


def freezes(path, min_s=FREEZE_S, noise=FREEZE_NOISE):
    """[(start_s, dauer_s)] aller Stellen, an denen das Bild mindestens min_s lang stillsteht."""
    r = subprocess.run(['ffmpeg', '-hide_banner', '-nostats', '-i', str(path), '-an', '-vf', f'scale=270:-2,freezedetect=n={noise}:d={min_s}', '-f', 'null', '-'],
                       capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f'ffmpeg freezedetect: {r.stderr[-400:]}')
    starts = [float(x) for x in re.findall(r'freeze_start: ([\d.]+)', r.stderr)]
    durs = [float(x) for x in re.findall(r'freeze_duration: ([\d.]+)', r.stderr)]
    if len(starts) > len(durs):   # Standbild bis zum Dateiende: ffmpeg meldet dann kein Ende
        total = [float(h) * 3600 + float(m) * 60 + float(s) for h, m, s in re.findall(r'time=(\d+):(\d+):([\d.]+)', r.stderr)]
        durs.append(max(0.0, (total[-1] if total else starts[-1]) - starts[-1]))
    return [(round(a, 2), round(d, 2)) for a, d in zip(starts, durs)]


def check(path, q=None):
    """(fails, review, messwerte) für 17_qa.py."""
    q = q or {}; fails, review = [], []
    luma = first_frame_luma(path)
    if luma < q.get('first_frame_min_luma', LUMA_MIN):
        fails.append(f'Erstes Bild ist schwarz (Helligkeit {luma:.0f} von 255) -> Frame 1 muss ein fertiges Bild sein, kein Aufblenden')
    fr = freezes(path, q.get('freeze_min_s', FREEZE_S), q.get('freeze_noise', FREEZE_NOISE))
    if fr:
        review.append(f'Standbild (Sekunde, Länge): {[list(x) for x in fr]} -> ansehen: gewollt (Screenshot im Vollbild) oder hängt ein Clip/Motion-Render?')
    return fails, review, {'first_frame_luma': round(luma, 1), 'freezes_s': [list(x) for x in fr]}


if __name__ == '__main__':
    f, r, m = check(sys.argv[1])
    print(m); [print('FAIL   ', x) for x in f]; [print('PRÜFEN ', x) for x in r]
    sys.exit(1 if f else 0)
