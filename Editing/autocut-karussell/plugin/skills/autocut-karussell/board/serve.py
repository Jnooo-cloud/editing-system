"""Run the carousel board on this computer, for when Claude can't publish artifacts.

  python serve.py [--home ~/autocut-karussell] [--port 8765] [--no-open]

Serves <home>/board/ at http://127.0.0.1:<port>/. Edits save to <home>/edits.json, uploaded photos to
<home>/uploads/. Both stay outside board/, so they never get published. Stops when the computer restarts; run it
again and everything comes back.
"""
import argparse, json, os, re, sys, threading, uuid, webbrowser
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
HOME = os.path.expanduser(os.environ.get("AUTOCUT_KARUSSELL_HOME", "~/autocut-karussell"))
NAME = re.compile(r"^[A-Za-z0-9_-]{1,80}$")
TYPES = {"image/png": ".png", "image/jpeg": ".jpg", "image/webp": ".webp", "image/gif": ".gif", "image/heic": ".heic",
         "video/mp4": ".mp4", "video/quicktime": ".mov"}
MAX_UPLOAD = 60 * 1024 * 1024
LOCK = threading.Lock()


def make_handler(home):
    board, edits, uploads = os.path.join(home, "board"), os.path.join(home, "edits.json"), os.path.join(home, "uploads")
    shim = open(os.path.join(HERE, "local-shim.js"), encoding="utf-8").read()

    def load():
        try:
            with open(edits, encoding="utf-8") as f:
                return json.load(f)
        except (OSError, ValueError):
            return {}

    def store(data):
        tmp = edits + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=1)
        os.replace(tmp, edits)

    class H(SimpleHTTPRequestHandler):
        def __init__(self, *a, **k):
            super().__init__(*a, directory=board, **k)

        def log_message(self, *a):
            pass

        def send(self, code, body=b"", ctype="application/json"):
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def body(self):
            n = int(self.headers.get("Content-Length") or 0)
            return self.rfile.read(n) if n else b""

        def doc_path(self):
            parts = self.path.split("?")[0].split("/")[2:]
            from urllib.parse import unquote
            parts = [unquote(p) for p in parts]
            if len(parts) != 2 or not all(NAME.match(p) for p in parts):
                return None
            return parts

        def do_GET(self):
            path = self.path.split("?")[0]
            if path in ("/", "/index.html"):
                html = open(os.path.join(board, "index.html"), encoding="utf-8").read()
                html = html.replace("<body>", "<body><script>\n" + shim + "\n</script>", 1)
                return self.send(200, html.encode("utf-8"), "text/html; charset=utf-8")
            if path == "/_db":
                with LOCK:
                    return self.send(200, json.dumps(load()).encode("utf-8"))
            if path.startswith("/_blob/"):
                bid = path[len("/_blob/"):]
                if not NAME.match(bid):
                    return self.send(404)
                for f in os.listdir(uploads) if os.path.isdir(uploads) else []:
                    if os.path.splitext(f)[0] == bid:
                        ext = os.path.splitext(f)[1]
                        ctype = next((t for t, e in TYPES.items() if e == ext), "application/octet-stream")
                        return self.send(200, open(os.path.join(uploads, f), "rb").read(), ctype)
                return self.send(404)
            return super().do_GET()

        def do_PUT(self):
            p = self.doc_path() if self.path.startswith("/_db/") else None
            if not p:
                return self.send(400)
            try:
                value = json.loads(self.body() or b"null")
            except ValueError:
                return self.send(400)
            with LOCK:
                data = load()
                data.setdefault(p[0], {})[p[1]] = value
                store(data)
            self.send(200, b"{}")

        def do_DELETE(self):
            p = self.doc_path() if self.path.startswith("/_db/") else None
            if not p:
                return self.send(400)
            with LOCK:
                data = load()
                data.get(p[0], {}).pop(p[1], None)
                store(data)
            self.send(200, b"{}")

        def do_POST(self):
            if self.path.split("?")[0] != "/_upload":
                return self.send(404)
            n = int(self.headers.get("Content-Length") or 0)
            if n > MAX_UPLOAD:
                return self.send(413)
            ctype = (self.headers.get("Content-Type") or "").split(";")[0].strip().lower()
            ext = TYPES.get(ctype)
            if not ext:
                return self.send(415)
            os.makedirs(uploads, exist_ok=True)
            bid = uuid.uuid4().hex
            with open(os.path.join(uploads, bid + ext), "wb") as f:
                f.write(self.rfile.read(n))
            self.send(200, json.dumps({"id": bid, "url": "/_blob/" + bid, "sizeBytes": n, "contentType": ctype}).encode())

    return H


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--home", default=HOME)
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--no-open", action="store_true")
    a = ap.parse_args()
    home = os.path.expanduser(a.home)
    if not os.path.exists(os.path.join(home, "board", "index.html")):
        sys.exit(f"serve: no board yet at {home}/board/index.html. Build it first (board/build.py).")
    handler = make_handler(home)
    for port in range(a.port, a.port + 20):
        try:
            srv = ThreadingHTTPServer(("127.0.0.1", port), handler)
            break
        except OSError:
            continue
    else:
        sys.exit(f"serve: ports {a.port}-{a.port + 19} are all busy")
    url = f"http://127.0.0.1:{port}/"
    print(f"Carousel board: {url}", flush=True)
    if not a.no_open:
        webbrowser.open(url)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
