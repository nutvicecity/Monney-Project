"""Nutlab homepage, shown at "/" on nutlab.in.th (Settings.home_hosts).

nutlab.in.th is served by the caption (seller) bot, so the homepage sits in front of that bot's
own pages: /caption (the product page), /checkout, /refund, /terms and /privacy keep working on
the same host, and the same owner footer is shown, because the payment provider reviews them here.

Look: near-black room lit by neon, as in the owner's reference picture. The light lives in two
places only, the opening and the closing band; everything between is calm and flat so prices,
terms and the service table read easily. The phones are drawn as real screens (thin frame, black
shadow, a thin line of reflected light) and carry the real product: its example input and the
shape of what the bot returns, labelled as a sample. No made-up customers, numbers or reviews.

Motion: one entrance when the page opens (phones settle in, the spark lines draw once), quick
press feedback on buttons, nothing that loops. All of it is off under prefers-reduced-motion.
No external fonts or scripts, so the privacy policy stays true.
"""

from html import escape

from .config import Settings
from .handlers import DAILY_LIMIT
from .niches import get_niche
from .site import _add_friend_url, _ai_processors, _contact_items, _plain, _provider, service_table

BAAN_URL = "https://baan.nutlab.in.th"   # the real-estate bot's own site (deploy/domains.conf)
FOOD_LINE_ID = "@897rxcqa"               # ครัวอร่อยสั่งง่าย (docs/PROJECT.md); its price is on its /apply page

# What one caption answer holds. Mirrors the rules in niches.SELLER_PROMPT (a test keeps them in step).
ANSWER_PARTS = (
    ("ชื่อสินค้า SEO", "3 แบบ แต่ละแบบไม่เกิน 100 ตัวอักษร ใช้คำที่คนไทยค้นหาจริง "
                       "ไม่ใส่ราคาหรือโปรโมชันในชื่อ เพราะ Shopee และ Lazada ไม่อนุญาต"),
    ("แคปชันขาย", "4–6 บรรทัด เปิดด้วยสิ่งที่ลูกค้าอยากได้ บอกจุดเด่น 3 ข้อ แล้วปิดด้วยการชวนกดสั่ง"),
    ("สคริปต์คลิปสั้น", "คลิป 15–30 วินาที แบ่งเป็นช่วงเปิด 3 วินาทีแรก กลางคลิป และปิดท้าย บอกทั้งภาพที่ถ่ายและคำพูด"),
    ("แฮชแท็ก", "10–15 แท็ก ผสมแท็กกว้างกับแท็กเฉพาะสินค้า"),
)


def is_home_host(s: Settings, host: str) -> bool:
    """True when this request came in on a Nutlab homepage name. Only the caption bot has one."""
    name = host.split(":", 1)[0].strip().lower().rstrip(".")
    return s.niche == "seller" and bool(name) and name in s.home_hosts


