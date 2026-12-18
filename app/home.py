"""Nutlab homepage, shown at "/" on nutlab.in.th (Settings.home_hosts).

nutlab.in.th is served by the caption (seller) bot, so the homepage sits in front of that bot's
own pages: /caption (the product page), /checkout, /refund, /terms and /privacy keep working on
the same host, and the same owner footer is shown, because the payment provider reviews them here.

Look: a bright, airy page with neon pink and electric blue, tilted phone screens with glowing edges,
small sparks and a glowing pill button. Everything on the phones is the real product (its example input
and what the bot returns), never made-up customers, numbers or reviews. No external fonts or
scripts, so the privacy policy stays true.
"""

from html import escape

from .config import Settings
from .handlers import DAILY_LIMIT
from .niches import get_niche
from .site import _add_friend_url, _ai_processors, _contact_items, _plain, _provider, service_table

BAAN_URL = "https://baan.nutlab.in.th"   # the real-estate bot's own site (deploy/domains.conf)
FOOD_LINE_ID = "@897rxcqa"               # ครัวอร่อยสั่งง่าย (docs/PROJECT.md); its price is on its /apply page


def is_home_host(s: Settings, host: str) -> bool:
    """True when this request came in on a Nutlab homepage name. Only the caption bot has one."""
    name = host.split(":", 1)[0].strip().lower().rstrip(".")
    return s.niche == "seller" and bool(name) and name in s.home_hosts


