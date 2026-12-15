"""Public website for each bot: landing page, terms, privacy and refund policies.

Payment providers review these pages before enabling live payments. The policy texts are
a starting point written to match how this code actually handles data and payments; the
owner should review them before relying on them (they are not legal advice).
"""

from datetime import date
from html import escape

from .config import Settings
from .handlers import DAILY_LIMIT

UPDATED = date(2026, 11, 23)


def _add_friend_url(line_id: str) -> str:
    return f"https://line.me/R/ti/p/{line_id}" if line_id else "#"


def _provider(s: Settings) -> str:
    return s.business_name or f"ผู้ให้บริการ {s.profile.brand}"


def _contact_items(s: Settings) -> list[str]:
    items = []
    if s.line_bot_id:
        items.append(f'LINE: <a href="{_add_friend_url(s.line_bot_id)}">{escape(s.line_bot_id)}</a>')
    if s.contact_email:
        e = escape(s.contact_email)
        items.append(f'อีเมล: <a href="mailto:{e}">{e}</a>')
    if s.contact_phone:
        items.append(f"โทร: {escape(s.contact_phone)}")
    if s.business_address:
        items.append(f"ที่อยู่: {escape(s.business_address)}")
    return items


def _ai_processors(s: Settings) -> list[str]:
    out = []
    if s.deepseek_api_key:
        out.append("DeepSeek (ประมวลผลที่สาธารณรัฐประชาชนจีน)")
    if s.anthropic_api_key:
        out.append("Anthropic / Claude (ประมวลผลที่สหรัฐอเมริกา)")
    return out or ["ผู้ให้บริการ AI ภายนอก"]


def _page(s: Settings, title: str, body: str) -> str:
    n = s.profile
    r, g, b = n.primary
    rd, gd, bd = n.primary_dark
    contact = " · ".join(_contact_items(s))
    return f"""<!doctype html>
<html lang="th"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(title)} | {escape(n.brand)}</title>
<meta name="description" content="{escape(n.intro)}">
<style>
:root {{ --brand: rgb({r},{g},{b}); --brand-dark: rgb({rd},{gd},{bd}); --ink: #1f2937; --muted: #6b7280;
        --bg: #ffffff; --soft: #f3f4f6; --card: #ffffff; --line: #e5e7eb; }}
@media (prefers-color-scheme: dark) {{
  :root {{ --ink: #f3f4f6; --muted: #9ca3af; --bg: #111827; --soft: #1f2937; --card: #1f2937; --line: #374151; }}
}}
* {{ box-sizing: border-box; }}
body {{ margin: 0; font-family: "Sarabun", "Noto Sans Thai", system-ui, sans-serif; color: var(--ink);
       background: var(--bg); line-height: 1.7; }}
a {{ color: var(--brand); }}
header {{ background: linear-gradient(135deg, var(--brand), var(--brand-dark)); color: #fff; }}
header a {{ color: #fff; }}
.wrap {{ max-width: 860px; margin: 0 auto; padding: 0 16px; }}
nav {{ display: flex; justify-content: space-between; align-items: center; padding: 16px 0; gap: 12px; flex-wrap: wrap; }}
nav .brand {{ font-weight: 700; font-size: 1.2rem; text-decoration: none; }}
nav .links a {{ margin-left: 14px; text-decoration: none; opacity: .9; }}
.hero {{ padding-top: 36px; padding-bottom: 48px; }}
.hero h1 {{ font-size: clamp(1.7rem, 5vw, 2.6rem); line-height: 1.3; margin: 0 0 12px; }}
.btn {{ display: inline-block; background: #fff; color: var(--brand); font-weight: 700; padding: 12px 22px;
       border-radius: 999px; text-decoration: none; margin-top: 12px; }}
.btn.solid {{ background: var(--brand); color: #fff; }}
main {{ padding: 32px 0 48px; }}
.grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 14px; }}
.card {{ background: var(--card); border: 1px solid var(--line); border-radius: 16px; padding: 18px; }}
.price {{ font-size: 2.2rem; font-weight: 700; color: var(--brand); }}
h2 {{ margin-top: 36px; }}
footer {{ border-top: 1px solid var(--line); color: var(--muted); padding: 24px 0 40px; font-size: .95rem; }}
footer a {{ margin-right: 14px; }}
.note {{ background: var(--soft); border-radius: 12px; padding: 12px 16px; color: var(--muted); }}
</style></head>
<body>
<header><div class="wrap"><nav>
  <a class="brand" href="/">{escape(n.brand)}</a>
  <span class="links"><a href="/terms">ข้อกำหนด</a><a href="/privacy">ความเป็นส่วนตัว</a><a href="/refund">การคืนเงิน</a></span>
</nav></div></header>
{body}
<footer><div class="wrap">
  <div><a href="/">หน้าแรก</a><a href="/terms">ข้อกำหนดการใช้บริการ</a><a href="/privacy">นโยบายความเป็นส่วนตัว</a><a href="/refund">นโยบายยกเลิกและคืนเงิน</a></div>
  <p>ให้บริการโดย {escape(_provider(s))}{' · ติดต่อ ' + contact if contact else ''}</p>
</div></footer>
</body></html>"""


