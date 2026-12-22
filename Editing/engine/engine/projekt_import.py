"""Editing-Style aus Projektdateien eines Schnittprogramms lesen (24.11.2026, Version 1.3).

Liest, wie jemand schneidet, aus der Projektdatei statt aus dem fertigen Video:
  Premiere Pro   .prproj (gepacktes XML)                       Schnitte, Spuren, Übergänge; Effekte und Texte nur soweit im Klartext
  Final Cut 7    .xml (xmeml), so exportieren Premiere und DaVinci   Schnitte, Zoom-Keyframes, Text-Generatoren, Pegel, Übergänge
  Final Cut Pro  .fcpxml / .fcpxmld                              Schnitte, Zoom, Titel mit Schrift, Pegel, Übergänge
  DaVinci        .drt (Zeitleiste), .otio, .edl                  Schnitte und Spuren; .otio auch Zoom; Effekte in .drt sind nicht lesbar
Dazu, wenn sie daneben liegt: .srt (Captions).

Aus einer oder mehreren Dateien entsteht eine Messung (Mittelwerte mit Streuung) und daraus ein Style in eigene/styles/<name>/
im selben Aufbau wie beim Referenzvideo (docs/14): STIL.md in Klartext, stil.json mit den Werten, die das Programm umsetzt,
messung.json mit allen Zahlen. Was die Datei nicht hergibt, steht als Lücke in STIL.md. Gelesen wird nur, nichts verändert.

Aufruf:  zsh pipeline/run ../engine/projekt_import.py finden "<Ordner>"                      Projektdateien in diesem Ordner auflisten
         zsh pipeline/run ../engine/projekt_import.py lesen "<Datei oder Ordner>" [...] --name <style> [--titel "…"] [--nur-messen]
"""
import gzip, json, re, statistics, struct, sys, time, zipfile
from fractions import Fraction
from pathlib import Path
from urllib.parse import unquote
import xml.etree.ElementTree as ET

HIER = Path(__file__).resolve().parent; ROOT = HIER.parent
ENDUNGEN = {'.prproj': 'Premiere Pro', '.xml': 'XML (Final Cut 7)', '.fcpxml': 'Final Cut Pro', '.fcpxmld': 'Final Cut Pro', '.drt': 'DaVinci Resolve (Zeitleiste)', '.otio': 'OpenTimelineIO', '.edl': 'EDL',
            '.drp': 'DaVinci Resolve (Projekt)', '.aaf': 'AAF'}
NICHT_LESBAR = {'.drp': 'DaVinci-Projektarchiv: bitte in DaVinci die Zeitleiste als .drt oder .xml exportieren.', '.aaf': 'AAF ist ein Binärformat: bitte als XML (Final Cut 7) exportieren.'}
TICKS = 254016000000   # Premiere zählt Zeit in Ticks pro Sekunde


def ort(p):
    """Pfade, die der Nutzer nennt, gelten auch relativ zum Paketordner (pipeline/run wechselt den Arbeitsordner)."""
    p = Path(p).expanduser()
    return p if p.is_absolute() or p.exists() or not (ROOT / p).exists() else ROOT / p


def zeitleiste(quelle, fmt, name='', fps=30.0, breite=0, hoehe=0):
    return {'quelle': str(quelle), 'format': fmt, 'name': name, 'fps': float(fps), 'breite': int(breite or 0), 'hoehe': int(hoehe or 0), 'video': [], 'ton': [], 'texte': [], 'uebergaenge': [], 'effekte': [], 'luecken': []}


def clip(von, bis, q0=None, name='', datei='', zoom=None, pegel=None, an=True):
    """Zeiten in Sekunden. zoom = [Anfang, Ende] als Faktor (1 = Grundgröße des Clips), None wenn unbekannt."""
    return {'von': round(float(von), 4), 'bis': round(float(bis), 4), 'quelle_von': None if q0 is None else round(float(q0), 4), 'name': name or '', 'datei': datei or '', 'zoom': zoom, 'pegel_db': pegel, 'an': an}


# ---------- xmeml (Final Cut 7 XML: Premiere, DaVinci) ----------
def lies_xmeml(pfad):
    wurzel = ET.parse(pfad).getroot(); out = []
    if wurzel.tag != 'xmeml': return None
    for seq in wurzel.iter('sequence'):
        if seq.find('media') is None: continue
        tb = float(seq.findtext('rate/timebase') or 30); fps = tb * 1000 / 1001 if (seq.findtext('rate/ntsc') or '').upper() == 'TRUE' else tb
        sc = seq.find('media/video/format/samplecharacteristics'); Z = zeitleiste(pfad, 'xmeml', seq.findtext('name') or '', fps, sc.findtext('width') if sc is not None else 0, sc.findtext('height') if sc is not None else 0)
        dateien = {}
        def datei(ci):
            f = ci.find('file')
            if f is None: return ''
            if f.find('pathurl') is not None or f.find('name') is not None: dateien[f.get('id')] = unquote((f.findtext('pathurl') or f.findtext('name') or '').replace('file://localhost', '').replace('file://', ''))
            return dateien.get(f.get('id'), '')
        def zahl(x):
            try: return float(x)
            except (TypeError, ValueError): return None
        for art, ziel in (('video', Z['video']), ('audio', Z['ton'])):
            for tr in seq.findall(f'media/{art}/track'):
                spur = []
                for el in tr:
                    if el.tag == 'transitionitem':
                        a, b = zahl(el.findtext('start')), zahl(el.findtext('end'))
                        if a is not None and b is not None and art == 'video': Z['uebergaenge'].append({'bei': round((a + b) / 2 / fps, 3), 'dauer': round((b - a) / fps, 3), 'name': el.findtext('effect/name') or ''})
                        continue
                    if el.tag not in ('clipitem', 'generatoritem'): continue
                    a, b = zahl(el.findtext('start')), zahl(el.findtext('end')); i, o = zahl(el.findtext('in')), zahl(el.findtext('out'))
                    if a is None or a < 0: a = (b - (o - i)) if None not in (b, i, o) else None   # -1 = Kante liegt unter einem Übergang
                    if b is None or b < 0: b = (a + (o - i)) if None not in (a, i, o) else None
                    if a is None or b is None or b <= a: continue
                    zoom = pegel = None; grund = None; text = None
                    for eff in el.iter('effect'):
                        en = eff.findtext('name') or ''; eid = (eff.findtext('effectid') or '').lower()
                        for p in eff.findall('parameter'):
                            pid = (p.findtext('parameterid') or '').lower()
                            if pid == 'scale' and eid in ('basic', 'basicmotion', ''):
                                ks = sorted((zahl(k.findtext('when')), zahl(k.findtext('value'))) for k in p.findall('keyframe')); ks = [k for k in ks if None not in k]
                                v = zahl(p.findtext('value')); zoom = [ks[0][1], ks[-1][1]] if len(ks) >= 2 else [v, v] if v is not None else None
                            elif pid == 'level' and art == 'audio':
                                v = zahl(p.findtext('value'))
                                if v and v > 0:
                                    import math; pegel = round(20 * math.log10(v), 1)
                            elif pid == 'str' and el.tag == 'generatoritem': text = text or {}; text['text'] = p.findtext('value') or ''
                            elif pid in ('fontname', 'font') and el.tag == 'generatoritem': text = text or {}; text['schrift'] = p.findtext('value') or ''
                            elif pid == 'fontsize' and el.tag == 'generatoritem': text = text or {}; text['groesse'] = zahl(p.findtext('value'))
                            elif pid in ('origin', 'center') and el.tag == 'generatoritem': text = text or {}; text['y'] = zahl(p.findtext('value/vert'))
                        if en and eid not in ('basic', 'crop', 'opacity', 'audiolevels', 'audiopan', 'timeremap') and en not in ('Basic Motion', 'Crop', 'Opacity', 'Audio Levels', 'Audio Pan', 'Time Remap', 'Distort') and el.tag == 'clipitem':
                            Z['effekte'].append(en)
                    if el.tag == 'generatoritem' and text and text.get('text', '').strip():
                        Z['texte'].append({'von': round(a / fps, 3), 'bis': round(b / fps, 3), 'text': text['text'].strip(), 'schrift': text.get('schrift'), 'groesse_rel': (text['groesse'] / Z['hoehe']) if text.get('groesse') and Z['hoehe'] else None,
                                           'y_von_unten': None if text.get('y') is None else round(0.5 - text['y'], 3)}); continue
                    spur.append(clip(a / fps, b / fps, None if i is None else i / fps, el.findtext('name') or '', datei(el), zoom, pegel, (el.findtext('enabled') or 'TRUE').upper() != 'FALSE'))
                ziel.append(spur)
        for sp in Z['video']:   # Zoom auf den Grundwert beziehen: der häufigste Anfangswert der Spur gilt als „füllt das Bild“
            ws = [c['zoom'][0] for c in sp if c['zoom']]
            if ws:
                grund = min(ws)
                for c in sp:
                    if c['zoom'] and grund: c['zoom'] = [round(c['zoom'][0] / grund, 4), round(c['zoom'][1] / grund, 4)]
        out.append(Z)
    return out