STYLE = """
* { box-sizing: border-box; }
html { color-scheme: dark; -webkit-text-size-adjust: 100%; }
body { position: relative; margin: 0; font-family: var(--sans); color: var(--ink); background: var(--bg);
  font-size: 17px; line-height: 1.75; overflow-x: hidden; }
a { color: var(--link); text-underline-offset: 3px; }
a:focus-visible { outline: 2px solid var(--link); outline-offset: 3px; border-radius: 6px; }
h1, h2, h3 { margin: 0; line-height: 1.3; letter-spacing: -.005em; text-wrap: balance; }
h2 { font-size: clamp(1.6rem, 3.1vw, 2.25rem); font-weight: 700; }
h3 { font-size: 1.12rem; font-weight: 600; }
p { margin: 0; }
.wrap { max-width: 1140px; margin: 0 auto; padding: 0 24px; }
.skip { position: absolute; left: 12px; top: -60px; background: var(--ink); color: var(--bg); padding: 8px 14px;
  border-radius: 8px; z-index: 10; }
.skip:focus { top: 12px; }

/* buttons: one filled action, everything else is a text link */
.btn { display: inline-flex; align-items: center; justify-content: center; min-height: 48px; padding: 0 24px;
  border-radius: 999px; background: var(--action); color: var(--action-ink); font-weight: 700; text-decoration: none;
  transition: background-color .16s cubic-bezier(.2,0,0,1), box-shadow .16s cubic-bezier(.2,0,0,1), transform .1s cubic-bezier(.2,0,0,1); }
.btn:hover { background: var(--action-hi); }
.btn:active { transform: scale(.97); }
.btn.lit { box-shadow: 0 0 0 1px rgba(255,255,255,.5) inset, 0 0 28px rgba(110,160,255,.55), 0 0 64px rgba(110,160,255,.28); }
.btn.lit:hover { box-shadow: 0 0 0 1px rgba(255,255,255,.6) inset, 0 0 32px rgba(130,175,255,.7), 0 0 80px rgba(130,175,255,.32); }
.btn.small { min-height: 44px; padding: 0 18px; font-size: .95rem; }
.go { font-weight: 600; }

/* the lit room behind the opening (decoration only) */
.room { position: absolute; top: 0; left: 0; right: 0; height: 1000px; z-index: -1; overflow: hidden; pointer-events: none;
  -webkit-mask-image: linear-gradient(#000 72%, transparent); mask-image: linear-gradient(#000 72%, transparent); }
.room::before { content: ""; position: absolute; inset: 0;
  background:
    radial-gradient(38% 42% at 72% 42%, rgba(255,48,200,.44), transparent 70%),
    radial-gradient(28% 36% at 93% 70%, rgba(70,120,255,.26), transparent 72%),
    radial-gradient(38% 46% at 6% 84%, rgba(120,40,210,.22), transparent 72%),
    linear-gradient(180deg, #120b1d 0%, var(--bg) 96%); }
.room::after { content: ""; position: absolute; inset: 0; filter: blur(2px);
  background:
    radial-gradient(circle at 54% 9%, rgba(255,60,80,.7) 0 3px, transparent 8px),
    radial-gradient(circle at 96% 14%, rgba(255,60,80,.55) 0 5px, transparent 12px),
    radial-gradient(circle at 88% 46%, rgba(255,90,120,.45) 0 2px, transparent 6px),
    radial-gradient(circle at 63% 80%, rgba(255,60,80,.5) 0 6px, transparent 14px),
    radial-gradient(circle at 4% 30%, rgba(255,60,80,.35) 0 4px, transparent 10px),
    radial-gradient(circle at 99% 84%, rgba(255,60,80,.45) 0 3px, transparent 8px),
    radial-gradient(circle at 44% 64%, rgba(255,90,120,.22) 0 8px, transparent 18px); }

/* header */
.bar nav { display: flex; align-items: center; gap: 28px; min-height: 76px; }
.mark { color: var(--ink); text-decoration: none; font-weight: 800; font-size: 1.3rem; letter-spacing: -.02em; margin-right: auto; }
.bar .links { display: flex; align-items: center; gap: 24px; }
.bar .links a:not(.btn) { color: var(--muted); text-decoration: none; font-size: .98rem; }
.bar .links a:not(.btn):hover { color: var(--ink); }

/* opening */
.hero { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1.08fr); gap: 32px; align-items: center;
  padding-top: 24px; padding-bottom: 80px; min-height: min(780px, 92vh); }
.hero h1 { font-size: clamp(2.15rem, 3.9vw, 3.3rem); font-weight: 800; line-height: 1.2; }
.nw { white-space: nowrap; }
.hero .lede { margin-top: 22px; font-size: 1.15rem; color: var(--muted); max-width: 31em; }
.acts { display: flex; flex-wrap: wrap; align-items: center; gap: 14px 26px; margin-top: 34px; }
.hero .fact { margin-top: 20px; color: var(--faint); font-size: .95rem; }

/* the phones */
.stage { position: relative; width: 37em; height: 38em; margin: 0 auto; font-size: clamp(10.5px, 1.24vw, 14.5px); }
.stage > div { position: absolute; inset: 0; }
.zaps { position: absolute; left: -3em; top: -3em; width: calc(100% + 6em); height: calc(100% + 6em); overflow: visible; }
.zaps path { fill: none; stroke-linecap: round; stroke-linejoin: round; }
.zaps .core { stroke: #ffd6fa; stroke-width: 1.1; }
.zaps .halo { stroke: #ff3bd4; stroke-width: 4; opacity: .55; filter: blur(2.5px); }
.zaps circle { fill: #ffd6fa; }
.phone { position: absolute; z-index: 1; width: 15.2em; aspect-ratio: 9 / 19; padding: .42em; border-radius: 2.5em;
  background: #0e0d13; box-shadow: 0 0 0 1px rgba(255,255,255,.12), 0 2.4em 3.6em -1.2em rgba(0,0,0,.95); }
.phone::before { content: ""; position: absolute; inset: 0; border-radius: inherit; padding: 1px; pointer-events: none;
  background: linear-gradient(160deg, rgba(255,120,230,.95), rgba(255,255,255,.08) 38%, rgba(255,255,255,.05) 62%, rgba(120,165,255,.9));
  -webkit-mask: linear-gradient(#000 0 0) content-box, linear-gradient(#000 0 0);
  -webkit-mask-composite: xor; mask-composite: exclude; }
.screen { position: relative; height: 100%; border-radius: 2.1em; overflow: hidden; background: #eef1f6; color: #16181d;
  display: flex; flex-direction: column; font-size: .88em; line-height: 1.45; }
.status { display: flex; justify-content: space-between; padding: .7em 1.4em .2em; font-size: .86em; font-weight: 600;
  font-variant-numeric: tabular-nums; background: #fff; }
.head { display: flex; align-items: center; gap: .6em; padding: .5em 1em .7em; background: #fff; border-bottom: 1px solid #e3e6ec; }
.head b { display: block; font-size: 1.02em; }
.head small { display: block; color: #555c69; font-size: .86em; }
.ava { flex: none; width: 2.1em; height: 2.1em; border-radius: 50%; display: grid; place-items: center; color: #fff; font-weight: 700; }
.chat { flex: 1; display: flex; flex-direction: column; gap: .55em; padding: .8em; }
.chat .day { align-self: center; font-size: .82em; color: #555c69; background: #dfe3ea; padding: .1em .8em; border-radius: 1em; }
.bub { max-width: 88%; padding: .55em .8em; border-radius: 1.1em; }
.bub.me { align-self: flex-end; background: #9fe870; border-bottom-right-radius: .35em; }
.bub.bot { align-self: flex-start; background: #fff; border-bottom-left-radius: .35em; box-shadow: 0 1px 0 #dde1e8; }
.bub.bot > b { display: block; font-size: .9em; color: #087a3c; }
.bub.bot > span { display: block; margin-bottom: .45em; }
.bub.bot > span:last-child { margin-bottom: 0; }
.bub .more { color: #555c69; font-size: .9em; }
.shop { flex: 1; padding: .7em .8em; display: flex; flex-direction: column; gap: .5em; }
.dish { display: grid; grid-template-columns: 3em 1fr auto; gap: .7em; align-items: center; background: #fff; border-radius: .9em; padding: .5em .8em .5em .5em; }
.dish i { width: 3em; height: 3em; border-radius: .7em; background: linear-gradient(135deg, #f6b26b, #c4622d); }
.dish i.b { background: linear-gradient(135deg, #f7dd8a, #d99a3a); }
.dish i.c { background: linear-gradient(135deg, #b9e39a, #5f9e3a); }
.dish small { display: block; color: #555c69; font-variant-numeric: tabular-nums; }
.dish .qty { font-weight: 700; color: #087a3c; font-variant-numeric: tabular-nums; }
.compose { margin-top: auto; display: flex; align-items: center; gap: .6em; padding: .6em .9em 1.1em; background: #fff; border-top: 1px solid #e3e6ec; color: #555c69; }
.compose span { flex: 1; background: #eef1f6; border-radius: 1em; padding: .3em .8em; }
.cart { margin: auto .8em .9em; display: flex; justify-content: space-between; background: #06a84a; color: #fff; font-weight: 700;
  padding: .7em 1em; border-radius: 1em; font-variant-numeric: tabular-nums; }
.p1 { left: 11em; top: 1.2em; transform: rotate(-4deg); z-index: 2; }
.p2 { left: .6em; top: 6em; transform: rotate(-13deg); }
.p3 { left: 21.4em; top: 5.2em; transform: rotate(10deg); }
.stage figcaption { position: absolute; left: 0; right: 0; bottom: -2.6em; text-align: center; color: var(--faint); font-size: 13px; }

/* calm sections */
.sec { padding-top: 104px; }
.sec-head { max-width: 40em; margin-bottom: 40px; }
.sec-head p { margin-top: 14px; color: var(--muted); }
.surface { background: var(--surface); border: 1px solid var(--line); border-radius: 22px; }

.steps { list-style: none; margin: 0; padding: 0; display: grid; grid-template-columns: repeat(3, 1fr); gap: 40px;
  counter-reset: step; position: relative; }
.steps::before { content: ""; position: absolute; left: 0; right: 0; top: 1.05em; height: 1px; background: var(--line); }
.steps li { counter-increment: step; position: relative; }
.steps li::before { content: counter(step); display: grid; place-items: center; width: 2.1em; height: 2.1em; border-radius: 50%;
  background: var(--bg); border: 1px solid var(--line-strong); color: var(--ink); font-weight: 700; margin-bottom: 18px;
  font-variant-numeric: tabular-nums; }
.steps p { margin-top: 8px; color: var(--muted); }

.answer { display: grid; grid-template-columns: minmax(0, .92fr) minmax(0, 1.08fr); gap: 56px; align-items: start; }
.reply { margin: 0; padding: 28px; }
.reply .ask { margin-left: auto; width: fit-content; max-width: 90%; background: #9fe870; color: #16181d; padding: 10px 16px;
  border-radius: 18px 18px 6px 18px; }
.reply .out { margin-top: 16px; background: #fff; color: #16181d; padding: 18px 20px; border-radius: 18px 18px 18px 6px; line-height: 1.65; }
.reply .out b { display: block; color: #087a3c; font-size: .92rem; margin-top: 14px; }
.reply .out b:first-child { margin-top: 0; }
.reply .out p { white-space: pre-line; }
.reply .tag { color: #2450c8; }
.reply figcaption { margin-top: 14px; color: var(--faint); font-size: .88rem; }
.spec { margin: 0; }
.spec div { display: grid; grid-template-columns: 9.5em 1fr; gap: 20px; padding: 20px 0; border-top: 1px solid var(--line); }
.spec div:last-child { border-bottom: 1px solid var(--line); }
.spec dt { font-weight: 600; }
.spec dd { margin: 0; color: var(--muted); }
.answer .rule { margin-top: 24px; color: var(--muted); }

.offer { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1fr); gap: 24px; align-items: stretch; }
.offer .surface { padding: 34px; }
.price { font-size: clamp(3rem, 6vw, 4.2rem); font-weight: 800; line-height: 1; margin: 12px 0 26px; font-variant-numeric: tabular-nums; }
.price small { font-size: 1.05rem; font-weight: 500; color: var(--muted); margin-left: 10px; }
.ticks { list-style: none; margin: 0; padding: 0; display: grid; gap: 12px; }
.ticks li { position: relative; padding-left: 28px; }
.ticks li::before { content: ""; position: absolute; left: 3px; top: .62em; width: 12px; height: 7px; border-left: 2px solid var(--link);
  border-bottom: 2px solid var(--link); transform: rotate(-45deg); }
.offer .acts { margin-top: 30px; }
.offer h3 { margin-bottom: 16px; }
.offer .policy .ticks li::before { border-color: var(--faint); }
.offer .policy a { display: inline-block; margin-top: 22px; }
.fine { margin-top: 22px; color: var(--faint); font-size: .93rem; max-width: 52em; }

.table-wrap { overflow-x: auto; }
.detail { width: 100%; border-collapse: collapse; }
.detail th, .detail td { text-align: left; vertical-align: top; padding: 16px 0; border-top: 1px solid var(--line); }
.detail tr:last-child th, .detail tr:last-child td { border-bottom: 1px solid var(--line); }
.detail th { width: 12em; padding-right: 24px; font-weight: 600; }
.detail td { color: var(--muted); }
.detail td b { color: var(--ink); }

.index { list-style: none; margin: 0; padding: 0; }
.index li { display: grid; grid-template-columns: minmax(0, .8fr) minmax(0, 1.4fr) 13em; gap: 32px; align-items: start;
  padding: 30px 0; border-top: 1px solid var(--line); }
.index li:last-child { border-bottom: 1px solid var(--line); }
.index .go { text-align: right; }
.index .for { color: var(--faint); font-size: .95rem; margin-top: 4px; }
.index p { color: var(--muted); }
.index .facts { margin-top: 12px; font-size: .97rem; }
.index .facts span { display: block; }
.index .facts b { color: var(--ink); font-weight: 600; margin-right: 6px; }

.letter { max-width: 44em; }
.letter h2 { margin-bottom: 20px; }
.letter p + p { margin-top: 16px; }
.letter p { color: var(--muted); }

/* closing band: the same light as the opening */
.close { position: relative; isolation: isolate; overflow: hidden; margin-top: 120px; padding: 96px 0 88px; text-align: center; }
.close::before { content: ""; position: absolute; inset: 0; z-index: -1; pointer-events: none;
  background: radial-gradient(45% 70% at 50% 100%, rgba(255,48,200,.28), transparent 70%),
              radial-gradient(30% 50% at 50% 100%, rgba(80,130,255,.3), transparent 72%); }
.close h2 { max-width: 18em; margin: 0 auto; }
.close .acts { justify-content: center; }
.contact { list-style: none; padding: 0; margin: 34px auto 0; display: flex; flex-wrap: wrap; justify-content: center; gap: 8px 28px; color: var(--muted); }

footer { border-top: 1px solid var(--line); padding: 34px 0 46px; color: var(--faint); font-size: .93rem; }
footer .links { display: flex; flex-wrap: wrap; gap: 8px 22px; margin-bottom: 14px; }
footer a { color: var(--muted); }

/* motion: one entrance, then still */
@media (prefers-reduced-motion: no-preference) {
  html { scroll-behavior: smooth; }
  .phone { animation: settle .72s cubic-bezier(.16,1,.3,1) both; }
  .p2 { animation-delay: .08s; } .p3 { animation-delay: .16s; } .p1 { animation-delay: .24s; }
  .zaps path { stroke-dasharray: 1; stroke-dashoffset: 1; animation: draw .9s cubic-bezier(.65,0,.35,1) .55s forwards; }
  .zaps circle { opacity: 0; animation: show .4s cubic-bezier(.2,0,0,1) 1.25s forwards; }
}
@keyframes settle { from { opacity: 0; translate: 0 2em; } }
@keyframes draw { to { stroke-dashoffset: 0; } }
@keyframes show { to { opacity: 1; } }

@media (max-width: 980px) {
  .room { height: 1500px; }
  .hero { grid-template-columns: 1fr; min-height: 0; padding-bottom: 64px; }
  .stage { font-size: min(14px, 2.5vw); margin-top: 24px; }
  .answer, .offer { grid-template-columns: 1fr; gap: 28px; }
  .index li { grid-template-columns: 1fr; gap: 12px; }
  .index .go { text-align: left; }
}
@media (max-width: 720px) {
  body { font-size: 16.5px; }
  .bar .links a:not(.btn) { display: none; }
  .bar nav { min-height: 64px; }
  .hero { overflow-x: clip; }
  .stage { width: 25em; height: 35em; font-size: min(14px, 3.55vw); }
  .p1 { left: 4.9em; top: .6em; }
  .stage figcaption { bottom: -3.6em; }
  .hero { padding-bottom: 96px; }
  .p2 { left: -5.6em; top: 5em; }
  .p3 { left: 15.6em; top: 4.4em; }
  .steps { grid-template-columns: 1fr; gap: 28px; }
  .steps::before { display: none; }
  .spec div { grid-template-columns: 1fr; gap: 4px; }
  .detail th, .detail td { display: block; width: auto; padding: 0; border: 0; }
  .detail th { padding-top: 16px; border-top: 1px solid var(--line); }
  .detail td { padding: 4px 0 16px; }
  .detail tr:last-child th { border-bottom: 0; }
  .detail tr:last-child td { border-bottom: 1px solid var(--line); }
  .offer .surface, .reply { padding: 24px; }
  .sec { padding-top: 80px; }
}
"""

