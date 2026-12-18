"""Public website for each bot: landing page, terms, privacy and refund policies.

Payment providers review these pages before enabling live payments. The policy texts are
a starting point written to match how this code actually handles data and payments; the
owner should review them before relying on them (they are not legal advice).
"""

import re
import unicodedata
from datetime import date
from html import escape
from urllib.parse import quote

from .config import Settings
from .handlers import DAILY_LIMIT

UPDATED = date(2026, 12, 18)


def _add_friend_url(line_id: str) -> str:
    return f"https://line.me/R/ti/p/{line_id}" if line_id else "#"


def _provider(s: Settings) -> str:
    name = s.business_name or f"ผู้ให้บริการ {s.profile.brand}"
    return f"{name} ({s.owner_name})" if s.owner_name else name


def _contact_items(s: Settings) -> list[str]:
    items = []
    if s.owner_name:
        items.append(f"ผู้ให้บริการ: {escape(s.owner_name)}")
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


def _plain(text: str) -> str:
    """Drop emoji from niche texts written for LINE chat, so the website reads as plain type."""
    text = re.sub(r"[#*0-9]\ufe0f?\u20e3", "", text)  # keycap emoji such as #️⃣
    kept = "".join(ch for ch in text if unicodedata.category(ch) != "So" and ch not in "\ufe0f\u200d")
    return re.sub(r"\s+", " ", kept).strip()


