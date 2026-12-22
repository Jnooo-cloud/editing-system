"""2D-Cartoon-Filme: aus film.json (Szenen) und einer Stimme wird ein fertiges Video.
Aufruf über `zsh Editing/werkzeuge/cartoon <befehl> <name>`:
  neu <name>                 legt filme/<name>/ mit Vorlage an
  plan <name>                rechnet Zeiten (Szenen auf die Stimme, Untertitel) und schreibt plan.json
  storyboard <name>          ein Bild je Szene auf einem Bogen (storyboard.jpg)
  standbild <name> <s> …     Standbilder zu Sekunden (stills/)
  stimme <name> [--test]     Stimme erzeugen: Gemini-TTS (gen.py, kostenlos) oder mit --test die Mac-Stimme zum Ausprobieren
  stimme <name> --elevenlabs [--stimme chris|will|brian|ben|otto|<id>] [--modell eleven_v4]   ElevenLabs (Schlüssel ELEVENLABS_API_KEY, zählt gegen das Zeichen-Kontingent)
  fertig <name>              rendert, legt Ton drunter: filme/<name>/<name>.mp4
Zeiten in Szenen sind Sekunden ab Szenenbeginn oder "w3" = das dritte Wort der Szene.
"""
import json, os, re, shutil, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent; EDIT = HERE.parent; ENGINE = EDIT / 'engine'; MOTION = ENGINE / 'motion'
FILME = HERE / 'filme'; FPS = 30
sys.path.insert(0, str(ENGINE / 'engine')); sys.path.insert(0, str(ENGINE / 'pipeline'))
import film as F   # Engine: Szenen auf die Stimme legen, Untertitel-Phrasen (zeiten)


def fehler(t): print(t, file=sys.stderr); sys.exit(1)
def ordner(name):
    f = FILME / name
    if not (f / 'film.json').exists(): fehler(f'Film {name} gibt es nicht. Vorhanden: {" ".join(p.name for p in FILME.glob("*") if p.is_dir())}')
    return f
def spec_laden(f): return json.loads((f / 'film.json').read_text(encoding='utf-8'))
def node_env():
    env = dict(os.environ)
    if not env.get('ES_CHROME'):
        c = sorted(Path.home().glob('.cache/hyperframes/chrome/chrome-headless-shell/*/chrome-headless-shell-mac-arm64/chrome-headless-shell'))
        if c: env['ES_CHROME'] = str(c[-1])
    return env
def render(f, *args):
    r = subprocess.run([shutil.which('node') or 'node', str(MOTION / 'render.mjs'), str(f / 'film.html'), *args], env=node_env())
    if r.returncode: fehler('Der Render ist gescheitert (Meldung oben).')


def wortzeit(v, s):
    """'w3' -> Sekunde ab Szenenbeginn des dritten Wortes."""
    if isinstance(v, str) and re.fullmatch(r'w\d+', v):
        k = int(v[1:]) - 1; wz = s.get('wz') or []
        return round((wz[min(k, len(wz) - 1)] if wz else s['von']) - s['von'], 3)
    return v
def zeiten_aufloesen(x, s):
    if isinstance(x, dict): return {k: (wortzeit(v, s) if k in ('ab', 'bis', 'start') else zeiten_aufloesen(v, s)) for k, v in x.items()}
    if isinstance(x, list):
        if x and all(isinstance(e, list) and e and (isinstance(e[0], (int, float)) or (isinstance(e[0], str) and re.fullmatch(r'w\d+', e[0]))) for e in x):
            return [[wortzeit(e[0], s), *e[1:]] for e in x]
        return [zeiten_aufloesen(e, s) for e in x]
    return x


