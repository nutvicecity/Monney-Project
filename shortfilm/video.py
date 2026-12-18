"""ตัวเรียกโมเดลสร้างวิดีโอ เลือกด้วย VIDEO_PROVIDER (stub | fal). คีย์อยู่ใน env เท่านั้น ห้ามใส่ใน repo."""

import json
import os
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass

from .pricing import VIDEO_MODELS


@dataclass
class ShotStatus:
    state: str              # queued | running | done | failed
    video_url: str | None = None
    error: str = ""


class StubProvider:
    """ไม่เรียกโมเดลจริง ไม่เสียเงิน ใช้ทดสอบระบบคิวและการตัดต่อ (คลิปเป็นภาพสีพื้นแทน)."""
    name = "stub"
    model = "stub"

    def submit(self, prompt: str, seconds: int, aspect: str, webhook_url: str | None = None) -> str:
        return f"stub-{abs(hash((prompt, seconds, aspect))) % 10**10}"

    def status(self, request_id: str) -> ShotStatus:
        return ShotStatus("done", video_url=None)


class FalProvider:
    """fal.ai queue API: https://fal.ai/docs/documentation/model-apis/inference/queue"""
    name = "fal"
    BASE = "https://queue.fal.run"

    def __init__(self, key: str, model: str = "kling3-std", generate_audio: bool = False, timeout: int = 60):
        if not key:
            raise ValueError("ต้องตั้ง FAL_KEY")
        self.model = model
        self.model_id = VIDEO_MODELS[model]["fal_model"]
        # URL สถานะ/ผลลัพธ์ใช้แค่ owner/app ไม่ใส่ path ของโมเดล (เอกสาร fal)
        self.app_id = "/".join(self.model_id.split("/")[:2])
        self._key = key
        self._audio = generate_audio
        self._timeout = timeout

    def _call(self, method: str, url: str, body: dict | None = None) -> dict:
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(url, data=data, method=method, headers={
            "Authorization": f"Key {self._key}", "Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=self._timeout) as r:
            return json.load(r)

    def submit(self, prompt: str, seconds: int, aspect: str, webhook_url: str | None = None) -> str:
        url = f"{self.BASE}/{self.model_id}"
        if webhook_url:
            url += "?" + urllib.parse.urlencode({"fal_webhook": webhook_url})
        out = self._call("POST", url, {
            "prompt": prompt,
            "duration": str(seconds),
            "aspect_ratio": aspect,
            "generate_audio": self._audio,
            "negative_prompt": "blur, distort, low quality, text, watermark, subtitles",
        })
        return out["request_id"]

    def status(self, request_id: str) -> ShotStatus:
        base = f"{self.BASE}/{self.app_id}/requests/{request_id}"
        try:
            st = self._call("GET", base + "/status")
        except urllib.error.HTTPError as e:
            return ShotStatus("failed", error=f"HTTP {e.code}")
        if st.get("status") in ("IN_QUEUE", "IN_PROGRESS"):
            return ShotStatus("running")
        try:
            result = self._call("GET", base)
        except urllib.error.HTTPError as e:
            # 422 = ตัวกรองเนื้อหาของโมเดลปฏิเสธ หรือพารามิเตอร์ผิด
            return ShotStatus("failed", error=f"HTTP {e.code}")
        url = (result.get("video") or {}).get("url")
        return ShotStatus("done", video_url=url) if url else ShotStatus("failed", error="ไม่มีไฟล์วิดีโอ")


def get_provider():
    kind = os.environ.get("VIDEO_PROVIDER", "stub").lower()
    if kind == "fal":
        return FalProvider(os.environ.get("FAL_KEY", ""), os.environ.get("VIDEO_MODEL", "kling3-std"),
                           generate_audio=os.environ.get("VIDEO_AUDIO", "false").lower() == "true")
    return StubProvider()
