"""Local travel search: http://localhost:8790 . One page, one request per source so results fill in as each answers. Nothing leaves this PC except the searches themselves."""
import datetime, json, os, threading, time, urllib.parse as U
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import cloud, flixbus, trainline, trip

HERE = os.path.dirname(os.path.abspath(__file__))
SOURCES = {"flixbus": flixbus, "trainline": trainline, **{n: cloud.Source(n) for n in cloud.NAMES}}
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
        elif u.path == "/api/start":
            try:
                o, d = q["from"].strip(), q["to"].strip()
                a = q["out_a"]; b = q.get("out_b") or a
                ra = q.get("ret_a") or None; rb = q.get("ret_b") or ra
                for x in (a, b, ra, rb):
                    if x:
                        datetime.date.fromisoformat(x)
                self._json({"ok": True, "id": trip.start(o, d, a, b, ra, rb)})
            except (KeyError, ValueError) as e:
                self._json({"ok": False, "error": "need from, to, out_a (YYYY-MM-DD): " + str(e)[:80]}, 400)
        elif u.path == "/api/job":
            s = trip.snapshot(q.get("id", ""))
            self._json(s if s else {"ok": False, "error": "unknown job"}, 200 if s else 404)
        elif u.path.startswith("/logos/") and u.path.endswith(".png") and "/" not in u.path[7:] and ".." not in u.path:
            p = os.path.join(HERE, "logos", u.path[7:])
            if not os.path.isfile(p):
                return self.send_error(404)
            b = open(p, "rb").read()
            self.send_response(200); self.send_header("Content-Type", "image/png"); self.send_header("Cache-Control", "max-age=86400"); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
        else:
            self.send_error(404)

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    print("Travel search on http://localhost:8790  (close this window to stop)")
    ThreadingHTTPServer(("127.0.0.1", 8790), H).serve_forever()