# ---------- FCPXML (Final Cut Pro, auch aus DaVinci) ----------
def _sek(s):
    if not s: return 0.0
    s = s.strip().rstrip('s')
    return float(Fraction(s)) if '/' in s else float(s)


def lies_fcpxml(pfad):
    pfad = Path(pfad)
    if pfad.is_dir(): pfad = next(iter(sorted(pfad.glob('*.fcpxml'))), pfad / 'Info.fcpxml')
    wurzel = ET.parse(pfad).getroot()
    if wurzel.tag != 'fcpxml': return None
    res = {r.get('id'): r for r in wurzel.find('resources') if r.get('id')} if wurzel.find('resources') is not None else {}; out = []
    def quelle(ref):
        r = res.get(ref)
        if r is None: return ''
        m = r.find('media-rep'); return unquote((m.get('src') if m is not None else r.get('src') or '').replace('file://localhost', '').replace('file://', ''))
    for proj in list(wurzel.iter('project')) or [wurzel]:
        seq = proj.find('sequence') if proj.tag == 'project' else wurzel.find('.//sequence')
        if seq is None: continue
        f = res.get(seq.get('format')); fd = _sek(f.get('frameDuration')) if f is not None and f.get('frameDuration') else 1 / 30
        Z = zeitleiste(pfad, 'fcpxml', proj.get('name') or '', 1 / fd, f.get('width') if f is not None else 0, f.get('height') if f is not None else 0); spuren = {}
        def ref(el):   # <clip> trägt seine Datei in einem <video> oder <audio> darunter
            if el.get('ref'): return el.get('ref')
            m = next((x for x in el if x.tag in ('video', 'audio') and x.get('lane') is None), None); return m.get('ref') if m is not None else None
        def ton(el):
            if el.tag == 'audio': return True
            if el.tag == 'clip': return el.find('video') is None and el.find('audio') is not None
            r = res.get(ref(el)); return r is not None and r.get('hasVideo') != '1'
        def ist_medium(k, el): return k.tag in ('video', 'audio') and el.tag == 'clip' and k.get('lane') is None
        def geh(el, t0, lane, eltern_start):
            for k in el:
                if ist_medium(k, el): continue
                if k.tag in ('asset-clip', 'clip', 'video', 'audio', 'title', 'ref-clip', 'sync-clip', 'mc-clip', 'gap'):
                    a = t0 + _sek(k.get('offset')) - eltern_start; d = _sek(k.get('duration')); ln = int(k.get('lane') or 0) + lane if el.tag != 'spine' else lane; st = _sek(k.get('start'))
                    if k.tag == 'title':
                        ts = next((x for x in k.iter('text-style') if x.get('font')), None); txt = ' '.join(''.join(x.itertext()) for x in k.findall('text')).strip(); pos = k.find('adjust-transform')
                        y = None
                        if pos is not None and pos.get('position'):
                            try: y = float(pos.get('position').split()[1])
                            except (ValueError, IndexError): pass
                        if txt: Z['texte'].append({'von': round(a, 3), 'bis': round(a + d, 3), 'text': txt, 'schrift': ts.get('font') if ts is not None else None,
                                                   'groesse_rel': float(ts.get('fontSize')) / Z['hoehe'] if ts is not None and ts.get('fontSize') and Z['hoehe'] else None, 'y_von_unten': None if y is None else round(0.5 + y / 100, 3)})
                    elif k.tag != 'gap':
                        zoom = None; tr = k.find('adjust-transform')
                        if tr is not None:
                            ks = [x.get('value', '1').split()[0] for p in tr.findall('param') if p.get('name') == 'scale' for x in p.iter('keyframe')]
                            try: zoom = [float(ks[0]), float(ks[-1])] if len(ks) >= 2 else [float(tr.get('scale').split()[0])] * 2 if tr.get('scale') else None
                            except ValueError: zoom = None
                        vol = k.find('adjust-volume'); pegel = None
                        if vol is not None and vol.get('amount'):
                            try: pegel = float(vol.get('amount').replace('dB', ''))
                            except ValueError: pass
                        spuren.setdefault(('ton' if ton(k) else 'video', ln), []).append(clip(a, a + d, st, k.get('name') or '', quelle(ref(k)), zoom, pegel, k.get('enabled') != '0'))
                        for fx in k.findall('filter-video'): Z['effekte'].append(fx.get('name') or '')
                    geh(k, a, ln, st)   # verbundene Clips: ihre Zeit zählt in der Quellzeit des Elternclips
                elif k.tag == 'transition':
                    a = t0 + _sek(k.get('offset')) - eltern_start; d = _sek(k.get('duration')); Z['uebergaenge'].append({'bei': round(a + d / 2, 3), 'dauer': round(d, 3), 'name': k.get('name') or ''})
                elif k.tag == 'spine': geh(k, t0 + (_sek(k.get('offset')) - eltern_start if k.get('offset') else 0), lane + int(k.get('lane') or 0), 0)
        sp = seq.find('spine')
        if sp is not None: geh(sp, 0.0, 0, 0)
        for (art, ln), cs in sorted(spuren.items(), key=lambda x: (x[0][0], abs(x[0][1]) if x[0][0] == 'ton' else x[0][1])): Z[art].append(sorted(cs, key=lambda c: c['von']))
        out.append(Z)
    return out


