"""Builds agent-flyer.html (recruiting poster) and agent-kit.html (what an agent earns + how to sell). Run: python build_agent.py"""
import base64, io, segno
OA = "@897rxcqa"
SHOP_URL = "https://146-190-97-206.sslip.io/food"
def qr(url, dark="#7A1010"):
    b = io.BytesIO(); segno.make(url, error="m").save(b, kind="png", scale=12, border=2, dark=dark)
    return "data:image/png;base64," + base64.b64encode(b.getvalue()).decode()
def img(p):
    return "data:image/png;base64," + base64.b64encode(open(p, "rb").read()).decode()
QADD, QSHOP = qr(f"https://line.me/R/ti/p/{OA}"), qr(SHOP_URL, "#14683A")
P1, P2, P3 = (img(f"assets/phone{i}.png") for i in (1, 2, 3))
RATE, PRICE = 99, 299
BASE = """*{margin:0;box-sizing:border-box}
body{font-family:'Loma','Noto Sans Thai',sans-serif;color:#2A1512;background:#fff}
:root{--red:#C81E1E;--green:#1B8A4C;--soft:#FFF3EC;--line:#F0D4CE}
@page{size:A4;margin:0}"""
phones = lambda h: f'<div style="display:flex;gap:14px;justify-content:center">' + "".join(f'<img src="{x}" style="height:{h}px;border-radius:22px;border:3px solid #fff;box-shadow:0 12px 28px rgba(120,40,30,.28)">' for x in (P1, P2, P3)) + "</div>"