def _luminance(rgb: tuple[int, int, int]) -> float:
    def ch(v: int) -> float:
        v = v / 255
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = (ch(v) for v in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def _signal(rgb: tuple[int, int, int]) -> tuple[int, int, int]:
    """The brand colour as text or an indicator light on the dark steel background."""
    if _luminance(rgb) >= 0.25:
        return rgb
    return tuple(round(v + (255 - v) * 0.45) for v in rgb)  # type: ignore[return-value]


STYLE = """
* { box-sizing: border-box; }
html { color-scheme: dark; -webkit-text-size-adjust: 100%; }
body { margin: 0; font-family: var(--sans); color: var(--ink); line-height: 1.7; font-size: 16.5px;
  background-color: #101215;
  background-image:
    radial-gradient(900px 520px at 78% -8%, rgba(var(--brand-rgb), .13), transparent 62%),
    radial-gradient(700px 500px at -10% 30%, rgba(255,255,255,.035), transparent 60%),
    repeating-linear-gradient(0deg, rgba(255,255,255,.028) 0 1px, transparent 1px 56px),
    repeating-linear-gradient(90deg, rgba(255,255,255,.028) 0 1px, transparent 1px 56px),
    linear-gradient(180deg, #15181c 0%, #0f1114 100%);
  background-attachment: fixed; }
body::before { content: ""; position: fixed; inset: 0; pointer-events: none; z-index: -1; opacity: .5;
  background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='160' height='160'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='.85' numOctaves='3' stitchTiles='stitch'/%3E%3CfeColorMatrix values='0 0 0 0 1 0 0 0 0 1 0 0 0 0 1 0 0 0 .07 0'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23n)'/%3E%3C/svg%3E"); }
a { color: var(--signal); text-underline-offset: 3px; }
h1, h2, h3 { line-height: 1.3; font-weight: 600; letter-spacing: -.01em; }
h1 { font-size: clamp(1.9rem, 4.6vw, 3.1rem); margin: 0 0 18px; }
h2 { font-size: clamp(1.4rem, 3vw, 1.9rem); margin: 0; }
.wrap { max-width: 1120px; margin: 0 auto; padding: 0 20px; }
.label { font-size: .86rem; color: var(--faint); display: inline-flex; align-items: center; gap: 8px; }
.led { width: 8px; height: 8px; border-radius: 50%; flex: none; display: inline-block;
  background: var(--signal); box-shadow: 0 0 0 2px rgba(0,0,0,.55), 0 0 10px rgba(var(--signal-rgb), .8); }
.led.idle { background: #c9ced4; box-shadow: 0 0 0 2px rgba(0,0,0,.55), 0 0 8px rgba(255,255,255,.45); }

/* surfaces: machined steel plate and frosted glass */
.plate { position: relative; border-radius: 14px; border: 1px solid #07080a;
  background: linear-gradient(180deg, #2b2f35 0%, #22262b 55%, #1d2024 100%);
  box-shadow: inset 0 1px 0 rgba(255,255,255,.11), inset 0 -1px 0 rgba(0,0,0,.55),
    0 1px 0 #0b0c0e, 0 2px 0 #0b0c0e, 0 3px 0 #0b0c0e, 0 4px 0 #0b0c0e, 0 22px 40px -18px rgba(0,0,0,.85); }
.plate.screws::before { content: ""; position: absolute; inset: 0; pointer-events: none; border-radius: inherit;
  --s: radial-gradient(circle, #6b717a 0 2.2px, #2a2d32 2.6px 3.6px, rgba(0,0,0,.6) 4px, transparent 4.8px);
  background: var(--s) 8px 8px / 10px 10px no-repeat, var(--s) calc(100% - 8px) 8px / 10px 10px no-repeat,
    var(--s) 8px calc(100% - 8px) / 10px 10px no-repeat, var(--s) calc(100% - 8px) calc(100% - 8px) / 10px 10px no-repeat; }
.glass { position: relative; border-radius: 14px; background: rgba(30,34,39,.52);
  -webkit-backdrop-filter: blur(18px) saturate(140%); backdrop-filter: blur(18px) saturate(140%);
  border: 1px solid rgba(255,255,255,.09); border-top-color: rgba(255,255,255,.18);
  box-shadow: inset 0 1px 0 rgba(255,255,255,.06), 0 30px 60px -30px rgba(0,0,0,.8); }
@supports not ((backdrop-filter: blur(1px)) or (-webkit-backdrop-filter: blur(1px))) {
  .glass { background: rgba(30,34,39,.94); } }

/* keycap buttons */
.btn { display: inline-flex; align-items: center; justify-content: center; gap: 10px; min-height: 50px;
  padding: 12px 22px; border-radius: 10px; font: inherit; font-weight: 600; text-decoration: none; cursor: pointer;
  color: var(--on-brand); border: 1px solid rgba(0,0,0,.45);
  background: linear-gradient(180deg, rgba(255,255,255,.24), rgba(255,255,255,0) 55%), var(--brand);
  box-shadow: inset 0 1px 0 rgba(255,255,255,.4), 0 1px 0 var(--brand-dark), 0 2px 0 var(--brand-dark),
    0 3px 0 var(--brand-dark), 0 4px 0 #0b0c0e, 0 14px 24px -10px rgba(var(--brand-rgb), .55);
  transition: transform .08s ease, box-shadow .08s ease; }
.btn:active { transform: translateY(3px); box-shadow: inset 0 1px 0 rgba(255,255,255,.4), 0 1px 0 #0b0c0e; }
.btn.ghost { color: var(--ink); background: linear-gradient(180deg, #3a3f46, #2a2e34);
  box-shadow: inset 0 1px 0 rgba(255,255,255,.14), 0 1px 0 #0b0c0e, 0 2px 0 #0b0c0e, 0 3px 0 #0b0c0e, 0 4px 0 #0b0c0e; }
.btn:focus-visible, a:focus-visible, select:focus-visible, input:focus-visible { outline: 2px solid var(--signal); outline-offset: 3px; }
button.btn[disabled] { opacity: .45; cursor: not-allowed; transform: none; }

/* top bar */
.bar { position: sticky; top: 0; z-index: 10; background: rgba(16,18,21,.62);
  -webkit-backdrop-filter: blur(16px) saturate(140%); backdrop-filter: blur(16px) saturate(140%);
  border-bottom: 1px solid rgba(255,255,255,.07); }
.bar nav { display: flex; justify-content: space-between; align-items: center; gap: 14px; min-height: 64px; flex-wrap: wrap; }
.bar .brand { display: inline-flex; align-items: center; gap: 10px; color: var(--ink); text-decoration: none; font-weight: 600; font-size: 1.08rem; }
.bar .links { display: flex; gap: 4px; flex-wrap: wrap; }
.bar .links a { color: var(--muted); text-decoration: none; padding: 6px 10px; border-radius: 8px; font-size: .95rem; }
.bar .links a:hover { color: var(--ink); background: rgba(255,255,255,.06); }

/* hero */
.hero { display: grid; grid-template-columns: 1.05fr 1fr; gap: 56px; align-items: center; padding-top: 64px; padding-bottom: 80px; }
.lede { color: var(--muted); font-size: 1.1rem; max-width: 34em; margin: 0 0 28px; }
.actions { display: flex; gap: 14px; flex-wrap: wrap; }
.readouts { display: grid; grid-template-columns: repeat(3, 1fr); gap: 0; margin: 36px 0 0; padding: 0;
  border-top: 1px solid var(--line); border-bottom: 1px solid var(--line); }
.readouts div { padding: 14px 16px 12px 0; }
.readouts div + div { padding-left: 16px; border-left: 1px solid var(--line); }
.readouts dt { font-size: .85rem; color: var(--faint); }
.readouts dd { margin: 2px 0 0; font-size: 1.6rem; font-weight: 600; color: var(--ink); line-height: 1.25; font-variant-numeric: tabular-nums; }
.readouts dd small { font-size: .85rem; font-weight: 400; color: var(--muted); }

/* the unit: a tilted machine that takes a LINE message in and puts content out */
.rig { perspective: 1700px; padding: 10px 0 40px; }
.unit { margin: 0; position: relative; transform-style: preserve-3d;
  transform: rotateY(-17deg) rotateX(9deg) rotateZ(1.5deg); }
.unit::after { content: ""; position: absolute; left: 8%; right: 4%; bottom: -46px; height: 50px; border-radius: 50%;
  background: rgba(0,0,0,.7); filter: blur(22px); transform: translateZ(-60px); z-index: -1; }
.unit .chassis { padding: 22px; transform-style: preserve-3d;
  box-shadow: inset 0 1px 0 rgba(255,255,255,.12), 1px 1px 0 #0c0d10, 2px 2px 0 #0c0d10, 3px 3px 0 #0c0d10,
    4px 4px 0 #0c0d10, 5px 5px 0 #0c0d10, 6px 6px 0 #0c0d10, 7px 7px 0 #0c0d10, 8px 8px 0 #0c0d10,
    9px 9px 0 #08090b, 10px 10px 0 #08090b, 30px 40px 60px -10px rgba(0,0,0,.7); }
.unit .head { display: flex; justify-content: space-between; align-items: center; margin: 0 6px 14px; }
.unit .bay { position: relative; border-radius: 10px; padding: 14px; background: #0d0f12;
  box-shadow: inset 0 2px 8px rgba(0,0,0,.8), inset 0 0 0 1px rgba(0,0,0,.6), 0 1px 0 rgba(255,255,255,.06);
  transform-style: preserve-3d; overflow: hidden; }
.unit .bay::before { content: ""; position: absolute; inset: 0;
  background:
    repeating-linear-gradient(90deg, rgba(var(--signal-rgb), .22) 0 2px, transparent 2px 22px),
    repeating-linear-gradient(0deg, rgba(255,255,255,.05) 0 1px, transparent 1px 11px),
    linear-gradient(120deg, rgba(var(--signal-rgb), .25), transparent 45%); }
.unit .glass { transform: translateZ(26px); padding: 14px 16px; border-radius: 9px; background: rgba(36,41,47,.5); }
.unit .msg { margin: 6px 0 0; font-size: 1.02rem; }
.unit .msg::before { content: "\\201C"; color: var(--signal); margin-right: 2px; }
.unit .msg::after { content: "\\201D"; color: var(--signal); margin-left: 2px; }
.unit .feed { display: flex; align-items: center; gap: 10px; margin: 14px 6px; font-size: .85rem; color: var(--muted); }
.unit .feed::before, .unit .feed::after { content: ""; flex: 1; height: 6px; border-radius: 3px;
  background: repeating-linear-gradient(135deg, #2f343a 0 6px, #1a1d21 6px 12px); box-shadow: inset 0 1px 2px rgba(0,0,0,.6); }
.unit ol { list-style: none; margin: 8px 0 0; padding: 0; }
.unit li { display: flex; align-items: center; gap: 12px; padding: 9px 0; border-top: 1px solid rgba(255,255,255,.07); }
.unit li:first-child { border-top: 0; }
.unit li .led { margin-right: 2px; }
.unit .foot { display: flex; justify-content: space-between; margin: 14px 6px 0; }

/* sections */
.sec { padding-top: 40px; padding-bottom: 40px; }
.sec-head { margin-bottom: 24px; padding-bottom: 14px; border-bottom: 1px solid var(--line); }
.modules { display: grid; grid-template-columns: repeat(auto-fit, minmax(230px, 1fr)); gap: 18px; }
.module { padding: 30px 24px 26px; min-height: 120px; display: flex; align-items: flex-end; }
.module b { font-size: 1.12rem; font-weight: 600; }
.module::after { content: ""; position: absolute; top: 18px; left: 24px; width: 34px; height: 5px; border-radius: 3px;
  background: var(--signal); box-shadow: 0 0 12px rgba(var(--signal-rgb), .6), inset 0 1px 0 rgba(255,255,255,.4); }
.process { display: grid; grid-template-columns: repeat(3, 1fr); gap: 18px; position: relative; counter-reset: step; }
.process::before { content: ""; position: absolute; left: 6%; right: 6%; top: 46px; height: 4px; border-radius: 2px;
  background: linear-gradient(90deg, #2c3036, #3b4047, #2c3036); box-shadow: inset 0 1px 1px rgba(0,0,0,.7); }
.step { padding: 22px; }
.step .socket { width: 48px; height: 48px; border-radius: 50%; display: grid; place-items: center; margin-bottom: 14px;
  font-weight: 600; font-size: 1.1rem; color: var(--signal); background: #0d0f12;
  box-shadow: inset 0 2px 6px rgba(0,0,0,.9), 0 0 0 4px #2a2e34, 0 0 0 5px #0b0c0e; }
.step p { margin: 6px 0 0; color: var(--muted); }
.pricing { display: grid; grid-template-columns: 1.1fr 1fr; gap: 22px; align-items: stretch; }
.price-plate { padding: 30px 30px 32px; }
.price { font-size: clamp(2.8rem, 6vw, 3.8rem); font-weight: 700; line-height: 1; color: var(--ink); margin: 14px 0 6px;
  font-variant-numeric: tabular-nums; letter-spacing: -.02em; }
.price .unit-l { font-size: 1rem; font-weight: 400; color: var(--muted); margin-left: 8px; letter-spacing: 0; }
.spec { list-style: none; padding: 0; margin: 20px 0 26px; }
.spec li { padding: 9px 0 9px 22px; border-top: 1px dashed rgba(255,255,255,.1); position: relative; }
.spec li::before { content: ""; position: absolute; left: 2px; top: 19px; width: 8px; height: 2px; background: var(--signal); }
.policy { padding: 28px 28px 24px; display: flex; flex-direction: column; }
.policy .spec { margin-top: 14px; }
.policy .more { margin-top: auto; }
.sheet { padding: 8px 26px 14px; overflow-x: auto; }
table.detail { width: 100%; border-collapse: collapse; }
table.detail th, table.detail td { text-align: left; vertical-align: top; padding: 14px 10px; border-bottom: 1px solid rgba(255,255,255,.07); }
table.detail tr:last-child th, table.detail tr:last-child td { border-bottom: 0; }
table.detail th { width: 30%; color: var(--muted); font-weight: 500; white-space: nowrap; }
.contact { padding: 24px 28px; }
.contact ul { list-style: none; margin: 10px 0 0; padding: 0; display: grid; gap: 6px; }
.note { background: rgba(255,255,255,.04); border: 1px solid rgba(255,255,255,.07); border-radius: 10px;
  padding: 12px 16px; color: var(--muted); }
.caution { margin-top: 22px; }

/* inner pages: policy documents, cart, payment */
main.inner { padding: 48px 0 64px; }
main.inner .wrap { max-width: 860px; }
.doc { padding: 34px 36px 30px; }
.doc h2 { font-size: 1.25rem; margin: 30px 0 8px; padding-top: 22px; border-top: 1px solid rgba(255,255,255,.07); }
.doc h1 + .note + h2 { border-top: 0; padding-top: 0; }
.card { border-radius: 14px; padding: 22px; background: rgba(30,34,39,.52);
  -webkit-backdrop-filter: blur(18px); backdrop-filter: blur(18px); border: 1px solid rgba(255,255,255,.09); }
.cart { max-width: 560px; margin: 0 auto 0 0; }
.cart .row { display: flex; justify-content: space-between; gap: 12px; padding: 12px 0; border-bottom: 1px solid rgba(255,255,255,.08); }
.cart .total { font-size: 1.4rem; font-weight: 600; border-bottom: 0; font-variant-numeric: tabular-nums; }
.cart select { font: inherit; padding: 6px 10px; color: var(--ink); background: #0d0f12; border: 1px solid #3a3f46; border-radius: 8px; }
.cart input[type=checkbox] { accent-color: var(--brand); width: 18px; height: 18px; vertical-align: -3px; }
.qr img { width: 100%; max-width: 300px; background: #fff; padding: 10px; border-radius: 12px; box-shadow: 0 0 0 6px #2a2e34, 0 0 0 7px #0b0c0e; }
.code { font-family: var(--mono); font-size: 2rem; font-weight: 600; letter-spacing: .14em; background: #0d0f12; color: var(--signal);
  border-radius: 10px; padding: 12px 18px; display: inline-block; user-select: all; box-shadow: inset 0 2px 6px rgba(0,0,0,.9); }
.status { display: inline-flex; align-items: center; gap: 12px; }

footer { margin-top: 40px; border-top: 1px solid rgba(255,255,255,.07); background: rgba(10,11,13,.5); color: var(--muted);
  padding: 30px 0 44px; font-size: .95rem; }
footer .links { display: flex; flex-wrap: wrap; gap: 6px 18px; margin-bottom: 14px; }
footer .links a { color: var(--ink); text-decoration: none; }
footer .links a:hover { color: var(--signal); }
footer p { margin: 0; }

@media (max-width: 880px) {
  .hero { grid-template-columns: 1fr; gap: 34px; padding-top: 40px; padding-bottom: 48px; }
  .unit { transform: rotateY(-8deg) rotateX(7deg); }
  .pricing, .process { grid-template-columns: 1fr; }
  .process::before { display: none; }
}
@media (max-width: 520px) {
  body { font-size: 16px; }
  .readouts dd { font-size: 1.2rem; }
  .readouts div { padding-right: 8px; } .readouts div + div { padding-left: 10px; }
  .doc { padding: 24px 20px; } .sheet { padding: 4px 14px 8px; }
  table.detail th, table.detail td { display: block; width: auto; padding: 4px 0; border: 0; }
  table.detail tr { display: block; padding: 12px 0; border-bottom: 1px solid rgba(255,255,255,.07); }
  .actions .btn { width: 100%; }
}
@media (prefers-reduced-motion: reduce) { .btn { transition: none; } }
"""


def _page(s: Settings, title: str, body: str, path: str = "/") -> str:
    """`path` is where the product page lives: "/" on the bot's own domain, "/caption" when the
    Nutlab homepage takes "/" (see app/home.py)."""
    n = s.profile
    r, g, b = n.primary
    rd, gd, bd = n.primary_dark
    sr, sg, sb = _signal(n.primary)
    on_brand = "#0b0d0f" if _luminance(n.primary) >= 0.3 else "#ffffff"
    contact = " · ".join(_contact_items(s))
    return f"""<!doctype html>
<html lang="th"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(title)} | {escape(n.brand)}</title>
<meta name="description" content="{escape(n.intro)}">
<meta name="theme-color" content="#121417">
<style>
:root {{ --brand: rgb({r},{g},{b}); --brand-rgb: {r},{g},{b}; --brand-dark: rgb({rd},{gd},{bd});
  --signal: rgb({sr},{sg},{sb}); --signal-rgb: {sr},{sg},{sb}; --on-brand: {on_brand};
  --ink: #e9ebee; --muted: #a3aab3; --faint: #858d97; --line: rgba(255,255,255,.1);
  --sans: "IBM Plex Sans Thai", "Noto Sans Thai", "Thonburi", "Leelawadee UI", "Sarabun", system-ui, sans-serif;
  --mono: "IBM Plex Mono", ui-monospace, "SFMono-Regular", Menlo, Consolas, monospace; }}
{STYLE}</style></head>
<body>
<header class="bar"><div class="wrap"><nav>
  <a class="brand" href="/"><span class="led"></span>{escape(n.brand)}</a>
  <span class="links"><a href="{path}#service">บริการ</a><a href="/checkout">สมัครสมาชิก</a><a href="/refund">การคืนเงิน</a></span>
</nav></div></header>
{body}
<footer><div class="wrap">
  <div class="links"><a href="/">หน้าแรก</a><a href="{path}#service">รายละเอียดบริการ</a><a href="/checkout">สมัครสมาชิก</a><a href="/terms">ข้อกำหนดการใช้บริการ</a><a href="/privacy">นโยบายความเป็นส่วนตัว</a><a href="/refund">นโยบายยกเลิกและคืนเงิน</a></div>
  <p>ให้บริการโดย {escape(_provider(s))}{' · ติดต่อ ' + contact if contact else ''}</p>
</div></footer>
</body></html>"""


def landing(s: Settings, path: str = "/") -> str:
    n = s.profile
    line = _add_friend_url(s.line_bot_id)
    items = [_plain(d) for d in n.deliverables]
    outputs = "".join(f'<li><span class="led"></span>{escape(d)}</li>' for d in items)
    modules = "".join(f'<div class="module plate screws"><b>{escape(d)}</b></div>' for d in items)
    contact = "".join(f"<li>{c}</li>" for c in _contact_items(s)) or "<li>ติดต่อผ่าน LINE ของบอท</li>"
    body = f"""
<section class="wrap hero">
  <div>
    <p class="label"><span class="led"></span>เขียนคอนเทนต์ด้วย AI ใช้งานผ่าน LINE</p>
    <h1>{escape(n.intro)}</h1>
    <p class="lede">{escape(_plain(n.photo_hint))} แล้วรับผลลัพธ์พร้อมใช้ในไม่ถึง 1 นาที ผ่าน LINE ที่คุณใช้อยู่ทุกวัน</p>
    <div class="actions">
      <a class="btn" href="{line}">เพิ่มเพื่อน LINE {escape(s.line_bot_id)} · ทดลองฟรี {s.trial_days} วัน</a>
      <a class="btn ghost" href="/checkout">สมัครสมาชิก {s.monthly_price_thb:,} บาท</a>
    </div>
    <dl class="readouts">
      <div><dt>ทดลองใช้ฟรี</dt><dd>{s.trial_days} <small>วัน</small></dd></div>
      <div><dt>สมาชิก</dt><dd>{s.monthly_price_thb:,} <small>บาท / 30 วัน</small></dd></div>
      <div><dt>ตัดเงินอัตโนมัติ</dt><dd>ไม่มี</dd></div>
    </dl>
  </div>
  <div class="rig">
    <figure class="unit" aria-label="ตัวอย่างการทำงาน: ส่งข้อความใน LINE แล้วได้ผลลัพธ์กลับมา">
      <div class="chassis plate screws">
        <div class="head"><span class="label">คุณส่งในแชต LINE</span><span class="led idle"></span></div>
        <div class="bay"><div class="glass"><span class="label">ตัวอย่างข้อความ</span>
          <p class="msg">{escape(n.example)}</p></div></div>
        <div class="feed">AI เขียนให้ ไม่ถึง 1 นาที</div>
        <div class="head"><span class="label">บอทตอบกลับในแชต</span><span class="led"></span></div>
        <div class="bay"><div class="glass"><ol>{outputs}</ol></div></div>
        <div class="foot"><span class="label">LINE {escape(s.line_bot_id)}</span><span class="label">ตลอด 24 ชั่วโมง</span></div>
      </div>
    </figure>
  </div>
</section>

<section class="wrap sec">
  <div class="sec-head"><h2>ได้อะไรบ้าง</h2></div>
  <div class="modules">{modules}</div>
</section>

<section class="wrap sec">
  <div class="sec-head"><h2>วิธีใช้</h2></div>
  <div class="process">
    <div class="step glass"><div class="socket">1</div><b>เพิ่มเพื่อน LINE</b><p>เริ่มทดลองใช้ฟรี {s.trial_days} วันทันที ไม่ต้องใส่บัตร</p></div>
    <div class="step glass"><div class="socket">2</div><b>ส่งรูปหรือพิมพ์ข้อมูล</b><p>เช่น "{escape(n.example)}"</p></div>
    <div class="step glass"><div class="socket">3</div><b>ก๊อปไปโพสต์</b><p>ตรวจทานข้อมูลอีกครั้ง แล้วนำไปใช้ได้เลย</p></div>
  </div>
</section>

<section class="wrap sec">
  <div class="sec-head"><h2>ราคา</h2></div>
  <div class="pricing">
    <div class="price-plate plate screws">
      <span class="label">สมาชิก 30 วัน</span>
      <div class="price">{s.monthly_price_thb:,}<span class="unit-l">บาท / 30 วัน</span></div>
      <ul class="spec">
        <li>ใช้ได้สูงสุดวันละ {DAILY_LIMIT['paid']} ครั้ง</li>
        <li>ชำระบนเว็บนี้ด้วย QR PromptPay (ผ่าน Omise) หรือพิมพ์ "สมัคร" ใน LINE</li>
        <li><b>ไม่ต่ออายุอัตโนมัติ</b> ไม่มีการตัดเงินซ้ำ</li>
        <li>ทดลองใช้ฟรี {s.trial_days} วันก่อนตัดสินใจ</li>
      </ul>
      <div class="actions">
        <a class="btn" href="/checkout">สมัครสมาชิก ชำระเงินบนเว็บ</a>
        <a class="btn ghost" href="{line}">ทดลองใช้ฟรีก่อน</a>
      </div>
    </div>
    <div class="policy glass">
      <span class="label">ยกเลิกและคืนเงิน</span>
      <ul class="spec">
        <li>ยกเลิกได้ทุกเมื่อ เพียงไม่ชำระรอบถัดไป ไม่มีค่าธรรมเนียมยกเลิก</li>
        <li>บริการใช้งานไม่ได้ตามที่ระบุ แจ้งภายใน 7 วันหลังชำระเงิน หากแก้ไขไม่ได้ภายใน 48 ชั่วโมง คืนเงินเต็มจำนวน</li>
        <li>ชำระเงินแล้วแต่ไม่ได้รับสิทธิ์ เปิดสิทธิ์ให้ภายใน 24 ชั่วโมง หากทำไม่ได้ คืนเงินเต็มจำนวน</li>
      </ul>
      <a class="more" href="/refund">อ่านนโยบายยกเลิกและคืนเงินฉบับเต็ม</a>
    </div>
  </div>
</section>

<section class="wrap sec" id="service">
  <div class="sec-head"><h2>รายละเอียดบริการ</h2></div>
  <div class="sheet glass">{service_table(s)}</div>
</section>

<section class="wrap sec">
  <div class="sec-head"><h2>ติดต่อเรา</h2></div>
  <div class="contact plate screws"><ul>{contact}</ul></div>
  <p class="note caution">เนื้อหาที่ได้จาก AI อาจมีข้อผิดพลาด กรุณาตรวจทานข้อเท็จจริง เช่น ราคา ขนาด และรายละเอียดสินค้าหรือทรัพย์ ก่อนนำไปเผยแพร่ทุกครั้ง</p>
</section>"""
    return _page(s, n.brand, body, path)


def service_table(s: Settings) -> str:
    """What exactly is sold: payment providers ask for this on the website."""
    n = s.profile
    rows = [
        ("บริการ", f"{escape(n.brand)}: {escape(n.intro)} โดยใช้ระบบปัญญาประดิษฐ์ (AI) "
                   f"ใช้งานผ่าน LINE Official Account {escape(s.line_bot_id)}"),
        ("สิ่งที่ได้รับทุกครั้ง", "<br>".join(escape(_plain(d)) for d in n.deliverables)),
        ("วิธีส่งข้อมูล", f"{escape(_plain(n.photo_hint))} เช่น \"{escape(n.example)}\""),
        ("การส่งมอบ", "บอทตอบกลับในแชต LINE อัตโนมัติ ปกติภายใน 1 นาที ตลอด 24 ชั่วโมง "
                      "เป็นบริการดิจิทัล ไม่มีการจัดส่งสินค้า"),
        ("แพ็กเกจและราคา", f"สมาชิก 30 วัน ราคา {s.monthly_price_thb:,} บาท (ชำระครั้งเดียวต่อรอบ) "
                          f"ใช้ได้สูงสุดวันละ {DAILY_LIMIT['paid']} ครั้ง"),
        ("ทดลองใช้ฟรี", f"{s.trial_days} วันแรก ใช้ได้วันละ {DAILY_LIMIT['trial']} ครั้ง ไม่ต้องใช้บัตร"),
        ("ระยะเวลาสมาชิก", "เริ่มนับเมื่อเปิดสิทธิ์ ถ้ายังเป็นสมาชิกอยู่ วันใหม่จะต่อท้ายวันหมดอายุเดิม "
                          "<b>ไม่ต่ออายุและไม่ตัดเงินอัตโนมัติ</b>"),
        ("สิทธิ์ในเนื้อหา", "นำเนื้อหาที่ได้ไปใช้ในเชิงพาณิชย์ได้ ผู้ใช้ควรตรวจทานความถูกต้องก่อนเผยแพร่"),
        ("สิ่งที่ไม่รวมในบริการ", "ไม่ได้โพสต์หรือขายสินค้าแทนผู้ใช้ และไม่รับประกันยอดขายหรือผลลัพธ์ทางธุรกิจ"),
        ("สิ่งที่ต้องมี", "บัญชี LINE และโทรศัพท์หรือคอมพิวเตอร์ที่ใช้ LINE ได้"),
    ]
    trs = "".join(f"<tr><th>{h}</th><td>{v}</td></tr>" for h, v in rows)
    return f'<table class="detail">{trs}</table>'


MAX_WEB_MONTHS = 3


def checkout(s: Settings, error: str = "") -> str:
    """The cart: the membership as one line item, a quantity, the total, terms, then payment on this site."""
    n = s.profile
    price = s.monthly_price_thb
    options = "".join(f'<option value="{m}">{m} รอบ ({30 * m} วัน)</option>' for m in range(1, MAX_WEB_MONTHS + 1))
    can_pay = s.omise_enabled
    note = ("" if can_pay else
            '<p class="note">ระบบชำระเงินบนเว็บยังไม่เปิดให้บริการชั่วคราว ระหว่างนี้พิมพ์ "สมัคร" ในแชต LINE ได้ค่ะ</p>')
    err = f'<p class="note" style="color:#b91c1c">{escape(error)}</p>' if error else ""
    body = f"""<main class="inner"><div class="wrap">
<h1>ตะกร้าสินค้า</h1>
{err}
<form method="post" action="/checkout" class="card cart">
  <div class="row"><b>สินค้า</b><b>ราคา</b></div>
  <div class="row"><span>สมาชิก {escape(n.brand)} 30 วัน<br>
    <small style="color:var(--muted)">{escape(" · ".join(_plain(d) for d in n.deliverables))}</small></span>
    <span>{price:,} บาท</span></div>
  <div class="row"><label for="months">จำนวน</label>
    <select id="months" name="months" onchange="document.getElementById('total').textContent=(this.value*{price}).toLocaleString('th-TH')">{options}</select></div>
  <div class="row total"><span>ยอดชำระ</span><span><span id="total">{price:,}</span> บาท</span></div>
  <p style="color:var(--muted)">ชำระด้วย QR PromptPay ผ่าน Omise บนหน้านี้ ไม่ต่ออายุและไม่ตัดเงินอัตโนมัติ
    ราคารวมภาษีแล้ว (ถ้ามี) ไม่มีค่าธรรมเนียมเพิ่ม</p>
  <label><input type="checkbox" name="accept" value="1" required>
    ฉันอ่านและยอมรับ <a href="/terms" target="_blank">ข้อกำหนดการใช้บริการ</a> และ
    <a href="/refund" target="_blank">นโยบายยกเลิกและคืนเงิน</a></label><br>
  <button class="btn solid" type="submit"{"" if can_pay else " disabled"}>ไปหน้าชำระเงิน</button>
</form>
{note}
<h2>หลังชำระเงิน</h2>
<ol>
  <li>หน้าชำระเงินจะแสดงโค้ดเปิดสิทธิ์ของคำสั่งซื้อนี้ทันทีที่ระบบได้รับเงิน</li>
  <li>เพิ่มเพื่อน LINE {escape(s.line_bot_id)} แล้วส่งโค้ดนั้นในแชต ระบบเปิดสิทธิ์ให้บัญชี LINE ของคุณอัตโนมัติ</li>
</ol>
</div></main>"""
    return _page(s, "ตะกร้าสินค้า", body)


def pay(s: Settings, charge: dict, code: str | None) -> str:
    """The payment page of one charge: the QR while unpaid, then the result (a code for web orders)."""
    status, token = charge["status"], charge["token"]
    web = not charge["line_user_id"]
    summary = (f'<div class="card cart"><div class="row"><span>สมาชิก {escape(s.profile.brand)} '
               f'{30 * charge["months"]} วัน</span><span>{charge["amount_thb"]:,} บาท</span></div></div>')
    refresh = ""
    if status == "successful" and web and code:
        msg_url = (f"https://line.me/R/oaMessage/{quote(s.line_bot_id)}/?{quote(code)}"
                   if s.line_bot_id else "#")
        body = f"""<h1 class='status'><span class='led'></span>ชำระเงินเรียบร้อย</h1>{summary}
<p>โค้ดเปิดสิทธิ์ของคำสั่งซื้อนี้:</p>
<p><span class="code">{escape(code)}</span></p>
<p>เพิ่มเพื่อน LINE {escape(s.line_bot_id)} แล้วส่งโค้ดนี้ในแชต ระบบจะเปิดสิทธิ์ให้บัญชีของคุณทันที
  โค้ดใช้ได้ 1 ครั้ง กรุณาเก็บหน้านี้หรือจดโค้ดไว้</p>
<a class="btn solid" href="{msg_url}">ส่งโค้ดใน LINE</a>"""
    elif status == "successful":
        body = f"<h1 class='status'><span class='led'></span>ชำระเงินเรียบร้อย</h1>{summary}<p>กลับไปที่ LINE แล้วใช้งานต่อได้เลยค่ะ</p>"
    elif status == "pending":
        body = f"""<h1>สแกนจ่าย {charge["amount_thb"]:,} บาท</h1>{summary}
<div class="qr"><img src="/pay/{escape(token)}/qr" alt="QR PromptPay"></div>
<p>เปิดแอปธนาคาร เลือกสแกน QR แล้วจ่ายได้เลย หน้านี้จะอัปเดตเองเมื่อจ่ายสำเร็จ</p>
<p class="note">บนมือถือ: กดค้างที่รูปเพื่อบันทึก แล้วเลือกรูปจากแอปธนาคาร QR ใช้ได้ภายในเวลาที่ธนาคารกำหนด</p>"""
        refresh = '<meta http-equiv="refresh" content="10">'
    else:
        again = ('<a class="btn solid" href="/checkout">สั่งซื้อใหม่</a>' if web
                 else '<p>กลับไปที่ LINE แล้วพิมพ์ "สมัคร" เพื่อรับ QR ใหม่ค่ะ</p>')
        body = f"<h1>QR นี้หมดอายุหรือใช้ไม่ได้แล้ว</h1>{summary}{again}"
    page = _page(s, "ชำระเงิน", f'<main class="inner"><div class="wrap" style="text-align:center">{body}</div></main>')
    return page.replace("<head>", "<head>" + refresh, 1) if refresh else page


def _doc(s: Settings, title: str, sections: list[tuple[str, str]]) -> str:
    inner = "".join(f"<h2>{escape(h)}</h2>{html}" for h, html in sections)
    body = f"""<main class="inner"><div class="wrap"><article class="doc glass">
<h1>{escape(title)}</h1>
<p class="note">ปรับปรุงล่าสุด {UPDATED:%d/%m/%Y}</p>
{inner}
</article></div></main>"""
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
        ("การยกเลิกบริการ",
         "<ul><li>สมาชิกเป็นแบบชำระล่วงหน้าครั้งละ 30 วัน <b>ไม่ต่ออายุและไม่ตัดเงินอัตโนมัติ</b></li>"
         "<li>ยกเลิกได้ทุกเมื่อ เพียงไม่ชำระรอบถัดไป <b>ไม่ต้องแจ้งล่วงหน้า</b> และไม่มีค่าธรรมเนียมยกเลิก</li>"
         "<li>สิทธิ์ใช้งานที่ชำระแล้วใช้ได้จนครบ 30 วันของรอบนั้น</li></ul>"),
        ("กรณีที่ขอคืนเงินได้",
         "<ul><li><b>บริการใช้งานไม่ได้ตามที่ระบุ:</b> แจ้งเราภายใน 7 วันหลังชำระเงิน "
         "หากเราแก้ไขให้ใช้งานได้ไม่ได้ภายใน 48 ชั่วโมงหลังได้รับแจ้ง คืนเงินเต็มจำนวน</li>"
         "<li><b>ชำระเงินแล้วแต่ไม่ได้รับสิทธิ์:</b> เราเปิดสิทธิ์ให้ภายใน 24 ชั่วโมงหลังได้รับแจ้ง "
         "หากทำไม่ได้ คืนเงินเต็มจำนวน</li>"
         "<li><b>ชำระเงินซ้ำโดยไม่ตั้งใจ:</b> คืนเงินส่วนที่ซ้ำเต็มจำนวน แจ้งได้ภายใน 30 วันหลังชำระ</li>"
         "<li><b>กรณีอื่น:</b> พิจารณาเป็นรายกรณี และแจ้งผลภายใน 3 วันทำการ</li></ul>"),
        ("ระยะเวลาดำเนินการ",
         "<ul><li>ตอบรับเรื่องภายใน 24 ชั่วโมงหลังได้รับแจ้ง</li>"
         "<li>แจ้งผลพิจารณาคืนเงินภายใน 3 วันทำการ</li>"
         "<li>คืนเงินผ่านช่องทางชำระเงินเดิม หรือโอนเข้าบัญชีของผู้ชำระ ภายใน 14 วันหลังอนุมัติ</li></ul>"),
        ("ช่องทางขอยกเลิกหรือคืนเงิน",
         f"<p>แจ้งเลขคำสั่งซื้อ โค้ดเปิดสิทธิ์ หรือวันที่ชำระเงิน พร้อมเหตุผล ผ่าน:</p><ul>{contact}</ul>"),
    ])