# ---------- Premiere Pro (.prproj: gzip-gepacktes XML mit Verweisen über ObjectID / ObjectUID) ----------
def lies_prproj(pfad):
    roh = Path(pfad).read_bytes()
    try: roh = gzip.decompress(roh)
    except OSError: pass
    try: wurzel = ET.fromstring(roh)
    except ET.ParseError as e: raise SystemExit(f'{Path(pfad).name}: lässt sich nicht als Premiere-Projekt lesen ({e}).')
    oid = {}; uid = {}
    for el in wurzel.iter():
        if el.get('ObjectID'): oid[el.get('ObjectID')] = el
        if el.get('ObjectUID'): uid[el.get('ObjectUID')] = el
    def ziel(el):
        if el is None: return None
        return oid.get(el.get('ObjectRef')) if el.get('ObjectRef') else uid.get(el.get('ObjectURef')) if el.get('ObjectURef') else el
    def zahl(el, pfad_):
        try: return int(el.findtext(pfad_))
        except (TypeError, ValueError): return None
    def medienname(ti):
        """Vom Clip auf der Spur über SubClip, Clip und Source zur Datei."""
        sc = ziel(ti.find('.//SubClip')); name = sc.findtext('Name') if sc is not None else ''; cl = ziel(sc.find('Clip')) if sc is not None else None; q0 = None; datei = ''
        if cl is not None:
            q0 = zahl(cl, './/InPoint'); src = ziel(cl.find('.//Source')); med = ziel(src.find('.//Media')) if src is not None else None
            if med is not None: datei = med.findtext('.//ActualMediaFilePath') or med.findtext('.//FilePath') or med.findtext('.//Title') or ''
        return name or Path(datei).name, datei, q0
    def spur(tr, fps):
        cs = []
        for ref in tr.findall('.//ClipItems/TrackItems/TrackItem'):
            ti = ziel(ref)
            if ti is None: continue
            a, b = zahl(ti, './/TrackItem/Start'), zahl(ti, './/TrackItem/End')
            if a is None or b is None or b <= a: continue
            name, datei, q0 = medienname(ti); cs.append(clip(a / TICKS, b / TICKS, None if q0 is None else q0 / TICKS, name, datei))
        ue = []
        for ref in tr.findall('.//TransitionItems/TrackItems/TrackItem'):
            ti = ziel(ref)
            if ti is None: continue
            a, b = zahl(ti, './/TrackItem/Start'), zahl(ti, './/TrackItem/End')
            if a is not None and b is not None: ue.append({'bei': round((a + b) / 2 / TICKS, 3), 'dauer': round((b - a) / TICKS, 3), 'name': ''})
        return sorted(cs, key=lambda c: c['von']), ue
    out = []; benutzt = set()
    for seq in wurzel.iter('Sequence'):
        if seq.get('ObjectUID') is None or seq.find('.//TrackGroups') is None: continue
        Z = zeitleiste(pfad, 'prproj', seq.findtext('Name') or '')
        for tg in seq.findall('.//TrackGroups/TrackGroup'):
            g = ziel(tg.find('Second'))
            if g is None: continue
            ist_video = g.tag == 'VideoTrackGroup'; fr = zahl(g, './/TrackGroup/FrameRate')
            if ist_video:
                if fr: Z['fps'] = round(TICKS / fr, 3)
                r = g.findtext('.//FrameRect') or ''; m = re.findall(r'-?\d+', r)
                if len(m) == 4: Z['breite'], Z['hoehe'] = int(m[2]) - int(m[0]), int(m[3]) - int(m[1])
            elif g.tag != 'AudioTrackGroup': continue
            for tref in g.findall('.//TrackGroup/Tracks/Track'):
                tr = ziel(tref)
                if tr is None: continue
                benutzt.add(id(tr)); cs, ue = spur(tr, Z['fps'])
                (Z['video'] if ist_video else Z['ton']).append(cs)
                if ist_video: Z['uebergaenge'] += ue
        if any(Z['video']) or any(Z['ton']): out.append(Z)
    if not out:   # Verweise ließen sich nicht auflösen: alle Spuren der Datei als eine Zeitleiste nehmen
        Z = zeitleiste(pfad, 'prproj', Path(pfad).stem)
        for tr in wurzel.iter():
            if tr.tag in ('VideoClipTrack', 'AudioClipTrack') and tr.get('ObjectUID'):
                cs, ue = spur(tr, 30)
                (Z['video'] if tr.tag.startswith('Video') else Z['ton']).append(cs); Z['uebergaenge'] += ue if tr.tag.startswith('Video') else []
        Z['luecken'].append('Die Sequenzen der Premiere-Datei ließen sich nicht trennen, alle Spuren wurden zusammen gelesen.')
        if any(Z['video']) or any(Z['ton']): out.append(Z)
    namen = sorted({(el.findtext('.//MatchName') or el.findtext('MatchName') or '') for el in wurzel.iter('VideoFilterComponent')} - {''})
    for Z in out:
        Z['effekte'] += [n.replace('AE.ADBE ', '').replace('ADBE ', '') for n in namen]
        Z['luecken'] += ['Premiere speichert Zoom, Lage, Texte und Lumetri-Farbe als verschachtelte Parameter und Binärblöcke: nicht gelesen. Für Zoom und Texte zusätzlich als „Final Cut Pro XML“ exportieren.',
                         'Verschachtelte Sequenzen zählen als ein Clip.']
    return out


