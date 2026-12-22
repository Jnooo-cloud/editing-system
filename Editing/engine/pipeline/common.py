"""Gemeinsame Helfer für alle Pipeline-Schritte.

Jedes Reel lebt in reels/<id>/ mit einer reel.json. Alle Skripte bekommen das Reel über
`--reel <id>` (oder die Umgebungsvariable REEL). Persönliche Werte kommen aus
config/style-profile.json, unveränderliche Regeln aus config/fixed-rules.json,
Rechner-/Tool-Einstellungen aus config/user-profile.json (legt das Onboarding an).
"""
from __future__ import annotations
import hashlib, json, os, subprocess, sys, time
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BUILD_ID = 'Tmljb2xhcyBEYW1lcml1cywga3VlbmRpZ2VkZWluZW5lZGl0b3IuZGU'   # Paket-Kennung (Server-Kennung der Einrichtung)
CONFIG = ROOT / 'config'
# Werkzeuge aus dem Paketordner (setup.sh) haben Vorrang vor System-Installationen.
os.environ['PATH'] = os.pathsep.join([*([os.environ['ES_FFMPEG_DIR']] if os.environ.get('ES_FFMPEG_DIR') else []), str(ROOT / 'tools' / 'bin'), str(ROOT / 'tools' / 'node' / 'bin'), os.environ.get('PATH', '')])
os.environ.setdefault('PLAYWRIGHT_BROWSERS_PATH', str(ROOT / 'tools' / 'playwright'))


def load(p):
    return json.loads(Path(p).read_text())


def save(p, data):
    p = Path(p); p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, indent=1, ensure_ascii=False))
    return p


def _cfg(name, fallback=None):
    p = CONFIG / name
    if p.exists():
        return load(p)
    if fallback and (CONFIG / fallback).exists():
        return load(CONFIG / fallback)
    raise SystemExit(f'{p} fehlt. Zuerst die Einrichtung durchführen (zsh pipeline/setup.sh legt es aus der Vorlage an).')


USER = _cfg('user-profile.json', 'user-profile.template.json')
STYLE = _cfg('style-profile.json', 'style-profile.template.json')
FIXED = _cfg('fixed-rules.json')


def tool_path(key, default):
    v = USER.get('paths', {}).get(key) or default
    v = Path(os.path.expanduser(v))
    return v if v.is_absolute() else ROOT / v


PARAKEET = tool_path('parakeet_model', 'tools/models/parakeet-tdt-0.6b-v3')
SFX_DIR = tool_path('sfx_dir', 'assets/sfx')


VERSIONED = ('prepared-enhanced.json', 'prepared-orig.json', 'timeline.json', 'visuals.json', 'sound-events.json', 'sound-plan.json',
             'EDIT-PLAN.frozen.json', 'style-profile.frozen.json')


def sig(p):
    """Fingerabdruck einer Datei: Inhalt-Hash für kleine Dateien, Größe+Zeit für große Medien."""
    p = Path(p)
    if not p.exists():
        return None
    st = p.stat()
    if st.st_size < 50_000_000:
        return hashlib.sha1(p.read_bytes()).hexdigest()[:16]
    return f'{st.st_size}-{int(st.st_mtime)}'