def landing(s: Settings) -> str:
    n = s.profile
    deliverables = "".join(f'<div class="card">{escape(d)}</div>' for d in n.deliverables)
    contact = "".join(f"<li>{c}</li>" for c in _contact_items(s)) or "<li>ติดต่อผ่าน LINE ของบอท</li>"
    body = f"""
<header style="padding-top:0"><div class="wrap hero">
  <h1>{escape(n.intro)}</h1>
  <p>{escape(n.photo_hint)} แล้วรับผลลัพธ์พร้อมใช้ในไม่ถึง 1 นาที ผ่าน LINE ที่คุณใช้อยู่ทุกวัน</p>
  <a class="btn" href="{_add_friend_url(s.line_bot_id)}">เพิ่มเพื่อน LINE {escape(s.line_bot_id)} · ทดลองฟรี {s.trial_days} วัน</a>
</div></header>
<main><div class="wrap">
  <h2>ได้อะไรบ้าง</h2>
  <div class="grid">{deliverables}</div>

  <h2>วิธีใช้</h2>
  <div class="grid">
    <div class="card"><b>1. เพิ่มเพื่อน LINE</b><br>เริ่มทดลองใช้ฟรี {s.trial_days} วันทันที ไม่ต้องใส่บัตร</div>
    <div class="card"><b>2. ส่งรูปหรือพิมพ์ข้อมูล</b><br>เช่น "{escape(n.example)}"</div>
    <div class="card"><b>3. ก๊อปไปโพสต์</b><br>ตรวจทานข้อมูลอีกครั้ง แล้วนำไปใช้ได้เลย</div>
  </div>

  <h2>ราคา</h2>
  <div class="card" style="max-width:420px">
    <div class="price">{s.monthly_price_thb:,} บาท <span style="font-size:1rem;color:var(--muted)">/ 30 วัน</span></div>
    <ul>
      <li>ใช้ได้สูงสุดวันละ {DAILY_LIMIT['paid']} ครั้ง</li>
      <li>ชำระผ่าน QR PromptPay เปิดสิทธิ์อัตโนมัติ</li>
      <li><b>ไม่ต่ออายุอัตโนมัติ</b> ไม่มีการตัดเงินซ้ำ</li>
      <li>ทดลองใช้ฟรี {s.trial_days} วันก่อนตัดสินใจ</li>
    </ul>
    <a class="btn solid" href="{_add_friend_url(s.line_bot_id)}">เริ่มทดลองใช้ฟรี</a>
  </div>

  <h2>ติดต่อเรา</h2>
  <ul>{contact}</ul>
  <p class="note">เนื้อหาที่ได้จาก AI อาจมีข้อผิดพลาด กรุณาตรวจทานข้อเท็จจริง เช่น ราคา ขนาด และรายละเอียดสินค้าหรือทรัพย์ ก่อนนำไปเผยแพร่ทุกครั้ง</p>
</div></main>"""
    return _page(s, n.brand, body)


def _doc(s: Settings, title: str, sections: list[tuple[str, str]]) -> str:
    inner = "".join(f"<h2>{escape(h)}</h2>{html}" for h, html in sections)
    body = f"""<main><div class="wrap">
<h1>{escape(title)}</h1>
<p class="note">ปรับปรุงล่าสุด {UPDATED:%d/%m/%Y}</p>
{inner}
</div></main>"""
    return _page(s, title, body)


