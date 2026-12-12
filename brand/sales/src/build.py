"""Builds flyer.html and kit.html (then shot.js makes PNG/PDF). Run: python build.py"""
import base64, io, segno

OA = "@897rxcqa"
ADD = f"https://line.me/R/ti/p/{OA}"
def qr(url):
    b = io.BytesIO(); segno.make(url, error="m").save(b, kind="png", scale=12, border=2, dark="#7A1010")
    return "data:image/png;base64," + base64.b64encode(b.getvalue()).decode()
Q = qr(ADD)

BASE = """*{margin:0;box-sizing:border-box}
body{font-family:'Loma','Noto Sans Thai',sans-serif;color:#2A1512;background:#fff}
:root{--red:#C81E1E;--green:#1B8A4C;--soft:#FFF3EC;--line:#F0D4CE}"""

flyer = f"""<!doctype html><meta charset="utf-8"><style>{BASE}
#p{{width:794px;height:1123px;position:relative;overflow:hidden;background:radial-gradient(40% 25% at 95% 0,rgba(214,40,40,.2),transparent 70%),radial-gradient(45% 25% at 0 100%,rgba(46,160,90,.22),transparent 70%),linear-gradient(170deg,#fff,#FFF6F0 60%,#F4FBF5);padding:44px 56px}}
.tag{{display:inline-block;background:var(--green);color:#fff;font-weight:700;font-size:20px;padding:7px 20px;border-radius:30px}}
h1{{font-size:50px;line-height:1.2;color:var(--red);margin:16px 0 8px}}
h1 span{{color:#2A1512}}
.sub{{font-size:21px;color:#6b4f49;line-height:1.5}}
.price{{display:flex;gap:16px;margin:18px 0}}
.box{{flex:1;border-radius:24px;padding:16px 24px;background:#fff;border:2px solid var(--line);box-shadow:0 10px 26px rgba(160,50,40,.12)}}
.box.r{{background:linear-gradient(180deg,#F25C5C,#C81E1E);color:#fff;border:0}}
.box b{{display:block;font-size:46px;line-height:1.1}}.box small{{font-size:19px}}
ul{{list-style:none;padding:0;display:grid;grid-template-columns:1fr 1fr;gap:10px 16px;margin:0 0 16px}}
li{{background:#fff;border:1px solid var(--line);border-radius:16px;padding:10px 14px 10px 50px;font-size:18px;line-height:1.4;position:relative}}
li:before{{content:'✓';position:absolute;left:14px;top:10px;width:28px;height:28px;border-radius:50%;background:var(--green);color:#fff;text-align:center;line-height:28px;font-size:17px;font-weight:700}}
.cmp{{background:var(--soft);border-radius:20px;padding:14px 22px;font-size:17px;line-height:1.55;border:1px solid var(--line)}}
.cmp b{{color:var(--red)}}.cmp small{{display:block;color:#8a6f69;font-size:14px;margin-top:4px}}
.foot{{position:absolute;left:56px;right:56px;bottom:40px;display:flex;align-items:center;gap:24px;background:#fff;border-radius:26px;padding:16px 24px;border:2px solid var(--line);box-shadow:0 10px 26px rgba(160,50,40,.12)}}
.foot img{{width:128px;height:128px}}.foot h2{{font-size:28px;color:var(--red);line-height:1.3}}.foot p{{font-size:18px;line-height:1.5;margin-top:6px}}
</style><div id="p">
<span class="tag">สำหรับร้านอาหาร</span>
<h1>รับออเดอร์ผ่าน LINE<br><span>ไม่หักค่า GP สักบาท</span></h1>
<p class="sub">ลูกค้าสั่งในแชท LINE ได้เลย ไม่ต้องโหลดแอป ออเดอร์เด้งเตือนที่มือถือร้านทันที</p>
<div class="price"><div class="box r"><small>ค่าบริการ</small><b>299 บาท</b><small>ต่อเดือน ราคาเดียว ไม่มีค่าแรกเข้า</small></div>
<div class="box"><small>ทดลองใช้ฟรี</small><b style="color:var(--green)">1 เดือน</b><small>เริ่มนับเมื่อร้านได้รับออเดอร์แรก</small></div></div>
<ul><li>ร้านตั้งเมนู ราคา รูปอาหาร จากมือถือเอง</li><li>กด “หมดแล้ว” หรือเปิด-ปิดร้านได้ทันที</li><li>เลือกรับเงินสดปลายทาง รับที่ร้าน หรือทานที่ร้าน</li><li>ติดตามสถานะออเดอร์ให้ลูกค้าอัตโนมัติ</li><li>เรียกไรเดอร์ในระบบมารับของได้ (ถ้าพื้นที่มี)</li><li>มีแต้มสะสมให้ลูกค้ากลับมาสั่งซ้ำ</li></ul>
<div class="cmp"><b>ลองคิดดู:</b> ถ้าร้านขายผ่านแอปส่งอาหารที่หัก GP ต่อออเดอร์ เช่น ขายเดือนละ 30,000 บาท หัก 30% = 9,000 บาท ส่วนกับเรา ไม่ว่าขายเท่าไรก็ 299 บาท
<small>* ตัวเลขเป็นตัวอย่างสมมติเพื่อเปรียบเทียบ อัตรา GP จริงขึ้นกับแต่ละแพลตฟอร์ม</small></div>
<div class="foot"><img src="{Q}" alt="QR เพิ่มเพื่อน LINE"><div><h2>สนใจ? สแกนเพิ่มเพื่อน LINE</h2><p>ครัวอร่อยสั่งง่าย {OA}<br>พิมพ์ “สนใจ” แล้วทีมงานจะติดต่อกลับ และตั้งร้านให้ฟรี</p></div></div>
</div>"""
open("flyer.html","w",encoding="utf-8").write(flyer)

