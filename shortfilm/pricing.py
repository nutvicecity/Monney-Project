"""แพ็กเกจ ต้นทุน และราคาขายต่อเรื่อง.

ราคาโมเดลอ่านจากหน้าราคาของ fal.ai วันที่ 18 ธ.ค. 2569 (ราคาตั้ง ไม่รวมส่วนลด) เปลี่ยนได้ทุกเมื่อ
ตรวจอีกครั้งก่อนเปิดขายจริง.
"""

import math
import os

# ดอลลาร์ต่อวินาทีของวิดีโอ
VIDEO_MODELS = {
    "kling3-std": {"label": "Kling 3.0 Standard (ไม่สร้างเสียง)", "usd_per_sec": 0.084,
                   "fal_model": "fal-ai/kling-video/v3/standard/text-to-video"},
    "kling3-pro": {"label": "Kling 3.0 Pro (ไม่สร้างเสียง)", "usd_per_sec": 0.112,
                   "fal_model": "fal-ai/kling-video/v3/pro/text-to-video"},
    "h3-turbo": {"label": "MiniMax H3 Max Turbo 768p", "usd_per_sec": 0.04,
                 "fal_model": "minimax/h3-max-turbo/text-to-video"},
    "h3-turbo-i2v": {"label": "MiniMax H3 Max Turbo 768p (ขยับจากภาพ)", "usd_per_sec": 0.04,
                     "fal_model": "minimax/h3-max-turbo/image-to-video"},
    "pixverse6-720p": {"label": "PixVerse V6 720p", "usd_per_sec": 0.045},
    "omni-720p": {"label": "Google Gemini Omni 1.1 Flash 720p (มีเสียง)", "usd_per_sec": 0.10},
    "minimax-h3": {"label": "MiniMax H3 Max 768p", "usd_per_sec": 0.08},
    "seedance2-720p": {"label": "Seedance 2.0 720p ผ่าน BytePlus", "usd_per_sec": 0.15},
    "stub": {"label": "โหมดทดสอบ (ไม่เรียกโมเดลจริง)", "usd_per_sec": 0.0},
}
# ดอลลาร์ต่อภาพ (ภาพขนาด 720x1280 ราว 0.92 ล้านพิกเซล คิดเต็ม 1 ล้านพิกเซลเผื่อไว้)
IMAGE_MODELS = {
    "flux-2": {"label": "FLUX 2", "usd_per_image": 0.012, "fal_model": "fal-ai/flux-2"},
    "stub": {"label": "โหมดทดสอบ", "usd_per_image": 0.0},
}

# แพ็กเกจที่ขาย: video_every = ทุกกี่ช็อตมีหนึ่งช็อตเป็นวิดีโอจริง (1 = ทุกช็อต)
# ช็อตที่ไม่ใช่วิดีโอ = ภาพนิ่งคมชัดที่เลื่อนหรือซูมกล้องช้า ๆ (แบบที่คลิปในโซเชียลนิยมใช้)
PACKAGES = {
    "economy": {
        "label": "ประหยัด",
        "desc": "ภาพนิ่งคมชัดเคลื่อนกล้อง สลับกับคลิปวิดีโอจริงทุก 3 ช็อต",
        "video_model": "h3-turbo-i2v", "image_model": "flux-2", "video_every": 3,
        "prices": {15: 49, 30: 99, 60: 179},
    },
    "standard": {
        "label": "วิดีโอเต็ม",
        "desc": "ทุกช็อตเป็นวิดีโอ ใช้โมเดลราคาประหยัด 768p",
        "video_model": "h3-turbo", "image_model": None, "video_every": 1,
        "prices": {30: 199, 60: 349, 90: 499},
    },
    "premium": {
        "label": "พรีเมียม",
        "desc": "ทุกช็อตเป็นวิดีโอ Kling 3.0 ภาพและการเคลื่อนไหวสวยที่สุด",
        "video_model": "kling3-std", "image_model": None, "video_every": 1,
        "prices": {30: 299, 60: 549, 90: 799},
    },
}
DEFAULT_PACKAGE = "premium"
SHOT_SECONDS = 5

RETRY_FACTOR = 1.3        # เผื่อช็อตที่ต้องสร้างใหม่ 30% (ภาพเพี้ยน ลูกค้าขอแก้ฟรี 1-2 ช็อต)
FIXED_USD = 0.10          # เขียนบท + ตรวจเนื้อหา + เสียงพากย์ไทย + เซิร์ฟเวอร์/พื้นที่เก็บ ต่อเรื่อง (ประมาณ)
CARD_FX_FEE = 0.03        # ค่าธรรมเนียมแลกเงินตอนเติมเครดิตด้วยบัตร (ประมาณ)
PAYMENT_FEE = 0.02        # ค่าธรรมเนียมรับเงิน PromptPay (ประมาณ ตรวจกับสัญญา Omise อีกครั้ง)


def thb_per_usd() -> float:
    try:
        return float(os.environ.get("THB_PER_USD", "35"))
    except ValueError:
        return 35.0


def package(name: str | None) -> tuple[str, dict]:
    key = name if name in PACKAGES else DEFAULT_PACKAGE
    return key, PACKAGES[key]


def lengths(name: str | None) -> tuple[int, ...]:
    return tuple(sorted(package(name)[1]["prices"]))


def video_shot_numbers(n_shots: int, name: str | None) -> list[int]:
    """เลขช็อตที่เป็นวิดีโอจริง: แพ็กประหยัดเลือกช็อตแรก ช็อตสุดท้าย และกระจายเท่า ๆ กันระหว่างนั้น."""
    every = package(name)[1]["video_every"]
    if every <= 1:
        return list(range(1, n_shots + 1))
    want = max(1, math.ceil(n_shots / every))
    if want == 1:
        return [1]
    return sorted({int(round(1 + i * (n_shots - 1) / (want - 1))) for i in range(want)})


def estimate(length_sec: int, package_name: str | None = None, model: str | None = None) -> dict:
    """ต้นทุนและกำไรต่อเรื่อง. model ใช้เทียบโมเดลอื่นในแพ็กพรีเมียม/วิดีโอเต็ม."""
    key, pk = package(package_name)
    n = max(1, length_sec // SHOT_SECONDS)
    v_model = VIDEO_MODELS.get(model or pk["video_model"], VIDEO_MODELS[pk["video_model"]])
    n_video = len(video_shot_numbers(n, key))
    n_images = n if pk["image_model"] else 0
    img = IMAGE_MODELS.get(pk["image_model"] or "stub", IMAGE_MODELS["stub"])
    gen_usd = (n_video * SHOT_SECONDS * v_model["usd_per_sec"] + n_images * img["usd_per_image"]) * RETRY_FACTOR
    cost_thb = (gen_usd + FIXED_USD) * thb_per_usd() * (1 + CARD_FX_FEE)
    price = pk["prices"].get(length_sec, round(cost_thb * 2.5, -1))
    net = price * (1 - PAYMENT_FEE)
    return {
        "package": key,
        "package_label": pk["label"],
        "model": model or pk["video_model"],
        "model_label": v_model["label"] + (f" + ภาพ {img['label']}" if n_images else ""),
        "length_sec": length_sec,
        "video_shots": n_video,
        "still_shots": n - n_video,
        "cost_thb": round(cost_thb),
        "price_thb": price,
        "profit_thb": round(net - cost_thb),
        "margin_pct": round((net - cost_thb) / price * 100) if price else 0,
    }


def price_table() -> list[dict]:
    return [estimate(sec, key) for key in PACKAGES for sec in lengths(key)]
