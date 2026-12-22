"""Lizenzprüfung (v1, 18.11.2026). Läuft ohne Server und ohne Anbieter: Ein Lizenzschlüssel ist ein vom Verkäufer signierter Datensatz.

Schlüssel  = ES1.<Daten>.<Signatur>   (Daten: Name, E-Mail, Nummer, Ablaufdatum; Signatur: Ed25519 mit dem privaten Schlüssel des Verkäufers)
Aktivieren = Signatur prüfen, an dieses Gerät binden (Geräte-Kennung aus der Hardware-UUID), ablegen unter
             ~/Library/Application Support/Editing System/lizenz.json
Prüfen     = bei jedem Start: Signatur, Produkt, Ablaufdatum, Gerät. Kein Netz nötig.

Was das leistet: Ohne gültigen Schlüssel startet nichts; jeder Schlüssel trägt Namen und E-Mail des Käufers (weitergegebene Schlüssel
sind zuordenbar); eine kopierte Lizenzdatei läuft auf einem anderen Gerät nicht. Was es NICHT leistet: Der Käufer kann seinen
Schlüssel auf beliebig vielen Geräten selbst aktivieren. Eine Geräte-Obergrenze braucht eine Zählstelle im Netz (ONLINE unten, noch leer).

Pflicht ist die Prüfung nur im gebauten Paket (Datei LIZENZ-PFLICHT im Paketordner) oder mit ES_LIZENZ_PFLICHT=1. In der Arbeitskopie
des Entwicklers läuft alles ohne Schlüssel.

Aufruf: <python> lizenz.py aktivieren <Schlüssel> | status | abmelden
"""
import base64, hashlib, json, os, subprocess, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PRODUKT = 'editing-system'
# Öffentlicher Schlüssel des Verkäufers (Ed25519, 32 Byte, base64). Der private Teil liegt nur beim Verkäufer (Schlüsselbund), nie im Paket.
OEFFENTLICH = '@@OEFFENTLICHER_SCHLUESSEL@@'
WIN = os.name == 'nt'
ABLAGE = ((Path(os.environ.get('APPDATA') or Path.home() / 'AppData' / 'Roaming') if WIN else Path.home() / 'Library' / 'Application Support')) / 'Editing System' / 'lizenz.json'
TESTBAU = OEFFENTLICH.startswith('@@')   # noch kein echter Schlüssel eingebaut: nur dann darf ein Test-Schlüssel per Umgebung kommen
# Käufe über Whop (seit 21.11.2026): Der Käufer gibt seinen Whop-Schlüssel ein, der Aktivierungs-Dienst des Verkäufers (verkauf/dienst) prüft den Kauf,
# zählt die Geräte und gibt eine signierte Freigabe ES2.<Daten>.<Signatur> für dieses Gerät zurück. Sie gilt gut sechs Wochen; ist sie älter als
# FRISCH_TAGE, holt Autocut still eine neue (höchstens ein Versuch am Tag). Ohne Netz läuft alles weiter, bis die Freigabe abläuft.
DIENST = '@@LIZENZ_DIENST@@'                 # Adresse des Dienstes, vom Paketbau eingesetzt (leer: nur ES1-Schlüssel)
DIENST_OEFFENTLICH = '@@DIENST_SCHLUESSEL@@'   # öffentlicher Schlüssel des Dienstes (eigenes Schlüsselpaar)
FRISCH_TAGE = 30
PFLICHT = '@@PFLICHT@@'   # der Paketbau setzt hier '1' ein: Die Pflicht steckt im Bytecode, Löschen der Datei LIZENZ-PFLICHT schaltet sie nicht ab


class LizenzFehler(Exception):
    grund = None


class Offline(LizenzFehler):
    """Der Dienst ist nicht erreichbar oder kann gerade nicht prüfen. Kein Urteil über die Lizenz."""


ENDGUELTIG = {'unbekannt', 'produkt', 'ungueltig', 'geraete'}   # Antworten des Dienstes, die die Lizenz selbst betreffen