def terms(s: Settings) -> str:
    n, p = s.profile, escape(_provider(s))
    return _doc(s, "ข้อกำหนดการใช้บริการ", [
        ("1. บริการ", f"<p>{escape(n.brand)} (\"บริการ\") ให้บริการโดย {p} ผ่าน LINE Official Account "
                      f"{escape(s.line_bot_id)} {escape(n.intro)} โดยใช้ระบบปัญญาประดิษฐ์ (AI)</p>"),
        ("2. การทดลองใช้และสมาชิก",
         f"<ul><li>ผู้ใช้ใหม่ทดลองใช้ฟรี {s.trial_days} วัน (อาจได้เพิ่มจากโค้ดชวนเพื่อนหรือโค้ดพาร์ทเนอร์)</li>"
         f"<li>สมาชิกราคา {s.monthly_price_thb:,} บาทต่อ 30 วัน ชำระล่วงหน้าผ่าน QR PromptPay</li>"
         "<li>บริการไม่ต่ออายุและไม่ตัดเงินอัตโนมัติ สมาชิกจะสิ้นสุดเมื่อครบกำหนด หากไม่ชำระต่อ</li>"
         f"<li>จำกัดการใช้งานไม่เกินวันละ {DAILY_LIMIT['paid']} ครั้งต่อบัญชี (ช่วงทดลองวันละ {DAILY_LIMIT['trial']} ครั้ง) "
         "เพื่อให้บริการทุกคนได้อย่างเป็นธรรม</li></ul>"),
        ("3. เนื้อหาที่สร้างโดย AI",
         "<ul><li>เนื้อหาที่ได้เป็นข้อเสนอแนะจาก AI อาจไม่ถูกต้องหรือไม่ครบถ้วน</li>"
         "<li>ผู้ใช้ต้องตรวจทานความถูกต้องก่อนเผยแพร่ และรับผิดชอบต่อเนื้อหาที่นำไปใช้ รวมถึงการปฏิบัติตามกฎหมายโฆษณา "
         "กฎของแพลตฟอร์ม และสิทธิของผู้อื่น</li>"
         "<li>ผู้ใช้นำเนื้อหาที่ได้ไปใช้ในเชิงพาณิชย์ได้</li></ul>"),
        ("4. การใช้งานที่ไม่อนุญาต",
         "<p>ห้ามใช้บริการเพื่อสินค้า บริการ หรือทรัพย์ที่ผิดกฎหมาย การโฆษณาเกินจริงหรือหลอกลวง การเลือกปฏิบัติ "
         "หรือส่งข้อมูลส่วนบุคคลของผู้อื่นโดยไม่ได้รับความยินยอม ผู้ให้บริการอาจระงับบัญชีที่ฝ่าฝืนได้</p>"),
        ("5. ความพร้อมให้บริการ",
         "<p>ผู้ให้บริการพยายามให้บริการได้ต่อเนื่อง แต่อาจมีช่วงหยุดชั่วคราวจากการปรับปรุงระบบหรือปัญหาของผู้ให้บริการภายนอก "
         "(เช่น LINE ผู้ให้บริการ AI หรือผู้ให้บริการชำระเงิน)</p>"),
        ("6. ความรับผิด",
         f"<p>ความรับผิดของผู้ให้บริการไม่เกินจำนวนเงินที่ผู้ใช้ชำระในรอบสมาชิกปัจจุบัน และไม่รวมความเสียหายทางอ้อม "
         "เช่น ยอดขายหรือโอกาสทางธุรกิจที่สูญเสีย เท่าที่กฎหมายอนุญาต</p>"),
        ("7. การเปลี่ยนแปลง", "<p>ผู้ให้บริการอาจปรับปรุงข้อกำหนดนี้ และจะแจ้งการเปลี่ยนแปลงที่สำคัญผ่าน LINE หรือหน้านี้</p>"),
        ("8. กฎหมายที่ใช้บังคับ", "<p>ข้อกำหนดนี้อยู่ภายใต้กฎหมายไทย</p>"),
    ])


