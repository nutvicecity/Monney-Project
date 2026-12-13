"""คู่มือร้านค้า ครัวอร่อยสั่งง่าย -> ../คู่มือร้านค้า-ครัวอร่อยสั่งง่าย.pdf   Run: python build_shop_guide.py && node shot_shop_guide.js"""
import base64, io, segno
OA, URL, SHOP, PRICE = "@897rxcqa", "kruaaroi.duckdns.org", "https://kruaaroi.duckdns.org/shop", 299
def qr(url, c="#8A2412"):
    b = io.BytesIO(); segno.make(url, error="m").save(b, kind="png", scale=10, border=2, dark=c)
    return "data:image/png;base64," + base64.b64encode(b.getvalue()).decode()
QADD, QSHOP = qr(f"https://line.me/R/ti/p/{OA}"), qr(SHOP)
html = f"""<!doctype html><meta charset="utf-8"><style>
*{{margin:0;box-sizing:border-box}}@page{{size:A4;margin:0}}
body{{font-family:'Loma','Noto Sans Thai',sans-serif;color:#2a1d18;background:#fff;font-size:15px;line-height:1.55}}
.pg{{width:794px;height:1123px;padding:34px 52px;position:relative;overflow:hidden;page-break-after:always;background:linear-gradient(170deg,#fff,#FFF4EE 70%)}}
h1{{font-size:36px;line-height:1.2;color:#B8321B}}h2{{font-size:21px;color:#B8321B;margin:12px 0 6px}}.tag{{display:inline-block;background:#B8321B;color:#fff;font-weight:700;padding:5px 16px;border-radius:20px;font-size:16px}}
.sub{{color:#7a5f55;font-size:17px;margin-top:6px}}.card{{background:#fff;border:1px solid #f0d6cb;border-radius:20px;padding:14px 20px;margin:10px 0;box-shadow:0 8px 20px rgba(150,60,30,.07)}}
.big{{background:linear-gradient(180deg,#E2553A,#B8321B);color:#fff;border:0}}.big b{{font-size:40px;line-height:1.1;display:block}}
.row{{display:flex;gap:14px}}.row>*{{flex:1}}ul{{padding-left:20px}}li{{margin:3px 0}}
.step{{display:flex;gap:14px;align-items:flex-start;margin:9px 0}}.n{{flex:none;width:38px;height:38px;border-radius:50%;background:#B8321B;color:#fff;font-weight:700;text-align:center;line-height:38px;font-size:19px}}
.warn{{background:#FFF7E0;border:1px solid #F0DCA0;border-radius:16px;padding:12px 16px;font-size:14px}}.foot{{position:absolute;left:52px;right:52px;bottom:22px;color:#8a7066;font-size:12px}}
.ok{{color:#16794A;font-weight:700}}.no{{color:#C81E1E;font-weight:700}}.k{{background:#FBE7DF;border-radius:8px;padding:1px 8px;font-weight:700;color:#8A2412}}
.flow{{display:flex;align-items:center;gap:6px;justify-content:center;margin:10px 0;flex-wrap:wrap}}.node{{background:#FDEDE6;border:2px solid #E2553A;border-radius:14px;padding:8px 12px;font-weight:700;text-align:center;font-size:14px}}.ar{{color:#B8321B;font-size:22px}}</style>

<div class="pg"><span class="tag">คู่มือร้านค้า</span>
<h1>เปิดร้านรับออเดอร์ผ่าน LINE<br>ใน 6 ขั้นตอน</h1>
<p class="sub">ครัวอร่อยสั่งง่าย · ลูกค้าสั่งใน LINE ร้านรับออเดอร์บนมือถือ ไม่หักค่า GP</p>
<div class="row" style="margin-top:12px"><div class="card big"><span>ค่าบริการ</span><b>{PRICE} บาท/เดือน</b><span>ไม่หักเปอร์เซ็นต์จากยอดขาย</span></div>
<div class="card"><span>ทดลองใช้</span><b style="font-size:40px;color:#B8321B;display:block;line-height:1.1">ฟรี 1 เดือน</b><span>นับตั้งแต่ได้ออเดอร์แรก</span></div></div>

<div class="step"><div class="n">1</div><div><b>รับรหัสผ่านร้านจากผู้ดูแล</b><br>ผู้ดูแลสร้างร้านให้ หรือคุณสมัครเองผ่านลิงก์ของตัวแทน แล้วรอผู้ดูแลอนุมัติ จะได้ <b>รหัสผ่านร้าน</b> ส่งให้เป็นการส่วนตัว (เก็บเป็นความลับ ห้ามแชร์)</div></div>
<div class="step"><div class="n">2</div><div><b>เข้าหลังร้าน</b><br>เปิด <span class="k">{SHOP.replace('https://','')}</span> บนมือถือ แล้วใส่รหัสผ่าน (หรือใช้แอปหลังร้านที่ผู้ดูแลให้ติดตั้ง) จะเห็นแท็บ <b>ออเดอร์ · ประวัติ · เมนู · ตั้งค่าร้าน</b></div></div>
<div class="step"><div class="n">3</div><div><b>ตั้งค่าร้าน</b> (แท็บ “ตั้งค่าร้าน”)<br>ใส่ชื่อร้าน คำโปรย เบอร์โทร ที่อยู่ และ <b>ค่าส่ง</b> เลือกว่าส่งเองหรือใช้ไรเดอร์ ติ๊กว่ารับเก็บเงินปลายทางไหม แล้วกด <b>บันทึก</b></div></div>
<div class="step"><div class="n">4</div><div><b>ใส่เมนูและรูป</b> (แท็บ “เมนู”)<br>แก้ราคาได้ทันที กดรูปเพื่อเปลี่ยนเป็น <b>รูปอาหารจริงของร้าน</b> (รูปตัวอย่างในระบบเป็นแค่ตัวช่วยเริ่มต้น รูปจริงทำให้ขายดีกว่า) ปิดเมนูที่หมดชั่วคราวได้</div></div>
<div class="step"><div class="n">5</div><div><b>ผูก LINE ให้เด้งเตือนออเดอร์</b><br>เพิ่มเพื่อน LINE <b>{OA}</b> แล้วพิมพ์ <span class="k">ไอดีฉัน</span> บอทจะตอบเลขยาวๆ ให้ คัดลอกไปวางในช่อง <b>“LINE userId”</b> ในตั้งค่าร้าน แล้วกดบันทึก ต่อไปมีออเดอร์ใหม่ LINE จะเด้งแจ้งทันที</div></div>
<div class="step"><div class="n">6</div><div><b>เปิดรับออเดอร์ แล้วแจกลิงก์</b><br>กดปุ่ม <b>เปิดรับออเดอร์</b> ในตั้งค่าร้าน แล้วส่งลิงก์หรือ QR ของร้านให้ลูกค้า ขอลิงก์และ QR ของร้านจากผู้ดูแล แล้ววางไว้ที่หน้าร้าน เพจ และกลุ่มลูกค้า</div></div>
<div class="warn"><b>ตั้งใจดูแลเรื่องเดียว:</b> ถ้ายังไม่พร้อมรับออเดอร์ (ยังไม่ใส่เบอร์ ที่อยู่ หรือรูป) ให้กด <b>ปิดรับออเดอร์</b> ไว้ก่อน แล้วค่อยเปิดเมื่อพร้อม</div>
<div class="foot">ครัวอร่อยสั่งง่าย · LINE {OA}</div></div>

<div class="pg"><h1 style="font-size:30px">เมื่อมีออเดอร์ ทำยังไง</h1>
<div class="flow"><div class="node">LINE เด้งเตือน<br>🔔 ออเดอร์ใหม่</div><span class="ar">→</span><div class="node">เปิดหลังร้าน<br>ดูรายการ</div><span class="ar">→</span><div class="node">กดปุ่มทำออเดอร์<br>ทีละขั้น</div><span class="ar">→</span><div class="node">ส่งให้ลูกค้า<br>เสร็จ ✓</div></div>
<div class="card"><ul><li>หน้าหลังร้านรีเฟรชเอง ถ้าเปิดค้างไว้จะมี <b>เสียงเตือน</b> เมื่อมีออเดอร์ใหม่ (ต้องเปิดแอปหรือหน้าเว็บไว้)</li>
<li>แต่ละออเดอร์แสดงเมนู จำนวน ระดับความเผ็ด ของเพิ่ม และหมายเหตุของลูกค้า</li>
<li>กดปุ่มใหญ่ใต้ออเดอร์ <b>ทีละขั้น</b> จนจบ ลูกค้าจะเห็นสถานะอัปเดตใน LINE ทุกขั้น</li>
<li>ถ้ารับไม่ได้ (ของหมด ปิดร้าน) กด <b>ยกเลิก</b> ทันที และบอกลูกค้า</li>
<li>ลูกค้าที่จ่ายพร้อมเพย์ จะขึ้น “รอชำระเงิน” ก่อน ระบบตรวจยอดแล้วค่อยเปลี่ยนสถานะ</li></ul></div>

<h2>ค่าบริการรายเดือน</h2>
<div class="card"><ul><li><b>ฟรี 1 เดือนแรก</b> นับจากออเดอร์แรกของร้าน (ไม่ใช่วันที่สมัคร)</li>
<li>หลังจากนั้น <b>{PRICE} บาท/เดือน</b> ไม่มี GP ไม่หักจากยอดขาย เงินจากลูกค้าเป็นของร้าน 100%</li>
<li>ใกล้ครบกำหนด หน้าหลังร้านจะมี <b>QR พร้อมเพย์</b> ยอด {PRICE} บาท สแกนโอน แล้วกด <b>“แจ้งโอนแล้ว”</b> ผู้ดูแลตรวจยอดและต่ออายุให้</li>
<li>ถ้าครบกำหนดแล้วไม่ต่ออายุ <b>ลูกค้าจะสั่งไม่ได้</b> จนกว่าจะต่ออายุ ระบบแจ้งเตือนทาง LINE ให้เจ้าของร้าน</li></ul></div>

<div class="row"><div class="card"><b class="ok">✓ ทำแล้วขายดี</b><ul><li>ใช้รูปอาหารจริง สวย สว่าง</li><li>กดเปิด–ปิดร้านให้ตรงกับเวลาจริง</li><li>ตอบลูกค้าไว ยืนยันออเดอร์ในไม่กี่นาที</li><li>เมนูหมดให้กดปิดทันที</li></ul></div>
<div class="card"><b class="no">✗ ควรเลี่ยง</b><ul><li>แชร์รหัสผ่านร้านให้คนนอก</li><li>ปล่อยเปิดร้านทั้งที่ไม่มีคนรับออเดอร์</li><li>ใช้รูปที่ไม่ใช่ของร้านตัวเอง</li><li>ลืมใส่ค่าส่งและพื้นที่ส่งให้ชัด</li></ul></div></div>

<h2>คำถามที่พบบ่อย</h2>
<div class="card"><b>ลืมรหัสผ่านทำยังไง?</b> แจ้งผู้ดูแลให้ออกรหัสใหม่ รหัสเดิมจะใช้ไม่ได้ทันที<br>
<b>ต้องมีคอมพิวเตอร์ไหม?</b> ไม่ต้อง ใช้มือถือเครื่องเดียว<br>
<b>แก้ราคาหรือเมนูตอนนี้ได้ไหม?</b> ได้ทุกเมื่อ ลูกค้าเห็นราคาใหม่ทันที<br>
<b>ถ้าอยากเลิกใช้?</b> แจ้งผู้ดูแลได้เลย ไม่ต้องจ่ายเพิ่มหลังครบเดือนที่จ่ายไปแล้ว</div>
<div class="card" style="display:flex;gap:20px;align-items:center"><img src="{QADD}" style="width:120px;height:120px"><div><b style="font-size:19px;color:#B8321B">ติดต่อสอบถาม</b><br>สแกนเพิ่มเพื่อน LINE {OA}<br>พิมพ์ <span class="k">ไอดีฉัน</span> เพื่อรับเลขผูกแจ้งเตือนออเดอร์</div></div>
<div class="foot">เอกสารนี้เป็นคู่มือแนะนำการใช้งาน ไม่ใช่สัญญา เงื่อนไขจริงเป็นไปตามข้อตกลงกับผู้ดูแล</div></div>"""
open("shop-guide.html", "w", encoding="utf-8").write(html)