STYLE = """
* { box-sizing: border-box; }
html { color-scheme: light; -webkit-text-size-adjust: 100%; scroll-behavior: smooth; }
body { margin: 0; font-family: var(--sans); color: var(--ink); background: #fbf9fe; line-height: 1.7;
  font-size: 16.5px; overflow-x: hidden; }
/* the room: pale violet haze, a pink glow behind the phones and soft out-of-focus lights */
body::before { content: ""; position: fixed; inset: 0; z-index: -2; pointer-events: none;
  background:
    radial-gradient(60vw 50vh at 72% 18%, rgba(255,43,214,.13), transparent 70%),
    radial-gradient(50vw 60vh at 10% 70%, rgba(61,123,255,.10), transparent 70%),
    radial-gradient(80vw 70vh at 50% 110%, rgba(150,90,255,.12), transparent 70%),
    linear-gradient(180deg, #fff 0%, #fbf9fe 45%, #f6f1fd 100%); }
body::after { content: ""; position: fixed; inset: 0; z-index: -1; pointer-events: none; filter: blur(2.5px); opacity: .42;
  background:
    radial-gradient(circle at 6% 14%, rgba(255,58,72,.75) 0 3px, transparent 7px),
    radial-gradient(circle at 18% 6%, rgba(255,58,72,.45) 0 5px, transparent 11px),
    radial-gradient(circle at 93% 9%, rgba(255,58,72,.6) 0 4px, transparent 9px),
    radial-gradient(circle at 84% 31%, rgba(255,90,120,.5) 0 2px, transparent 6px),
    radial-gradient(circle at 97% 52%, rgba(255,58,72,.55) 0 6px, transparent 13px),
    radial-gradient(circle at 3% 47%, rgba(255,58,72,.5) 0 4px, transparent 10px),
    radial-gradient(circle at 12% 83%, rgba(255,58,72,.4) 0 7px, transparent 15px),
    radial-gradient(circle at 46% 4%, rgba(255,90,120,.45) 0 2px, transparent 5px),
    radial-gradient(circle at 63% 92%, rgba(255,58,72,.45) 0 4px, transparent 10px),
    radial-gradient(circle at 89% 78%, rgba(255,58,72,.6) 0 3px, transparent 8px),
    radial-gradient(circle at 37% 63%, rgba(255,90,120,.25) 0 2px, transparent 5px),
    radial-gradient(circle at 74% 57%, rgba(255,58,72,.3) 0 9px, transparent 18px); }
a { color: var(--blue-ink); text-underline-offset: 3px; }
h1, h2, h3 { line-height: 1.25; letter-spacing: -.01em; margin: 0; }
h2 { font-size: clamp(1.5rem, 3.2vw, 2.1rem); font-weight: 700; }
.wrap { max-width: 1160px; margin: 0 auto; padding: 0 22px; }
.muted { color: var(--muted); }
.sr { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); white-space: nowrap; }

/* glowing pill: the one loud button on the page */
.pill { display: inline-flex; align-items: center; justify-content: center; gap: 10px; min-height: 54px;
  padding: 14px 30px; border-radius: 999px; font: inherit; font-weight: 700; font-size: 1.05rem;
  color: #fff; text-decoration: none; border: 1px solid rgba(170,200,255,.85);
  background: linear-gradient(180deg, rgba(255,255,255,.22), rgba(255,255,255,0) 60%), linear-gradient(90deg, #2f6bff, #5a4dff);
  box-shadow: inset 0 1px 0 rgba(255,255,255,.55), 0 0 0 4px rgba(61,123,255,.14), 0 0 22px rgba(61,123,255,.55),
    0 10px 40px rgba(110,80,255,.35); text-shadow: 0 0 10px rgba(180,210,255,.6); transition: box-shadow .2s, transform .2s; }
.pill:hover { transform: translateY(-1px); box-shadow: inset 0 1px 0 rgba(255,255,255,.6), 0 0 0 5px rgba(61,123,255,.2),
  0 0 30px rgba(61,123,255,.7), 0 14px 54px rgba(110,80,255,.45); }
.pill.small { min-height: 40px; padding: 7px 18px; font-size: .95rem; }
.textlink { color: var(--ink); font-weight: 600; text-decoration: none; border-bottom: 2px solid rgba(255,43,214,.55);
  padding-bottom: 1px; }
.textlink:hover { color: var(--pink-ink); border-bottom-color: var(--pink); }
a:focus-visible, .pill:focus-visible { outline: 2px solid #3d6bff; outline-offset: 4px; }

/* top bar */
.bar { position: sticky; top: 0; z-index: 20; background: rgba(255,255,255,.74);
  -webkit-backdrop-filter: blur(14px); backdrop-filter: blur(14px); border-bottom: 1px solid rgba(40,20,70,.08); }
.bar nav { display: flex; align-items: center; justify-content: space-between; gap: 14px; min-height: 66px; flex-wrap: wrap; }
.mark { font-weight: 800; font-size: 1.3rem; letter-spacing: -.02em; color: var(--ink); text-decoration: none; }
.mark i { font-style: normal; color: var(--pink-ink); text-shadow: 0 0 14px rgba(255,43,214,.45); }
.bar .links { display: flex; align-items: center; gap: 2px; flex-wrap: wrap; }
.bar .links a:not(.pill) { color: var(--muted); text-decoration: none; padding: 6px 11px; border-radius: 8px; font-size: .96rem; }
.bar .links a:not(.pill):hover { color: var(--ink); }
.bar .links .pill { margin-left: 8px; }

/* hero */
.hero { display: grid; grid-template-columns: 1fr 1.08fr; gap: 30px; align-items: center; padding-top: 56px; padding-bottom: 72px; }
.kicker { display: inline-flex; align-items: center; gap: 10px; color: var(--muted); font-size: .95rem; margin: 0 0 18px; }
.kicker::before { content: ""; width: 26px; height: 2px; border-radius: 2px; background: var(--pink);
  box-shadow: 0 0 10px var(--pink); }
h1 { font-size: clamp(2.1rem, 5.2vw, 3.6rem); font-weight: 800; margin-bottom: 20px; }
h1 em { font-style: normal; color: var(--pink-ink); text-shadow: 0 0 22px rgba(255,43,214,.4), 0 0 48px rgba(255,43,214,.18); }
.lede { color: var(--muted); font-size: 1.12rem; max-width: 31em; margin: 0 0 30px; }
.cta { display: flex; align-items: center; gap: 22px; flex-wrap: wrap; }
.terms-line { margin: 22px 0 0; color: var(--faint); font-size: .93rem; }
.terms-line a { color: var(--muted); }

/* the phones */
.stage { position: relative; width: 36em; height: 37em; margin: 0 auto; font-size: clamp(10px, 1.22vw, 14.5px); }
.stage::before { content: ""; position: absolute; inset: 8% 4% 6% 6%; border-radius: 50%; z-index: 0; pointer-events: none;
  background: radial-gradient(closest-side, rgba(255,43,214,.4), rgba(140,70,255,.22) 55%, transparent);
  filter: blur(1.4em); }
.phone { position: absolute; width: 14em; height: 28.5em; border-radius: 2.3em; padding: 2px;
  background: linear-gradient(160deg, #ff4fd8 0%, #9b5cff 48%, #3d8bff 100%);
  box-shadow: 0 0 .9em rgba(255,43,214,.5), 0 0 2.6em rgba(110,80,255,.32), 0 2.2em 3.4em -.8em rgba(60,20,110,.35); }
.phone::after { content: ""; position: absolute; inset: 2px; border-radius: calc(2.3em - 2px); pointer-events: none;
  background: linear-gradient(125deg, rgba(255,255,255,.5) 0%, rgba(255,255,255,0) 34%); }
.screen { height: 100%; border-radius: calc(2.3em - 2px); overflow: hidden; background: #fff; display: flex; flex-direction: column; }
.notch { width: 4.6em; height: 1.05em; border-radius: 0 0 .8em .8em; background: #1a1424; margin: 0 auto; flex: none; }
.chat-head { display: flex; align-items: center; gap: .6em; padding: .7em 1em; font-size: .82em; font-weight: 700;
  border-bottom: 1px solid rgba(40,20,70,.08); flex: none; }
.chat-head small { display: block; font-weight: 400; color: #6f6882; font-size: .9em; line-height: 1.3; }
.ava { width: 2.2em; height: 2.2em; border-radius: 50%; flex: none; display: grid; place-items: center; font-weight: 800;
  font-size: .92em; color: #fff; }
.chat { padding: .9em .85em; display: flex; flex-direction: column; gap: .6em; font-size: .78em; line-height: 1.5; }
.bub { max-width: 88%; padding: .6em .8em; border-radius: 1.1em; }
.bub.me { align-self: flex-end; background: #06c755; color: #04210f; border-bottom-right-radius: .35em; font-weight: 600; }
.bub.bot { align-self: flex-start; background: #f1edf8; border-bottom-left-radius: .35em; }
.bub.bot b { display: block; font-size: .95em; margin-top: .45em; color: var(--ink); }
.bub.bot b:first-child { margin-top: 0; }
.ln { display: block; height: .42em; border-radius: .3em; background: rgba(40,20,70,.12); margin: .32em 0; }
.ln.s { width: 62%; } .ln.m { width: 80%; }
.time { align-self: center; font-size: .85em; color: #6f6882; }
.menu { padding: .8em .85em; display: flex; flex-direction: column; gap: .55em; font-size: .8em; }
.dish { display: flex; align-items: center; gap: .7em; padding: .55em; border-radius: .9em; background: #f6f3fb; }
.dish .pic { width: 3em; height: 3em; border-radius: .7em; flex: none;
  background: radial-gradient(circle at 35% 35%, #ffd38a, #e0742d 55%, #7a2d10); }
.dish .pic.b { background: radial-gradient(circle at 40% 40%, #ffe7b8, #c98a3a 50%, #5e3510); }
.dish .pic.c { background: radial-gradient(circle at 40% 35%, #d6f5c8, #5aa36b 55%, #1f4a2b); }
.dish span { flex: 1; line-height: 1.35; } .dish em { font-style: normal; color: var(--pink-ink); font-weight: 700; }
.add { width: 1.7em; height: 1.7em; border-radius: 50%; background: #06c755; color: #04210f; display: grid; place-items: center; font-weight: 800; }
.cartbar { margin: auto .85em .9em; padding: .75em 1em; border-radius: 1.2em; background: #06c755; color: #04210f;
  font-size: .8em; font-weight: 700; display: flex; justify-content: space-between; }
.paycard { position: absolute; width: 15.5em; padding: 1.1em 1.2em; border-radius: 1.3em; font-size: 1em;
  background: rgba(255,255,255,.9); -webkit-backdrop-filter: blur(10px); backdrop-filter: blur(10px);
  border: 1px solid rgba(61,123,255,.6);
  box-shadow: 0 0 .9em rgba(61,139,255,.45), 0 0 2.6em rgba(61,139,255,.25), 0 1.8em 3em -.8em rgba(30,40,110,.35); }
.paycard .row { display: flex; justify-content: space-between; gap: 1em; font-size: .8em; color: #5d566d; padding: .25em 0; }
.paycard .sum { font-size: 1.05em; color: var(--ink); font-weight: 800; border-top: 1px dashed rgba(40,20,70,.18); margin-top: .35em; padding-top: .55em; }
.paycard .qr { margin-top: .7em; display: flex; align-items: center; gap: .8em; font-size: .74em; color: #6f6882; line-height: 1.4; }
.paycard .qr svg { width: 3.6em; height: 3.6em; flex: none; border-radius: .35em; box-shadow: 0 0 0 1px rgba(40,20,70,.12); }
.p1 { left: 10.8em; top: .6em; transform: rotate(-5deg); z-index: 3; }
.p2 { left: 1.6em; top: 5.2em; transform: rotate(-14deg); z-index: 2; }
.p3 { left: 20.6em; top: 4.2em; transform: rotate(11deg); z-index: 2; }
.p4 { left: 4.6em; top: 25.6em; transform: rotate(-4deg); z-index: 4; }
.zaps { position: absolute; inset: -2em; width: calc(100% + 4em); height: calc(100% + 4em); z-index: 5; pointer-events: none; overflow: visible; }
.zaps path { fill: none; stroke-linecap: round; stroke-linejoin: round; }
.zaps .core { stroke: #e0159f; stroke-width: 1.2; }
.zaps .halo { stroke: #ff5fdc; stroke-width: 4; opacity: .45; filter: url(#glow); }
.zaps g { animation: flick 4.2s steps(1, end) infinite; }
.zaps g:nth-of-type(2) { animation-duration: 3.1s; animation-delay: -1.3s; }
.zaps g:nth-of-type(3) { animation-duration: 5.3s; animation-delay: -2.2s; }
.zaps g:nth-of-type(4) { animation-duration: 3.7s; animation-delay: -.6s; }
.zaps g:nth-of-type(5) { animation-duration: 4.7s; animation-delay: -3.1s; }
.zaps g:nth-of-type(6) { animation-duration: 3.4s; animation-delay: -1.9s; }
@keyframes flick { 0%, 100% { opacity: .95; } 7% { opacity: .25; } 9% { opacity: 1; } 46% { opacity: .7; } 48% { opacity: .1; }
  51% { opacity: .9; } 78% { opacity: .55; } }
.zaps .ember { fill: #ff3bd4; filter: url(#glow); }

/* products */
.sec { padding-top: 56px; padding-bottom: 56px; }
.sec-head { display: flex; justify-content: space-between; align-items: end; gap: 20px; margin-bottom: 26px; flex-wrap: wrap; }
.sec-head h2::after { content: ""; display: block; width: 54px; height: 3px; border-radius: 3px; margin-top: 14px;
  background: linear-gradient(90deg, var(--pink), #7a5cff); box-shadow: 0 0 14px rgba(255,43,214,.5); }
.sec-head p { margin: 0; color: var(--muted); max-width: 30em; }
.prods { display: grid; gap: 18px; }
.prod { position: relative; display: grid; grid-template-columns: 1.15fr 1fr .95fr; gap: 28px; padding: 28px 30px;
  border-radius: 22px; background: rgba(255,255,255,.86); border: 1px solid rgba(40,20,70,.08);
  box-shadow: 0 1px 2px rgba(40,20,70,.05), 0 18px 40px -24px rgba(60,20,110,.3); }
.prod::before { content: ""; position: absolute; left: 30px; right: 30px; top: -1px; height: 2px; border-radius: 2px;
  background: linear-gradient(90deg, transparent, var(--c), transparent); box-shadow: 0 0 16px var(--c); }
.prod .for { color: var(--c-ink); font-size: .92rem; font-weight: 600; margin: 0 0 6px; }
.prod h3 { font-size: 1.5rem; font-weight: 800; margin-bottom: 8px; }
.prod p { margin: 0; color: var(--muted); }
.prod ul { list-style: none; margin: 0; padding: 0; }
.prod li { position: relative; padding: 7px 0 7px 18px; border-top: 1px solid rgba(40,20,70,.07); }
.prod li:first-child { border-top: 0; }
.prod li::before { content: ""; position: absolute; left: 0; top: 18px; width: 7px; height: 7px; border-radius: 50%;
  background: var(--c); box-shadow: 0 0 8px var(--c); }
.prod dl { margin: 0 0 16px; display: grid; grid-template-columns: auto 1fr; gap: 6px 14px; font-size: .96rem; }
.prod dt { color: var(--faint); } .prod dd { margin: 0; font-weight: 600; }
.prod .go { display: flex; gap: 18px; flex-wrap: wrap; }

/* the paid service: everything the payment provider looks for, in one place */
.offer { display: grid; grid-template-columns: 1fr 1fr; gap: 20px; }
.panel { border-radius: 22px; padding: 30px; background: rgba(255,255,255,.86); border: 1px solid rgba(40,20,70,.08);
  box-shadow: 0 1px 2px rgba(40,20,70,.05), 0 18px 40px -24px rgba(60,20,110,.3); }
.panel.lit { border-color: rgba(61,123,255,.5); box-shadow: 0 0 0 1px rgba(61,139,255,.12), 0 0 40px -6px rgba(61,139,255,.4); }
.price { font-size: clamp(3rem, 7vw, 4.4rem); font-weight: 800; line-height: 1; margin: 10px 0 4px; letter-spacing: -.03em;
  font-variant-numeric: tabular-nums; text-shadow: 0 0 26px rgba(61,139,255,.3); }
.price small { font-size: 1.05rem; font-weight: 500; color: var(--muted); margin-left: 8px; letter-spacing: 0; }
.ticks { list-style: none; margin: 18px 0 26px; padding: 0; }
.ticks li { padding: 8px 0 8px 26px; position: relative; border-top: 1px solid rgba(40,20,70,.07); }
.ticks li::before { content: ""; position: absolute; left: 2px; top: 15px; width: 10px; height: 5px;
  border-left: 2px solid var(--blue-ink); border-bottom: 2px solid var(--blue-ink); transform: rotate(-45deg); }
.panel h3 { font-size: 1.2rem; }
.table-wrap { margin-top: 20px; overflow-x: auto; }
table.detail { width: 100%; border-collapse: collapse; }
table.detail th, table.detail td { text-align: left; vertical-align: top; padding: 13px 12px; border-bottom: 1px solid rgba(40,20,70,.08); }
table.detail tr:last-child th, table.detail tr:last-child td { border-bottom: 0; }
table.detail th { width: 28%; color: var(--muted); font-weight: 500; white-space: nowrap; }
.fine { margin: 16px 0 0; color: var(--faint); font-size: .93rem; }

/* behind the lab + contact */
.lab { display: grid; grid-template-columns: 1.3fr 1fr; gap: 20px; align-items: start; }
.lab p { margin: 12px 0 0; color: var(--muted); max-width: 36em; }
.contact ul { list-style: none; padding: 0; margin: 12px 0 0; display: grid; gap: 6px; }

footer { margin-top: 30px; border-top: 1px solid rgba(40,20,70,.08); background: rgba(243,238,250,.8); color: var(--muted);
  padding: 30px 0 46px; font-size: .95rem; }
footer .links { display: flex; flex-wrap: wrap; gap: 6px 18px; margin-bottom: 14px; }
footer .links a { color: var(--ink); text-decoration: none; }
footer .links a:hover { color: var(--pink-ink); }
footer p { margin: 0; }

@media (max-width: 940px) {
  .hero { grid-template-columns: 1fr; padding-top: 34px; gap: 18px; }
  .stage { font-size: min(14px, 2.45vw); }
  .prod { grid-template-columns: 1fr; gap: 16px; }
  .offer, .lab { grid-template-columns: 1fr; }
}
@media (max-width: 560px) {
  body { font-size: 16px; }
  .bar .links a:not(.pill) { display: none; }
  .cta .pill { width: 100%; }
  .panel, .prod { padding: 22px 20px; }
  table.detail th, table.detail td { display: block; width: auto; padding: 3px 0; border: 0; }
  table.detail tr { display: block; padding: 12px 0; border-bottom: 1px solid rgba(40,20,70,.08); }
}
@media (prefers-reduced-motion: reduce) {
  html { scroll-behavior: auto; } .zaps g { animation: none; opacity: .85; } .pill { transition: none; }
}
"""