# Spark lines behind the phones: a core line and a blurred halo for each branch, plus a few embers.
_BRANCHES = (
    "M18 132 L44 118 L38 104 L66 92 L60 76 L88 66",
    "M44 118 L30 96 L36 80",
    "M352 40 L330 58 L338 72 L312 84 L318 102 L294 112",
    "M330 58 L352 74 L346 92",
    "M10 300 L36 290 L30 274 L58 270 L54 252",
    "M366 278 L344 292 L350 308 L326 318 L334 336",
)
_EMBERS = ((88, 66, 1.6), (36, 80, 1.2), (294, 112, 1.6), (346, 92, 1.2), (54, 252, 1.4), (334, 336, 1.5), (60, 76, 1))


def _zaps() -> str:
    paths = "".join(f'<path class="halo" pathLength="1" d="{d}"/><path class="core" pathLength="1" d="{d}"/>' for d in _BRANCHES)
    dots = "".join(f'<circle cx="{x}" cy="{y}" r="{r}"/>' for x, y, r in _EMBERS)
    return f'<svg class="zaps" viewBox="0 0 370 380" preserveAspectRatio="none">{paths}{dots}</svg>'


def _stage(s: Settings) -> str:
    seller, estate = get_niche("seller"), get_niche("realestate")
    est = "".join(f"<span>{escape(_plain(d))}</span>" for d in estate.deliverables[:3])
    return f"""<figure class="stage" aria-label="ภาพตัวอย่างหน้าจอ: แชต {escape(seller.brand)} แชต {escape(estate.brand)} และหน้าสั่งอาหารครัวอร่อยสั่งง่าย">
<div aria-hidden="true">
  {_zaps()}
  <div class="phone p2"><div class="screen">
    <div class="status"><span>9:41</span><span>5G</span></div>
    <div class="head"><span class="ava" style="background:#3f6fe6">อ</span><span><b>{escape(estate.brand)}</b><small>LINE</small></span></div>
    <div class="chat"><span class="bub me">{escape(estate.example)}</span><span class="bub bot">{est}</span></div>
    <div class="compose"><span>Aa</span></div>
  </div></div>
  <div class="phone p3"><div class="screen">
    <div class="status"><span>12:05</span><span>5G</span></div>
    <div class="head"><span class="ava" style="background:#c9621f">ค</span><span><b>ครัวอร่อยสั่งง่าย</b><small>ร้านตัวอย่าง</small></span></div>
    <div class="shop">
      <div class="dish"><i></i><span>ก๋วยเตี๋ยวเรือหมู<small>45 บาท</small></span><span class="qty">1</span></div>
      <div class="dish"><i class="b"></i><span>ข้าวมันไก่ทอด<small>55 บาท</small></span><span class="qty">1</span></div>
      <div class="dish"><i class="c"></i><span>ชาเขียวมัทฉะ<small>45 บาท</small></span><span class="qty"></span></div>
    </div>
    <div class="cart"><span>ตะกร้า 2 รายการ</span><span>100 บาท</span></div>
  </div></div>
  <div class="phone p1"><div class="screen">
    <div class="status"><span>14:32</span><span>5G</span></div>
    <div class="head"><span class="ava" style="background:#06a84a">แ</span><span><b>{escape(seller.brand)}</b><small>LINE {escape(s.line_bot_id)}</small></span></div>
    <div class="chat"><span class="day">วันนี้</span>
      <span class="bub me">{escape(seller.example)}</span>
      <span class="bub bot"><b>ชื่อสินค้า SEO</b><span>เสื้อยืดคอตตอนสีขาว ไซซ์ S-XL ใส่ทำงาน ใส่เที่ยว</span>
        <b>แคปชันขาย</b><span>หาเสื้อยืดสีขาวที่ใส่ได้ทุกวันอยู่ใช่ไหม</span>
        <span class="more">พร้อมสคริปต์คลิปและแฮชแท็ก</span></span>
    </div>
    <div class="compose"><span>Aa</span></div>
  </div></div>
</div>
<figcaption>ภาพตัวอย่าง ข้อความในจอเขียนขึ้นเพื่อแสดงรูปแบบ</figcaption>
</figure>"""


