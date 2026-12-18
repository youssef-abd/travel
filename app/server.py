"""Local travel search: http://localhost:8790 . One page, one request per source so results fill in as each answers. Nothing leaves this PC except the searches themselves."""
import datetime, json, os, threading, time, urllib.parse as U
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import checkmybus, cloud, flixbus, trainline

HERE = os.path.dirname(os.path.abspath(__file__))
SOURCES = {"flixbus": flixbus, "checkmybus": checkmybus, "trainline": trainline, **{n: cloud.Source(n) for n in cloud.NAMES}}
LOCKS = {k: threading.Lock() for k in SOURCES}  # one search at a time per source (Trainline may drive Chrome)


class H(BaseHTTPRequestHandler):
    def _json(self, obj, code=200):
        b = json.dumps(obj).encode()
        self.send_response(code); self.send_header("Content-Type", "application/json; charset=utf-8"); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)

    def do_GET(self):
        u = U.urlparse(self.path); q = {k: v[0] for k, v in U.parse_qs(u.query).items()}
        if u.path == "/":
            b = open(os.path.join(HERE, "index.html"), "rb").read()
            self.send_response(200); self.send_header("Content-Type", "text/html; charset=utf-8"); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
        elif u.path == "/api/sources":
            self._json(list(SOURCES))
        elif u.path == "/api/search":
            src, o, d, date = q.get("source"), q.get("from", "").strip(), q.get("to", "").strip(), q.get("date", "")
            if src not in SOURCES or not o or not d:
                return self._json({"ok": False, "error": "missing source, from or to"}, 400)
            try:
                datetime.date.fromisoformat(date)
            except ValueError:
                return self._json({"ok": False, "error": "date must be YYYY-MM-DD"}, 400)
            t = time.time()
            try:
                with LOCKS[src]:
                    rows = SOURCES[src].search(o, d, date)
                self._json({"ok": True, "rows": rows, "ms": int((time.time() - t) * 1000)})
            except Exception as e:
                self._json({"ok": False, "error": str(e)[:300], "ms": int((time.time() - t) * 1000)})
        else:
            self.send_error(404)

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    print("Travel search on http://localhost:8790  (close this window to stop)")
    ThreadingHTTPServer(("127.0.0.1", 8790), H).serve_forever()