class Reel:
    def __init__(self, rid: str, version: str | None = None):
        self.id = rid
        self.dir = ROOT / 'reels' / rid
        if not (self.dir / 'reel.json').exists():
            raise SystemExit(f'{self.dir}/reel.json fehlt. Vorlage: templates/reel.template.json')
        self.cfg = load(self.dir / 'reel.json')
        fr = Fraction(self.cfg.get('fps', '30000/1001'))
        self.fps_frac = fr
        self.fps = float(fr)
        self.media = Path(os.path.expanduser(self.cfg['media_dir']))
        # Format: reel.json -> format "hoch" | "quer" | "auto" (aus dem ersten Kameraclip; new_reel.py trägt es fest ein).
        # Fehlt der Eintrag (Reels aus Version 1.0), bleibt es Hochformat. Größe "auto" (Standard): 4K-Material = 2160x3840 bzw. 3840x2160,
        # sonst 1080x1920 bzw. 1920x1080 (fixed-rules.json -> export.resolution).
        fmt = str(self.cfg.get('format', 'hoch')).lower()
        if str(self.cfg.get('width', 'auto')) == 'auto':
            sizes = self._clip_sizes()
            self.quadrat = fmt == 'quadrat'   # Beitragsvideo 1:1 (seit 1.3): dritter Koordinatenraum 1080 x 1080, Material wird zugeschnitten (reel.json -> ausschnitt)
            self.quer = not self.quadrat and (fmt == 'quer' or (fmt == 'auto' and bool(sizes) and sizes[0][0] > sizes[0][1]))
            self.width, self.height = reel_size(*min(sizes, key=min), quer=self.quer, quadrat=self.quadrat) if sizes else ((1080, 1080) if self.quadrat else (1920, 1080) if self.quer else (1080, 1920))
        else:
            self.width, self.height = int(self.cfg['width']), int(self.cfg.get('height', 1920)); self.quer = self.width > self.height; self.quadrat = self.width == self.height
        self.format = 'quadrat' if self.quadrat else 'quer' if self.quer else 'hoch'
        self.base = (1080, 1080) if self.quadrat else (1920, 1080) if self.quer else (1080, 1920)   # Koordinatenraum aller Stil-/Safe-Zone-Werte (px, oben links = 0)
        self.k = min(self.width, self.height) / 1080  # Faktor gegenüber dem Koordinatenraum (4K = 2)
        self.assets = Path(os.path.expanduser(self.cfg.get('assets_dir') or self.media / 'Assets'))
        for sub in ('analysis', 'audio', 'edit', 'preview', 'derived'):
            d = self.dir / sub; d.mkdir(parents=True, exist_ok=True); setattr(self, sub, d)
        self.sr = 48000
        # --- Version: alles, was eine Timeline referenziert, liegt in versions/<V>/ und wird nie von einer anderen Version überschrieben
        vroot = self.dir / 'versions'; vroot.mkdir(exist_ok=True); cur = vroot / 'CURRENT'
        self.version = version or (cur.read_text().strip() if cur.exists() else 'V1')
        if not cur.exists():
            cur.write_text(self.version)
        self.vdir = vroot / self.version
        for sub in ('edit', 'audio', 'fusion'):
            d = self.vdir / sub; d.mkdir(parents=True, exist_ok=True)
        self.vedit, self.vaudio, self.fusion = self.vdir / 'edit', self.vdir / 'audio', self.vdir / 'fusion'
        # Bildkopie (version.py new --copy-timeline): der Ton gehört weiter der Quellversion -> nur lesen
        # Dialog (audio_version) und Soundmix (sound_version) werden getrennt vererbt: eine Kopie kann eigenes Sounddesign
        # bekommen, und deren Kopien erben dann diesen Mix, nicht den der Ur-Version.
        tj = load(self.vedit / 'timeline.json') if (self.vedit / 'timeline.json').exists() else {}
        av, sv = tj.get('audio_version'), tj.get('sound_version') or tj.get('audio_version')
        self.audio_read = vroot / av / 'audio' if av else self.vaudio
        self._sound_inherited = vroot / sv / 'audio' / 'sounddesign' if sv else self.vaudio / 'sounddesign'

    def assert_not_exported(self, what='Änderung'):
        self.assert_writable()
        if (self.vedit / 'exports.json').exists() or f'16_render@{self.version}' in self._state()['steps']:
            raise SystemExit(f'{self.version} wurde schon exportiert. {what} = neue Version (version.py new <V> [--copy-timeline "<Name>"]).')

    def assert_audio_writable(self):
        """Dialog-Ton (Schritt 10) nur in einer Version mit eigenem Ton, die noch nicht exportiert ist."""
        self.assert_not_exported('Tonänderung')
        if self.audio_read != self.vaudio:
            raise SystemExit(f'{self.version} ist eine Bildkopie; ihr Dialog-Ton gehört {self.audio_read.parent.name}. Takes/Timing ändern = neue Version '
                             f'ohne --copy-timeline (version.py new <V>), dann ab Schritt 10. Nur Sounds/Musik: Schritt 14 geht auch in der Kopie.')

    @property
    def sound_dir(self):
        """Sounddesign dieser Version: eigenes (Schritt 14 lief hier) oder das der Quellversion (reine Bildkopie)."""
        own = self.vaudio / 'sounddesign'
        return own if (own / 'final-mix-master.wav').exists() else self._sound_inherited

    # --- versions ----------------------------------------------------------
    @property
    def approval(self):
        p = self.vdir / 'APPROVAL.json'
        return load(p) if p.exists() else {}

    def assert_writable(self):
        if self.approval.get('locked'):
            raise SystemExit(f'Version {self.version} ist abgenommen und gesperrt. Neue Version: '
                             f'zsh pipeline/run version.py --reel {self.id} new <V> --from {self.version}')

    def freeze_plan(self):
        """Schnittplan und Stilprofil so einfrieren, wie sie für diese Version benutzt wurden."""
        self.assert_writable()
        save(self.vedit / 'EDIT-PLAN.frozen.json', self.plan)
        save(self.vedit / 'style-profile.frozen.json', STYLE)

    # --- sources -------------------------------------------------------
    def _clip_sizes(self):
        """[Breite, Höhe] der Kameraclips, so wie man sie sieht (Drehung aus den Metadaten eingerechnet), in Clip-Reihenfolge."""
        mc = self.dir / 'analysis' / 'media-check.json'
        got = load(mc)['clips'] if mc.exists() else {}
        sizes = [got[c['name']]['size'] for c in self.cfg.get('clips', []) if got.get(c['name'], {}).get('size')]
        if not sizes:
            for c in self.cfg.get('clips', []):
                p = Path(c['file']); s = probe_size(p if p.is_absolute() else self.media / p)
                if s: sizes.append(s)
        return sizes

    @property
    def clips(self):
        return self.cfg['clips']

    def clip_cfg(self, name):
        return next(c for c in self.clips if c['name'] == name)

    def original_clip_file(self, name):
        p = Path(self.clip_cfg(name)['file'])
        return p if p.is_absolute() else self.media / p

    def clip_file(self, name):
        """Datei, mit der geschnitten wird: normalisierte Arbeitskopie (Mediencheck, Schritt 1) oder Original."""
        mc = self.analysis / 'media-check.json'
        if mc.exists():
            w = load(mc).get('clips', {}).get(name, {}).get('work_file')
            if w:   # seit 26.11.2026 relativ zum Reel-Ordner; ältere Angaben sind volle Pfade, die nach einem Umzug des Ordners ins Leere zeigen
                p = Path(w) if Path(w).is_absolute() else self.dir / w
                if not p.exists() and f'/reels/{self.id}/' in str(w): p = self.dir / str(w).split(f'/reels/{self.id}/', 1)[1]
                return p
        return self.original_clip_file(name)

    def require_media_ok(self):
        """Quellframes werden in der Reel-Framerate gerechnet -> nur mit bestandenem Mediencheck (Schritt 1) weiter."""
        mc = self.analysis / 'media-check.json'
        bad = [n for n, i in load(mc)['clips'].items() if i['decision'] != 'ok'] if mc.exists() else ['Mediencheck fehlt']
        if bad:
            raise SystemExit(f'Mediencheck (Schritt 1) nicht bestanden: {bad}. Zuerst 01_extract_audio.py ausführen/klären.')

    def audio_stream(self, name):
        return int(self.clip_cfg(name).get('audio_stream', 0))

    def orig_wav(self, clip):
        return self.audio / f'{clip}-orig.wav'

    def analysis_wav(self, clip):
        return self.audio / f'{clip}-analysis.wav'

    def asset(self, name):
        """Asset aus dem Reel-Assetordner, derived/ oder absoluter Pfad."""
        p = Path(os.path.expanduser(name))
        if p.is_absolute():
            return p
        for base in (self.derived, self.assets, self.dir):
            if (base / name).exists():
                return base / name
        raise FileNotFoundError(f'Asset {name} weder in {self.derived} noch in {self.assets}')

    # --- plan files ------------------------------------------------------
    def _edit_path(self, name):
        return (self.vedit if name in VERSIONED else self.edit) / name

    def edit_json(self, name, default=None):
        p = self._edit_path(name)
        if not p.exists():
            if default is not None:
                return default
            raise SystemExit(f'{p} fehlt (vorheriger Schritt? Version {self.version})')
        return load(p)

    def save_edit(self, name, data):
        if name in VERSIONED:
            self.assert_writable()
        return save(self._edit_path(name), data)

    @property
    def plan(self):
        return self.edit_json('EDIT-PLAN.json')

    # --- Fortschritt / veraltete Ableitungen --------------------------------
    def _state(self):
        p = self.dir / 'state.json'
        return load(p) if p.exists() else {'steps': {}}

    def _rel(self, p):
        p = Path(p)
        try:
            return str(p.resolve().relative_to(self.dir.resolve()))
        except ValueError:
            return str(p)

    def _abs(self, r):
        p = Path(r)
        return p if p.is_absolute() else self.dir / p

    def record(self, step, inputs=(), outputs=(), versioned=False):
        """Schritt als erledigt vermerken, mit Fingerabdrücken der Ein- und Ausgaben (reels/<id>/state.json)."""
        st = self._state(); key = f'{step}@{self.version}' if versioned else step
        st['steps'][key] = {'time': time.strftime('%Y-%m-%d %H:%M:%S'), 'version': self.version,
                            'inputs': {self._rel(p): sig(p) for p in inputs}, 'outputs': {self._rel(p): sig(p) for p in outputs}}
        save(self.dir / 'state.json', st)

    def stale_steps(self):
        """{schritt: grund} für alle Schritte, deren Eingaben sich seit dem Lauf geändert haben (transitiv)."""
        steps = self._state()['steps']; stale = {}
        for key, s in sorted(steps.items(), key=lambda kv: kv[1]['time']):
            for r, h in s['inputs'].items():
                cur = sig(self._abs(r))
                if cur != h:
                    stale[key] = f'{r} geändert'; break
                prod = next((k for k, o in steps.items() if r in o['outputs'] and k in stale), None)
                if prod:
                    stale[key] = f'{r} kommt aus veraltetem Schritt {prod}'; break
        return stale

    def guard(self, inputs):
        """Abbrechen, wenn eine Eingabe aus einem veralteten Schritt stammt (statt still Altes weiterzuverwenden)."""
        stale = self.stale_steps(); steps = self._state()['steps']
        for p in inputs:
            r = self._rel(p)
            for k, s in steps.items():
                if r in s['outputs'] and k in stale:
                    raise SystemExit(f'{r} ist veraltet ({stale[k]}). Zuerst Schritt {k.split("@")[0]} erneut ausführen '
                                     f'(Übersicht: zsh pipeline/run status.py --reel {self.id}).')

    def require_step(self, step, outputs):
        """Abbrechen, wenn `step` nie sauber durchlief oder eine Ausgabe danach von außen ersetzt wurde
        (z. B. eine Datei, die ein abgebrochener Lauf halb geschrieben hat)."""
        s = self._state()['steps'].get(step)
        for p in outputs:
            if not s or s['outputs'].get(self._rel(p)) != sig(p):
                raise SystemExit(f'{self._rel(p)} stammt nicht aus einem erfolgreichen Lauf von Schritt {step}. '
                                 f'Zuerst Schritt {step} erneut ausführen (Übersicht: zsh pipeline/run status.py --reel {self.id}).')

    def _fp(self, inputs, params):
        return {'inputs': {self._rel(p): sig(p) for p in inputs}, 'params': json.loads(json.dumps(params or {}))}

    def fresh(self, out, inputs, params=None):
        """True, wenn `out` existiert und aus genau diesen Eingaben UND Verarbeitungsparametern entstanden ist (Sidecar <out>.src.json)."""
        out = Path(out); side = out.with_name(out.name + '.src.json')
        return out.exists() and side.exists() and load(side) == self._fp(inputs, params)

    def mark_fresh(self, out, inputs, params=None):
        out = Path(out); save(out.with_name(out.name + '.src.json'), self._fp(inputs, params))