# ---------- DaVinci: .drt (Zip mit der Zeitleiste als XML), .otio, .edl ----------
def lies_drt(pfad):
    out = []
    with zipfile.ZipFile(pfad) as z:
        for n in z.namelist():
            if not n.startswith('SeqContainer/') or not n.endswith('.xml'): continue
            wurzel = ET.fromstring(z.read(n)); Z = zeitleiste(pfad, 'drt', Path(pfad).stem); fps = None
            for tr in wurzel.iter('Sm2TiTrack'):
                cs = []
                for el in tr.iter():
                    if el.tag not in ('Sm2TiVideoClip', 'Sm2TiAudioClip'): continue
                    try: a, d, i = float(el.findtext('Start')), float(el.findtext('Duration')), float(el.findtext('In') or 0)
                    except (TypeError, ValueError): continue
                    if fps is None:
                        try: fps = struct.unpack('<d', bytes.fromhex((el.findtext('MediaFrameRate') or '')[:16]))[0]
                        except (struct.error, ValueError): pass
                    cs.append((a, d, i, el.findtext('Name') or '', el.findtext('MediaFilePath') or '', el.tag))
                if cs: (Z['video'] if cs[0][5] == 'Sm2TiVideoClip' else Z['ton']).append(cs)
            fps = fps if fps and 10 < fps < 130 else 30.0; Z['fps'] = fps
            start = min((c[0] for sp in Z['video'] + Z['ton'] for c in sp), default=0)
            for art in ('video', 'ton'):
                Z[art] = [sorted((clip((a - start) / fps, (a - start + d) / fps, i / fps, n_, f) for a, d, i, n_, f, _ in sp), key=lambda c: c['von']) for sp in Z[art]]
            Z['luecken'].append('DaVinci speichert Zoom, Farbe, Texte und Pegel in der .drt als Binärblöcke: nicht gelesen. Für Zoom zusätzlich als .otio oder als „FCP 7 XML“ exportieren.')
            out.append(Z)
    return out


def lies_otio(pfad):
    o = json.loads(Path(pfad).read_text(encoding='utf-8')); Z = zeitleiste(pfad, 'otio', o.get('name') or '')
    def t(x): return (x or {}).get('value', 0) / ((x or {}).get('rate') or 30)
    for tr in ((o.get('tracks') or {}).get('children') or []):
        pos = 0.0; cs = []
        for k in tr.get('children') or []:
            sr = k.get('source_range') or {}; d = t(sr.get('duration')); art = k.get('OTIO_SCHEMA', '')
            if sr.get('duration', {}).get('rate'): Z['fps'] = float(sr['duration']['rate'])
            if art.startswith('Transition'):
                d = t(k.get('in_offset')) + t(k.get('out_offset')); Z['uebergaenge'].append({'bei': round(pos, 3), 'dauer': round(d, 3), 'name': k.get('name') or ''}); continue
            if art.startswith('Clip'):
                zoom = None
                for e in k.get('effects') or []:
                    for p in ((e.get('metadata') or {}).get('Resolve_OTIO') or {}).get('Parameters') or []:
                        if p.get('Parameter ID') == 'transformationZoomX':
                            kf = sorted(((float(a), b.get('Value')) for a, b in (p.get('Key Frames') or {}).items()), key=lambda x: x[0]); v = p.get('Parameter Value')
                            zoom = [kf[0][1], kf[-1][1]] if len(kf) >= 2 else [v, v] if v is not None else None
                ref = k.get('media_reference') or (k.get('media_references') or {}).get(k.get('active_media_reference_key') or 'DEFAULT_MEDIA') or {}
                cs.append(clip(pos, pos + d, t(sr.get('start_time')), k.get('name') or '', unquote((ref.get('target_url') or '').replace('file://', '')), zoom, None, k.get('enabled', True)))
            pos += d
        (Z['video'] if tr.get('kind') == 'Video' else Z['ton']).append(cs)
    return [Z]


def lies_edl(pfad, fps=None):
    txt = Path(pfad).read_text(encoding='utf-8', errors='replace'); Z = zeitleiste(pfad, 'edl', (re.search(r'TITLE:\s*(.+)', txt) or [None, ''])[1].strip()); ev = []; ff = 0
    for l in txt.splitlines():
        m = re.match(r'\s*(\d+)\s+(\S+)\s+(\S+)\s+(\S+)(?:\s+(\d+))?\s+(\d\d:\d\d:\d\d[:;]\d\d)\s+(\d\d:\d\d:\d\d[:;]\d\d)\s+(\d\d:\d\d:\d\d[:;]\d\d)\s+(\d\d:\d\d:\d\d[:;]\d\d)', l)
        if m: ev.append({'spur': m.group(3), 'art': m.group(4), 'tdauer': int(m.group(5) or 0), 'tc': m.group(6, 7, 8, 9), 'name': ''}); ff = max(ff, *(int(x[-2:]) for x in m.group(6, 7, 8, 9)))
        else:
            m = re.match(r'\*\s*FROM CLIP NAME:\s*(.+)', l)
            if m and ev: ev[-1]['name'] = m.group(1).strip()
    fps = fps or next((f for f in (24, 25, 30, 50, 60) if ff < f), 30); Z['fps'] = float(fps)
    def s(tc): h, m_, sek, f = (int(x) for x in re.split('[:;]', tc)); return h * 3600 + m_ * 60 + sek + f / fps
    if not ev: return [Z]
    start = min(s(e['tc'][2]) for e in ev); v, a = [], []
    for e in ev:
        c = clip(s(e['tc'][2]) - start, s(e['tc'][3]) - start, s(e['tc'][0]), e['name'])
        if c['bis'] <= c['von']: continue
        (v if e['spur'].upper().startswith('V') else a).append(c)
        if e['art'].upper() not in ('C',) and e['tdauer']: Z['uebergaenge'].append({'bei': c['von'], 'dauer': round(e['tdauer'] / fps, 3), 'name': e['art']})
    Z['video'], Z['ton'] = ([v] if v else []), ([a] if a else [])
    Z['luecken'].append('Eine EDL trägt nur die Schnitte einer Spur und einfache Blenden: kein Zoom, keine Texte, keine Sounds. Bildrate aus den Zeitcodes geschätzt.')
    return [Z]


def lies_srt(pfad):
    out = []
    for b in re.split(r'\n\s*\n', Path(pfad).read_text(encoding='utf-8', errors='replace').strip()):
        m = re.search(r'(\d+):(\d+):(\d+)[,.](\d+)\s*-->\s*(\d+):(\d+):(\d+)[,.](\d+)\s*\n(.+)', b, re.S)
        if m:
            g = [int(x) for x in m.groups()[:8]]; out.append({'von': g[0] * 3600 + g[1] * 60 + g[2] + g[3] / 1000, 'bis': g[4] * 3600 + g[5] * 60 + g[6] + g[7] / 1000, 'text': re.sub(r'<[^>]+>', '', m.group(9)).strip().replace('\n', ' ')})
    return out