# Hand-drawn lightning around the front phone. Coordinates are in the stage's own units (360 x 370).
ZAPS = """<svg class="zaps" viewBox="-20 -20 400 410" aria-hidden="true">
<defs><filter id="glow" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="2.6"/></filter></defs>
<g><path class="halo" d="M96 92 l14 9 -6 7 17 6 -4 9 19 3"/><path class="core" d="M96 92 l14 9 -6 7 17 6 -4 9 19 3"/><path class="halo" d="M110 101 l-9 15 8 2 -6 12"/><path class="core" d="M110 101 l-9 15 8 2 -6 12"/></g>
<g><path class="halo" d="M262 36 l-10 12 9 3 -13 11 7 4 -12 14"/><path class="core" d="M262 36 l-10 12 9 3 -13 11 7 4 -12 14"/><path class="halo" d="M256 51 l12 6 -3 8 11 3"/><path class="core" d="M256 51 l12 6 -3 8 11 3"/><path class="halo" d="M262 36 l9 -10 -6 -4 12 -9 -3 -6"/><path class="core" d="M262 36 l9 -10 -6 -4 12 -9 -3 -6"/></g>
<g><path class="halo" d="M300 262 l-14 6 5 7 -16 5 6 8 -15 4"/><path class="core" d="M300 262 l-14 6 5 7 -16 5 6 8 -15 4"/><path class="halo" d="M286 268 l4 12 -8 3"/><path class="core" d="M286 268 l4 12 -8 3"/><path class="halo" d="M300 262 l18 -9 -4 -7 17 -4 -2 -9 14 -6 -3 -8"/><path class="core" d="M300 262 l18 -9 -4 -7 17 -4 -2 -9 14 -6 -3 -8"/></g>
<g><path class="halo" d="M40 262 l12 -4 -2 9 13 -3 -3 8 12 -2"/><path class="core" d="M40 262 l12 -4 -2 9 13 -3 -3 8 12 -2"/><path class="halo" d="M40 262 l-14 -10 6 -5 -12 -9 7 -3 -9 -11"/><path class="core" d="M40 262 l-14 -10 6 -5 -12 -9 7 -3 -9 -11"/><path class="halo" d="M27 250 l-11 6 2 -8"/><path class="core" d="M27 250 l-11 6 2 -8"/></g>
<g><path class="halo" d="M352 150 l-12 10 8 4 -14 8 9 5 -11 9"/><path class="core" d="M352 150 l-12 10 8 4 -14 8 9 5 -11 9"/><path class="halo" d="M344 162 l14 4 -2 7"/><path class="core" d="M344 162 l14 4 -2 7"/></g>
<g><path class="halo" d="M18 150 l13 9 -9 4 12 8 -8 5 11 10"/><path class="core" d="M18 150 l13 9 -9 4 12 8 -8 5 11 10"/><path class="halo" d="M31 159 l-13 5 3 6"/><path class="core" d="M31 159 l-13 5 3 6"/></g>
<g><circle class="ember" cx="36" cy="264" r="1.6"/><circle class="ember" cx="304" cy="259" r="2.0"/><circle class="ember" cx="266" cy="32" r="2.4"/><circle class="ember" cx="92" cy="89" r="1.6"/><circle class="ember" cx="352" cy="148" r="2.0"/><circle class="ember" cx="18" cy="150" r="2.4"/><circle class="ember" cx="140" cy="372" r="1.6"/><circle class="ember" cx="214" cy="-4" r="2.0"/><circle class="ember" cx="330" cy="330" r="2.4"/></g>
</svg>"""


