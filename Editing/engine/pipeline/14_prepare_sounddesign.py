"""Schritt 14: Musik + SFX als eigene Stems, synchron zu den tatsächlichen Bild-Ereignissen (sound-events.json aus Schritt 12).
Läuft auch in einer Bildkopie (eigenes Sounddesign, Dialog aus der Quellversion), aber nie nach einem Export.
SFX-Cues stehen im EDIT-PLAN pro Beat (`sfx`), Standardwerte je Sound-Art in config/style-profile.json -> sound.kinds.
Ereignisse: card_entry (Karteneinfahrt), markers (jeder rote Balken), word (anchor_word), title, behind (Bild hinter dem Kopf steigt auf), motion (t Sekunden ab Shotstart), transition (automatisch).
Musik: EDIT-PLAN.music {file, start_s}; Pegel relativ zum Dialog, Ducking unter Sprache, Dip unter Drum Roll.
Ergebnis (in der aktuellen Version): versions/<V>/audio/sounddesign/{music,sfx-stem,final-mix-master}.wav + sound-plan.json
Aufruf: zsh pipeline/run 14_prepare_sounddesign.py --reel <id> [--version V2]"""
import json, math, subprocess
import numpy as np, soundfile as sf
from pathlib import Path
from scipy.ndimage import maximum_filter1d, gaussian_filter1d
from common import reel_from_argv, STYLE, FIXED, SFX_DIR, ROOT, loudness, decode, log, cut_frames
from timing import Timing

reel, _ = reel_from_argv()
reel.assert_not_exported('Sound-Änderung'); reel.guard([reel.vedit / 'sound-events.json', reel.vedit / 'timeline.json']); reel.freeze_plan()
T = Timing(reel); tl = reel.edit_json('timeline.json'); prep = reel.edit_json(f'prepared-{tl["mode"]}.json')
SR = 48000; FPS = reel.fps; FR = prep['frames']; N = round(FR / FPS * SR)
A = reel.vaudio / 'sounddesign'; A.mkdir(exist_ok=True)
# Alles Ton-Relevante kommt aus sound-events.json (von Schritt 12): Ereignis-Frames + SFX/Musik aus dem Plan
se = reel.edit_json('sound-events.json'); SND = json.loads(json.dumps(STYLE['sound']))
def _mischen(a, b):
    for k, v in (b or {}).items():
        if isinstance(v, dict) and isinstance(a.get(k), dict): _mischen(a[k], v)
        elif not str(k).startswith('_'): a[k] = v
# Ton aus dem Style des Videos und aus seinen Anpassungen (26.11.2026, Stil-Übernahme misst Sounds und Musikpegel): bisher galt hier nur das Standardprofil
if reel.cfg.get('stil'):
    _sj = ROOT / 'eigene' / 'styles' / Path(str(reel.cfg['stil'])).name / 'stil.json'
    if _sj.exists(): _mischen(SND, (json.loads(_sj.read_text()).get('profil') or {}).get('sound'))
_mischen(SND, (reel.cfg.get('anpassung') or {}).get('sound')); KINDS = SND['kinds']
bytake = {int(k): v for k, v in se['events'].items()}
plan = {'music': se['sound_plan']['music'],
        'beats': [{'take': int(k), 'sfx': v['sfx'], 'motion': {'sfx': v['motion_sfx']}, 'expects': v.get('expects', {})} for k, v in se['sound_plan']['beats'].items()]}
# Fehlen Ereignisse, die der Plan verspricht (z. B. Schritt 12 brach in einem Shot ab), NICHT still weniger Sounds bauen (Test Sam 3.19)
for b in plan['beats']:
    ev, ex = bytake.get(b['take'], {'markers': []}), b['expects']
    lost = [k for k in ('card_entry', 'title') if ex.get(k) and f'{k}_timeline' not in ev] + (['markers'] if len(ev.get('markers', [])) < ex.get('markers', 0) else [])
    if lost:
        raise SystemExit(f"Take {b['take']}: Plan hat {lost}, aber Schritt 12 hat dazu kein Ereignis protokolliert. Zuerst 12_build_visuals.py für diesen Take nachbauen.")
def fit(x, n): return x[:n].copy() if len(x) >= n else np.pad(x, ((0, n - len(x)), (0, 0)))
def fade(x, a=.005, b=.035):
    n = len(x); a = min(n, round(a * SR)); b = min(n, round(b * SR))
    if a: x[:a] *= np.sin(np.linspace(0, np.pi / 2, a))[:, None] ** 2
    if b: x[-b:] *= np.cos(np.linspace(0, np.pi / 2, b))[:, None] ** 2
    return x
