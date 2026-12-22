"""Wörter mit Zeiten aus einer Stimme (Whisper medium, Deutsch), im Format, das engine/film.py als ton-woerter.json zwischenspeichert.
Läuft mit der Python-Umgebung des Autocut Kit:  ~/autocut-kit/.venv/bin/python woerter.py <filmordner> <ton>
"""
import json, os, subprocess, sys
from pathlib import Path
import numpy as np
from scipy.io import wavfile

f = Path(sys.argv[1]); ton = f / sys.argv[2]
marke = f'{ton.name}:{ton.stat().st_size}:{int(ton.stat().st_mtime)}'
lager = f / 'ton-woerter.json'
if lager.exists() and json.loads(lager.read_text()).get('marke') == marke: sys.exit(0)
wav = f / 'ton-16k.wav'
subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(ton), '-ar', '16000', '-ac', '1', str(wav)], check=True)
sr, pcm = wavfile.read(wav); wav.unlink()
from faster_whisper import WhisperModel
print('Stimme wird erkannt (Whisper medium, Deutsch) …', flush=True)
model = WhisperModel('medium', compute_type='int8')
out, _ = model.transcribe(pcm.astype(np.float32) / 32768.0, language=os.environ.get('CARTOON_SPRACHE', 'de'), word_timestamps=True,
                          vad_filter=False, condition_on_previous_text=False)
ws = [[w.word.strip(), round(w.start, 3), round(w.end, 3)] for s in out for w in s.words if w.word.strip()]
dauer = float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', str(ton)],
                             capture_output=True, text=True).stdout.strip() or 0) or (ws[-1][2] + .5 if ws else 0)
lager.write_text(json.dumps({'marke': marke, 'dauer': dauer, 'woerter': ws}, ensure_ascii=False), encoding='utf-8')
print(' '.join(f'{w[0]}@{w[1]:.2f}' for w in ws))