flyer = f"""<!doctype html><meta charset="utf-8"><style>{BASE}
#p{{width:794px;height:1123px;position:relative;overflow:hidden;padding:44px 56px;background:radial-gradient(40% 25% at 95% 0,rgba(214,40,40,.2),transparent 70%),radial-gradient(45% 25% at 0 100%,rgba(46,160,90,.24),transparent 70%),linear-gradient(170deg,#fff,#FFF6F0 60%,#F4FBF5)}}
.tag{{display:inline-block;background:var(--red);color:#fff;font-weight:700;font-size:20px;padding:7px 20px;border-radius:30px}}
h1{{font-size:46px;line-height:1.2;color:var(--red);margin:16px 0 8px}}h1 span{{color:#2A1512}}
.sub{{font-size:21px;color:#6b4f49;line-height:1.5}}
.big{{display:flex;gap:16px;margin:18px 0}}
.box{{flex:1;border-radius:24px;padding:16px 24px;background:#fff;border:2px solid var(--line);box-shadow:0 10px 26px rgba(160,50,40,.12)}}
.box.g{{background:linear-gradient(180deg,#34AE63,#1B8A4C);color:#fff;border:0}}
.box b{{display:block;font-size:50px;line-height:1.1}}.box small{{font-size:18px}}
table{{width:100%;border-collapse:collapse;font-size:18px;background:#fff;border-radius:16px;overflow:hidden;box-shadow:0 8px 22px rgba(160,50,40,.1)}}
td,th{{padding:8px 14px;text-align:center;border-bottom:1px solid var(--line)}}th{{background:var(--soft);color:var(--red)}}td b{{color:var(--green)}}
.note{{font-size:14px;color:#8a6f69;margin:6px 2px 12px}}
ul{{list-style:none;padding:0;margin:8px 0}}li{{font-size:19px;line-height:1.5;padding-left:34px;position:relative;margin:5px 0}}
li:before{{content:'✓';position:absolute;left:0;top:2px;width:24px;height:24px;border-radius:50%;background:var(--green);color:#fff;text-align:center;line-height:24px;font-size:15px;font-weight:700}}
.foot{{position:absolute;left:56px;right:56px;bottom:38px;display:flex;align-items:center;gap:22px;background:#fff;border-radius:26px;padding:14px 24px;border:2px solid var(--line);box-shadow:0 10px 26px rgba(160,50,40,.12)}}
.foot img{{width:120px;height:120px}}.foot h2{{font-size:26px;color:var(--red);line-height:1.3}}.foot p{{font-size:17px;line-height:1.5;margin-top:4px}}
</style><div id="p"><span class="tag">ชวนเป็นตัวแทนขาย</span>
<h1>ชวนร้านอาหารมาใช้ระบบ<br><span>รับส่วนแบ่ง {RATE} บาท/ร้าน/เดือน</span></h1>
<p class="sub">ร้านจ่ายค่าบริการ {PRICE} บาท/เดือน คุณได้ {RATE} บาททุกเดือนที่ร้านนั้นยังใช้อยู่ ระบบบันทึกให้อัตโนมัติ ดูยอดได้เอง</p>
<div class="big"><div class="box g"><small>ส่วนแบ่งต่อร้าน</small><b>{RATE} บาท</b><small>ทุกเดือนที่ร้านจ่ายค่าบริการ</small></div><div class="box"><small>ค่าสมัคร / ลงทุน</small><b style="color:var(--green)">0 บาท</b><small>ไม่ต้องซื้อของ ไม่ต้องสต็อก</small></div></div>
<table><tr><th>ร้านที่ยังใช้อยู่</th><th>5 ร้าน</th><th>10 ร้าน</th><th>20 ร้าน</th><th>30 ร้าน</th><th>50 ร้าน</th></tr>
<tr><td>ส่วนแบ่ง/เดือน</td><td><b>{RATE*5:,}</b></td><td><b>{RATE*10:,}</b></td><td><b>{RATE*20:,}</b></td><td><b>{RATE*30:,}</b></td><td><b>{RATE*50:,}</b></td></tr></table>
<p class="note">* คำนวณจาก {RATE} บาท × จำนวนร้านที่จ่ายค่าบริการในเดือนนั้น ไม่รวมเดือนทดลองฟรีของร้าน เป็นตัวอย่างการคำนวณ ไม่ใช่การรับประกันรายได้</p>
<ul><li>ร้านที่ร้านของคุณชวนเพื่อนมาใช้ต่อ ก็ได้ส่วนแบ่งเข้าคุณทุกร้าน ทุกชั้น</li><li>มีร้านตัวอย่างพร้อมรูปให้เปิดโชว์บนมือถือ</li><li>มีคู่มือ สคริปต์ขาย และข้อความสำเร็จรูปให้ใช้</li><li>ดูร้านของตัวเองและยอดค้างรับได้ที่หน้าตัวแทนเสมอ</li></ul>
{phones(210).replace('display:flex','display:flex;margin-top:6px')}
<div class="foot"><img src="{QADD}"><div><h2>สนใจเป็นตัวแทน? สแกนทัก LINE</h2><p>ครัวอร่อยสั่งง่าย {OA}<br>พิมพ์ “ตัวแทน” แล้วแจ้งชื่อ ทีมงานจะติดต่อกลับ</p></div></div></div>"""
open("agent-flyer.html", "w", encoding="utf-8").write(flyer)

