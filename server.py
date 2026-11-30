"""Talk sync: one presenter (phone), any number of viewers (phones, room screen). Standard library only.
GET  /talk/            audience page (follows the presenter's slide live via SSE, polls as fallback)
GET  /talk/present     presenter page; needs ?key=<PRESENTER_KEY> once (kept in a cookie)
GET  /talk/state       {"slide": n, "ts": ...}
GET  /talk/events      SSE stream of state
POST /talk/set         {"slide": n} with the presenter key (cookie or X-Key header)
Slides and notes come from slides.json beside this file; edit it and restart."""
import json, os, sys, time, threading, html, secrets
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from http.cookies import SimpleCookie
from pathlib import Path

HERE = Path(__file__).parent
PORT = int(os.environ.get("TALK_PORT", "8095"))
KEY = os.environ.get("PRESENTER_KEY") or (HERE / "presenter.key").read_text().strip()
DECK = json.loads(((HERE / "slides.json") if (HERE / "slides.json").exists() else (HERE / "example-slides.json")).read_text())   # your deck, or the example
STATE_FILE = HERE / "state.json"
state = {"slide": 0, "ts": time.time()}
if STATE_FILE.exists():
    try: state.update(json.loads(STATE_FILE.read_text()))
    except Exception: pass
lock = threading.Lock(); subscribers: list = []

def set_slide(n: int):
    with lock:
        state["slide"] = max(0, min(len(DECK["slides"]) - 1, int(n))); state["ts"] = time.time()
        STATE_FILE.write_text(json.dumps(state))
        payload = f"data: {json.dumps(state)}\n\n".encode()
        dead = []
        for q in subscribers:
            try: q.put_nowait(payload)
            except Exception: dead.append(q)
        for q in dead: subscribers.remove(q)

import queue
def page(kind: str) -> bytes:
    deck_json = json.dumps(DECK, ensure_ascii=False).replace("<", "\\u003c")
    base = (HERE / "page.html").read_text()
    return base.replace("__DECK__", deck_json).replace("__MODE__", kind).encode()

class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def _send(self, code, body, ctype="text/html; charset=utf-8", extra=None):
        self.send_response(code); self.send_header("Content-Type", ctype); self.send_header("Cache-Control", "no-store")
        for k, v in (extra or {}).items(): self.send_header(k, v)
        self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)
    def _key_ok(self):
        c = SimpleCookie(self.headers.get("Cookie", "")); k = self.headers.get("X-Key") or (c["pk"].value if "pk" in c else "")
        return secrets.compare_digest(k, KEY)
    def do_GET(self):
        p, _, qs = self.path.partition("?"); q = dict(x.split("=", 1) for x in qs.split("&") if "=" in x)
        if p in ("/talk", "/talk/"): return self._send(200, page("view"))
        if p == "/talk/present":
            if q.get("key") == KEY: return self._send(200, page("present"), extra={"Set-Cookie": f"pk={KEY}; Path=/talk; Max-Age=86400; SameSite=Lax; Secure"})
            if self._key_ok(): return self._send(200, page("present"))
            return self._send(403, b"presenter key required", "text/plain")
        if p == "/talk/state": return self._send(200, json.dumps(state).encode(), "application/json")
        if p == "/talk/events":
            self.send_response(200); self.send_header("Content-Type", "text/event-stream"); self.send_header("Cache-Control", "no-store"); self.send_header("X-Accel-Buffering", "no"); self.end_headers()
            qq = queue.Queue(); subscribers.append(qq)
            try:
                self.wfile.write(f"data: {json.dumps(state)}\n\n".encode()); self.wfile.flush()
                while True:
                    try: m = qq.get(timeout=20)
                    except queue.Empty: m = b": ping\n\n"
                    self.wfile.write(m); self.wfile.flush()
            except Exception: pass
            finally:
                if qq in subscribers: subscribers.remove(qq)
            return
        return self._send(404, b"not found", "text/plain")
    def do_POST(self):
        if self.path.split("?")[0] == "/talk/set":
            if not self._key_ok(): return self._send(403, b"no", "text/plain")
            raw = self.rfile.read(int(self.headers.get("Content-Length", "0") or 0)) or b"{}"
            try: body = json.loads(raw)
            except Exception: body = {}
            set_slide(body.get("slide", 0)); return self._send(200, json.dumps(state).encode(), "application/json")
        return self._send(404, b"not found", "text/plain")

if __name__ == "__main__":
    print(f"talk sync on 127.0.0.1:{PORT}, {len(DECK['slides'])} slides", flush=True)
    ThreadingHTTPServer(("127.0.0.1", PORT), H).serve_forever()