def reel_from_argv(argv=None) -> tuple[Reel, list[str]]:
    argv = list(sys.argv[1:] if argv is None else argv)
    rid = os.environ.get('REEL'); ver = os.environ.get('REEL_VERSION')
    if '--reel' in argv:
        i = argv.index('--reel'); rid = argv[i + 1]; del argv[i:i + 2]
    if '--version' in argv:
        i = argv.index('--version'); ver = argv[i + 1]; del argv[i:i + 2]
    if not rid:
        raise SystemExit(f'Reel fehlt: --reel <id> als zwei getrennte Argumente (Ordnername unter reels/). Empfangen: {sys.argv[1:]}')
    return Reel(rid, ver), argv


# --- audio ---------------------------------------------------------------
def ffmpeg(*args, input=None):
    return subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-y', *map(str, args)], input=input, check=True, capture_output=True)


def decode(path, sr=48000, channels=2, start=None, duration=None, filters=None, stream=0):
    import numpy as np
    cmd = ['ffmpeg', '-nostdin', '-v', 'error'] + (['-ss', str(start)] if start else []) + ['-i', str(path), '-map', f'0:a:{stream}']
    cmd += (['-t', str(duration)] if duration else []) + (['-af', filters] if filters else [])
    raw = subprocess.check_output(cmd + ['-ar', str(sr), '-ac', str(channels), '-f', 'f32le', '-'])
    return np.frombuffer(raw, np.float32).reshape(-1, channels).copy()