QR_MARK = ('<svg viewBox="-2 -2 25 25" aria-hidden="true"><rect x="-2" y="-2" width="25" height="25" fill="#fff"/>'
           '<path fill="#1a1424" d="M0 0h1v1h-1zM0 1h1v1h-1zM0 2h1v1h-1zM0 3h1v1h-1zM0 4h1v1h-1zM0 5h1v1h-1zM0 6h1v1h-1zM0 8h1v1h-1zM0 9h1v1h-1zM0 11h1v1h-1zM0 14h1v1h-1zM0 15h1v1h-1zM0 16h1v1h-1zM0 17h1v1h-1zM0 18h1v1h-1zM0 19h1v1h-1zM0 20h1v1h-1zM1 0h1v1h-1zM1 6h1v1h-1zM1 8h1v1h-1zM1 9h1v1h-1zM1 11h1v1h-1zM1 12h1v1h-1zM1 14h1v1h-1zM1 20h1v1h-1zM2 0h1v1h-1zM2 2h1v1h-1zM2 3h1v1h-1zM2 4h1v1h-1zM2 6h1v1h-1zM2 8h1v1h-1zM2 9h1v1h-1zM2 10h1v1h-1zM2 12h1v1h-1zM2 14h1v1h-1zM2 16h1v1h-1zM2 17h1v1h-1zM2 18h1v1h-1zM2 20h1v1h-1zM3 0h1v1h-1zM3 2h1v1h-1zM3 3h1v1h-1zM3 4h1v1h-1zM3 6h1v1h-1zM3 8h1v1h-1zM3 12h1v1h-1zM3 14h1v1h-1zM3 16h1v1h-1zM3 17h1v1h-1zM3 18h1v1h-1zM3 20h1v1h-1zM4 0h1v1h-1zM4 2h1v1h-1zM4 3h1v1h-1zM4 4h1v1h-1zM4 6h1v1h-1zM4 9h1v1h-1zM4 11h1v1h-1zM4 12h1v1h-1zM4 14h1v1h-1zM4 16h1v1h-1zM4 17h1v1h-1zM4 18h1v1h-1zM4 20h1v1h-1zM5 0h1v1h-1zM5 6h1v1h-1zM5 8h1v1h-1zM5 9h1v1h-1zM5 11h1v1h-1zM5 14h1v1h-1zM5 20h1v1h-1zM6 0h1v1h-1zM6 1h1v1h-1zM6 2h1v1h-1zM6 3h1v1h-1zM6 4h1v1h-1zM6 5h1v1h-1zM6 6h1v1h-1zM6 9h1v1h-1zM6 11h1v1h-1zM6 12h1v1h-1zM6 14h1v1h-1zM6 15h1v1h-1zM6 16h1v1h-1zM6 17h1v1h-1zM6 18h1v1h-1zM6 19h1v1h-1zM6 20h1v1h-1zM7 8h1v1h-1zM7 10h1v1h-1zM7 11h1v1h-1zM8 1h1v1h-1zM8 4h1v1h-1zM8 9h1v1h-1zM8 11h1v1h-1zM8 12h1v1h-1zM8 14h1v1h-1zM8 16h1v1h-1zM9 0h1v1h-1zM9 9h1v1h-1zM9 14h1v1h-1zM9 15h1v1h-1zM9 17h1v1h-1zM9 19h1v1h-1zM9 20h1v1h-1zM10 0h1v1h-1zM10 2h1v1h-1zM10 3h1v1h-1zM10 4h1v1h-1zM10 6h1v1h-1zM10 7h1v1h-1zM10 12h1v1h-1zM10 13h1v1h-1zM10 14h1v1h-1zM10 17h1v1h-1zM10 18h1v1h-1zM10 19h1v1h-1zM10 20h1v1h-1zM11 2h1v1h-1zM11 3h1v1h-1zM11 4h1v1h-1zM11 5h1v1h-1zM11 12h1v1h-1zM11 17h1v1h-1zM11 18h1v1h-1zM11 19h1v1h-1zM12 0h1v1h-1zM12 1h1v1h-1zM12 2h1v1h-1zM12 3h1v1h-1zM12 4h1v1h-1zM12 5h1v1h-1zM12 6h1v1h-1zM12 7h1v1h-1zM12 8h1v1h-1zM12 9h1v1h-1zM12 10h1v1h-1zM12 13h1v1h-1zM12 14h1v1h-1zM12 15h1v1h-1zM12 16h1v1h-1zM12 17h1v1h-1zM13 9h1v1h-1zM13 10h1v1h-1zM13 11h1v1h-1zM13 12h1v1h-1zM13 14h1v1h-1zM13 15h1v1h-1zM13 18h1v1h-1zM13 20h1v1h-1zM14 0h1v1h-1zM14 1h1v1h-1zM14 2h1v1h-1zM14 3h1v1h-1zM14 4h1v1h-1zM14 5h1v1h-1zM14 6h1v1h-1zM14 12h1v1h-1zM14 13h1v1h-1zM14 14h1v1h-1zM14 18h1v1h-1zM14 19h1v1h-1zM15 0h1v1h-1zM15 6h1v1h-1zM15 13h1v1h-1zM15 15h1v1h-1zM15 16h1v1h-1zM15 17h1v1h-1zM15 18h1v1h-1zM15 19h1v1h-1zM16 0h1v1h-1zM16 2h1v1h-1zM16 3h1v1h-1zM16 4h1v1h-1zM16 6h1v1h-1zM16 9h1v1h-1zM16 13h1v1h-1zM16 14h1v1h-1zM16 15h1v1h-1zM16 16h1v1h-1zM16 17h1v1h-1zM17 0h1v1h-1zM17 2h1v1h-1zM17 3h1v1h-1zM17 4h1v1h-1zM17 6h1v1h-1zM17 11h1v1h-1zM17 17h1v1h-1zM17 19h1v1h-1zM18 0h1v1h-1zM18 2h1v1h-1zM18 3h1v1h-1zM18 4h1v1h-1zM18 6h1v1h-1zM18 9h1v1h-1zM18 10h1v1h-1zM18 13h1v1h-1zM18 14h1v1h-1zM18 15h1v1h-1zM18 18h1v1h-1zM19 0h1v1h-1zM19 6h1v1h-1zM19 9h1v1h-1zM19 11h1v1h-1zM19 12h1v1h-1zM19 17h1v1h-1zM19 20h1v1h-1zM20 0h1v1h-1zM20 1h1v1h-1zM20 2h1v1h-1zM20 3h1v1h-1zM20 4h1v1h-1zM20 5h1v1h-1zM20 6h1v1h-1zM20 8h1v1h-1zM20 9h1v1h-1zM20 10h1v1h-1zM20 12h1v1h-1zM20 13h1v1h-1zM20 14h1v1h-1zM20 16h1v1h-1zM20 20h1v1h-1z"/></svg>')


