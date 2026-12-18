"""ตัวเรียกโมเดลสร้างภาพและวิดีโอ เลือกด้วย VIDEO_PROVIDER (stub | fal). คีย์อยู่ใน env เท่านั้น ห้ามใส่ใน repo.

งานหนึ่งชิ้น (job) คือ dict:
  {"kind": "image" | "video", "model": คีย์ใน pricing.VIDEO_MODELS/IMAGE_MODELS,
   "prompt": str, "seconds": int, "aspect": "9:16" | "16:9", "image_url": str | None}
"""

import json
import os
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass

from .pricing import IMAGE_MODELS, VIDEO_MODELS

IMAGE_SIZES = {"9:16": (720, 1280), "16:9": (1280, 720)}
NEGATIVE = "blur, distort, low quality, text, watermark, subtitles"


@dataclass
class ShotStatus:
    state: str              # running | done | failed
    url: str | None = None  # ลิงก์ไฟล์ภาพหรือวิดีโอที่สร้างเสร็จ
    error: str = ""


def fal_model_id(model: str) -> str:
    entry = VIDEO_MODELS.get(model) or IMAGE_MODELS.get(model) or {}
    if "fal_model" not in entry:
        raise ValueError(f"โมเดล {model} ยังไม่มีบน fal ในต้นแบบนี้")
    return entry["fal_model"]


class StubProvider:
    """ไม่เรียกโมเดลจริง ไม่เสียเงิน ใช้ทดสอบระบบคิวและการตัดต่อ (ภาพ/คลิปเป็นสีพื้นแทน)."""
    name = "stub"

    def submit(self, job: dict, webhook_url: str | None = None) -> str:
        return f"stub-{abs(hash((job['kind'], job['prompt'], job['seconds']))) % 10**10}"

    def status(self, request_id: str, model: str) -> ShotStatus:
        return ShotStatus("done", url=None)


class FalProvider:
    """fal.ai queue API: https://fal.ai/docs/documentation/model-apis/inference/queue"""
    name = "fal"
    BASE = "https://queue.fal.run"

    def __init__(self, key: str, generate_audio: bool = False, timeout: int = 60):
        if not key:
            raise ValueError("ต้องตั้ง FAL_KEY")
        self._key = key
        self._audio = generate_audio
        self._timeout = timeout

    def _call(self, method: str, url: str, body: dict | None = None) -> dict:
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(url, data=data, method=method, headers={
            "Authorization": f"Key {self._key}", "Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=self._timeout) as r:
            return json.load(r)

    def payload(self, job: dict) -> dict:
        model, prompt, aspect = job["model"], job["prompt"], job["aspect"]
        if job["kind"] == "image":
            w, h = IMAGE_SIZES.get(aspect, IMAGE_SIZES["9:16"])
            return {"prompt": prompt, "image_size": {"width": w, "height": h}, "output_format": "jpeg"}
        if model.startswith("kling"):
            return {"prompt": prompt, "duration": str(job["seconds"]), "aspect_ratio": aspect,
                    "generate_audio": self._audio, "negative_prompt": NEGATIVE}
        if model.startswith("h3-turbo"):
            body = {"prompt": prompt, "duration": float(job["seconds"]), "resolution": "768P",
                    "prompt_expansion_mode": "disabled"}
            if model.endswith("i2v"):
                if not job.get("image_url"):
                    raise ValueError("ขยับภาพต้องมีภาพตั้งต้น")
                body["image_url"] = job["image_url"]   # ขนาดคลิปตามภาพตั้งต้น
            else:
                body["aspect_ratio"] = aspect
            return body
        raise ValueError(f"ยังไม่รองรับโมเดล {model}")

    def submit(self, job: dict, webhook_url: str | None = None) -> str:
        url = f"{self.BASE}/{fal_model_id(job['model'])}"
        if webhook_url:
            url += "?" + urllib.parse.urlencode({"fal_webhook": webhook_url})
        return self._call("POST", url, self.payload(job))["request_id"]

    def status(self, request_id: str, model: str) -> ShotStatus:
        # URL สถานะ/ผลลัพธ์ใช้แค่ owner/app ไม่ใส่ path ของโมเดล (เอกสาร fal)
        app_id = "/".join(fal_model_id(model).split("/")[:2])
        base = f"{self.BASE}/{app_id}/requests/{request_id}"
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
        if result.get("has_nsfw_concepts") and any(result["has_nsfw_concepts"]):
            return ShotStatus("failed", error="ตัวกรองของโมเดลปฏิเสธภาพ")
        url = (result.get("video") or {}).get("url") or ((result.get("images") or [{}])[0] or {}).get("url")
        return ShotStatus("done", url=url) if url else ShotStatus("failed", error="ไม่มีไฟล์ผลลัพธ์")


def get_provider():
    kind = os.environ.get("VIDEO_PROVIDER", "stub").lower()
    if kind == "fal":
        return FalProvider(os.environ.get("FAL_KEY", ""),
                           generate_audio=os.environ.get("VIDEO_AUDIO", "false").lower() == "true")
    return StubProvider()
