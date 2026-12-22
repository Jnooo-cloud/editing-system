"""Zeigt, welche Video-Encoder dieser Rechner nutzt (Einrichtung unter Windows). Endet mit Fehler, wenn keiner geht.
Aufruf: pipeline\\run.cmd encoder_pruefen.py"""
import plattform
h = plattform.encoder('h264', 12)[1]; v = plattform.encoder('hevc', 35)[1]
print(f'Arbeitskopien und Entwürfe: {h} | fertiges Video: {v}' + ('' if v.startswith('hevc') else ' (kein HEVC-Encoder da, das fertige Video wird H.264)'))