def resolve_file(p):
    p = Path(p).expanduser()
    for base in (p if p.is_absolute() else None, SFX_DIR / p, ROOT / 'assets' / p, reel.dir / p):
        if base and base.exists(): return base
    raise SystemExit(f'Sounddatei nicht gefunden: {p}')

dia, _ = sf.read(reel.audio_read / f'roughcut-{tl["mode"]}' / 'dialogue-master-24.wav', always_2d=True); dia = fit(dia.astype(np.float32), N)
DI = float(loudness(dia, tmpdir=A)['input_i'])

# ---------- SFX-Cues aus dem EDIT-PLAN ----------
specs = []
for b in plan['beats']:
    tk = b['take']; ev = bytake.get(tk, {'markers': []})
    cues = list(b.get('sfx', [])) + [dict(c, event='motion') for c in (b.get('motion') or {}).get('sfx', [])]
    for c in cues:
        kind = c['kind']
        if kind not in KINDS and not c.get('file'):
            raise SystemExit(f"Take {tk}: Sound-Art {kind!r} gibt es nicht in style-profile.json -> sound.kinds (oder 'file' angeben)")
        d = dict(KINDS.get(kind, {'frames': 15, 'peak_db': -17})); d.update(c)
        e = c.get('event', 'word')
        if e == 'card_entry':
            if 'card_entry_timeline' not in ev: log(f'Take {tk}: Sound card_entry, aber die Karte steht schon (instant) oder fehlt im Plan -> übersprungen'); continue
            frames = [ev['card_entry_timeline']]
        elif e == 'markers': frames = ev['markers']
        elif e == 'title':
            if 'title_timeline' not in ev: log(f'Take {tk}: kein Titel'); continue
            frames = [ev['title_timeline']]
        elif e == 'behind':
            if 'behind_timeline' not in ev: log(f'Take {tk}: kein Bild hinter dem Kopf, das aufsteigt'); continue
            frames = [ev['behind_timeline']]
        elif e == 'motion': frames = [T.rec_in(tk) + round(c['t'] * FPS)]
        else: frames = [T.word_rec(tk, c['anchor_word'])]
        for f in frames:
            f += d.get('event_offset_frames', 0)
            start = f - d['frames'] if d.get('align') == 'end' else f - d.get('peak_frames', 0)
            specs.append(dict(d, frame=max(0, start), take=tk, why=c.get('why', f'{kind} @ {e} (Take {tk})')))
# Sounds an Schnitten und Einblendungen nach dem Stil (sound.auto, aus der Stil-Übernahme gemessen): Anteil der Stellen gleichmäßig verteilt,
# Spitze auf dem Ereignis, nie dort, wo der Plan schon einen Sound hat (±0,35 s)
import sound_auto
for s_ in sound_auto.setzen(SND.get('auto'), KINDS, specs, [T.rec_in(b['take']) for b in plan['beats'][1:] if b['take'] in T.by_take],
                            [ev[k] for ev in bytake.values() for k in ('card_entry_timeline', 'title_timeline', 'behind_timeline') if k in ev], FPS):
    specs.append(s_)
# Transition (Full -> 50/50): leiser Whoosh, Peak auf dem Schnitt, automatisch (style sound.kinds.transition), außer der Plan hat schon einen
for tk, ev in bytake.items():
    if 'transition_timeline' in ev and 'transition' in KINDS and not any(s['take'] == tk and s.get('kind') == 'transition' for s in specs):
        d = dict(KINDS['transition']); f = ev['transition_timeline']
        specs.append(dict(d, kind='transition', frame=max(0, f - d.get('peak_frames', 0)), take=tk, why=f'Transition Full -> 50/50 (Take {tk})'))
specs.sort(key=lambda s: s['frame'])

# ---------- Musik ----------
M = plan.get('music') or {}
if M.get('file'):
    mpath = resolve_file(M['file'])
    music = fit(decode(mpath, SR, 2, M.get('start_s', 0), N / SR + .1, 'highpass=f=60,lowpass=f=11000,equalizer=f=2600:t=q:w=0.8:g=-4'), N)
    music *= 10 ** ((DI - SND['music_below_dialogue_lu'] - float(loudness(music, tmpdir=A)['input_i'])) / 20)
    block = 480; cnt = math.ceil(N / block); pad = np.pad(dia, ((0, cnt * block - N), (0, 0))); rms = np.sqrt(np.mean(pad.reshape(cnt, block, 2) ** 2, axis=(1, 2)))
    pres = gaussian_filter1d(maximum_filter1d(np.clip((20 * np.log10(rms + 1e-9) - DI + 22) / 10, 0, 1), size=19, mode='nearest'), sigma=5)
    env = -SND['music_duck_db'] * np.interp(np.arange(N) / block, np.arange(cnt), pres)
    t = np.arange(N) / SR
    for s in specs:
        if s.get('music_dip_db'):
            a0, a1 = s['frame'] / FPS, (s['frame'] + s['frames'] + 3) / FPS
            env += -s['music_dip_db'] * np.minimum(np.clip((t - a0) / .12, 0, 1), np.clip((a1 - t) / .12, 0, 1))
    music *= 10 ** (env[:, None] / 20); fade(music, .01, .6)