def loudness(x, sr=48000, tmpdir=None):
    """Integrierte Lautheit/True Peak. Immer STEREO messen (Mono liest 3 dB zu leise)."""
    import numpy as np, soundfile as sf, tempfile
    x = np.asarray(x, np.float32)
    if x.ndim == 1:
        x = np.stack([x, x], 1)
    fd, name = tempfile.mkstemp(suffix='.wav', dir=tmpdir); os.close(fd); f = Path(name); sf.write(f, x, sr, subtype='FLOAT')   # Griff schließen: Windows löscht keine Datei, die noch offen ist
    r = subprocess.run(['ffmpeg', '-hide_banner', '-nostats', '-i', str(f), '-af', 'loudnorm=I=-10:TP=-1:LRA=11:print_format=json', '-f', 'null', '-'],
                       capture_output=True, text=True, check=True)
    f.unlink()
    e = r.stderr
    return json.loads(e[e.rfind('{'):e.rfind('}') + 1])


def words(reel, clip):
    """[wort, start_s, ende_s] aus der Parakeet-Transkription eines Clips."""
    d = load(reel.analysis / 'parakeet' / f'{clip}.json'); out = []
    for s in d['sentences']:
        for t in s['tokens']:
            if t['text'].startswith(' ') or not out:
                out.append([t['text'].strip(), t['start'], t['end']])
            else:
                out[-1][0] += t['text']; out[-1][2] = t['end']
    return out


