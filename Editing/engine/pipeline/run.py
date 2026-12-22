"""Starter für die Schritte des Pakets ohne zsh (Windows; auf dem Mac nur zum Testen). Gegenstück zu pipeline/run:
richtige Python-Umgebung, Werkzeuge aus tools/ vorn im Suchpfad, Brücke zum Workspace, Aufrufe mit .py bleiben im gebauten Paket gültig.

  <python> pipeline/run.py 05_build_cutlist.py --reel <id>      Windows: pipeline\\run.cmd 05_build_cutlist.py --reel <id>
"""
import os, random, signal, subprocess, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent; ROOT = HERE.parent


def python():
    for basis in (os.environ.get('ES_PYTHON_DIR'), os.environ.get('RESOLVE_MCP_DIR'), ROOT / 'tools' / 'python', ROOT / 'tools' / 'davinci-resolve-mcp'):
        for rel in ('venv/Scripts/python.exe', 'venv/bin/python'):
            if basis and (Path(basis) / rel).exists(): return str(Path(basis) / rel)
    return None


def bruecke(args):
    """Schritt an den Workspace übergeben, wenn der Assistent in einer Sandbox läuft (siehe pipeline/run). None = selbst ausführen."""
    b = os.environ.get('ES_BRUECKE')
    if not b or not Path(b).is_dir() or os.environ.get('ES_BRUECKE_INNEN'): return None
    b = Path(b); bid = f'{int(time.time())}-{os.getpid()}-{random.randrange(10 ** 6)}'; f = lambda end: b / f'{bid}.{end}'
    def weg():
        for p in b.glob(bid + '.*'): p.unlink(missing_ok=True)
    f('aus').write_bytes(b''); f('teil').write_text('\0'.join(args), encoding='utf-8'); f('teil').replace(f('auftrag'))
    for _ in range(40):
        if f('angenommen').exists() or f('fertig').exists(): break
        time.sleep(0.2)
    else: weg(); return None
    pos = 0
    def zeig():
        nonlocal pos
        try:
            with f('aus').open('rb') as h: h.seek(pos); neu = h.read(); pos += len(neu)
            sys.stdout.buffer.write(neu); sys.stdout.flush()
        except OSError: pass
    try:
        while not f('fertig').exists(): zeig(); time.sleep(0.3)
    except KeyboardInterrupt: f('stopp').write_text(''); return 130
    time.sleep(0.4); zeig()
    try: code = int(f('fertig').read_text().strip() or 1)
    except ValueError: code = 1
    weg(); return code


def beenden(pr):
    if os.name == 'nt': subprocess.run(['taskkill', '/T', '/F', '/PID', str(pr.pid)], capture_output=True)   # ganzer Prozessbaum, sonst läuft ffmpeg weiter
    else: pr.terminate()


def main():
    args = sys.argv[1:]
    if not args: sys.exit(__doc__)
    env = dict(os.environ); vor = [ROOT / 'tools' / 'bin', ROOT / 'tools' / 'node' / 'bin', ROOT / 'tools' / 'node', Path.home() / '.local' / 'bin']
    env['PATH'] = os.pathsep.join([str(p) for p in vor] + [env.get('PATH', '')]); env['PLAYWRIGHT_BROWSERS_PATH'] = str(ROOT / 'tools' / 'playwright')
    env['PYTHONUTF8'] = '1'; env['PYTHONIOENCODING'] = 'utf-8'   # Windows: Umlaute in Dateien und Ausgaben, sonst rechnet Python mit der alten Codepage
    os.environ.update(env); code = bruecke(args)
    if code is not None: sys.exit(code)
    py = python()
    if not py: sys.exit('Python-Umgebung fehlt (tools/python). Zuerst die Einrichtung ausführen.')
    if not (HERE / args[0]).exists() and args[0].endswith('.py') and (HERE / (args[0][:-3] + '.pyc')).exists(): args[0] = args[0][:-3] + '.pyc'   # gebautes Paket
    kind = subprocess.Popen([py, *args], cwd=HERE, env=env)
    def ende(*_):   # wird der Starter beendet, endet auch der Schritt (sonst liefe ein Render oder der Workspace verwaist weiter)
        beenden(kind); sys.exit(143)
    signal.signal(signal.SIGTERM, ende)
    try: sys.exit(kind.wait())
    except KeyboardInterrupt: beenden(kind); sys.exit(130)


if __name__ == '__main__': main()