def lesen(pfad):
    """Eine Datei lesen. Liefert eine Liste von Zeitleisten (eine Datei kann mehrere Sequenzen enthalten)."""
    pfad = Path(pfad); e = pfad.suffix.lower()
    if e in NICHT_LESBAR: raise SystemExit(f'{pfad.name}: {NICHT_LESBAR[e]}')
    if e == '.prproj': zs = lies_prproj(pfad)
    elif e in ('.fcpxml', '.fcpxmld') or pfad.is_dir(): zs = lies_fcpxml(pfad)
    elif e == '.drt': zs = lies_drt(pfad)
    elif e == '.otio': zs = lies_otio(pfad)
    elif e == '.edl': zs = lies_edl(pfad)
    elif e == '.xml':
        kopf = pfad.read_bytes()[:600]
        zs = lies_fcpxml(pfad) if b'<fcpxml' in kopf else lies_xmeml(pfad)
    else: raise SystemExit(f'{pfad.name}: unbekanntes Format. Lesbar sind {", ".join(k for k in ENDUNGEN if k not in NICHT_LESBAR)}.')
    if not zs: raise SystemExit(f'{pfad.name}: keine Zeitleiste gefunden.')
    srts = sorted(pfad.parent.glob('*.srt'))
    for Z in zs:
        if not Z['texte'] or all(len(t['text'].split()) > 12 for t in Z['texte']):
            s = next((x for x in srts if x.stem == pfad.stem), srts[0] if len(srts) == 1 else None)
            if s: Z['captions_srt'] = lies_srt(s)
    return zs


def finden(ordner, tiefe=4):
    """Projektdateien in genau diesem Ordner (und seinen Unterordnern bis zur Tiefe). Nur lesen, nie außerhalb suchen."""
    ordner = ort(ordner)
    if not ordner.is_dir(): raise SystemExit(f'Ordner nicht gefunden: {ordner}')
    out = []
    def geh(p, t):
        try: eintraege = sorted(p.iterdir())
        except OSError: return
        for x in eintraege:
            if x.name.startswith('.') or x.name in ('node_modules', 'Medien'): continue
            e = x.suffix.lower()
            if e in ENDUNGEN and (x.is_file() or e == '.fcpxmld' or (e == '.fcpxml' and x.is_dir())):
                if e == '.xml':
                    try: kopf = x.read_bytes()[:600]
                    except OSError: continue
                    if b'<xmeml' not in kopf and b'<fcpxml' not in kopf: continue
                if 'Adobe Premiere Pro Auto-Save' in str(x): continue
                try: st = x.stat()
                except OSError: continue
                out.append({'datei': str(x), 'programm': ENDUNGEN[e], 'lesbar': e not in NICHT_LESBAR, 'geaendert': time.strftime('%Y-%m-%d', time.localtime(st.st_mtime)), 'kb': round(st.st_size / 1024) if x.is_file() else None})
            elif x.is_dir() and t > 0: geh(x, t - 1)
    geh(ordner, tiefe); return sorted(out, key=lambda d: d['geaendert'], reverse=True)


# ---------- Messen ----------
def _med(xs): return round(statistics.median(xs), 3) if xs else None
def _q(xs, p):
    if not xs: return None
    xs = sorted(xs); return round(xs[min(len(xs) - 1, int(p * len(xs)))], 3)


