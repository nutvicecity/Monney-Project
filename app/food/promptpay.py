"""PromptPay QR (Thai QR Payment, EMVCo) with a fixed amount, drawn locally -- no payment provider involved.
The money goes straight from the payer's bank app to the account behind the PromptPay id."""

import io
import re


def _crc16(data: bytes) -> int:
    """CRC-16/CCITT-FALSE, which the Thai QR standard uses for the last field."""
    crc = 0xFFFF
    for b in data:
        crc ^= b << 8
        for _ in range(8):
            crc = ((crc << 1) ^ 0x1021) & 0xFFFF if crc & 0x8000 else (crc << 1) & 0xFFFF
    return crc


def _tlv(tag: str, value: str) -> str:
    return f"{tag}{len(value):02d}{value}"


def payload(promptpay_id: str, amount: float | None = None) -> str:
    """promptpay_id: mobile number (0812345678 / +66812345678), 13-digit national or tax id, or 15-digit e-wallet id."""
    digits = re.sub(r"\D", "", promptpay_id or "")
    if len(digits) == 10 and digits.startswith("0"):
        sub, target = "01", "0066" + digits[1:]
    elif len(digits) == 11 and digits.startswith("66"):
        sub, target = "01", "00" + digits
    elif len(digits) == 13:
        sub, target = "02", digits
    elif len(digits) == 15:
        sub, target = "03", digits
    else:
        raise ValueError("เลขพร้อมเพย์ต้องเป็นเบอร์มือถือ 10 หลัก เลขบัตรประชาชน/ภาษี 13 หลัก หรือ e-Wallet 15 หลัก")
    merchant = _tlv("00", "A000000677010111") + _tlv(sub, target)
    body = (_tlv("00", "01") + _tlv("01", "12" if amount else "11") + _tlv("29", merchant)
            + _tlv("53", "764") + (_tlv("54", f"{amount:.2f}") if amount else "") + _tlv("58", "TH") + "6304")
    return body + f"{_crc16(body.encode()):04X}"


def qr_png(promptpay_id: str, amount: float | None = None, scale: int = 10) -> bytes:
    import segno
    out = io.BytesIO()
    segno.make(payload(promptpay_id, amount), error="m").save(out, kind="png", scale=scale, border=4)
    return out.getvalue()
