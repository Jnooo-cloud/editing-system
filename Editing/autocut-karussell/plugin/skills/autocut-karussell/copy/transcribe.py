"""Transcribe a finished video when it has no Autocut Kit project (path 2 without a match).

  python transcribe.py <video>

Prints the words with timestamps, one line per phrase. Uses Autocut Kit's faster-whisper (model "medium").
"""
import sys

from faster_whisper import WhisperModel

if len(sys.argv) != 2:
    sys.exit("usage: transcribe.py <video>")
model = WhisperModel("medium", compute_type="int8")
segs, _ = model.transcribe(sys.argv[1], vad_filter=True)
for s in segs:
    print(f"[{int(s.start // 60)}:{s.start % 60:04.1f}] {s.text.strip()}")