else:
    log('Keine Musik im EDIT-PLAN (music.file) -> nur Sprache + SFX'); music = np.zeros_like(dia); mpath = None

# ---------- SFX rendern ----------
sfx = np.zeros_like(dia); cues = []
for i, s in enumerate(specs, 1):
    target = s['frames'] / FPS; filt = s.get('filter', 'highpass=f=65,lowpass=f=11500'); src = resolve_file(s['file'])
    if s.get('src_len'):
        tempo = s['src_len'] / target; fs = []; v = tempo
        while v > 2: fs.append(2); v /= 2
        while v < .5: fs.append(.5); v /= .5
        fs.append(v)
        x = decode(src, SR, 2, s.get('src_in', 0), None, f"atrim=duration={s['src_len']},asetpts=PTS-STARTPTS,{filt}," + ','.join(f'atempo={q:.8f}' for q in fs))
    else:
        x = decode(src, SR, 2, s.get('src_in', 0), target, filt)
    x = fit(x, round(target * SR)); fade(x, .004, s.get('fade_out_s', .05)); x *= 10 ** ((s['peak_db'] + SND.get('sfx_gain_db', 0)) / 20) / (np.max(np.abs(x)) + 1e-12)
    at = math.ceil(s['frame'] / FPS * SR); end = min(N, at + len(x)); sfx[at:end] += x[:end - at]
    fn = A / f"{i:02}-{s['kind']}-t{s['take']:02}.wav"; sf.write(fn, x, SR, subtype='PCM_24')
    cues.append(dict(name=fn.stem, kind=s['kind'], frame=s['frame'], frames=s['frames'], peak_dbfs=s['peak_db'], file=str(fn), reason=s['why']))

# Start-Schutz (fixed-rules.json -> start_lead): Musik UND SFX blenden über dieselben Frames ein wie die Stimme (ein
# Benachrichtigungston vor seinem Peak war sonst in Frame 1 hörbar)
CF_ = cut_frames(FPS); LEAD_N = round(CF_['start_fade'] / FPS * SR) if CF_['lead'] else 0
if LEAD_N:
    ramp = np.linspace(0, 1, LEAD_N, endpoint=False)[:, None] ** 1.5; music[:LEAD_N] *= ramp; sfx[:LEAD_N] *= ramp
sf.write(A / 'music.wav', music, SR, subtype='PCM_24'); sf.write(A / 'sfx-stem.wav', sfx, SR, subtype='PCM_24')
mix = dia + music + sfx
i, o = A / '_mix.wav', A / 'final-mix-master.wav'; sf.write(i, mix, SR, subtype='FLOAT')
lim = 10 ** (FIXED['loudness']['bus_limit_dbfs'] / 20)
subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(i), '-af', f'aresample=192000,alimiter=limit={lim:.4f}:attack=5:release=250:level=0:latency=1,aresample=48000', '-c:a', 'pcm_s24le', str(o)], check=True); i.unlink()
fm, _ = sf.read(o, always_2d=True); fm = fit(fm.astype(np.float32), N); sf.write(o, fm, SR, subtype='PCM_24')
h = 480; k = N // h
gr = 20 * np.log10(np.sqrt((mix.mean(1)[:k * h].reshape(k, h) ** 2).mean(1)) + 1e-9) - 20 * np.log10(np.sqrt((fm.mean(1)[:k * h].reshape(k, h) ** 2).mean(1)) + 1e-9)
fin = loudness(fm, tmpdir=A)
rep = dict(frames=FR, music=str(mpath) if mpath else None, dialogue_lufs=DI, cues=cues, final_master=dict(file=str(o), measure=fin, bus_gr_db={'p90': round(float(np.percentile(gr, 90)), 2), 'max': round(float(gr.max()), 2)}),
           listening='Nicht gehört (Tool-Kontext). Hörabnahme durch den Nutzer nötig.')
reel.save_edit('sound-plan.json', rep)
reel.record('14_prepare_sounddesign', [reel.vedit / 'sound-events.json', reel.audio_read / f'roughcut-{tl["mode"]}' / 'dialogue-master-24.wav'],
            [reel.vedit / 'sound-plan.json', o], versioned=True)
log('Cues', len(cues), '| Final I', fin['input_i'], 'TP', fin['input_tp'], '| Bus-Limiter max', rep['final_master']['bus_gr_db']['max'], 'dB')
