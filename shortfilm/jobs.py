"""คิวงานสร้างหนัง: เก็บใน SQLite, ทีละช็อต, ลองใหม่เมื่อพัง, ตัดต่อเมื่อครบ.

สถานะหนัง: rendering -> stitching -> done | failed
สถานะช็อต: queued -> running -> done | failed (ลองใหม่ได้ MAX_ATTEMPTS ครั้งต่อขั้น)
ขั้นของช็อต (stage): แพ็กที่มีโมเดลภาพ สร้างภาพก่อน (image) แล้ว
  - ช็อตวิดีโอ: เอาภาพไปขยับเป็นคลิป (video)
  - ช็อตภาพนิ่ง: ทำคลิปซูม/เลื่อนกล้องจากภาพบนเครื่องเรา ไม่เสียค่าโมเดลเพิ่ม
แพ็กที่ไม่มีโมเดลภาพ สร้างวิดีโอจากข้อความเลย (video)
ถ้าหนังพัง ให้คืนเครดิต/เงินลูกค้า (refund_due = 1) แล้วแจ้งทาง LINE.
"""

import json
import logging
import sqlite3
import threading
import time
import urllib.request
import uuid
from pathlib import Path

from . import pricing, stitch

log = logging.getLogger(__name__)
MAX_ATTEMPTS = 3
MAX_RUNNING = 4           # ส่งพร้อมกันกี่ช็อต (ตามโควตาของผู้ให้บริการ)
COLORS = ["0x264653", "0x2a9d8f", "0xe9c46a", "0xf4a261", "0xe76f51", "0x6d597a"]

SCHEMA = """
CREATE TABLE IF NOT EXISTS films (
  id TEXT PRIMARY KEY, created REAL, status TEXT, aspect TEXT, provider TEXT, package TEXT,
  script TEXT, output TEXT, error TEXT, refund_due INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS shots (
  film_id TEXT, no INTEGER, seconds INTEGER, prompt TEXT, kind TEXT, stage TEXT, model TEXT,
  status TEXT, request_id TEXT, attempts INTEGER DEFAULT 0, image_url TEXT, video_url TEXT,
  path TEXT, error TEXT, PRIMARY KEY (film_id, no));
"""


