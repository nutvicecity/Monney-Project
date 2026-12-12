"""The sales agent's own page (/partner): password in, their numbers out. No customer names or LINE ids are ever shown."""

from html import escape

from .config import Settings

PAGE = """<!doctype html><html lang="th"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex"><title>หน้าตัวแทน · __BRAND__</title>
<style>
*{box-sizing:border-box;margin:0}body{font-family:'Noto Sans Thai',system-ui,sans-serif;background:#F4F8F5;color:#1c2a22;padding:18px 14px 40px}
.w{max-width:620px;margin:0 auto}h1{font-size:22px;color:#16794A}h2{font-size:16px;margin:22px 0 8px}
.card{background:#fff;border:1px solid #dfeae3;border-radius:18px;padding:16px;margin-top:12px;box-shadow:0 6px 18px rgba(30,90,60,.07)}
.g{display:grid;grid-template-columns:1fr 1fr;gap:10px}.s{background:#fff;border:1px solid #dfeae3;border-radius:16px;padding:14px}.s b{display:block;font-size:26px;color:#16794A}.s span{font-size:13px;color:#5b6f63}
.big{background:linear-gradient(180deg,#2EA05A,#16794A);color:#fff;border:0}.big b,.big span{color:#fff}
input{width:100%;font:inherit;padding:12px 14px;border:1px solid #cfe0d5;border-radius:12px;margin:8px 0}button{font:inherit;font-weight:700;color:#fff;background:#16794A;border:0;border-radius:12px;padding:12px 18px;cursor:pointer}
button.g2{background:#fff;color:#16794A;border:1px solid #16794A}.m{color:#5b6f63;font-size:14px;line-height:1.6}.err{color:#C81E1E;font-size:14px}
table{width:100%;border-collapse:collapse;font-size:14px}td,th{padding:8px 4px;border-bottom:1px solid #e6efe9;text-align:left}th{color:#5b6f63;font-weight:600}td.r,th.r{text-align:right}
.b{display:inline-block;padding:2px 9px;border-radius:12px;font-size:12px;background:#e6f5ec;color:#16794A}.b.t{background:#FFF3D6;color:#8a6a10}.b.e{background:#eee;color:#777}
pre{white-space:pre-wrap;background:#f1f6f3;border-radius:12px;padding:12px;font:inherit;font-size:14px;line-height:1.6}
</style></head><body><div class="w" id="app">
<h1>หน้าตัวแทน</h1><p class="m">__BRAND__ · ใส่รหัสผ่านที่ผู้ดูแลส่งให้</p>
<div class="card"><input id="pw" type="password" placeholder="รหัสผ่านตัวแทน" autocomplete="current-password"><div class="err" id="err"></div><button onclick="go()">เข้าดูยอด</button></div></div>
<script>
const SHARE=__SHARE__;const $=id=>document.getElementById(id);let pw=sessionStorage.pt||'';
const esc=s=>String(s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));const f=n=>'฿'+Number(n).toLocaleString('th-TH');
async function go(){pw=($('pw')?$('pw').value:pw).trim();try{const r=await fetch('/api/partner/summary',{method:'POST',headers:{Authorization:'Bearer '+pw}});
 if(!r.ok)throw new Error(r.status==429?'ลองผิดหลายครั้ง รอสักพักแล้วลองใหม่':'รหัสผ่านไม่ถูกต้อง');sessionStorage.pt=pw;show(await r.json())}catch(e){sessionStorage.removeItem('pt');if($('err'))$('err').textContent=e.message}}
const st={paid:['จ่ายอยู่',''],trial:['ทดลองใช้','t'],expired:['หมดอายุ','e']};
function show(d){const t=d.totals,fixed=d.rate!==null;
$('app').innerHTML=`<h1>หน้าตัวแทน · ${esc(d.name)}</h1><p class="m">โค้ดของคุณ <b>${esc(d.code)}</b> ${fixed?`· ได้ ${f(d.rate)} ต่อคนต่อเดือนที่จ่ายจริง`:`· ได้ ${d.pct}% ของยอด`}</p>
<div class="g" style="margin-top:12px">${fixed?`<div class="s big"><b>${f(t.owed)}</b><span>ยอดค้างโอน</span></div><div class="s"><b>${f(t.paid_thb)}</b><span>โอนให้แล้ว</span></div>`:`<div class="s big"><b>${f(t.commission)}</b><span>ได้เดือนนี้</span></div><div class="s"><b>${t.paying}</b><span>จ่ายอยู่ตอนนี้</span></div>`}
<div class="s"><b>${t.signups}</b><span>คนในสายของคุณ</span></div><div class="s"><b>${t.paying}</b><span>กำลังจ่ายอยู่</span></div>
${fixed?`<div class="s"><b>${f(t.commission)}</b><span>ได้เดือนนี้</span></div><div class="s"><b>${f(t.earned_total)}</b><span>ได้สะสมทั้งหมด</span></div>`:''}</div>
<p class="m" style="margin-top:8px">ในสายของคุณ ${t.signups} คน เป็นคนที่ใช้โค้ดคุณตรงๆ ${t.signups-t.via_friends} คน และมาจากเพื่อนชวนต่อ ${t.via_friends} คน (นับให้ทุกชั้น)</p>
<h2>ข้อความส่งต่อให้ลูกค้า</h2><div class="card"><pre id="sh"></pre><button class="g2" onclick="cp()">คัดลอกข้อความ</button></div>
${d.months.length?`<h2>รายเดือน</h2><div class="card"><table><tr><th>เดือน</th><th class="r">คนที่จ่าย (ครั้ง)</th>${fixed?'<th class="r">ได้</th>':''}</tr>${d.months.map(m=>`<tr><td>${esc(m.month)}</td><td class="r">${m.months}</td>${fixed?`<td class="r">${f(m.earned)}</td>`:''}</tr>`).join('')}</table></div>`:''}
<h2>ลูกค้าในสาย</h2><div class="card">${d.customers.length?`<table><tr><th>#</th><th>เข้ามา</th><th>มาจาก</th><th>สถานะ</th>${fixed?'<th class="r">ได้</th>':''}</tr>${d.customers.map(c=>`<tr><td>${c.n}</td><td>${esc(c.joined)}</td><td>${c.via==='code'?'โค้ดคุณ':'เพื่อนชวน'}</td><td><span class="b ${st[c.status][1]}">${st[c.status][0]}</span></td>${fixed?`<td class="r">${f(c.earned)}</td>`:''}</tr>`).join('')}</table>`:'<p class="m">ยังไม่มีลูกค้าในสาย ส่งข้อความด้านบนให้เพื่อนหรือลูกค้าได้เลย</p>'}
<p class="m" style="margin-top:8px">ไม่แสดงชื่อหรือข้อมูลส่วนตัวของลูกค้า</p></div>
<p class="m" style="margin-top:14px">ส่วนแบ่งคิดจากการจ่ายเงินจริง เดือนทดลองและเดือนที่ผู้ดูแลแจกฟรีไม่นับ ผู้ดูแลโอนให้ตามรอบที่ตกลงกัน ยอดค้างโอนจะลดลงเมื่อโอนแล้ว</p>
<button class="g2" style="margin-top:12px" onclick="sessionStorage.removeItem('pt');location.reload()">ออก</button>`;
$('sh').textContent=SHARE.replace('{code}',d.code);window.cp=()=>navigator.clipboard.writeText($('sh').textContent).then(()=>alert('คัดลอกแล้ว'),()=>{})}
if(pw)go();
</script></body></html>"""


def page(s: Settings) -> str:
    from .growth import share_text
    share = share_text("{code}", s.line_bot_id, s.profile)
    import json
    return (PAGE.replace("__BRAND__", escape(s.profile.brand))
            .replace("__SHARE__", json.dumps(share, ensure_ascii=False).replace("<", "\\u003c")))