def plan(f, spec=None):
    spec = spec or spec_laden(f)
    for s in spec['szenen']:   # Satzzeichen gehören hinter die Betonung: *Montag.* -> *Montag*. (sonst trennt die Phrase nicht am Satzende)
        if s.get('text'): s['text'] = re.sub(r'([.,!?:;]+)\*', r'*\1', s['text'])
    eng = {'ton': spec.get('stimme'), 'untertitel': True, 'fps': FPS,
           'szenen': [{'text': s.get('text', ''), **({'dauer': s['dauer']} if s.get('dauer') else {})} for s in spec['szenen']]}
    if eng['ton'] and not (f / eng['ton']).exists(): fehler(f'Stimme {eng["ton"]} fehlt in {f}.')
    if not eng['ton']: eng.pop('ton')
    if eng.get('ton'):   # Wörter aus der Stimme: Whisper aus dem Autocut Kit (der Engine fehlt Parakeet), Ergebnis landet dort, wo film.py es sucht
        kit = Path.home() / 'autocut-kit' / '.venv' / 'bin' / 'python'
        if subprocess.run([str(kit), '-I', str(HERE / 'woerter.py'), str(f), eng['ton']]).returncode: fehler('Die Stimme konnte nicht erkannt werden.')
    sz, gesamt, ut = F.zeiten(f, eng)
    szenen = []
    for s, z in zip(spec['szenen'], sz):
        s = dict(s); s['von'] = round(z['von'], 3); s['bis'] = round(z['bis'], 3); s['dauer'] = round(z['bis'] - z['von'], 3); s['wz'] = z.get('wz', [])
        szenen.append(zeiten_aufloesen(s, s))
    # Untertitel: Betonung *…* über Wortgrenzen hinweg verfolgen, Phrasen in Szenen ohne Untertitel weglassen
    offen = False; unter = []
    for u in ut:
        ws = []
        for w in u['text'].split():
            auf = w.startswith('*'); em = offen or auf
            if auf: offen = True
            if re.search(r'\*[.,!?:;]*$', w): offen = False
            ws.append([w.replace('*', ''), em])
        s = next((x for x in szenen if x['von'] <= u['von'] < x['bis']), szenen[-1])
        if s.get('untertitel') is False or s.get('art') == 'endkarte': continue
        unter.append({'von': u['von'], 'bis': u['bis'], 'woerter': ws})
    p = {'dauer': round(gesamt, 3), 'fps': FPS, 'szenen': szenen, 'untertitel': unter}
    (f / 'plan.json').write_text(json.dumps(p, ensure_ascii=False, indent=1), encoding='utf-8')
    return p


def cmd_neu(name):
    if not re.fullmatch(r'[a-z0-9][a-z0-9-]{1,38}', name): fehler('Name: kleine Buchstaben, Ziffern, Bindestrich.')
    f = FILME / name
    if f.exists(): fehler(f'Den Film {name} gibt es schon.')
    f.mkdir(parents=True); (f / 'lib').symlink_to('../../lib'); shutil.copy2(HERE / 'vorlage' / 'film.html', f / 'film.html')
    shutil.copy2(HERE / 'vorlage' / 'film.json', f / 'film.json')
    print(f'Film angelegt: {f.relative_to(EDIT.parent)}/film.json')


def cmd_plan(name):
    f = ordner(name); p = plan(f)
    for i, s in enumerate(p['szenen'], 1): print(f'{i:2d}  {s["von"]:6.2f}–{s["bis"]:6.2f}  {s.get("ort") or s.get("art", "")[:12]:12s}  {s.get("text", "")[:60]}')
    print(f'Gesamt {p["dauer"]:.1f} s, {len(p["untertitel"])} Untertitel-Phrasen' + ('' if spec_laden(f).get('stimme') else ' (ohne Stimme: Zeiten geschätzt)'))


def cmd_standbild(name, ts):
    f = ordner(name); plan(f); render(f, 'stills', *ts); print(f'Standbilder: {f / "stills"}')