def messen(Z):
    """Kennzahlen einer Zeitleiste. Hauptspur = die Videospur, die am längsten belegt ist."""
    vs = [[c for c in sp if c['an'] is not False] for sp in Z['video']]; laenge = max([c['bis'] for sp in Z['video'] + Z['ton'] for c in sp] or [0])
    M = {'quelle': Path(Z['quelle']).name, 'format': Z['format'], 'name': Z['name'], 'dauer_s': round(laenge, 2), 'fps': Z['fps'], 'bildformat': 'quer' if Z['breite'] > Z['hoehe'] else 'hoch' if Z['hoehe'] > Z['breite'] else 'quadrat' if Z['breite'] else None}
    if not vs or not any(vs) or laenge <= 0: M['leer'] = True; return M
    haupt = max(range(len(vs)), key=lambda i: sum(c['bis'] - c['von'] for c in vs[i])); H = vs[haupt]; ls = [c['bis'] - c['von'] for c in H]; cuts = [c['von'] for c in H[1:]]
    M['schnitt'] = {'einstellungen': len(H), 'laenge_median_s': _med(ls), 'laenge_kurz_s': _q(ls, 0.1), 'laenge_lang_s': _q(ls, 0.9), 'schnitte_pro_10s': round(len(cuts) / laenge * 10, 2)}
    spr = []   # Sprung im Quellmaterial an jedem Schnitt: wie viel wurde zwischen zwei Sätzen entfernt
    for a, b in zip(H, H[1:]):
        if a['quelle_von'] is not None and b['quelle_von'] is not None and a['datei'] == b['datei'] and abs(b['von'] - a['bis']) < 0.05:
            g = b['quelle_von'] - (a['quelle_von'] + a['bis'] - a['von'])
            if 0 <= g < 30: spr.append(g)
    if spr: M['schnitt']['entfernt_median_s'] = _med(spr)
    zs = [c['zoom'] for c in H if c['zoom']]
    if zs:
        bew = [z for z in zs if abs(z[1] - z[0]) > 0.004]; st = [z[1] / z[0] for z in bew if z[0]]
        M['zoom'] = {'anteil_mit_zoom': round(len(bew) / len(H), 2), 'staerke_median': _med(st), 'staerke_max': round(max(st), 3) if st else None, 'richtung': None if not bew else 'hinein' if sum(z[1] > z[0] for z in bew) >= len(bew) / 2 else 'heraus',
                     'start_median': _med([z[0] for z in zs]), 'ende_median': _med([z[1] for z in zs])}
    ue = []   # Ton, der über die Bildkante des zugehörigen Schnitts hinausläuft (J- und L-Schnitte, Überlappung)
    for sp in Z['ton']:
        for c in sp:
            if not c['datei'] or c['quelle_von'] is None: continue
            v = next((h for h in H if h['datei'] == c['datei'] and h['quelle_von'] is not None and abs((h['quelle_von'] - h['von']) - (c['quelle_von'] - c['von'])) < 0.02 and h['von'] < c['bis'] and c['von'] < h['bis']), None)
            if v: ue.append((round(v['von'] - c['von'], 3), round(c['bis'] - v['bis'], 3)))
    if ue: M['ueberlappung'] = {'ton_vor_bild_median_s': _med([u[0] for u in ue]), 'ton_nach_bild_median_s': _med([u[1] for u in ue]), 'paare': len(ue)}
    kurz = []; lang = []
    for i, sp in enumerate(Z['ton']):
        for c in sp:
            if c['an'] is False: continue
            d = c['bis'] - c['von']
            if d <= 3.0 and not any(h['datei'] and h['datei'] == c['datei'] for h in H): kurz.append(c)
            elif d >= 0.5 * laenge and not any(h['datei'] and h['datei'] == c['datei'] for h in H): lang.append(c)
    alle_kanten = cuts + [o['von'] for i, sp in enumerate(vs) if i != haupt for o in sp]
    if kurz:
        ab = [min((abs(k['von'] - x) for x in alle_kanten), default=None) for k in kurz]; ab = [a for a in ab if a is not None]
        M['sounds'] = {'anzahl': len(kurz), 'pro_minute': round(len(kurz) / laenge * 60, 1), 'laenge_median_s': _med([k['bis'] - k['von'] for k in kurz]), 'abstand_zur_kante_median_s': _med(ab),
                       'anteil_an_kante': round(sum(a <= 0.5 for a in ab) / len(ab), 2) if ab else None, 'namen': sorted({Path(k['datei'] or k['name']).stem for k in kurz})[:12]}
    else: M['sounds'] = {'anzahl': 0, 'pro_minute': 0}
    mus = [c for c in lang if re.search(r'musi[ck]|song|track|beat|bgm', (c['name'] + c['datei']).lower())] or (lang[1:] if len(lang) > 1 else [])
    M['musik'] = {'vorhanden': bool(mus), 'pegel_db': next((c['pegel_db'] for c in mus if c['pegel_db'] is not None), None)}
    ob = [c for i, sp in enumerate(vs) if i != haupt for c in sp if c['bis'] - c['von'] < 0.8 * laenge]
    M['einblendungen'] = {'anzahl': len(ob), 'pro_minute': round(len(ob) / laenge * 60, 1), 'laenge_median_s': _med([c['bis'] - c['von'] for c in ob]), 'durchgehende_ebenen': sum(1 for i, sp in enumerate(vs) if i != haupt for c in sp if c['bis'] - c['von'] >= 0.8 * laenge)}
    tx = Z.get('captions_srt') or Z['texte']
    if tx:
        cap = [t for t in tx if t['bis'] - t['von'] <= 6]; w = [len(t['text'].split()) for t in cap]
        M['captions'] = {'quelle': 'srt' if Z.get('captions_srt') else 'projekt', 'anzahl': len(cap), 'woerter_median': _med(w), 'woerter_max': max(w) if w else None, 'dauer_median_s': _med([t['bis'] - t['von'] for t in cap]),
                         'grossbuchstaben_anteil': round(sum(t['text'].isupper() for t in cap) / len(cap), 2) if cap else None,
                         'schrift': next((t.get('schrift') for t in Z['texte'] if t.get('schrift')), None), 'groesse_rel_median': _med([t['groesse_rel'] for t in Z['texte'] if t.get('groesse_rel')]),
                         'y_von_unten_median': _med([t['y_von_unten'] for t in Z['texte'] if t.get('y_von_unten') is not None])}
        erst = next((t for t in sorted(Z['texte'], key=lambda t: t['von']) if t['von'] < 0.6 and t['bis'] - t['von'] >= 1.5), None)
        if erst: M['hook_text'] = {'text_woerter': len(erst['text'].split()), 'steht_s': round(erst['bis'] - erst['von'], 2)}
    M['uebergaenge'] = {'anzahl': len(Z['uebergaenge']), 'anteil_der_schnitte': round(len(Z['uebergaenge']) / max(1, len(cuts)), 2), 'dauer_median_s': _med([u['dauer'] for u in Z['uebergaenge']]), 'namen': sorted({u['name'] for u in Z['uebergaenge'] if u['name']})[:8]}
    M['effekte'] = sorted(set(e for e in Z['effekte'] if e))[:20]; M['luecken'] = Z['luecken']
    return M


def mitteln(ms):
    """Mehrere Projekte: je Kennzahl Mittelwert und Streuung (Standardabweichung), dazu wie viele Projekte den Wert hatten."""
    ms = [m for m in ms if not m.get('leer')]; out = {'projekte': len(ms), 'dateien': [m['quelle'] for m in ms]}
    for block in ('schnitt', 'zoom', 'ueberlappung', 'sounds', 'musik', 'einblendungen', 'captions', 'hook_text', 'uebergaenge'):
        keys = sorted({k for m in ms for k in (m.get(block) or {})}); b = {}
        for k in keys:
            ws = [m[block][k] for m in ms if m.get(block) and m[block].get(k) is not None]
            if not ws: continue
            if all(isinstance(w, bool) for w in ws): b[k] = {'anteil': round(sum(ws) / len(ws), 2), 'n': len(ws)}
            elif all(isinstance(w, (int, float)) for w in ws): b[k] = {'mittel': round(statistics.mean(ws), 3), 'streuung': round(statistics.pstdev(ws), 3) if len(ws) > 1 else 0, 'n': len(ws)}
            elif all(isinstance(w, str) for w in ws): b[k] = {'haeufigster': max(set(ws), key=ws.count), 'n': len(ws)}
            else: b[k] = {'werte': sorted({x for w in ws for x in (w if isinstance(w, list) else [w])})[:12], 'n': len(ws)}
        if b: out[block] = b
    out['effekte'] = sorted({e for m in ms for e in m.get('effekte', [])}); out['luecken'] = sorted({l for m in ms for l in m.get('luecken', [])})
    out['bildformat'] = max({m['bildformat'] for m in ms if m.get('bildformat')} or {None}, key=lambda f: sum(m.get('bildformat') == f for m in ms))
    return out


# ---------- Style schreiben ----------
def _w(G, block, key, feld='mittel'):
    return ((G.get(block) or {}).get(key) or {}).get(feld)