def parakeet():
    os.environ.update(HF_HUB_OFFLINE='1', HF_HUB_DISABLE_TELEMETRY='1')
    import mlx.core as mx
    from parakeet_mlx import from_pretrained
    if not PARAKEET.exists():
        raise SystemExit(f'Parakeet-Modell fehlt: {PARAKEET}. pipeline/setup.sh ausführen.')
    return from_pretrained(str(PARAKEET), dtype=mx.bfloat16), mx


def overlap_frames(fps):
    """Überlappung ist eine ZEIT (bei 29,97 fps getestet: 8 Frames vor, 1 Frame Nachklang) -> auf die Reel-Framerate umrechnen."""
    ov = FIXED['overlap']
    return max(1, round(ov['advance_s'] * fps)), max(1, round(ov['post_s'] * fps))


def cut_frames(fps):
    """Alle festen Schnitt-Zeiten in Frames der Reel-Framerate: advance/post (Überlappung), tail (Nachlauf je Segment),
    fade (Ausblende des alten Tons), lead (Start-Vorlauf), start_fade (Einblendung ab Frame 0). Bei 29,97 fps: 8/1/3/1/1/3."""
    ov, sl = FIXED['overlap'], FIXED.get('start_lead', {})
    adv, post = overlap_frames(fps)
    return {'advance': adv, 'post': post, 'tail': round(ov.get('tail_s', 0) * fps), 'fade': max(1, round(ov.get('fade_s', ov['post_s']) * fps)),
            'lead': round(sl.get('lead_s', 0) * fps), 'start_fade': max(1, round(sl.get('fade_s', sl.get('lead_s', 0)) * fps))}


def reel_size(width, height, quer=False, quadrat=False):
    """Arbeits-/Exportgröße aus dem Material: 4K nur, wenn die kurze Seite der Quelle >= 2160 px ist. quer = Querformat (16:9), quadrat = 1:1."""
    s = (2160, 3840) if min(width, height) >= 2160 else (1080, 1920)
    return (s[0], s[0]) if quadrat else s[::-1] if quer else s


def probe_size(path):
    """[Breite, Höhe] eines Videos, wie man es sieht (iPhone-Hochformat steht als 1920x1080 mit Drehung 90 in der Datei). None = nicht lesbar."""
    try:
        st = json.loads(subprocess.check_output(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries',
                                                 'stream=width,height:stream_tags=rotate:stream_side_data=rotation', '-of', 'json', str(path)],
                                                stderr=subprocess.DEVNULL))['streams'][0]
    except Exception:
        return None
    rot = next((int(round(float(d['rotation']))) for d in st.get('side_data_list', []) if 'rotation' in d), int(st.get('tags', {}).get('rotate', 0)))
    return [st['height'], st['width']] if rot % 180 == 90 else [st['width'], st['height']]