def _lines(n: int) -> str:
    widths = ("", "m", "s")
    return "".join(f'<i class="ln {widths[i % 3]}"></i>' for i in range(n))


def _stage(s: Settings) -> str:
    seller, estate = get_niche("seller"), get_niche("realestate")
    cap = "".join(f"<b>{escape(_plain(d))}</b>{_lines(2)}" for d in seller.deliverables[:3])
    est = "".join(f"<b>{escape(_plain(d))}</b>{_lines(1)}" for d in estate.deliverables[:3])
    return f"""<figure class="stage" aria-label="ตัวอย่างหน้าจอ: แชตแคปชันขายดี AI แชตประกาศอสังหา AI หน้าสั่งอาหารครัวอร่อยสั่งง่าย และตะกร้าสมาชิก {s.monthly_price_thb:,} บาท">
<div aria-hidden="true">
  <div class="phone p2"><div class="screen"><div class="notch"></div>
    <div class="chat-head"><span class="ava" style="background:#7aa2ff">อ</span><span>{escape(estate.brand)}<small>ตัวอย่างการใช้งาน</small></span></div>
    <div class="chat"><span class="bub me">{escape(estate.example)}</span><span class="bub bot">{est}</span></div>
  </div></div>
  <div class="phone p3"><div class="screen"><div class="notch"></div>
    <div class="chat-head"><span class="ava" style="background:#ffb36b">ค</span><span>ครัวอร่อยสั่งง่าย<small>ร้านตัวอย่าง</small></span></div>
    <div class="menu">
      <div class="dish"><i class="pic"></i><span>ก๋วยเตี๋ยวเรือหมู<br><em>45 บาท</em></span><b class="add">+</b></div>
      <div class="dish"><i class="pic b"></i><span>ข้าวมันไก่ทอด<br><em>55 บาท</em></span><b class="add">+</b></div>
      <div class="dish"><i class="pic c"></i><span>ชาเขียวมัทฉะ<br><em>45 บาท</em></span><b class="add">+</b></div>
    </div>
    <div class="cartbar"><span>ตะกร้า 2 รายการ</span><span>100 บาท</span></div>
  </div></div>
  <div class="phone p1"><div class="screen"><div class="notch"></div>
    <div class="chat-head"><span class="ava" style="background:#06c755">แ</span><span>{escape(seller.brand)}<small>LINE {escape(s.line_bot_id)}</small></span></div>
    <div class="chat"><span class="time">ตัวอย่างการใช้งาน</span>
      <span class="bub me">{escape(seller.example)}</span><span class="bub bot">{cap}</span></div>
  </div></div>
  <div class="paycard p4">
    <div class="row"><span>สมาชิก 30 วัน</span><span>{s.monthly_price_thb:,} บาท</span></div>
    <div class="row"><span>ตัดเงินอัตโนมัติ</span><span>ไม่มี</span></div>
    <div class="row sum"><span>ยอดชำระ</span><span>{s.monthly_price_thb:,} บาท</span></div>
    <div class="qr">{QR_MARK}<span>สแกนจ่ายด้วย QR PromptPay<br>ผ่าน Omise บนเว็บนี้</span></div>
  </div>
  {ZAPS}
</div></figure>"""


