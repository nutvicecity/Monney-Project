"""ต้นทุนและราคาขายต่อเรื่อง. ราคาโมเดลอ่านจากหน้าราคาทางการวันที่ 18 ธ.ค. 2569 เปลี่ยนได้ทุกเมื่อ."""

import os

# ดอลลาร์ต่อวินาทีของวิดีโอ (ราคาตั้ง ไม่รวมส่วนลด)
VIDEO_MODELS = {
    "kling3-std": {"label": "Kling 3.0 Standard ผ่าน fal (ไม่สร้างเสียง)", "usd_per_sec": 0.084,
                   "fal_model": "fal-ai/kling-video/v3/standard/text-to-video"},
    "kling3-pro": {"label": "Kling 3.0 Pro ผ่าน fal (ไม่สร้างเสียง)", "usd_per_sec": 0.112,
                   "fal_model": "fal-ai/kling-video/v3/pro/text-to-video"},
    "omni-720p": {"label": "Google Gemini Omni 1.1 Flash 720p (มีเสียง)", "usd_per_sec": 0.10},
    "minimax-h3": {"label": "MiniMax H3 768p", "usd_per_sec": 0.08},
    "seedance2-720p": {"label": "Seedance 2.0 720p ผ่าน BytePlus", "usd_per_sec": 0.15},
    "stub": {"label": "โหมดทดสอบ (ไม่เรียกโมเดลจริง)", "usd_per_sec": 0.0},
}
RETRY_FACTOR = 1.3        # เผื่อช็อตที่ต้องสร้างใหม่ 30% (ภาพเพี้ยน ลูกค้าขอแก้ฟรี 1-2 ช็อต)
FIXED_USD = 0.10          # เขียนบท + ตรวจเนื้อหา + เสียงพากย์ไทย + เซิร์ฟเวอร์/พื้นที่เก็บ ต่อเรื่อง (ประมาณ)
CARD_FX_FEE = 0.03        # ค่าธรรมเนียมแลกเงินตอนเติมเครดิตด้วยบัตร (ประมาณ)
PAYMENT_FEE = 0.02        # ค่าธรรมเนียมรับเงิน PromptPay (ประมาณ ตรวจกับสัญญา Omise อีกครั้ง)
SELL_PRICE_THB = {30: 299, 60: 549, 90: 799}


def thb_per_usd() -> float:
    try:
        return float(os.environ.get("THB_PER_USD", "35"))
    except ValueError:
        return 35.0


def estimate(length_sec: int, model: str = "kling3-std") -> dict:
    m = VIDEO_MODELS.get(model, VIDEO_MODELS["kling3-std"])
    video_usd = length_sec * m["usd_per_sec"] * RETRY_FACTOR
    cost_thb = (video_usd + FIXED_USD) * thb_per_usd() * (1 + CARD_FX_FEE)
    price = SELL_PRICE_THB.get(length_sec, round(cost_thb * 2.2, -1))
    net = price * (1 - PAYMENT_FEE)
    return {
        "model": model,
        "model_label": m["label"],
        "length_sec": length_sec,
        "cost_thb": round(cost_thb),
        "price_thb": price,
        "profit_thb": round(net - cost_thb),
        "margin_pct": round((net - cost_thb) / price * 100) if price else 0,
    }
