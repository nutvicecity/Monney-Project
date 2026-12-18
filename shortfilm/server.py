"""เว็บต้นแบบ: python -m shortfilm.server แล้วเปิด http://localhost:8090

ตัวแปรที่ใช้ (ไม่มีก็รันได้ จะเป็นโหมดทดลอง):
  DEEPSEEK_API_KEY / DEEPSEEK_MODEL  เขียนบทด้วย AI จริง
  VIDEO_PROVIDER=stub|fal, FAL_KEY, VIDEO_MODEL=kling3-std  สร้างวิดีโอ
  ALLOW_PAID_VIDEO=1  ต้องตั้งเองถึงจะยอมเรียกโมเดลที่เสียเงิน (กันกดพลาด)
  SHORTFILM_DATA=./shortfilm-data  ที่เก็บฐานข้อมูลและไฟล์หนัง
"""

import json
import logging
import os
import re
import threading
import time
import uuid
from collections import defaultdict, deque
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from . import jobs, moderation, pricing, script_writer, video

log = logging.getLogger("shortfilm")
STATIC = Path(__file__).parent / "static"
MAX_BODY = 20_000
SCRIPT_LIMIT_PER_HOUR = 10   # ต่อ IP กันคนยิงเปลืองค่า AI
SCRIPTS_KEEP = 500


class App:
    def __init__(self, data_dir: str | Path | None = None, provider=None):
        data = Path(data_dir or os.environ.get("SHORTFILM_DATA", "shortfilm-data"))
        data.mkdir(parents=True, exist_ok=True)
        self.store = jobs.FilmStore(data / "films.db", data / "films")
        self.provider = provider or video.get_provider()
        self.scripts: dict[str, dict] = {}
        self.hits: dict[str, deque] = defaultdict(deque)
        self.lock = threading.Lock()

    def allow(self, ip: str) -> bool:
        now = time.time()
        with self.lock:
            q = self.hits[ip]
            while q and now - q[0] > 3600:
                q.popleft()
            if len(q) >= SCRIPT_LIMIT_PER_HOUR:
                return False
            q.append(now)
            return True

    def make_script(self, body: dict, ip: str) -> tuple[int, dict]:
        idea = str(body.get("idea", ""))
        check = moderation.check_prompt(idea)
        if not check.ok:
            return 400, {"ok": False, "reasons": check.reasons}
        if not self.allow(ip):
            return 429, {"ok": False, "reasons": ["วันนี้เขียนบทเยอะแล้ว รอสักครู่แล้วลองใหม่นะคะ"]}
        try:
            length = int(body.get("length_sec", 60))
        except (TypeError, ValueError):
            length = 60
        try:
            script = script_writer.write_script(idea, length, str(body.get("style", "drama")),
                                                str(body.get("aspect", "9:16")))
        except script_writer.ScriptError as e:
            return 400, {"ok": False, "reasons": [str(e)]}
        # ตรวจซ้ำทุกช็อตที่ AI เขียน เผื่อ AI ใส่สิ่งต้องห้ามเอง
        for s in script["shots"]:
            again = moderation.check_prompt(f"{s['visual_prompt_en']} {s['narration_th']}", max_chars=10_000)
            if not again.ok:
                return 400, {"ok": False, "reasons": again.reasons}
        script_id = uuid.uuid4().hex[:12]
        with self.lock:
            self.scripts[script_id] = script
            while len(self.scripts) > SCRIPTS_KEEP:
                self.scripts.pop(next(iter(self.scripts)))
        model = getattr(self.provider, "model", "kling3-std")
        est = pricing.estimate(script["length_sec"], "kling3-std" if model == "stub" else model)
        return 200, {"ok": True, "script_id": script_id, "script": script, "estimate": est}

    def make_film(self, body: dict) -> tuple[int, dict]:
        script = self.scripts.get(str(body.get("script_id", "")))
        if not script:
            return 404, {"ok": False, "reasons": ["ไม่พบบทนี้ ลองเขียนบทใหม่อีกครั้ง"]}
        if self.provider.name != "stub" and os.environ.get("ALLOW_PAID_VIDEO") != "1":
            return 403, {"ok": False, "reasons": ["ระบบยังไม่เปิดรับสร้างวิดีโอจริง"]}
        # ของจริง: ต้องชำระเงินก่อน (PromptPay) แล้วจึงสร้างงานนี้
        return 200, {"ok": True, "film_id": self.store.create(script, self.provider.name)}


def handler_for(app: App):
    class Handler(BaseHTTPRequestHandler):
        server_version = "ShortFilm/0.1"

        def log_message(self, fmt, *args):
            log.info("%s %s", self.address_string(), fmt % args)

        def _json(self, code: int, payload: dict) -> None:
            data = json.dumps(payload, ensure_ascii=False).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def _file(self, path: Path, ctype: str) -> None:
            data = path.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def _body(self) -> dict | None:
            n = int(self.headers.get("Content-Length") or 0)
            if n <= 0 or n > MAX_BODY:
                return None
            try:
                body = json.loads(self.rfile.read(n))
            except (json.JSONDecodeError, UnicodeDecodeError):
                return None
            return body if isinstance(body, dict) else None

        def do_GET(self):  # noqa: N802
            path = self.path.split("?")[0]
            if path in ("/", "/index.html"):
                return self._file(STATIC / "index.html", "text/html; charset=utf-8")
            if path in ("/moderation_rules.json", "/sample_script.json"):
                return self._file(STATIC / path[1:], "application/json")
            if path == "/plan.html":
                return self._file(STATIC / "plan.html", "text/html; charset=utf-8")
            if path == "/api/health":
                return self._json(200, {"ok": True, "provider": app.provider.name,
                                        "ai_script": bool(os.environ.get("DEEPSEEK_API_KEY"))})
            m = re.fullmatch(r"/api/films/([0-9a-f]{12})(/video)?", path)
            if m:
                if m.group(2):
                    out = app.store.output_path(m.group(1))
                    return self._file(out, "video/mp4") if out and out.exists() else self._json(404, {"ok": False})
                film = app.store.get(m.group(1))
                return self._json(200, {"ok": True, **film}) if film else self._json(404, {"ok": False})
            self._json(404, {"ok": False})

        def do_POST(self):  # noqa: N802
            body = self._body()
            if body is None:
                return self._json(400, {"ok": False, "reasons": ["ข้อมูลไม่ถูกต้อง"]})
            if self.path == "/api/script":
                return self._json(*app.make_script(body, self.client_address[0]))
            if self.path == "/api/films":
                return self._json(*app.make_film(body))
            self._json(404, {"ok": False})

    return Handler


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    app = App()
    threading.Thread(target=jobs.run_worker, args=(app.store, app.provider), daemon=True).start()
    port = int(os.environ.get("PORT", "8090"))
    log.info("short film prototype on http://localhost:%s (video provider: %s)", port, app.provider.name)
    ThreadingHTTPServer(("0.0.0.0", port), handler_for(app)).serve_forever()


if __name__ == "__main__":
    main()