def cmd_storyboard(name):
    f = ordner(name); p = plan(f)
    ts = [f'{round(s["von"] + min(max(s["dauer"] * 0.7, 0.6), s["dauer"] - 0.3), 2):.2f}' for s in p['szenen']]
    shutil.rmtree(f / 'stills', ignore_errors=True); render(f, 'stills', *ts)
    bilder = [f / 'stills' / f'{float(t)}.png' if (f / 'stills' / f'{float(t)}.png').exists() else f / 'stills' / f'{t}.png' for t in ts]
    n = len(bilder); spalten = min(5, n); zeilen = -(-n // spalten)
    eing = sum((['-i', str(b)] for b in bilder), [])
    filt = ''.join(f'[{i}]scale=324:576,drawtext=text={i + 1}:x=14:y=10:fontsize=34:fontcolor=white:box=1:boxcolor=0x0B1114@0.7:boxborderw=8[v{i}];' for i in range(n))
    filt += ''.join(f'[v{i}]' for i in range(n)) + (f'xstack=inputs={n}:layout=' + '|'.join(f'{(i % spalten) * 330}_{(i // spalten) * 582}' for i in range(n)) + ':fill=0x0B1114' if n > 1 else 'null')
    subprocess.run(['ffmpeg', '-v', 'error', '-y', *eing, '-filter_complex', filt, '-frames:v', '1', str(f / 'storyboard.jpg')], check=True)
    print(f'Storyboard: {f / "storyboard.jpg"}')
    for i, s in enumerate(p['szenen'], 1): print(f'{i:2d}  {s["von"]:6.2f} s  {s.get("text", "")}')


# ElevenLabs. Im kostenlosen Tarif gehen per API nur die fertigen Stimmen (chris, will, brian), Bibliotheks-Stimmen
# (ben, otto: echte deutsche Sprecher) und Voice Design erst ab Starter. Name -> (voice_id, Besitzer in der Bibliothek)
ELEVEN = {'chris': ('iP95p4xoKVk53GoZ742B', None), 'will': ('bIHbv24MWmeRgasZH58o', None), 'brian': ('nPczCjzI2devNBz1zQrb', None),
          'ben': ('aTTiK3YzK3dXETpuDE2h', 'bc00a8580b93152a9f05dfd2a01d208731202b2105a3e9ba65e30362c8b0cb92'),
          'otto': ('FTNCalFNG5bRnkkaP5Ug', '80d9191368f6824d0aacf4080a0894aecb0c4bdd82928eb623e585caf54a84b7')}


def elevenlabs(spec, ziel, stimme='chris', modell='eleven_v4'):
    import urllib.request, urllib.error
    k = subprocess.run(['security', 'find-generic-password', '-s', 'ELEVENLABS_API_KEY', '-w'], capture_output=True, text=True).stdout.strip()
    if not k: fehler('Kein ELEVENLABS_API_KEY im Schlüsselbund. Anleitung: Editing/GENERIEREN.md, Abschnitt „So bindest du an“.')
    def rufe(pfad, body=None):
        r = urllib.request.Request('https://api.elevenlabs.io' + pfad, data=json.dumps(body).encode() if body is not None else None,
                                   headers={'xi-api-key': k, 'Content-Type': 'application/json'}, method='POST' if body is not None else 'GET')
        try: return urllib.request.urlopen(r, timeout=300).read()
        except urllib.error.HTTPError as e: fehler(f'ElevenLabs {e.code}: {e.read().decode()[:300]}' + ('\nDiese Stimme braucht den Starter-Tarif. Kostenlos gehen chris, will, brian.' if e.code in (402, 403) else ''))
    # Szenen mit kurzer Pause verbinden, vor der Endkarte eine längere
    teile = []
    for s in spec['szenen']:
        t = re.sub(r'\*', '', s.get('text', '')).strip()
        if not t: continue
        if teile and modell == 'eleven_multilingual_v2': teile.append('<break time="0.8s" />' if s.get('art') == 'endkarte' else '<break time="0.35s" />')
        elif teile: teile.append('\n\n')   # v3/v4 kennen keine break-Marken, Absätze geben die Pause
        teile.append(t)
    text = ' '.join(teile).replace(' \n\n ', '\n\n')
    abo = json.loads(rufe('/v1/user/subscription')); rest = abo['character_limit'] - abo['character_count']; n = len(re.sub(r'<[^>]+>', '', text))
    print(f'ElevenLabs ({abo["tier"]}): {n} Zeichen, übrig danach {rest - n} von {abo["character_limit"]}.')
    if n > rest: fehler('Das Zeichen-Kontingent reicht nicht.')
    vid, besitzer = ELEVEN.get(stimme, (stimme, None))
    eigene = {v['voice_id'] for v in json.loads(rufe('/v1/voices'))['voices']}
    if vid not in eigene and besitzer: rufe(f'/v1/voices/add/{besitzer}/{vid}', {'new_name': stimme.capitalize()})
    mp3 = ziel.with_suffix('.mp3')
    body = {'text': text, 'model_id': modell, 'voice_settings': {'stability': 0.5, 'similarity_boost': 0.75, 'style': 0.15, 'use_speaker_boost': True}}
    if modell != 'eleven_multilingual_v2': body['language_code'] = os.environ.get('CARTOON_SPRACHE', 'de')
    mp3.write_bytes(rufe(f'/v1/text-to-speech/{vid}?output_format=mp3_44100_128', body))
    print(f'Stimme: {stimme} ({modell})')
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(mp3), '-ar', '48000', '-ac', '1', str(ziel)], check=True); mp3.unlink()