def _dienst():
    if TESTBAU and os.environ.get('ES_LIZENZ_DIENST'): return os.environ['ES_LIZENZ_DIENST'], os.environ.get('ES_LIZENZ_DIENST_SCHLUESSEL')
    return (None, None) if DIENST.startswith('@@') or not DIENST else (DIENST, DIENST_OEFFENTLICH)


def _frage(url, pfad, body):
    import urllib.request, urllib.error
    rq = urllib.request.Request(url.rstrip('/') + pfad, data=json.dumps(body).encode(), headers={'Content-Type': 'application/json', 'User-Agent': 'Autocut'})
    try:
        with urllib.request.urlopen(rq, timeout=8) as r: return json.loads(r.read())
    except urllib.error.HTTPError as e:
        try: d = json.loads(e.read())
        except Exception: d = {}
        f = (LizenzFehler if d.get('grund') in ENDGUELTIG or d.get('grund') == 'reset' else Offline)(d.get('fehler') or 'Der Lizenz-Dienst antwortet nicht wie erwartet.'); f.grund = d.get('grund'); raise f
    except (OSError, ValueError):
        raise Offline('Der Lizenz-Dienst ist nicht erreichbar. Bitte die Internetverbindung prüfen.')


def _zeige(d):
    """Angaben für Anzeige und Aufrufer: ES2-Freigaben tragen keinen Namen (Whop gibt ihn nicht heraus), nur die Nummer des Kaufs."""
    return d if d.get('v') != 2 else {**d, 'name': 'Kauf über Whop', 'email': f"Kauf vom {d.get('kauf') or '?'}", 'frei_bis': d.get('bis'), 'bis': None}


def _test():
    return os.environ.get('ES_LIZENZ_TESTSCHLUESSEL') if TESTBAU else None


def _b64(s):
    return base64.urlsafe_b64decode(s + '=' * (-len(s) % 4))


def geraet():
    """Kennung dieses Geräts: Hash der Hardware-UUID (die UUID selbst wird nirgends gespeichert)."""
    if WIN:   # Windows: die Kennung der Installation aus der Registrierung
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r'SOFTWARE\Microsoft\Cryptography', 0, winreg.KEY_READ | winreg.KEY_WOW64_64KEY) as k: uuid = winreg.QueryValueEx(k, 'MachineGuid')[0]
        except OSError: uuid = None
    else:
        out = subprocess.run(['ioreg', '-rd1', '-c', 'IOPlatformExpertDevice'], capture_output=True, text=True).stdout
        uuid = next((l.split('"')[-2] for l in out.splitlines() if 'IOPlatformUUID' in l), None)
    if not uuid: raise LizenzFehler('Geräte-Kennung nicht lesbar.')
    return hashlib.sha256(f'{PRODUKT}:{uuid}'.encode()).hexdigest()[:32]


def lesen(key, oeffentlich=None, art='ES1'):
    """Schlüssel prüfen und seine Daten liefern. Wirft LizenzFehler mit einer Meldung für den Nutzer."""
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
    from cryptography.exceptions import InvalidSignature
    if not oeffentlich and TESTBAU: raise LizenzFehler('In diesem Paket ist noch kein Verkäufer-Schlüssel eingebaut (Testbau).')
    parts = key.strip().split('.')
    if len(parts) != 3 or parts[0] != art: raise LizenzFehler('Das ist kein Lizenzschlüssel für dieses Programm.')
    try:
        daten, sig = _b64(parts[1]), _b64(parts[2])
        Ed25519PublicKey.from_public_bytes(base64.b64decode(oeffentlich or OEFFENTLICH)).verify(sig, parts[0].encode() + b'.' + parts[1].encode())
        d = json.loads(daten)
    except InvalidSignature:
        raise LizenzFehler('Der Lizenzschlüssel ist ungültig (Signatur stimmt nicht). Bitte genau so einfügen, wie er in deinem Kauf steht.')
    except Exception:
        raise LizenzFehler('Der Lizenzschlüssel ist beschädigt oder unvollständig.')
    if d.get('produkt') != PRODUKT: raise LizenzFehler('Der Lizenzschlüssel gehört zu einem anderen Produkt.')
    if not isinstance(d, dict): raise LizenzFehler('Der Lizenzschlüssel ist beschädigt oder unvollständig.')
    if art == 'ES1' and d.get('bis') and d['bis'] < time.strftime('%Y-%m-%d'): raise LizenzFehler(f"Die Lizenz ist am {d['bis']} abgelaufen.")
    return d