def sec(n, t, b): return f'<section><h2><i>{n}</i>{t}</h2>{b}</section>'
rows = "".join(f"<tr><td>{n} ร้าน</td><td>{RATE*n:,} บาท</td><td>{RATE*n*12:,} บาท</td><td>{PRICE*n:,} บาท</td></tr>" for n in (3, 5, 10, 20, 30, 50))
goals = "".join(f"<tr><td>{g:,} บาท/เดือน</td><td>{-(-g//RATE)} ร้าน</td></tr>" for g in (500, 1000, 3000, 5000, 10000))
kit = f"""<!doctype html><meta charset="utf-8"><style>{BASE}
.pg{{width:794px;min-height:1123px;padding:46px 56px 40px;page-break-after:always;background:linear-gradient(170deg,#fff,#FFF8F3)}}
h1{{font-size:38px;color:var(--red);line-height:1.25}}.lead{{font-size:19px;color:#6b4f49;margin:8px 0 18px;line-height:1.55}}
h2{{font-size:25px;color:var(--red);margin:20px 0 10px;display:flex;align-items:center;gap:12px}}
h2 i{{font-style:normal;background:var(--green);color:#fff;width:36px;height:36px;border-radius:50%;text-align:center;line-height:36px;font-size:19px;flex:none}}
p,li{{font-size:17px;line-height:1.65}}ul,ol{{padding-left:26px;margin:6px 0}}
.say{{border-left:6px solid var(--green);background:#F2FAF4;padding:12px 18px;border-radius:0 14px 14px 0;margin:8px 0;font-size:17px;line-height:1.65}}
.warn{{border-left:6px solid var(--red);background:var(--soft);padding:12px 18px;border-radius:0 14px 14px 0;margin:10px 0;font-size:16px;line-height:1.6}}
table{{width:100%;border-collapse:collapse;margin:8px 0;font-size:16.5px;background:#fff}}td,th{{border:1px solid var(--line);padding:8px 12px;text-align:left;vertical-align:top}}th{{background:var(--soft);color:var(--red)}}
.big{{display:flex;gap:14px;margin:12px 0}}.big div{{flex:1;background:#fff;border:2px solid var(--line);border-radius:20px;padding:14px 18px;text-align:center;box-shadow:0 8px 20px rgba(160,50,40,.1)}}
.big b{{display:block;font-size:42px;color:var(--green);line-height:1.15}}.big span{{font-size:15px;color:#6b4f49}}
.step{{display:flex;gap:12px;align-items:center;background:#fff;border:1px solid var(--line);border-radius:16px;padding:10px 16px;margin:8px 0}}
.step b.n{{flex:none;width:34px;height:34px;border-radius:50%;background:var(--red);color:#fff;text-align:center;line-height:34px;font-size:18px}}
.msg{{background:#fff;border:1px dashed #C9A9A3;border-radius:14px;padding:12px 16px;margin:8px 0;font-size:16px;line-height:1.6}}.small{{font-size:14px;color:#8a6f69}}
</style>
<div class="pg"><h1>ชุดตัวแทนขาย: ขายแล้วได้อะไร</h1>
<p class="lead">ระบบรับออเดอร์ผ่าน LINE ของ “ครัวอร่อยสั่งง่าย” คุณช่วยพาร้านอาหารมาใช้ แล้วรับส่วนแบ่งทุกเดือนที่ร้านนั้นยังจ่ายค่าบริการ ไม่ต้องลงทุน ไม่ต้องสต็อกของ</p>
<div class="big"><div><b>{RATE} บาท</b><span>ต่อร้าน ต่อเดือน<br>(ร้านจ่าย {PRICE} บาท)</span></div><div><b>0 บาท</b><span>ค่าสมัครตัวแทน<br>ไม่ต้องซื้อสินค้า</span></div><div><b>ทุกเดือน</b><span>ตราบที่ร้านยัง<br>ต่ออายุ</span></div></div>
{sec(1,"รายได้คิดยังไง","<ul><li>ร้านจ่ายค่าบริการ 299 บาทแล้ว ผู้ดูแลกดยืนยัน ระบบบันทึกส่วนแบ่ง <b>99 บาท</b> ให้คุณทันที (ถ้าต่อ 15 วันก็ได้ตามสัดส่วน)</li><li><b>เดือนแรกของร้านฟรี จึงยังไม่มีส่วนแบ่ง</b> ส่วนแบ่งแรกเกิดตอนร้านจ่ายเป็นครั้งแรก</li><li>ผู้ดูแลโอนส่วนแบ่งที่ค้างให้คุณเป็นรอบ แล้วกด “จ่ายแล้ว” ในระบบ ยอดจะถูกเคลียร์ให้เห็น</li><li>ถ้าร้านไม่ต่ออายุ ส่วนแบ่งของร้านนั้นก็หยุด ถ้าผู้ดูแลกดต่ออายุผิดและยกเลิก ส่วนแบ่งที่ผิดก็ถูกยกเลิกตามด้วย (ก่อนโอน)</li></ul>")}
{sec(2,"ตัวอย่างรายได้ (คำนวณเท่านั้น ไม่ใช่การรับประกัน)",f"<table><tr><th>ร้านที่ยังจ่ายอยู่</th><th>ส่วนแบ่ง/เดือน</th><th>ส่วนแบ่ง/ปี</th><th>ค่าบริการที่ร้านจ่ายรวม/เดือน</th></tr>{rows}</table><p class='small'>ตัวเลขข้างต้นคือผลคูณ 99 บาท × จำนวนร้านที่ยังต่ออายุ ในความเป็นจริงร้านบางร้านอาจเลิกใช้ และการหาร้านใช้เวลา</p>")}
</div>
<div class="pg">{sec(3,"อยากได้เท่านี้ ต้องมีกี่ร้าน",f"<table><tr><th>เป้ารายได้ส่วนแบ่ง</th><th>ต้องมีร้านที่จ่ายอยู่</th></tr>{goals}</table>")}
{sec(4,"เส้นทางตั้งแต่เสนอจนได้เงิน","""<div class="step"><b class="n">1</b><div><b>เสนอร้าน</b> ใช้ร้านตัวอย่างโชว์บนมือถือ แล้วขอเมนูและรูปอาหาร</div></div>
<div class="step"><b class="n">2</b><div><b>ส่งข้อมูลร้านให้ผู้ดูแล</b> ผู้ดูแลตั้งร้านและผูกร้านนี้กับชื่อคุณ (ถ้าไม่ผูก จะไม่มีส่วนแบ่ง)</div></div>
<div class="step"><b class="n">3</b><div><b>ช่วยให้ร้านได้ออเดอร์แรก</b> เดือนทดลองฟรีเริ่มนับตอนออเดอร์แรก ช่วยร้านชวนลูกค้าประจำ ติด QR หน้าร้าน</div></div>
<div class="step"><b class="n">4</b><div><b>ครบเดือนฟรี ร้านสแกน QR จ่าย 299 บาท</b> แล้วกด “แจ้งโอนแล้ว” ช่วยเตือนร้านถ้าลืม</div></div>
<div class="step"><b class="n">5</b><div><b>ผู้ดูแลยืนยัน ระบบบันทึก 99 บาทให้คุณ</b> และแจ้งทาง LINE พร้อมยอดค้างรับ</div></div>
<div class="step"><b class="n">6</b><div><b>รับโอนเป็นรอบ</b> ทุกเดือนที่ร้านยังต่อ ก็ได้ส่วนแบ่งต่อ</div></div>""")}
{sec(5,"ดูยอดของคุณได้เอง","<ul><li>เข้า <b>/shop</b> ของระบบ ใส่รหัสตัวแทนที่ผู้ดูแลให้ (ไม่ใช่รหัสของร้าน)</li><li>เห็นร้านของคุณ สถานะแต่ละร้าน (ทดลองฟรี/จ่ายแล้ว/หมดอายุ) ยอดค้างรับ ยอดรับแล้ว และรายการส่วนแบ่งทุกครั้ง</li><li>ให้ผู้ดูแลตั้ง LINE ของคุณไว้ในระบบ จะได้ข้อความแจ้งทุกครั้งที่ร้านต่ออายุ</li><li>รหัสแสดงครั้งเดียวตอนสร้าง ถ้าลืมให้ผู้ดูแลรีเซ็ต อย่าแชร์รหัสกับคนอื่น</li></ul>")}
</div>
<div class="pg">{sec(6,"ร้านตัวอย่างไว้โชว์","<p>เปิดบนมือถือแล้วโชว์ให้เจ้าของร้านลองสั่งเอง ภาพอาหารในร้านตัวอย่างสร้างด้วย AI เพื่อโชว์ ร้านจริงจะอัปโหลดรูปถ่ายอาหารของตัวเองได้ในหลังร้าน</p>"+phones(300).replace('display:flex','display:flex;margin:10px 0'))}
<div style="display:flex;gap:18px;align-items:center;margin-top:6px"><img src="{QSHOP}" style="width:110px;height:110px"><p>สแกนเปิดร้านตัวอย่าง<br><b>{SHOP_URL}</b><br><span class="small">(ลองสั่งผ่านลิงก์นี้ได้โดยไม่เสียเงิน ใช้โหมดทดลองของผู้ดูแล)</span></p></div>
{sec(7,"ข้อความสำเร็จรูป (ส่งทักร้านทางแชท)","""<div class="msg"><b>ข้อความสั้น</b><br>สวัสดีครับ/ค่ะ พี่ครับ ร้านพี่รับออเดอร์ผ่าน LINE ได้ ไม่หักค่า GP เดือนละ 299 บาทราคาเดียว ทดลองฟรี 1 เดือน ขอส่งตัวอย่างให้ดูได้ไหมครับ</div>
<div class="msg"><b>หลังร้านสนใจ</b><br>ขอบคุณครับ รบกวนส่งรูปเมนูกับราคามาทางนี้ เดี๋ยวตั้งร้านให้ แล้วส่งลิงก์ให้พี่ลองสั่งเองก่อนครับ ยังไม่เสียเงินอะไรเลย</div>
<div class="msg"><b>ตอนเตือนต่ออายุ</b><br>พี่ครับ ช่วงทดลองฟรีของร้านจะหมดวันที่ __ ถ้าอยากใช้ต่อ สแกน QR ในหลังร้านจ่าย 299 บาท แล้วกด “แจ้งโอนแล้ว” ได้เลยครับ ถ้าไม่ต่อ ลูกค้าจะสั่งไม่ได้ชั่วคราว</div>""")}
</div>
<div class="pg">{sec(8,"ข้อตกลงตัวแทน (ฉบับร่างสั้น)","""<ol><li>ส่วนแบ่ง {RATE} บาทต่อร้านต่อ 30 วันที่ร้านจ่ายค่าบริการแล้วและผู้ดูแลยืนยัน (คิดตามสัดส่วนถ้าต่อไม่ครบ 30 วัน) ไม่มีส่วนแบ่งในช่วงทดลองฟรี</li>
<li>ส่วนแบ่งนับเฉพาะร้านที่ผู้ดูแลผูกกับชื่อตัวแทนในระบบ</li>
<li>จ่ายส่วนแบ่งเป็นรอบ (กำหนดวัน: ________ ) ผ่านการโอนเข้าบัญชีที่ตัวแทนแจ้ง</li>
<li>ตัวแทนต้องไม่รับเงินค่าบริการจากร้านแทนผู้ดูแล ไม่รับประกันยอดขายหรือผลลัพธ์ให้ร้านเกินจริง และไม่อ้างชื่อร้านที่ยังไม่ใช้งานจริง</li>
<li>ไม่ใช่การจ้างงาน ไม่มีเงินเดือน ตัวแทนทำงานอิสระ รับเฉพาะส่วนแบ่งตามข้อ 1 ไม่มีค่าสมัครหรือค่าลงทุน และไม่มีส่วนแบ่งจากการชวนตัวแทนคนอื่น</li>
<li>ตัวแทนรับผิดชอบเรื่องภาษีจากรายได้ของตนตามกฎหมาย</li>
<li>เลิกเป็นตัวแทนได้ทุกเมื่อ ส่วนแบ่งที่เกิดแล้วยังได้รับ ร้านที่ผูกไว้ยังนับต่อจนกว่าตกลงเป็นอย่างอื่นเป็นลายลักษณ์อักษร (กำหนดเอง)</li></ol>
<div class='warn'>ฉบับร่างเพื่อใช้เป็นแนวทาง ไม่ใช่คำปรึกษากฎหมาย ควรให้ผู้รู้ตรวจก่อนใช้จริง โดยเฉพาะข้อ 5–7 ที่ผู้ดูแลต้องตัดสินใจเอง</div>""".replace("{RATE}",str(RATE)))}
{sec(9,"ตารางเป้าหมายและติดตามของคุณ","""<table><tr><th>ร้าน</th><th>วันที่เสนอ</th><th>ส่งเมนูแล้ว</th><th>ออเดอร์แรก</th><th>จ่ายแล้ว</th></tr>""" + "<tr><td>&nbsp;</td><td></td><td></td><td></td><td></td></tr>"*9 + "</table>")}
<p class="small">ติดต่อผู้ดูแล: LINE ครัวอร่อยสั่งง่าย {OA}</p></div>"""
open("agent-kit.html", "w", encoding="utf-8").write(kit)