class FilmStore:
    def __init__(self, db_path: str | Path, work_dir: str | Path):
        self.work = Path(work_dir)
        self.work.mkdir(parents=True, exist_ok=True)
        self._db = sqlite3.connect(str(db_path), check_same_thread=False)
        self._db.row_factory = sqlite3.Row
        self._lock = threading.Lock()
        with self._lock:
            self._db.executescript(SCHEMA)

    def close(self) -> None:
        with self._lock:
            self._db.close()

    def create(self, script: dict, provider_name: str) -> str:
        film_id = uuid.uuid4().hex[:12]
        key, pk = pricing.package(script.get("package"))
        with self._lock, self._db:
            self._db.execute("INSERT INTO films (id, created, status, aspect, provider, package, script) "
                             "VALUES (?,?,?,?,?,?,?)",
                             (film_id, time.time(), "rendering", script.get("aspect", "9:16"), provider_name, key,
                              json.dumps(script, ensure_ascii=False)))
            for s in script["shots"]:
                kind = s.get("kind", "video") if pk["image_model"] else "video"
                stage = "image" if pk["image_model"] else "video"
                model = pk["image_model"] if stage == "image" else pk["video_model"]
                self._db.execute("INSERT INTO shots (film_id, no, seconds, prompt, kind, stage, model, status) "
                                 "VALUES (?,?,?,?,?,?,?,?)",
                                 (film_id, s["no"], s["seconds"], s["visual_prompt_en"], kind, stage, model, "queued"))
        return film_id

    def get(self, film_id: str) -> dict | None:
        with self._lock:
            f = self._db.execute("SELECT * FROM films WHERE id=?", (film_id,)).fetchone()
            if not f:
                return None
            shots = self._db.execute("SELECT no, kind, stage, status, attempts, error FROM shots WHERE film_id=? ORDER BY no",
                                     (film_id,)).fetchall()
        done = sum(1 for s in shots if s["status"] == "done")
        return {"id": f["id"], "status": f["status"], "package": f["package"], "error": f["error"], "refund_due": bool(f["refund_due"]),
                "has_output": bool(f["output"]), "progress": {"done": done, "total": len(shots)},
                "shots": [dict(s) for s in shots]}

    def output_path(self, film_id: str) -> Path | None:
        with self._lock:
            row = self._db.execute("SELECT output FROM films WHERE id=? AND status='done'", (film_id,)).fetchone()
        return Path(row["output"]) if row and row["output"] else None

    def _q(self, sql: str, args: tuple = ()) -> list[sqlite3.Row]:
        with self._lock, self._db:
            return self._db.execute(sql, args).fetchall()

    # ---- worker -------------------------------------------------------------
    def step(self, provider) -> None:
        """ทำงานหนึ่งรอบ: เช็กช็อตที่กำลังสร้าง, ส่งช็อตใหม่, ตัดต่อหนังที่ครบแล้ว."""
        for s in self._q("SELECT * FROM shots WHERE status='running'"):
            self._poll(provider, s)
        running = len(self._q("SELECT 1 FROM shots WHERE status='running'"))
        for s in self._q("SELECT s.*, f.aspect FROM shots s JOIN films f ON f.id=s.film_id "
                         "WHERE s.status='queued' AND f.status='rendering' ORDER BY f.created, s.no LIMIT ?",
                         (max(0, MAX_RUNNING - running),)):
            self._submit(provider, s)
        for f in self._q("SELECT * FROM films WHERE status='rendering'"):
            states = [r["status"] for r in self._q("SELECT status FROM shots WHERE film_id=?", (f["id"],))]
            if any(st == "failed" for st in states):
                self._fail(f["id"], "สร้างบางช็อตไม่สำเร็จหลังลองหลายครั้ง")
            elif states and all(st == "done" for st in states):
                self._stitch(f)

    def _submit(self, provider, s) -> None:
        try:
            rid = provider.submit({"kind": s["stage"], "model": s["model"], "prompt": s["prompt"],
                                   "seconds": s["seconds"], "aspect": s["aspect"], "image_url": s["image_url"]})
        except Exception as e:  # noqa: BLE001 - เครือข่าย/โควตา/เครดิตหมด: ลองใหม่รอบหน้า
            log.warning("submit failed %s#%s: %s", s["film_id"], s["no"], e)
            self._retry_or_fail(s, f"ส่งงานไม่สำเร็จ: {type(e).__name__}")
            return
        self._q("UPDATE shots SET status='running', request_id=?, attempts=attempts+1 WHERE film_id=? AND no=?",
                (rid, s["film_id"], s["no"]))

    def _aspect(self, film_id: str) -> str:
        return self._q("SELECT aspect FROM films WHERE id=?", (film_id,))[0]["aspect"]

    def _poll(self, provider, s) -> None:
        st = provider.status(s["request_id"], s["model"])
        if st.state == "running":
            return
        if st.state == "failed":
            self._retry_or_fail(s, st.error)
            return
        folder = self.work / s["film_id"]
        folder.mkdir(parents=True, exist_ok=True)
        color = COLORS[s["no"] % len(COLORS)]
        try:
            if s["stage"] == "image":
                image = folder / f"shot{s['no']:02}.jpg"
                if st.url:
                    urllib.request.urlretrieve(st.url, image)  # noqa: S310 - URL มาจาก API ผู้ให้บริการ
                else:
                    stitch.run(stitch.placeholder_image_cmd(image, self._aspect(s["film_id"]), color))
                if s["kind"] == "video":
                    # ภาพพร้อมแล้ว ส่งต่อไปขยับเป็นวิดีโอในรอบถัดไป
                    pk = pricing.package(self._q("SELECT package FROM films WHERE id=?",
                                                 (s["film_id"],))[0]["package"])[1]
                    self._q("UPDATE shots SET stage='video', model=?, status='queued', attempts=0, image_url=?, "
                            "error=NULL WHERE film_id=? AND no=?", (pk["video_model"], st.url, s["film_id"], s["no"]))
                    return
                path = folder / f"shot{s['no']:02}.mp4"
                stitch.run(stitch.still_clip_cmd(image, path, s["seconds"], self._aspect(s["film_id"]),
                                                 stitch.move_for(s["no"])))
            else:
                path = folder / f"shot{s['no']:02}.mp4"
                if st.url:
                    urllib.request.urlretrieve(st.url, path)  # noqa: S310 - URL มาจาก API ผู้ให้บริการ
                else:
                    stitch.run(stitch.placeholder_cmd(path, s["seconds"], self._aspect(s["film_id"]), color))
        except Exception as e:  # noqa: BLE001
            self._retry_or_fail(s, f"เตรียมไฟล์ไม่สำเร็จ: {type(e).__name__}")
            return
        self._q("UPDATE shots SET status='done', video_url=?, path=? WHERE film_id=? AND no=?",
                (st.url if s["stage"] == "video" else None, str(path), s["film_id"], s["no"]))

    def _retry_or_fail(self, s, error: str) -> None:
        attempts = s["attempts"] + (0 if s["status"] == "running" else 1)
        status = "failed" if attempts >= MAX_ATTEMPTS else "queued"
        self._q("UPDATE shots SET status=?, attempts=?, error=? WHERE film_id=? AND no=?",
                (status, attempts, error, s["film_id"], s["no"]))

    def _fail(self, film_id: str, error: str) -> None:
        self._q("UPDATE films SET status='failed', error=?, refund_due=1 WHERE id=?", (error, film_id))

    def _stitch(self, f) -> None:
        self._q("UPDATE films SET status='stitching' WHERE id=?", (f["id"],))
        script = json.loads(f["script"])
        folder = self.work / f["id"]
        clips = [Path(r["path"]) for r in self._q("SELECT path FROM shots WHERE film_id=? ORDER BY no", (f["id"],))]
        srt_text = stitch.build_srt(script["shots"])
        srt = None
        if srt_text:
            srt = folder / "subs.srt"
            srt.write_text(srt_text, encoding="utf-8")
        out = folder / "film.mp4"
        try:
            stitch.run(stitch.stitch_cmd(clips, out, f["aspect"], srt=srt))
        except Exception as e:  # noqa: BLE001
            log.exception("stitch failed %s", f["id"])
            self._fail(f["id"], f"ตัดต่อไม่สำเร็จ: {type(e).__name__}")
            return
        self._q("UPDATE films SET status='done', output=? WHERE id=?", (str(out), f["id"]))


def run_worker(store: FilmStore, provider, interval: float = 5.0, stop: threading.Event | None = None) -> None:
    stop = stop or threading.Event()
    while not stop.is_set():
        try:
            store.step(provider)
        except Exception:  # noqa: BLE001
            log.exception("worker step failed")
        stop.wait(interval)