def privacy(s: Settings) -> str:
    p = escape(_provider(s))
    ai = "".join(f"<li>{escape(x)}</li>" for x in _ai_processors(s))
    contact = "".join(f"<li>{c}</li>" for c in _contact_items(s)) or "<li>ติดต่อผ่าน LINE ของบอท</li>"
    return _doc(s, "นโยบายความเป็นส่วนตัว", [
        ("ผู้ควบคุมข้อมูล", f"<p>{p} เป็นผู้ควบคุมข้อมูลส่วนบุคคลตามพระราชบัญญัติคุ้มครองข้อมูลส่วนบุคคล พ.ศ. 2562 (PDPA)</p>"),
        ("ข้อมูลที่เก็บ",
         "<ul><li>รหัสผู้ใช้ LINE (User ID) ที่ LINE ส่งมาให้เมื่อคุณเพิ่มเพื่อนหรือส่งข้อความ</li>"
         "<li>วันเริ่มทดลองใช้ วันหมดอายุสมาชิก และจำนวนครั้งที่ใช้งานต่อวัน</li>"
         "<li>ข้อมูลการชำระเงิน: เลขรายการ ยอดเงิน และวันที่ชำระ (เราไม่เห็นและไม่เก็บข้อมูลบัญชีธนาคารหรือบัตรของคุณ)</li>"
         "<li>ช่องทางที่คุณบอกว่ารู้จักเรา และโค้ดชวนเพื่อนหรือโค้ดพาร์ทเนอร์ที่ใช้</li></ul>"),
        ("ข้อความและรูปที่คุณส่ง",
         "<p>ข้อความและรูปที่คุณส่งให้บอท จะถูกส่งไปให้ผู้ให้บริการ AI ประมวลผลเพื่อสร้างเนื้อหาให้คุณเท่านั้น "
         "<b>ระบบของเราไม่บันทึกเนื้อหาข้อความหรือรูปเก็บไว้</b> ผู้ให้บริการ AI ที่ใช้:</p>"
         f"<ul>{ai}</ul>"
         "<p>ผู้ให้บริการเหล่านี้อาจเก็บข้อมูลชั่วคราวตามนโยบายของตน กรุณาอย่าส่งข้อมูลส่วนบุคคลที่อ่อนไหว "
         "หรือข้อมูลส่วนบุคคลของผู้อื่น (เช่น เลขบัตรประชาชน หรือหน้าคนในรูปโดยไม่ได้รับอนุญาต)</p>"),
        ("ผู้ประมวลผลข้อมูลอื่น",
         "<ul><li>LINE (LY Corporation): ช่องทางรับส่งข้อความ</li>"
         "<li>Omise: ผู้ให้บริการรับชำระเงิน PromptPay</li>"
         "<li>DigitalOcean: ผู้ให้บริการเซิร์ฟเวอร์ (ตั้งอยู่ในสิงคโปร์)</li></ul>"),
        ("วัตถุประสงค์และฐานทางกฎหมาย",
         "<p>เพื่อให้บริการตามสัญญา (สร้างเนื้อหา จัดการสมาชิก รับชำระเงิน แจ้งเตือนวันหมดอายุ) "
         "และเพื่อประโยชน์โดยชอบด้วยกฎหมายในการปรับปรุงบริการและป้องกันการใช้งานผิดวัตถุประสงค์</p>"),
        ("การส่งข้อมูลไปต่างประเทศ",
         "<p>ข้อมูลบางส่วนถูกประมวลผลนอกประเทศไทยโดยผู้ประมวลผลข้างต้น เท่าที่จำเป็นต่อการให้บริการ</p>"),
        ("ระยะเวลาเก็บ",
         "<p>เก็บข้อมูลบัญชีตลอดระยะเวลาที่คุณใช้บริการ และข้อมูลการชำระเงินตามระยะเวลาที่กฎหมายภาษีและบัญชีกำหนด "
         "เมื่อคุณขอลบ เราจะลบข้อมูลที่ไม่จำเป็นต้องเก็บตามกฎหมายภายใน 30 วัน</p>"),
        ("สิทธิของคุณ",
         "<p>คุณมีสิทธิขอเข้าถึง แก้ไข ลบ หรือคัดค้านการประมวลผลข้อมูล และร้องเรียนต่อสำนักงานคณะกรรมการคุ้มครองข้อมูลส่วนบุคคล "
         "ติดต่อเราได้ที่:</p>"
         f"<ul>{contact}</ul>"),
    ])


def refund(s: Settings) -> str:
    contact = "".join(f"<li>{c}</li>" for c in _contact_items(s)) or "<li>ติดต่อผ่าน LINE ของบอท</li>"
    return _doc(s, "นโยบายยกเลิกและคืนเงิน", [
        ("ทดลองก่อนจ่าย", f"<p>ผู้ใช้ใหม่ทดลองใช้ฟรี {s.trial_days} วัน เพื่อให้มั่นใจว่าบริการเหมาะกับคุณก่อนชำระเงิน</p>"),
        ("การยกเลิก",
         "<p>สมาชิกเป็นแบบชำระล่วงหน้าครั้งละ 30 วัน <b>ไม่ต่ออายุและไม่ตัดเงินอัตโนมัติ</b> "
         "หากไม่ต้องการใช้ต่อ เพียงไม่ชำระรอบถัดไป ไม่ต้องแจ้งยกเลิก</p>"),
        ("การคืนเงิน",
         "<ul><li>ขอคืนเงินเต็มจำนวนได้ภายใน 7 วันหลังชำระเงิน หากบริการใช้งานไม่ได้ตามที่ระบุไว้ "
         "และเราแก้ไขให้ไม่ได้ภายในเวลาที่เหมาะสม</li>"
         "<li>กรณีชำระเงินซ้ำโดยไม่ตั้งใจ คืนเงินส่วนที่ซ้ำเต็มจำนวน</li>"
         "<li>กรณีอื่น ๆ พิจารณาเป็นรายกรณี</li>"
         "<li>คืนเงินผ่านช่องทางชำระเงินเดิมหรือโอนเข้าบัญชีของผู้ชำระ ภายใน 14 วันหลังอนุมัติ</li></ul>"),
        ("ช่องทางขอคืนเงิน", f"<p>แจ้งเลขรายการหรือวันที่ชำระเงินผ่าน:</p><ul>{contact}</ul>"),
    ])