def cmd_stimme(name, test=False, stimme='Charon', stil=None, eleven=False, modell=None):
    f = ordner(name); spec = spec_laden(f)
    text = ' '.join(re.sub(r'\*', '', s.get('text', '')) for s in spec['szenen'] if s.get('text'))
    if eleven: elevenlabs(spec, f / 'stimme.wav', stimme if stimme != 'Charon' else 'chris', modell or 'eleven_v4')
    elif test:   # Mac-Stimme, nur zum Ausprobieren der Kette (kostenlos, lokal)
        subprocess.run(['say', '-v', 'Anna', '-r', '165', '-o', str(f / 'stimme.aiff'), text], check=True)
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(f / 'stimme.aiff'), '-ar', '48000', '-ac', '1', str(f / 'stimme.wav')], check=True); (f / 'stimme.aiff').unlink()
    else:
        cmd = [sys.executable, str(EDIT / 'werkzeuge' / 'generieren' / 'gen.py'), 'stimme', text, str(f / 'stimme.wav'), '--stimme', stimme]
        if stil: cmd += ['--stil', stil]
        if subprocess.run(cmd).returncode: fehler('Die Stimme konnte nicht erzeugt werden (Meldung oben).')
    spec['stimme'] = 'stimme.wav'; (f / 'film.json').write_text(json.dumps(spec, ensure_ascii=False, indent=1), encoding='utf-8')
    print(f'Stimme: {f / "stimme.wav"}')


def cmd_fertig(name):
    f = ordner(name); spec = spec_laden(f); p = plan(f, spec)
    stumm = f / 'bild.mp4'; render(f, 'film', str(stumm))
    ziel = f / f'{name}.mp4'; d = f'{p["dauer"]:.3f}'
    ein = ['-i', str(stumm)]; filt = []; n = 1
    if spec.get('stimme'): ein += ['-i', str(f / spec['stimme'])]; filt.append(f'[{n}:a]aresample=48000,aformat=channel_layouts=stereo[st]'); n += 1
    if spec.get('musik') and (f / spec['musik']).exists():
        ein += ['-stream_loop', '-1', '-i', str(f / spec['musik'])]
        filt.append(f'[{n}:a]aresample=48000,aformat=channel_layouts=stereo,volume={spec.get("musik_pegel", 0.12)},afade=t=out:st={max(0, p["dauer"] - 1.5):.2f}:d=1.5[mu]'); n += 1
    if len(filt) == 2: filt.append('[st][mu]amix=inputs=2:duration=longest:normalize=0,loudnorm=I=-14:TP=-1.5:LRA=11[a]')
    elif filt: filt[-1] = filt[-1].rsplit('[', 1)[0] + ',loudnorm=I=-14:TP=-1.5:LRA=11[a]'
    cmd = ['ffmpeg', '-v', 'error', '-y', *ein]
    cmd += (['-filter_complex', ';'.join(filt), '-map', '0:v', '-map', '[a]', '-c:a', 'aac', '-b:a', '192k'] if filt else ['-map', '0:v'])
    cmd += ['-c:v', 'copy', '-t', d, '-movflags', '+faststart', str(ziel)]
    subprocess.run(cmd, check=True); stumm.unlink(missing_ok=True)
    print(f'Fertig: {ziel} ({p["dauer"]:.1f} s)')


if __name__ == '__main__':
    a = sys.argv[1:]
    if len(a) < 2: sys.exit(__doc__)
    cmd, name = a[0], a[1]
    if cmd == 'neu': cmd_neu(name)
    elif cmd == 'plan': cmd_plan(name)
    elif cmd == 'standbild': cmd_standbild(name, a[2:])
    elif cmd == 'storyboard': cmd_storyboard(name)
    elif cmd == 'stimme': cmd_stimme(name, '--test' in a, a[a.index('--stimme') + 1] if '--stimme' in a else 'Charon', a[a.index('--stil') + 1] if '--stil' in a else None, '--elevenlabs' in a, a[a.index('--modell') + 1] if '--modell' in a else None)
    elif cmd == 'fertig': cmd_fertig(name)
    else: sys.exit(__doc__)