def _reply() -> str:
    seller = get_niche("seller")
    return f"""<figure class="reply surface">
  <p class="ask">{escape(seller.example)}</p>
  <div class="out">
    <b>ชื่อสินค้า SEO</b><p>1. เสื้อยืดคอตตอนสีขาว ไซซ์ S-XL ใส่ทำงาน ใส่เที่ยว
2. เสื้อยืดสีขาวผ้าคอตตอน มีไซซ์ S M L XL
3. เสื้อยืดขาวเรียบ คอตตอน ใส่ได้ทุกวัน</p>
    <b>แคปชันขาย</b><p>หาเสื้อยืดสีขาวที่ใส่ได้ทุกวันอยู่ใช่ไหม
ผ้าคอตตอน สีขาว มีให้เลือกตั้งแต่ไซซ์ S ถึง XL
ราคา 199 บาท กดสั่งได้เลย</p>
    <b>สคริปต์คลิปสั้น</b><p>3 วินาทีแรก: ยกเสื้อขึ้นกล้อง แล้วพูดว่า "เสื้อยืดขาวตัวเดียว ใส่ได้ทั้งอาทิตย์"</p>
    <b>แฮชแท็ก</b><p class="tag">#เสื้อยืด #เสื้อยืดสีขาว #เสื้อคอตตอน #เสื้อยืดผู้หญิง …</p>
  </div>
  <figcaption>ตัวอย่างนี้เขียนขึ้นเพื่อแสดงรูปแบบ คำตอบจริงจากบอทยาวกว่านี้และขึ้นกับข้อมูลที่คุณส่ง</figcaption>
</figure>"""