def _ablegen(ablage, st):
    ablage = Path(ablage); ablage.parent.mkdir(parents=True, exist_ok=True); tmp = ablage.with_name(ablage.name + f'.{os.getpid()}.teil')
    tmp.write_text(json.dumps(st, indent=1), encoding='utf-8'); os.chmod(tmp, 0o600); tmp.replace(ablage)


def _freigabe(key, dienst):
    """Beim Dienst eine Freigabe für dieses Gerät holen und prüfen (Signatur des Dienstes, richtiges Gerät)."""
    url, pub = dienst or _dienst()
    if not url or not pub: raise LizenzFehler('Das ist kein Lizenzschlüssel für dieses Programm.' if not url else 'In diesem Paket fehlt der Schlüssel des Lizenz-Dienstes.')
    r = _frage(url, '/aktivieren', {'schluessel': key, 'geraet': geraet()}); d = lesen(str(r.get('lizenz') or ''), pub, 'ES2')
    if d.get('geraet') != geraet(): raise LizenzFehler('Der Lizenz-Dienst hat eine Freigabe für ein anderes Gerät geschickt.')
    return r['lizenz'], d


def aktivieren(key, ablage=None, oeffentlich=None, dienst=None):
    key = key.strip(); ablage = Path(ablage or ABLAGE); st = {'schluessel': key, 'geraet': geraet(), 'aktiviert': time.strftime('%Y-%m-%d %H:%M'), 'gesehen': time.strftime('%Y-%m-%d')}
    if key.startswith('ES1.'): d = lesen(key, oeffentlich)   # vom Verkäufer direkt ausgestellter Schlüssel: ohne Netz
    else:
        try: liz, d = _freigabe(key, dienst)
        except Offline as e: raise LizenzFehler(str(e))
        st.update(lizenz=liz, versucht=time.strftime('%Y-%m-%d'))
    _ablegen(ablage, st); return _zeige(d)


def abmelden(ablage=None, dienst=None):
    """Dieses Gerät beim Dienst freigeben (macht einen der Geräteplätze wieder frei) und die Lizenzdatei entfernen."""
    ablage = Path(ablage or ABLAGE); frei = False
    try: st = json.loads(ablage.read_text(encoding='utf-8'))
    except Exception: st = {}
    if not isinstance(st, dict): st = {}
    url, _ = dienst or _dienst()
    if st.get('lizenz') and url:
        try: _frage(url, '/abmelden', {'schluessel': st['schluessel'], 'geraet': geraet()}); frei = True
        except LizenzFehler: pass
    ablage.unlink(missing_ok=True); return frei


def _online(st, ablage, dienst):
    """Freigabe des Dienstes prüfen und bei Bedarf still erneuern. Ohne Netz gilt die vorhandene weiter, bis sie abläuft."""
    _, pub = dienst or _dienst(); d = lesen(st['lizenz'], pub, 'ES2'); heute = time.strftime('%Y-%m-%d')
    if d.get('geraet') != geraet(): raise LizenzFehler('Die Lizenzdatei stammt von einem anderen Gerät. Bitte hier neu aktivieren.')
    alter = (time.time() - time.mktime(time.strptime(d['ausgestellt'], '%Y-%m-%d'))) / 86400; abgelaufen = d['bis'] < heute
    if abgelaufen or (alter >= FRISCH_TAGE and st.get('versucht') != heute):
        try:
            liz, d = _freigabe(st['schluessel'], dienst); st.update(lizenz=liz, versucht=heute); _ablegen(ablage, st)
        except Offline:
            if abgelaufen: raise LizenzFehler('Autocut konnte die Lizenz seit über sechs Wochen nicht prüfen. Bitte einmal mit Internet starten.')
            try: st['versucht'] = heute; _ablegen(ablage, st)
            except OSError: pass
    return d