# Querformat (16:9, seit 1.1): Randschutz im Raum 1920x1080, falls fixed-rules.json (aus 1.0, selbst angepasst) den Eintrag noch nicht hat
SAFE_QUER = {'box_px': {'x': [96, 1824], 'y': [54, 1010]}, 'caption_max_width_px': 1500, 'glass_word_max_width_px': 1500,
             'title_char_em': 0.36, 'title_half_height_em': 0.29}


# Beitragsvideo (1:1, seit 1.3): Randschutz im Raum 1080 x 1080, falls fixed-rules.json den Eintrag noch nicht hat
SAFE_QUADRAT = {'box_px': {'x': [60, 1020], 'y': [60, 1020]}, 'caption_max_width_px': 900, 'glass_word_max_width_px': 900, 'title_char_em': 0.36, 'title_half_height_em': 0.29}


def safe_zone(reel):
    if getattr(reel, 'quadrat', False): return FIXED.get('safe_zone_1x1', SAFE_QUADRAT)
    return FIXED.get('safe_zone_16x9', SAFE_QUER) if reel.quer else FIXED['safe_zone_9x16']


def style_for(reel):
    """Stilprofil für dieses Video. Im Querformat gelten zusätzlich die Werte aus style-profile.json -> quer (Captions unten als längere
    Zeile, Hook-Text-Lage, kleinere Titel); fehlt der Block (Profil aus 1.0), kommen die Standardwerte aus der Vorlage."""
    block = 'quadrat' if getattr(reel, 'quadrat', False) else 'quer' if reel.quer else None   # 1:1 hat wie das Querformat einen eigenen Block im Stilprofil
    if not block:
        return STYLE
    def merge(a, b):
        return {**a, **{k: merge(a[k], v) if isinstance(v, dict) and isinstance(a.get(k), dict) else v for k, v in b.items() if not k.startswith('_')}}
    over = STYLE.get(block) or load(CONFIG / 'style-profile.template.json').get(block, {})
    return merge(STYLE, over)


def log(*a):
    print(*a, flush=True)


def speicher_gb():
    """Arbeitsspeicher, wo es kein sysctl gibt (Windows, Linux). Unbekannt: 8 GB (ein Prozess). Auf Windows ungeprüft."""
    try:
        if os.name == 'nt':
            import ctypes
            class M(ctypes.Structure): _fields_ = [('l', ctypes.c_ulong), ('last', ctypes.c_ulong), *[(n, ctypes.c_ulonglong) for n in ('phys', 'avail', 'pf', 'apf', 'virt', 'av', 'ext')]]
            m = M(); m.l = ctypes.sizeof(M); ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)); return m.phys / 2 ** 30
        return os.sysconf('SC_PAGE_SIZE') * os.sysconf('SC_PHYS_PAGES') / 2 ** 30
    except Exception: return 8


def motion_workers():
    """Wie viele Render-Prozesse parallel laufen. Jeder Prozess ist ein eigener unsichtbarer Chromium, der einen Frame-Bereich rendert
    (seek(t) ist deterministisch, Ergebnis bitgleich). Gemessen M3 Max, einer frühen Fassung 4K, 57 Frames: 1 = 84 s, 4 = 23 s, 8 = 13 s, 12 = 11 s;
    pro Prozess ca. 1,2 GB RAM (4K). Regel: Performance-Kerne minus 2 (der Mac bleibt bedienbar), höchstens (RAM - 8 GB) / 1,5 GB, 1-12.
    motion_graphics.workers im Stilprofil überschreibt."""
    w = STYLE.get('motion_graphics', {}).get('workers')
    if w: return int(w)
    def sysctl(k, d):
        try: return int(subprocess.run(['sysctl', '-n', k], capture_output=True, text=True).stdout)
        except (ValueError, OSError): return d   # OSError: kein sysctl (Windows)
    perf = sysctl('hw.perflevel0.physicalcpu', (os.cpu_count() or 4) // 2); mem = sysctl('hw.memsize', 0) / 2 ** 30 or speicher_gb()
    return max(1, min(12, perf - 2, int((mem - 8) / 1.5)))