def _others() -> str:
    estate = get_niche("realestate")
    gets = "".join(f"<span>{escape(_plain(d))}</span>" for d in estate.deliverables)
    return f"""<ul class="index">
  <li>
    <div><h3>{escape(estate.brand)}</h3><p class="for">สำหรับนายหน้าและเจ้าของทรัพย์</p></div>
    <div><p>ส่งรูปห้องหรือข้อมูลทรัพย์ในแชต LINE แล้วได้ประกาศขายหรือให้เช่าครบ 3 ภาษา ไทย อังกฤษ และจีน</p>
      <p class="facts">{gets}</p></div>
    <a class="go" href="{BAAN_URL}">ไปที่ baan.nutlab.in.th</a>
  </li>
  <li>
    <div><h3>ครัวอร่อยสั่งง่าย</h3><p class="for">สำหรับร้านอาหาร</p></div>
    <div><p>ลูกค้าสั่งอาหารในแชต LINE ของร้าน จ่ายพร้อมเพย์หรือเงินสด ร้านรับออเดอร์และแจ้งสถานะจากหน้าหลังร้าน ไม่หักค่า GP</p>
      <p class="facts"><span><b>ทดลองใช้</b>ฟรี 1 เดือน นับจากออเดอร์แรก</span>
        <span><b>ค่าบริการ</b>299 บาท / เดือน ต่อร้าน</span><span><b>LINE</b>{FOOD_LINE_ID}</span></p></div>
    <a class="go" href="{_add_friend_url(FOOD_LINE_ID)}">เพิ่มเพื่อน LINE</a>
  </li>
</ul>"""