def pflicht():
    return PFLICHT == '1' or os.environ.get('ES_LIZENZ_PFLICHT') == '1' or (ROOT / 'LIZENZ-PFLICHT').exists()


def _uhr(st, ablage):
    """Ablauf hängt an der Uhr des Geräts: Das größte schon gesehene Datum wird mitgeschrieben, ein Rücksprung um mehr als einen Tag gilt nicht."""
    heute = time.strftime('%Y-%m-%d'); gesehen = str(st.get('gesehen') or '')
    if gesehen and heute < time.strftime('%Y-%m-%d', time.localtime(time.mktime(time.strptime(gesehen, '%Y-%m-%d')) - 86400)):
        raise LizenzFehler(f'Die Uhr dieses Geräts steht vor dem {gesehen}. Bitte Datum und Uhrzeit in den Systemeinstellungen richtig stellen.')
    if heute > gesehen:
        st['gesehen'] = heute
        try: _ablegen(ablage, st)
        except OSError: pass


def pruefen(ablage=None, oeffentlich=None, erzwingen=False, dienst=None):
    """Am Programmstart aufrufen. Ohne Pflicht (Arbeitskopie) passiert nichts. Sonst: Daten der Lizenz, oder Abbruch mit klarer Meldung."""
    if not (erzwingen or pflicht()): return None
    ablage = Path(ablage or os.environ.get('ES_LIZENZ_DATEI') or ABLAGE)
    try:
        if not ablage.exists(): raise LizenzFehler('Dieses Programm ist auf diesem Gerät noch nicht aktiviert.')
        st = json.loads(ablage.read_text(encoding='utf-8'))
        if not isinstance(st, dict): raise ValueError('keine Lizenzdatei')
        if st.get('geraet') != geraet(): raise LizenzFehler('Die Lizenzdatei stammt von einem anderen Gerät. Bitte hier neu aktivieren.')
        _uhr(st, ablage)
        if st.get('lizenz'): return _zeige(_online(st, ablage, dienst))   # Kauf über Whop
        return lesen(st['schluessel'], oeffentlich or _test())
    except LizenzFehler as e:
        raise SystemExit(f'LIZENZ: {e}\nAktivieren: zsh pipeline/run ../engine/lizenz.py aktivieren <Lizenzschlüssel aus deinem Kauf>')
    except (ValueError, KeyError, TypeError, AttributeError):
        raise SystemExit('LIZENZ: Die Lizenzdatei ist beschädigt. Bitte neu aktivieren: zsh pipeline/run ../engine/lizenz.py aktivieren <Schlüssel>')


if __name__ == '__main__':
    a = sys.argv[1:]; test = _test(); datei = os.environ.get('ES_LIZENZ_DATEI')
    try:
        if a[:1] == ['aktivieren'] and len(a) == 2:
            d = aktivieren(a[1], datei, test); print(f"Aktiviert für {d['name']} ({d['email']})" + (f", gültig bis {d['bis']}" if d.get('bis') else ', ohne Ablaufdatum') + '.')
        elif a[:1] == ['status']:
            d = pruefen(datei, test, erzwingen=True); print(f"Lizenz gültig: {d['name']} ({d['email']}), Nummer {d['nr']}" + (f", bis {d['bis']}" if d.get('bis') else ''))
        elif a[:1] in (['entfernen'], ['abmelden']):
            frei = abmelden(datei); print('Lizenz von diesem Gerät entfernt.' + (' Der Geräteplatz ist wieder frei.' if frei else ''))
        else:
            sys.exit(__doc__)
    except LizenzFehler as e:
        sys.exit(f'LIZENZ: {e}')