def _products(s: Settings) -> str:
    seller, estate = get_niche("seller"), get_niche("realestate")
    line = _add_friend_url(s.line_bot_id)

    def gets(n) -> str:
        return "".join(f"<li>{escape(_plain(d))}</li>" for d in n.deliverables)

    return f"""
<article class="prod" style="--c:#ff3bd4;--c-ink:#c4128c">
  <div><p class="for">สำหรับแม่ค้าออนไลน์ Shopee, Lazada, TikTok Shop</p><h3>{escape(seller.brand)}</h3>
    <p>ส่งรูปสินค้าหรือพิมพ์รายละเอียดในแชต LINE แล้วได้ข้อความขายพร้อมโพสต์กลับมาในไม่ถึง 1 นาที</p></div>
  <ul>{gets(seller)}</ul>
  <div><dl><dt>ใช้ผ่าน</dt><dd>LINE {escape(s.line_bot_id)}</dd><dt>ทดลองใช้</dt><dd>ฟรี {s.trial_days} วัน</dd>
    <dt>สมาชิก</dt><dd>{s.monthly_price_thb:,} บาท / 30 วัน</dd></dl>
    <div class="go"><a class="textlink" href="/caption">ดูรายละเอียด</a><a class="textlink" href="{line}">เพิ่มเพื่อน LINE</a></div></div>
</article>
<article class="prod" style="--c:#4d7dff;--c-ink:#2f5fe0">
  <div><p class="for">สำหรับนายหน้าและเจ้าของทรัพย์</p><h3>{escape(estate.brand)}</h3>
    <p>ส่งรูปห้องหรือข้อมูลทรัพย์ แล้วได้ประกาศขายหรือให้เช่าครบ 3 ภาษา ไทย อังกฤษ และจีน</p></div>
  <ul>{gets(estate)}</ul>
  <div><dl><dt>ใช้ผ่าน</dt><dd>LINE</dd><dt>ราคาและทดลองใช้</dt><dd>ดูที่หน้าบริการ</dd></dl>
    <div class="go"><a class="textlink" href="{BAAN_URL}">ไปที่ baan.nutlab.in.th</a></div></div>
</article>
<article class="prod" style="--c:#ff9a3d;--c-ink:#b2560c">
  <div><p class="for">สำหรับร้านอาหาร</p><h3>ครัวอร่อยสั่งง่าย</h3>
    <p>ลูกค้าสั่งอาหารในแชต LINE ของร้าน จ่ายพร้อมเพย์หรือเงินสด ร้านรับออเดอร์และเปลี่ยนสถานะจากหน้าหลังร้าน</p></div>
  <ul><li>เมนู ตะกร้า และติดตามออเดอร์ใน LINE</li><li>แจ้งสถานะให้ลูกค้าทุกขั้น</li>
    <li>หน้าหลังร้านมีเสียงเตือนออเดอร์ใหม่</li><li>ไม่หักค่า GP</li></ul>
  <div><dl><dt>ใช้ผ่าน</dt><dd>LINE {FOOD_LINE_ID}</dd><dt>ทดลองใช้</dt><dd>ฟรี 1 เดือน นับจากออเดอร์แรก</dd>
    <dt>ค่าบริการ</dt><dd>299 บาท / เดือน ต่อร้าน</dd></dl>
    <div class="go"><a class="textlink" href="{_add_friend_url(FOOD_LINE_ID)}">เพิ่มเพื่อน LINE</a></div></div>
</article>"""