def stil_bauen(name, G, titel=None):
    """Aus der gemittelten Messung: stil.json (nur Werte, die das Programm umsetzt) und STIL.md in Klartext."""
    profil = {}; plan = []; geht_nicht = []; offen = []
    def pm(block, key, einheit='', fmt='{:.2f}'):
        m, s, n = _w(G, block, key), _w(G, block, key, 'streuung'), _w(G, block, key, 'n')
        if m is None: return None
        return (fmt.format(m) + einheit + (f' (± {fmt.format(s)}, {n} Projekte)' if n and n > 1 else '')).replace('.', ',')
    za = _w(G, 'zoom', 'anteil_mit_zoom'); zs = _w(G, 'zoom', 'staerke_median')
    if za is not None:
        if za >= 0.3 and zs:
            ende = round(min(1.3, max(1.0, zs)), 3); profil['zoom'] = {'default_talking': [1.0, ende], 'default_hook': [1.0, round(min(1.3, ende + 0.02), 3)]}
            plan.append(f'Zoom: in etwa {round(za * 100)} % der Einstellungen, von 1,0 auf rund {str(ende).replace(".", ",")}')
        else:
            profil['zoom'] = {'default_talking': [1.0, 1.0], 'default_hook': [1.0, 1.0], 'emphasis': [1.0, 1.0]}; plan.append('Kein Zoom auf dem Kamerabild')
    else: offen.append('Zoom: Die Datei trägt keine Zoom-Werte.')
    cw = _w(G, 'captions', 'woerter_median')
    if cw is not None:
        c = {'max_words': max(1, round(cw))}; y = _w(G, 'captions', 'y_von_unten_median'); g = _w(G, 'captions', 'groesse_rel_median'); f = _w(G, 'captions', 'schrift', 'haeufigster')
        if y is not None and 0.03 <= y <= 0.97: c['center'] = [0.5, round(y, 3)]
        if g is not None and 0.01 <= g <= 0.2: c['size_px_at_1080'] = round(g * (1920 if G.get('bildformat') != 'quer' else 1080))
        if f: c['font'] = f
        profil['captions'] = c; gr = _w(G, 'captions', 'grossbuchstaben_anteil')
        plan.append(f'Captions: {max(1, round(cw))} {"Wort" if round(cw) <= 1 else "Wörter"} pro Einblendung' + (', in Großbuchstaben' if gr and gr > 0.6 else ''))
        if y is None: offen.append('Captions: Lage und Schrift stehen nicht in der Datei (nur Text und Zeiten).')
    else: offen.append('Captions: In der Datei stehen keine Texte. Leg die Untertitel als .srt neben die Projektdatei, dann zählen die Wörter mit.')
    if G.get('hook_text'): profil['hook_text'] = {'use': True}; plan.append('Hook-Text am Anfang, steht rund ' + pm('hook_text', 'steht_s', ' s', '{:.1f}'))
    elif G.get('captions') and _w(G, 'captions', 'quelle', 'haeufigster') == 'projekt': profil['hook_text'] = {'use': False}; plan.append('Kein Hook-Text am Anfang')
    lm = _w(G, 'schnitt', 'laenge_median_s')
    if lm is not None: plan.append(f'Tempo: eine Einstellung dauert im Mittel {pm("schnitt", "laenge_median_s", " s", "{:.1f}")}, das sind {pm("schnitt", "schnitte_pro_10s", "", "{:.1f}")} Schnitte in 10 Sekunden')
    sp = _w(G, 'sounds', 'pro_minute')
    if sp: plan.append(f'Sounds: rund {pm("sounds", "pro_minute", "", "{:.0f}")} pro Minute' + (f', {round((_w(G, "sounds", "anteil_an_kante") or 0) * 100)} % davon direkt an einem Schnitt oder einer Einblendung' if _w(G, 'sounds', 'anteil_an_kante') is not None else ''))
    elif G.get('sounds'): plan.append('Keine Sounds an Schnitten')
    if _w(G, 'musik', 'vorhanden', 'anteil'): plan.append('Musik unter dem ganzen Video' + (f', Pegel rund {pm("musik", "pegel_db", " dB", "{:.0f}")}' if _w(G, 'musik', 'pegel_db') is not None else ''))
    ep = _w(G, 'einblendungen', 'pro_minute')
    if ep: plan.append(f'Einblendungen über dem Kamerabild: rund {pm("einblendungen", "pro_minute", "", "{:.0f}")} pro Minute, je etwa {pm("einblendungen", "laenge_median_s", " s", "{:.1f}")}')
    ua = _w(G, 'uebergaenge', 'anteil_der_schnitte')
    if ua and ua > 0.1: plan.append(f'Übergänge an rund {round(ua * 100)} % der Schnitte'); geht_nicht.append('Übergänge zwischen Kamera-Einstellungen (das Programm schneidet hart; Übergänge gibt es nur beim Wechsel ins geteilte Bild)')
    else: plan.append('Harte Schnitte, keine Übergänge')
    if G.get('effekte'): geht_nicht.append('Effekte aus dem Schnittprogramm werden nicht nachgebaut: ' + ', '.join(G['effekte'][:8]))
    tv = _w(G, 'ueberlappung', 'ton_nach_bild_median_s')
    stil = {'name': name, 'titel': titel or name, 'kurz': 'Aus Projektdateien gelesen: ' + '; '.join(plan[:3]) + '.', 'referenzen': G.get('dateien', []), 'quelle': 'projektdatei', 'profil': profil, 'schnittplan': plan, 'geht_noch_nicht': geht_nicht}
    Z = lambda b, k, e='', f='{:.2f}': pm(b, k, e, f) or 'nicht in der Datei'
    md = [f'# Style „{titel or name}“', '', f'Gelesen aus {G["projekte"]} Projektdatei{"en" if G["projekte"] != 1 else ""}: ' + ', '.join(G.get('dateien', [])) + '. Die Zahlen sind Mittelwerte, in Klammern die Streuung zwischen den Projekten.', '',
          '## Kurz', '', stil['kurz'], '', '## Gemessen', '', '| Element | Wert |', '|---|---|',
          f'| Länge einer Einstellung | {Z("schnitt", "laenge_median_s", " s")} (kurz {Z("schnitt", "laenge_kurz_s", " s")}, lang {Z("schnitt", "laenge_lang_s", " s")}) |',
          f'| Schnitte in 10 Sekunden | {Z("schnitt", "schnitte_pro_10s", "", "{:.1f}")} |', f'| Zwischen zwei Sätzen entfernt | {Z("schnitt", "entfernt_median_s", " s")} |',
          f'| Ton läuft über die Bildkante | davor {Z("ueberlappung", "ton_vor_bild_median_s", " s")}, danach {Z("ueberlappung", "ton_nach_bild_median_s", " s")} |',
          f'| Einstellungen mit Zoom | {Z("zoom", "anteil_mit_zoom")} (Anteil), Stärke {Z("zoom", "staerke_median", "", "{:.3f}")} |',
          f'| Captions | {Z("captions", "woerter_median", " Wörter", "{:.1f}")} pro Einblendung, je {Z("captions", "dauer_median_s", " s")} |',
          f'| Caption-Schrift und Lage | {_w(G, "captions", "schrift", "haeufigster") or "nicht in der Datei"}, Lage von unten {Z("captions", "y_von_unten_median")} |',
          f'| Sounds | {Z("sounds", "pro_minute", " pro Minute", "{:.1f}")}, Abstand zur nächsten Kante {Z("sounds", "abstand_zur_kante_median_s", " s")} |',
          f'| Musik | {"ja" if _w(G, "musik", "vorhanden", "anteil") else "keine erkannt"}, Pegel {Z("musik", "pegel_db", " dB", "{:.1f}")} |',
          f'| Einblendungen über dem Bild | {Z("einblendungen", "pro_minute", " pro Minute", "{:.1f}")} |', f'| Übergänge | {Z("uebergaenge", "anteil_der_schnitte")} (Anteil der Schnitte) |', '',
          '## So schneide ich in diesem Style', ''] + [f'- {p}' for p in plan] + ([f'- Ton: Der Satz klingt rund {str(round(tv, 2)).replace(".", ",")} s über den Schnitt hinaus (das Programm überlappt die Sätze ohnehin)'] if tv and tv > 0.02 else []) + ['',
          '## Geht mit dem Programm / geht noch nicht', ''] + ([f'- Geht noch nicht: {g}' for g in geht_nicht] or ['- Alles Gemessene lässt sich umsetzen.']) + ['',
          '## Lücken: was die Projektdatei nicht hergibt', ''] + [f'- {l}' for l in (offen + G.get('luecken', []))] + [
          '- Farbe: Presets, Lumetri und LUTs aus dem Schnittprogramm werden nicht gelesen. Den Look wählst du im Workspace oder legst eine .cube in eigene/looks/.',
          '- Plugins, Vorlagen aus dem Schnittprogramm und verschachtelte Sequenzen sind nicht aufgelöst.', '- Wie es aussieht, zeigt nur das fertige Video: Wirf es zusätzlich als Referenzvideo ein (docs/14), dann ergänzt der Assistent Bildaufbau und Schrift.', '']
    return stil, '\n'.join(md)