def sec(n, title, body): return f'<section><h2><i>{n}</i>{title}</h2>{body}</section>'
kit = f"""<!doctype html><meta charset="utf-8"><style>{BASE}
@page{{size:A4;margin:0}}
.pg{{width:794px;min-height:1123px;padding:48px 56px 40px;page-break-after:always;background:linear-gradient(170deg,#fff,#FFF8F3)}}
h1{{font-size:38px;color:var(--red);line-height:1.25}}.lead{{font-size:19px;color:#6b4f49;margin:8px 0 22px;line-height:1.55}}
h2{{font-size:26px;color:var(--red);margin:22px 0 10px;display:flex;align-items:center;gap:12px}}
h2 i{{font-style:normal;background:var(--green);color:#fff;width:38px;height:38px;border-radius:50%;text-align:center;line-height:38px;font-size:20px;flex:none}}
h3{{font-size:20px;margin:14px 0 6px;color:#2A1512}}
p,li{{font-size:17px;line-height:1.65}}ul,ol{{padding-left:26px;margin:6px 0}}
.card{{background:#fff;border:1px solid var(--line);border-radius:16px;padding:14px 20px;margin:10px 0;box-shadow:0 6px 16px rgba(160,50,40,.08)}}
.say{{border-left:6px solid var(--green);background:#F2FAF4;padding:12px 18px;border-radius:0 14px 14px 0;margin:8px 0;font-size:17px;line-height:1.65}}
.warn{{border-left:6px solid var(--red);background:var(--soft);padding:12px 18px;border-radius:0 14px 14px 0;margin:10px 0;font-size:16px;line-height:1.6}}
table{{width:100%;border-collapse:collapse;margin:8px 0;font-size:16px}}td,th{{border:1px solid var(--line);padding:8px 10px;text-align:left;vertical-align:top}}th{{background:var(--soft);color:var(--red)}}
.qa b{{color:var(--red)}}.qa{{margin:10px 0}}.small{{font-size:14px;color:#8a6f69}}
.ck li{{list-style:none;position:relative}}.ck li:before{{content:'☐';position:absolute;left:-26px;color:var(--green)}}
</style>
<div class="pg"><h1>คู่มือเซลล์: ครัวอร่อยสั่งง่าย</h1>
<p class="lead">ระบบรับออเดอร์อาหารผ่าน LINE สำหรับร้านเล็ก-กลาง คิดค่าบริการรายเดือนแทนการหักเปอร์เซ็นต์ คู่มือนี้ให้เซลล์พูดได้ตรงกัน ไม่สัญญาเกินจริง และเปิดร้านใหม่ได้เร็ว</p>
{sec(1,"ข้อเสนอในประโยคเดียว","<div class='say'>“ร้านพี่รับออเดอร์ผ่าน LINE ได้เลย ลูกค้าไม่ต้องโหลดแอป ค่าบริการเดือนละ 299 บาทราคาเดียว ไม่หักเปอร์เซ็นต์ ทดลองใช้ฟรี 1 เดือน”</div>")}
{sec(2,"สิ่งที่ร้านได้ / ไม่ได้","""<table><tr><th>ร้านได้</th><th>ต้องบอกให้ชัดว่า “ไม่ใช่”</th></tr>
<tr><td>รับออเดอร์ใน LINE มีแจ้งเตือนเสียงที่หลังร้าน<br>จัดการเมนู ราคา รูป หมดของ เปิด-ปิดร้านเอง<br>ลูกค้าติดตามสถานะได้ มีแต้มสะสม<br>เรียกไรเดอร์ในระบบได้ (ถ้ามีไรเดอร์ในพื้นที่)<br>ราคาคงที่ 299 บาท/เดือน</td>
<td><b>ไม่ได้พาลูกค้าใหม่มาเอง</b> เหมือนแอปส่งอาหารใหญ่ ร้านต้องชวนลูกค้าประจำมาสั่ง (แปะ QR หน้าร้าน แชร์ในกลุ่ม LINE/เพจ)<br>ไม่ได้ส่งอาหารให้ ร้านส่งเอง หรือใช้ไรเดอร์ในระบบ<br>ตอนนี้ลูกค้าจ่ายเงินสดปลายทาง/ที่ร้านเป็นหลัก<br>ไม่รับประกันยอดขาย</td></tr></table>""")}
{sec(3,"ร้านแบบไหนเหมาะ","<ul><li>ร้านที่มีลูกค้าประจำ/ลูกค้าในหมู่บ้าน ออฟฟิศ หอพักใกล้ๆ อยู่แล้ว และอยากให้สั่งง่ายขึ้น</li><li>ร้านที่เสีย GP หนักจากแอปส่งอาหาร อยากมีช่องทางของตัวเองเสริม</li><li>ร้านที่ปัจจุบันรับออเดอร์ทางแชทแล้วจดมือ ตกหล่นบ่อย</li></ul><div class='warn'>ร้านที่ยอดขายแทบมาจากแอปส่งอาหารอย่างเดียวและไม่มีลูกค้าประจำ อาจยังไม่เห็นผลเร็ว ให้บอกตรงๆ อย่าฝืนขาย</div>")}
</div>
<div class="pg">{sec(4,"สคริปต์ 30 วินาที (ตอนเดินเข้าร้าน)","""<div class='say'><b>เปิด:</b> “สวัสดีครับ/ค่ะ พี่เป็นเจ้าของร้านใช่ไหมครับ ขอเวลา 2 นาทีครับ ผม/หนูมีระบบให้ลูกค้าสั่งอาหารผ่าน LINE ให้ร้านโดยไม่หักเปอร์เซ็นต์ครับ”<br>
<b>ถามปัญหา:</b> “ตอนนี้ลูกค้าสั่งทางไหนบ้างครับ มีตกหล่นหรือเสียค่าคอมมิชชันให้แอปบ้างไหม?”<br>
<b>ข้อเสนอ:</b> “ของเราเดือนละ 299 บาทราคาเดียว ทดลองฟรี 1 เดือน เริ่มนับเมื่อมีออเดอร์แรก ถ้าไม่ชอบก็ไม่ต้องจ่ายอะไร”<br>
<b>ปิด:</b> “ขอรูปเมนูกับราคา เดี๋ยวทีมตั้งร้านให้เลย พรุ่งนี้พี่ลองสั่งเองดูได้ครับ ไม่ต้องเสียเงินวันนี้”</div>""")}
{sec(5,"คำถามที่เจอบ่อย","""<div class='qa'><b>“ลูกค้าจะมาจากไหน?”</b><br>ตอบตรงๆ: “ระบบนี้ไม่ได้หาลูกค้าใหม่ให้ แต่ช่วยลูกค้าประจำของพี่สั่งง่ายขึ้นและไม่เสียค่า GP เราช่วยทำ QR ติดหน้าร้านให้”</div>
<div class='qa'><b>“299 บาทแพงไหม?”</b><br>“ถ้าเดือนหนึ่งมีออเดอร์ผ่านระบบแค่ไม่กี่ออเดอร์ ก็คุ้มกว่าจ่าย GP แล้วครับ และลองฟรีเดือนแรก”</div>
<div class='qa'><b>“ยุ่งยากไหม ใช้ไม่เป็น”</b><br>“ใช้แค่ LINE กับมือถือ ทีมตั้งเมนูให้ พี่แค่กดรับออเดอร์ ถ้าติดปัญหาทักมาได้”</div>
<div class='qa'><b>“เงินลูกค้าเข้าที่ไหน?”</b><br>“ตอนนี้ลูกค้าจ่ายเงินสดปลายทางหรือที่ร้าน เงินเป็นของร้านทั้งหมด เราไม่ผ่านมือ”</div>
<div class='qa'><b>“ถ้าเลิกใช้ล่ะ?”</b><br>“ไม่ต่ออายุก็เลิกได้เลย ไม่มีสัญญาผูกมัด ไม่ตัดเงินอัตโนมัติ”</div>
<div class='qa'><b>“ข้อมูลลูกค้าเป็นของใคร?”</b><br>“ข้อมูลออเดอร์เป็นของร้าน เราใช้เพื่อให้บริการเท่านั้น”</div>""")}
{sec(6,"ห้ามพูด","<ul><li>ห้ามรับประกันยอดขายหรือจำนวนลูกค้า</li><li>ห้ามบอกว่า “เป็นแอปส่งอาหารแข่งกับแอปดัง” เราเป็นเครื่องมือรับออเดอร์ของร้านเอง</li><li>ห้ามอ้างลูกค้าหรือร้านที่ใช้อยู่ ถ้ายังไม่มีจริง</li><li>ห้ามเรียกเก็บเงินก่อนช่วงฟรีจบ หรือรับเงินเข้าบัญชีส่วนตัวของเซลล์</li></ul>""")}
</div>
<div class="pg">{sec(7,"เช็กลิสต์เปิดร้านใหม่ (ให้เสร็จในวันเดียว)","""<ul class='ck'><li>ชื่อร้าน คำโปรย ที่อยู่ เบอร์โทรร้าน</li><li>เมนูทั้งหมด ราคา หมวด (ถ่ายรูปอาหารจากมือถือได้เลย)</li><li>ค่าส่ง และใครส่ง (ร้านส่งเอง หรือไรเดอร์ในระบบ)</li><li>รับเงินสดปลายทางหรือไม่</li><li>LINE userId ของเจ้าของร้านเพื่อรับแจ้งออเดอร์ (ให้พิมพ์ “ไอดีฉัน” ในแชท OA)</li><li>ผู้ดูแลระบบสร้างร้าน ได้รหัสผ่านร้าน (แสดงครั้งเดียว ส่งให้เจ้าของทาง LINE ส่วนตัว)</li><li>ถ้ามีเซล: เลือกชื่อเซลล์ที่ช่อง “ตัวแทนขาย” ของร้าน</li><li>ลองสั่งทดสอบ 1 ออเดอร์ให้เจ้าของเห็นแจ้งเตือน แล้วกดจนจบ</li><li>ทำ QR/ลิงก์ร้านให้ ติดหน้าร้านและแชร์ในกลุ่มลูกค้า</li></ul>""")}
{sec(8,"ค่าบริการและการต่ออายุ","""<table><tr><th>เรื่อง</th><th>รายละเอียด</th></tr>
<tr><td>ราคา</td><td>299 บาท/เดือน ราคาเดียวทุกร้าน</td></tr>
<tr><td>ทดลองฟรี</td><td>1 เดือน เริ่มนับเมื่อร้านได้รับออเดอร์แรก</td></tr>
<tr><td>ต่ออายุ</td><td>ร้านสแกน QR พร้อมเพย์ในหลังร้านจ่าย 299 บาท แล้วกด “แจ้งโอนแล้ว” ผู้ดูแลตรวจยอดแล้วกดยืนยัน ระบบต่อให้ 30 วัน</td></tr>
<tr><td>แจ้งเตือน</td><td>ระบบเตือนทาง LINE ก่อนหมด 7 วัน และเมื่อหมด (ลูกค้าจะสั่งไม่ได้จนกว่าจะต่อ)</td></tr></table>""")}
{sec(9,"สำหรับตัวแทนขาย","""<ul><li>ได้ส่วนแบ่ง <b>99 บาทต่อร้านต่อเดือน</b> ทุกครั้งที่ร้านที่คุณหามาจ่ายค่าบริการแล้ว (ช่วงฟรีไม่มีส่วนแบ่ง)</li><li>ระบบบันทึกส่วนแบ่งให้อัตโนมัติเมื่อผู้ดูแลกดยืนยันการต่ออายุ และแจ้งทาง LINE</li><li>ดูยอดค้างรับและรายชื่อร้านของตัวเองได้ที่หน้า /shop ด้วยรหัสตัวแทน</li><li>ผู้ดูแลโอนส่วนแบ่งให้เป็นรอบ (เช่นเดือนละครั้ง) แล้วกด “จ่ายแล้ว” ในระบบ</li></ul>""")}
</div>
<div class="pg">{sec(10,"ข้อตกลงการให้บริการ (ฉบับร่างสั้น)","""<ol><li><b>บริการ:</b> ระบบรับออเดอร์อาหารผ่าน LINE ให้ร้านค้า ประกอบด้วยหน้าสั่งอาหารของลูกค้า หลังร้านสำหรับจัดการออเดอร์/เมนู และการแจ้งเตือนทาง LINE</li>
<li><b>ค่าบริการ:</b> 299 บาทต่อ 30 วัน ไม่มีค่าแรกเข้า ไม่หักเปอร์เซ็นต์จากยอดขาย ทดลองฟรี 1 เดือนนับจากออเดอร์แรก</li>
<li><b>การชำระเงิน:</b> ร้านชำระค่าบริการด้วยการโอนพร้อมเพย์เข้าบัญชีของผู้ให้บริการ แล้วแจ้งโอนในระบบ ผู้ให้บริการตรวจยอดแล้วต่ออายุ ไม่มีการตัดเงินอัตโนมัติ</li>
<li><b>การหมดอายุ:</b> เมื่อหมดอายุ ลูกค้าจะสั่งอาหารจากร้านไม่ได้จนกว่าจะต่ออายุ ข้อมูลของร้านยังอยู่ครบ</li>
<li><b>การยกเลิก:</b> ร้านเลิกใช้ได้ทุกเมื่อโดยไม่ต่ออายุ ไม่มีค่าปรับ ค่าบริการที่ชำระแล้วสำหรับรอบที่กำลังใช้อยู่ไม่คืน เว้นแต่ระบบใช้งานไม่ได้ต่อเนื่องเป็นเวลานานโดยความผิดของผู้ให้บริการ</li>
<li><b>ข้อมูล:</b> ข้อมูลเมนู ออเดอร์ และลูกค้าเป็นของร้าน ผู้ให้บริการใช้เท่าที่จำเป็นเพื่อให้บริการ ไม่ขายหรือเปิดเผยแก่บุคคลอื่น และร้านต้องดูแลข้อมูลลูกค้าตามกฎหมายคุ้มครองข้อมูลส่วนบุคคล</li>
<li><b>ความรับผิดชอบของร้าน:</b> คุณภาพอาหาร ราคา การจัดส่งโดยร้าน และการรักษารหัสผ่านร้านเป็นหน้าที่ของร้าน</li>
<li><b>ข้อจำกัด:</b> ผู้ให้บริการไม่รับประกันยอดขาย จำนวนลูกค้า หรือการทำงานต่อเนื่องตลอดเวลา และไม่รับผิดชอบความเสียหายทางอ้อม</li>
<li><b>การเปลี่ยนแปลง:</b> หากเปลี่ยนราคาหรือเงื่อนไข จะแจ้งร้านล่วงหน้าอย่างน้อย 30 วัน</li></ol>
<div class='warn'>นี่เป็นร่างเพื่อใช้เป็นแนวทางเท่านั้น ไม่ใช่คำปรึกษาทางกฎหมาย ก่อนใช้จริงควรให้ผู้รู้กฎหมายตรวจ และปรับชื่อผู้ให้บริการ/ที่อยู่/ข้อมูลติดต่อให้ตรงตัวจริง (เช่น หากรับเงินในนามธุรกิจ ต้องพิจารณาเรื่องภาษีและการออกใบเสร็จ)</div>""")}
</div>
<div class="pg">{sec(11,"ตารางติดตามร้านที่เสนอ","""<table><tr><th>ชื่อร้าน</th><th>เบอร์/LINE</th><th>วันที่เสนอ</th><th>สถานะ</th><th>นัดครั้งถัดไป</th></tr>
""" + "<tr><td>&nbsp;</td><td></td><td></td><td></td><td></td></tr>"*14 + "</table><p class='small'>สถานะ: สนใจ / ส่งเมนูแล้ว / ตั้งร้านแล้ว / มีออเดอร์แรก / จ่ายแล้ว / ไม่สนใจ (บันทึกเหตุผล)</p>")}
<p class="small" style="margin-top:14px">ติดต่อทีมงาน: LINE ครัวอร่อยสั่งง่าย {OA}</p>
</div>"""
open("kit.html","w",encoding="utf-8").write(kit)