def page(s: Settings) -> str:
    seller = get_niche("seller")
    line = _add_friend_url(s.line_bot_id)
    contact = " · ".join(_contact_items(s))
    contact_list = "".join(f"<li>{c}</li>" for c in _contact_items(s)) or f'<li>LINE: <a href="{line}">{escape(s.line_bot_id)}</a></li>'
    ai = " และ ".join(escape(x) for x in _ai_processors(s))
    who = (f"Nutlab ดำเนินการโดย {escape(s.owner_name)} ผู้เขียนและดูแลระบบทั้งหมดเอง" if s.owner_name
           else "Nutlab เขียนและดูแลระบบทั้งหมดเอง")
    return f"""<!doctype html>
<html lang="th"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Nutlab | ผู้ช่วยขายของในแชต LINE</title>
<meta name="description" content="Nutlab ทำบอทและระบบเล็ก ๆ ที่ทำงานในแชต LINE: {escape(seller.brand)} ประกาศอสังหา AI และครัวอร่อยสั่งง่าย">
<meta name="theme-color" content="#fbf9fe">
<style>
:root {{ --ink: #1a1424; --muted: #564f66; --faint: #6b647b; --pink: #ff2bd6; --pink-ink: #c4128c; --blue-ink: #2f5fe0;
  --sans: "IBM Plex Sans Thai", "Noto Sans Thai", "Thonburi", "Leelawadee UI", "Sarabun", system-ui, sans-serif; }}
{STYLE}</style></head>
<body>
<header class="bar"><div class="wrap"><nav>
  <a class="mark" href="/">Nut<i>lab</i></a>
  <span class="links"><a href="#products">ผลงาน</a><a href="#service">ราคาและรายละเอียด</a><a href="/refund">การคืนเงิน</a><a href="#contact">ติดต่อ</a>
    <a class="pill small" href="/checkout">สมัครสมาชิก</a></span>
</nav></div></header>

<main>
<section class="wrap hero">
  <div>
    <p class="kicker">Nutlab · เครื่องมือขายของที่อยู่ในแชต LINE</p>
    <h1>ผู้ช่วยขายของ<br>ที่อยู่ใน<em>แชต LINE</em><br>ของคุณ</h1>
    <p class="lede">Nutlab ทำบอทและระบบเล็ก ๆ ให้แม่ค้าออนไลน์ นายหน้าอสังหา และร้านอาหาร
      ส่งข้อความเดียวในแชต แล้วได้งานกลับมาพร้อมใช้</p>
    <div class="cta">
      <a class="pill" href="{line}">ลองแคปชันขายดี AI ฟรี {s.trial_days} วัน</a>
      <a class="textlink" href="/checkout">สมัครสมาชิก {s.monthly_price_thb:,} บาท / 30 วัน</a>
    </div>
    <p class="terms-line">ไม่ตัดเงินอัตโนมัติ · จ่ายด้วย QR PromptPay · <a href="/refund">นโยบายยกเลิกและคืนเงิน</a></p>
  </div>
  {_stage(s)}
</section>

<section class="wrap sec" id="products">
  <div class="sec-head"><h2>ที่ Nutlab ทำอยู่ตอนนี้</h2><p>ทั้งสามตัวทำงานผ่าน LINE ที่ลูกค้าใช้อยู่แล้ว และเริ่มจากทดลองใช้ฟรีได้ทุกตัว</p></div>
  <div class="prods">{_products(s)}</div>
</section>

<section class="wrap sec" id="service">
  <div class="sec-head"><h2>สมัครสมาชิก {escape(seller.brand)}</h2><p>บริการที่ชำระเงินบนเว็บนี้ได้ รายละเอียดทั้งหมดอยู่ในส่วนนี้</p></div>
  <div class="offer">
    <div class="panel lit">
      <span class="muted">สมาชิก 30 วัน</span>
      <div class="price">{s.monthly_price_thb:,}<small>บาท / 30 วัน</small></div>
      <ul class="ticks">
        <li>ใช้ได้สูงสุดวันละ {DAILY_LIMIT['paid']} ครั้ง</li>
        <li>ทดลองใช้ฟรี {s.trial_days} วันก่อน (วันละ {DAILY_LIMIT['trial']} ครั้ง) ไม่ต้องใช้บัตร</li>
        <li>จ่ายบนเว็บนี้ด้วย QR PromptPay ผ่าน Omise หรือพิมพ์ "สมัคร" ใน LINE</li>
        <li>ไม่ต่ออายุและไม่ตัดเงินอัตโนมัติ</li>
      </ul>
      <div class="cta"><a class="pill" href="/checkout">ไปที่ตะกร้า ชำระเงินบนเว็บ</a><a class="textlink" href="/caption">หน้าบริการเต็ม</a></div>
    </div>
    <div class="panel">
      <h3>ยกเลิกและคืนเงิน</h3>
      <ul class="ticks">
        <li>ยกเลิกได้ทุกเมื่อ เพียงไม่ชำระรอบถัดไป ไม่มีค่าธรรมเนียมยกเลิก</li>
        <li>บริการใช้งานไม่ได้ตามที่ระบุ แจ้งภายใน 7 วันหลังชำระเงิน หากแก้ไขไม่ได้ภายใน 48 ชั่วโมง คืนเงินเต็มจำนวน</li>
        <li>ชำระเงินแล้วแต่ไม่ได้รับสิทธิ์ เปิดสิทธิ์ให้ภายใน 24 ชั่วโมง หากทำไม่ได้ คืนเงินเต็มจำนวน</li>
      </ul>
      <a class="textlink" href="/refund">อ่านนโยบายยกเลิกและคืนเงินฉบับเต็ม</a>
    </div>
  </div>
  <div class="panel table-wrap">{service_table(s)}</div>
  <p class="fine">การชำระเงินบนเว็บนี้ใช้กับสมาชิก {escape(seller.brand)} เท่านั้น บริการอื่นของ Nutlab แจ้งราคาและวิธีชำระในหน้าของบริการนั้น
    เนื้อหาที่ได้จาก AI อาจมีข้อผิดพลาด กรุณาตรวจทานก่อนเผยแพร่ทุกครั้ง</p>
</section>

<section class="wrap sec" id="contact">
  <div class="lab">
    <div class="panel"><h2>เบื้องหลัง Nutlab</h2>
      <p>{who} ตั้งแต่บอท LINE หน้าเว็บ ไปจนถึงหน้ารับชำระเงิน
        {escape(seller.brand)} ใช้ AI ของ {ai} ผ่านบัญชีของ Nutlab เอง ข้อความและรูปที่คุณส่งให้บอทไม่ถูกบันทึกเก็บไว้ในระบบของเรา
        อ่านรายละเอียดได้ใน<a href="/privacy">นโยบายความเป็นส่วนตัว</a></p></div>
    <div class="panel contact"><h3>ติดต่อเรา</h3><ul>{contact_list}</ul></div>
  </div>
</section>
</main>

<footer><div class="wrap">
  <div class="links"><a href="/">หน้าแรก</a><a href="/caption">{escape(seller.brand)}</a><a href="#service">รายละเอียดบริการ</a><a href="/checkout">สมัครสมาชิก</a><a href="/terms">ข้อกำหนดการใช้บริการ</a><a href="/privacy">นโยบายความเป็นส่วนตัว</a><a href="/refund">นโยบายยกเลิกและคืนเงิน</a></div>
  <p>ให้บริการโดย {escape(_provider(s))}{' · ติดต่อ ' + contact if contact else ''}</p>
</div></footer>
</body></html>"""