def stil_schreiben(name, quellen, titel=None, nur_messen=False):
    name = re.sub(r'[^a-z0-9_-]+', '-', name.lower()).strip('-')
    if not name: raise SystemExit('Name für den Style fehlt (--name).')
    dateien = []
    for q in quellen:
        q = ort(q)
        if q.is_dir() and q.suffix.lower() not in ('.fcpxml', '.fcpxmld'): dateien += [Path(d['datei']) for d in finden(q) if d['lesbar']]
        elif q.exists(): dateien.append(q)
        else: raise SystemExit(f'Nicht gefunden: {q}')
    if not dateien: raise SystemExit('Keine lesbare Projektdatei gefunden.')
    ms = []; fehler = []
    for d in dateien:
        try:
            for Z in lesen(d):
                m = messen(Z)
                if not m.get('leer'): ms.append(m)
        except SystemExit as e: fehler.append(str(e))
        except Exception as e: fehler.append(f'{d.name}: nicht lesbar ({type(e).__name__}: {str(e)[:120]})')
    if not ms: raise SystemExit('Aus keiner Datei ließ sich eine Zeitleiste mit Schnitten lesen.\n' + '\n'.join(fehler))
    G = mitteln(ms); stil, md = stil_bauen(name, G, titel); out = {'name': name, 'gemittelt': G, 'einzeln': ms, 'nicht_gelesen': fehler}
    if nur_messen: return out
    ziel = ROOT / 'eigene' / 'styles' / name; ziel.mkdir(parents=True, exist_ok=True)
    if (ziel / 'stil.json').exists():   # bestehenden Style nicht überschreiben: Profilwerte ergänzen, den Rest behalten
        alt = json.loads((ziel / 'stil.json').read_text(encoding='utf-8'))
        if alt.get('quelle') != 'projektdatei':
            for k, v in stil['profil'].items(): alt.setdefault('profil', {}).setdefault(k, {}).update({a: b for a, b in v.items() if a not in alt['profil'].get(k, {})})
            alt['schnittplan'] = list(alt.get('schnittplan', [])) + [p for p in stil['schnittplan'] if p not in alt.get('schnittplan', [])]; alt['projektdateien'] = G.get('dateien', []); stil = alt
            md = (ziel / 'STIL.md').read_text(encoding='utf-8').split('\n## Aus Projektdateien gemessen')[0].rstrip() + '\n\n## Aus Projektdateien gemessen\n\n' + md.split('## Gemessen', 1)[1].lstrip() if (ziel / 'STIL.md').exists() else md
    (ziel / 'stil.json').write_text(json.dumps(stil, ensure_ascii=False, indent=1), encoding='utf-8'); (ziel / 'STIL.md').write_text(md, encoding='utf-8')
    (ziel / 'messung.json').write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding='utf-8'); out['ordner'] = str(ziel); out['stil'] = stil; return out


def main():
    a = sys.argv[1:]
    if not a or a[0] not in ('finden', 'lesen'): raise SystemExit(__doc__)
    if a[0] == 'finden':
        if len(a) < 2: raise SystemExit('Ordner fehlt: finden "<Ordner>"')
        fs = finden(a[1]); print(f'{len(fs)} Projektdatei{"en" if len(fs) != 1 else ""} in {a[1]}:')
        for f in fs: print(f"  {f['geaendert']}  {f['programm']:<28} {'' if f['lesbar'] else '(nicht direkt lesbar) '}{f['datei']}")
        return
    name = a[a.index('--name') + 1] if '--name' in a else None; titel = a[a.index('--titel') + 1] if '--titel' in a else None; weg = {'--name', '--titel'}; q = []; i = 1
    while i < len(a):
        if a[i] in weg: i += 2; continue
        if not a[i].startswith('--'): q.append(a[i])
        i += 1
    r = stil_schreiben(name or 'messung', q, titel, nur_messen='--nur-messen' in a or not name); G = r['gemittelt']
    print(f"Gelesen: {G['projekte']} Zeitleiste(n) aus {len(set(G['dateien']))} Datei(en).")
    for m in r['einzeln']: print(f"  {m['quelle']} ({m['format']}): {m['dauer_s']} s, {m['schnitt']['einstellungen']} Einstellungen, Zoom {'ja' if m.get('zoom') else 'nicht in der Datei'}, Captions {'ja' if m.get('captions') else 'nicht in der Datei'}, Sounds {m['sounds']['anzahl']}")
    for f in r['nicht_gelesen']: print('  NICHT GELESEN:', f)
    if r.get('ordner'): print(f"FERTIG Style „{r['stil']['titel']}“: {r['ordner']}\n  " + '\n  '.join(r['stil']['schnittplan']))
    else: print(json.dumps(G, ensure_ascii=False, indent=1))


if __name__ == '__main__':
    sys.path.insert(0, str(HIER)); import lizenz; lizenz.pruefen()
    main()