def page(s: Settings) -> str:
    seller = get_niche("seller")
    line = _add_friend_url(s.line_bot_id)
    contact = " · ".join(_contact_items(s))
    contact_list = "".join(f"<li>{c}</li>" for c in _contact_items(s)) or f'<li>LINE <a href="{line}">{escape(s.line_bot_id)}</a></li>'
    ai = " และ ".join(escape(x) for x in _ai_processors(s))
    who = (f"Nutlab ดำเนินการโดย {escape(s.owner_name)} ผู้เขียนและดูแลระบบทั้งหมดเอง" if s.owner_name
           else "Nutlab เขียนและดูแลระบบทั้งหมดเอง")
    spec = "".join(f"<div><dt>{escape(h)}</dt><dd>{escape(t)}</dd></div>" for h, t in ANSWER_PARTS)
    trial = f"ทดลองฟรี {s.trial_days} วัน"
    return f"""<!doctype html>
<html lang="th"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Nutlab | ผู้ช่วยขายของในแชต LINE</title>
<meta name="description" content="ส่งรูปหรือรายละเอียดสินค้าในแชต LINE แล้วได้ชื่อสินค้า แคปชันขาย สคริปต์คลิป และแฮชแท็กกลับมา {trial} สมาชิก {s.monthly_price_thb:,} บาท / 30 วัน">
<meta name="theme-color" content="#08070c">
<style>
:root {{ --bg: #08070c; --surface: #121019; --line: rgba(255,255,255,.1); --line-strong: rgba(255,255,255,.24);
  --ink: #f2eff7; --muted: #b6b0c6; --faint: #938da4; --link: #9dbcff;
  --action: #9dbcff; --action-hi: #b7ceff; --action-ink: #080a18;
  --sans: "IBM Plex Sans Thai", "Noto Sans Thai", "Thonburi", "Leelawadee UI", "Sarabun", system-ui, sans-serif; }}
{STYLE}</style></head>
<body>
<a class="skip" href="#main">ข้ามไปเนื้อหา</a>
<div class="room" aria-hidden="true"></div>
<header class="bar"><div class="wrap"><nav aria-label="เมนูหลัก">
  <a class="mark" href="/">Nutlab</a>
  <span class="links"><a href="#how">วิธีใช้</a><a href="#service">ราคา</a><a href="#more">เครื่องมืออื่น</a><a href="#contact">ติดต่อ</a>
    <a href="/checkout">สมัครสมาชิก</a><a class="btn small" href="{line}">{trial}</a></span>
</nav></div></header>

<main id="main">
<section class="wrap hero">
  <div>
    <h1>ผู้ช่วยขายของ<br><span class="nw">ที่ทำงานในแชต LINE</span></h1>
    <p class="lede">ส่งรูปหรือรายละเอียดสินค้าให้ {escape(seller.brand)} แล้วได้ชื่อสินค้า แคปชันขาย สคริปต์คลิป และแฮชแท็กกลับมาในแชตเดียว</p>
    <div class="acts">
      <a class="btn lit" href="{line}">{trial}</a>
      <a class="go" href="#service">ดูราคาและเงื่อนไข</a>
    </div>
    <p class="fact">ใช้ผ่าน LINE {escape(s.line_bot_id)} ไม่ต้องใช้บัตรตอนทดลอง</p>
  </div>
  {_stage(s)}
</section>

<section class="wrap sec" id="how">
  <div class="sec-head"><h2>เริ่มใช้ได้ในแชตที่คุณเปิดอยู่แล้ว</h2></div>
  <ol class="steps">
    <li><h3>เพิ่มเพื่อน LINE</h3><p>ทดลองใช้ฟรี {s.trial_days} วันเริ่มทันที ใช้ได้วันละ {DAILY_LIMIT['trial']} ครั้ง</p></li>
    <li><h3>ส่งรูปหรือพิมพ์รายละเอียดสินค้า</h3><p>เช่น "{escape(seller.example)}"</p></li>
    <li><h3>ตรวจทานแล้วนำไปโพสต์</h3><p>บอทตอบกลับในแชต ปกติภายใน 1 นาที ก๊อปไปวางใน Shopee, Lazada หรือ TikTok Shop ได้เลย</p></li>
  </ol>
</section>

<section class="wrap sec" id="answer">
  <div class="sec-head"><h2>คำตอบหนึ่งครั้งมีอะไรบ้าง</h2></div>
  <div class="answer">
    {_reply()}
    <div>
      <dl class="spec">{spec}</dl>
      <p class="rule">ถ้าข้อมูลไม่พอ เช่น ไม่ได้บอกราคา บอทจะเว้น [ใส่ราคา] ไว้ให้คุณเติมเองแทนการเดา
        และจะไม่เขียนสรรพคุณที่ตรวจสอบไม่ได้</p>
    </div>
  </div>
</section>

<section class="wrap sec" id="service">
  <div class="sec-head"><h2>ราคาสมาชิก {escape(seller.brand)}</h2>
    <p>ทดลองใช้ฟรี {s.trial_days} วันก่อน แล้วค่อยสมัครเมื่อพอใจ</p></div>
  <div class="offer">
    <div class="surface">
      <h3>สมาชิก 30 วัน</h3>
      <p class="price">{s.monthly_price_thb:,}<small>บาท / 30 วัน</small></p>
      <ul class="ticks">
        <li>ใช้ได้สูงสุดวันละ {DAILY_LIMIT['paid']} ครั้ง</li>
        <li>จ่ายบนเว็บนี้ด้วย QR PromptPay ผ่าน Omise หรือพิมพ์ "สมัคร" ใน LINE</li>
        <li>ไม่ต่ออายุและไม่ตัดเงินอัตโนมัติ</li>
      </ul>
      <div class="acts"><a class="btn" href="/checkout">สมัครสมาชิก</a><a class="go" href="{line}">{trial}ก่อน</a></div>
    </div>
    <div class="surface policy">
      <h3>ยกเลิกและคืนเงิน</h3>
      <ul class="ticks">
        <li>ยกเลิกได้ทุกเมื่อ เพียงไม่ชำระรอบถัดไป ไม่มีค่าธรรมเนียมยกเลิก</li>
        <li>บริการใช้งานไม่ได้ตามที่ระบุ แจ้งภายใน 7 วันหลังชำระเงิน หากแก้ไขไม่ได้ภายใน 48 ชั่วโมง คืนเงินเต็มจำนวน</li>
        <li>ชำระเงินแล้วแต่ไม่ได้รับสิทธิ์ เปิดสิทธิ์ให้ภายใน 24 ชั่วโมง หากทำไม่ได้ คืนเงินเต็มจำนวน</li>
      </ul>
      <a href="/refund">อ่านนโยบายยกเลิกและคืนเงินฉบับเต็ม</a>
    </div>
  </div>
  <p class="fine">การชำระเงินบนเว็บนี้ใช้กับสมาชิก {escape(seller.brand)} เท่านั้น บริการอื่นของ Nutlab แจ้งราคาและวิธีชำระในหน้าของบริการนั้น</p>
</section>

<section class="wrap sec" id="detail">
  <div class="sec-head"><h2>รายละเอียดบริการ</h2><p>สิ่งที่คุณได้รับเมื่อเป็นสมาชิก และสิ่งที่ไม่รวมอยู่ในบริการ</p></div>
  <div class="table-wrap">{service_table(s)}</div>
</section>

<section class="wrap sec" id="more">
  <div class="sec-head"><h2>เครื่องมืออื่นจาก Nutlab</h2><p>ทำงานผ่าน LINE เหมือนกัน แต่ละตัวมีหน้าและราคาของตัวเอง</p></div>
  {_others()}
</section>

<section class="wrap sec" id="about">
  <div class="letter">
    <h2>เบื้องหลัง Nutlab</h2>
    <p>{who} ตั้งแต่บอท LINE หน้าเว็บ ไปจนถึงหน้ารับชำระเงิน</p>
    <p>{escape(seller.brand)} ใช้ AI ของ {ai} ผ่านบัญชีของ Nutlab เอง ข้อความและรูปที่คุณส่งให้บอทไม่ถูกบันทึกเก็บไว้ในระบบของเรา
      อ่านรายละเอียดได้ใน<a href="/privacy">นโยบายความเป็นส่วนตัว</a></p>
    <p>เนื้อหาที่ได้จาก AI อาจมีข้อผิดพลาด กรุณาตรวจทานราคา ขนาด และรายละเอียดสินค้าก่อนเผยแพร่ทุกครั้ง</p>
  </div>
</section>

<section class="close" id="contact">
  <div class="wrap">
    <h2>ลองกับสินค้าชิ้นต่อไปของคุณ</h2>
    <div class="acts"><a class="btn lit" href="{line}">{trial}</a><a class="go" href="/checkout">สมัครสมาชิก {s.monthly_price_thb:,} บาท / 30 วัน</a></div>
    <ul class="contact">{contact_list}</ul>
  </div>
</section>
</main>

<footer><div class="wrap">
  <div class="links"><a href="/">หน้าแรก</a><a href="/caption">{escape(seller.brand)}</a><a href="#service">รายละเอียดบริการ</a><a href="/checkout">สมัครสมาชิก</a><a href="/terms">ข้อกำหนดการใช้บริการ</a><a href="/privacy">นโยบายความเป็นส่วนตัว</a><a href="/refund">นโยบายยกเลิกและคืนเงิน</a></div>
  <p>ให้บริการโดย {escape(_provider(s))}{' · ติดต่อ ' + contact if contact else ''}</p>
</div></footer>
</body></html>"""
