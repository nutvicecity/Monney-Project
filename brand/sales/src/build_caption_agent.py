"""คู่มือตัวแทนของบอท "แคปชั่นขายดี AI" -> ../คู่มือตัวแทน-แคปชั่นขายดี-AI.pdf   Run: python build_caption_agent.py && node shot_caption_agent.js"""
import base64, io, segno
OA, RATE, PRICE, TRIAL = "@543tmnev", 99, 299, 7
def qr(url):
    b = io.BytesIO(); segno.make(url, error="m").save(b, kind="png", scale=10, border=2, dark="#14683A")
    return "data:image/png;base64," + base64.b64encode(b.getvalue()).decode()
def img(p): return "data:image/png;base64," + base64.b64encode(open(p, "rb").read()).decode()
Q, PH = qr(f"https://line.me/R/ti/p/{OA}"), img("assets/partner-page.png")
rows = "".join(f"<td>{n}</td>" for n in (5, 10, 20, 50)); earn = "".join(f"<td><b>{n*RATE:,}</b></td>" for n in (5, 10, 20, 50))
html = f"""<!doctype html><meta charset="utf-8"><style>
*{{margin:0;box-sizing:border-box}}@page{{size:A4;margin:0}}
body{{font-family:'Loma','Noto Sans Thai',sans-serif;color:#1c2a22;background:#fff;font-size:15px;line-height:1.55}}
.pg{{width:794px;height:1123px;padding:34px 52px;position:relative;overflow:hidden;page-break-after:always;background:linear-gradient(170deg,#fff,#F3FAF5 70%)}}
h1{{font-size:38px;line-height:1.2;color:#16794A}}h2{{font-size:22px;color:#16794A;margin:12px 0 6px}}.tag{{display:inline-block;background:#16794A;color:#fff;font-weight:700;padding:5px 16px;border-radius:20px;font-size:16px}}
.sub{{color:#5b6f63;font-size:17px;margin-top:6px}}.card{{background:#fff;border:1px solid #d7e8dc;border-radius:20px;padding:16px 20px;margin:10px 0;box-shadow:0 8px 20px rgba(30,90,60,.07)}}
.big{{background:linear-gradient(180deg,#2EA05A,#16794A);color:#fff;border:0}}.big b{{font-size:44px;line-height:1.1;display:block}}
.row{{display:flex;gap:14px}}.row>*{{flex:1}}ul{{padding-left:20px}}li{{margin:3px 0}}
table{{width:100%;border-collapse:collapse;text-align:center}}td,th{{padding:8px;border-bottom:1px solid #e1eee5}}th{{color:#16794A}}
.step{{display:flex;gap:14px;align-items:flex-start;margin:10px 0}}.n{{flex:none;width:38px;height:38px;border-radius:50%;background:#16794A;color:#fff;font-weight:700;text-align:center;line-height:38px;font-size:19px}}
.chain{{display:flex;align-items:center;gap:8px;justify-content:center;margin:10px 0;flex-wrap:wrap}}.node{{background:#E7F5EC;border:2px solid #2EA05A;border-radius:14px;padding:8px 14px;font-weight:700;text-align:center;font-size:14px}}.node.me{{background:#16794A;color:#fff}}.ar{{color:#16794A;font-size:22px}}
.warn{{background:#FFF7E0;border:1px solid #F0DCA0;border-radius:16px;padding:12px 16px;font-size:14px}}.foot{{position:absolute;left:52px;right:52px;bottom:22px;color:#6b7f72;font-size:12px}}
.ok{{color:#16794A;font-weight:700}}.no{{color:#C81E1E;font-weight:700}}</style>

<div class="pg"><span class="tag">คู่มือตัวแทน</span>
<h1>ขาย “แคปชั่นขายดี AI”<br>รับ {RATE} บาท ทุกคน ทุกเดือน</h1>
<p class="sub">บอทใน LINE ที่ช่วยแม่ค้าเขียนชื่อสินค้า แคปชั่น และสคริปต์คลิป ภายในไม่ถึง 1 นาที</p>
<div class="row" style="margin-top:14px"><div class="card big"><span>ส่วนแบ่งของตัวแทน</span><b>{RATE} บาท</b><span>ต่อคน ต่อเดือนที่จ่ายจริง</span></div>
<div class="card"><span class="m">ค่าสมัครตัวแทน</span><b style="font-size:44px;color:#16794A;display:block;line-height:1.1">0 บาท</b><span>ไม่ต้องซื้อของ ไม่ต้องสต็อก</span></div></div>
<h2>บอทตัวนี้ทำอะไรได้</h2>
<div class="card"><ul><li>แม่ค้าส่ง <b>รูปสินค้า</b> หรือพิมพ์ชื่อสินค้า บอทตอบเป็น ชื่อสินค้าติด SEO 3 แบบ, แคปชั่นพร้อมโพสต์, สคริปต์คลิป TikTok / Reels, และแฮชแท็กที่ใช้ได้เลย</li>
<li>ทดลองใช้ฟรี {TRIAL} วัน หลังจากนั้นสมาชิก {PRICE} บาท/เดือน จ่ายผ่าน QR พร้อมเพย์ในแชท</li>
<li>เหมาะกับแม่ค้าออนไลน์ เจ้าของร้าน และคนที่ต้องโพสต์ขายทุกวันแต่ไม่มีเวลาคิดคำ</li></ul></div>
<h2>คุณได้เท่าไร</h2>
<div class="card"><table><tr><th>ลูกค้าที่จ่ายอยู่</th><th>5 คน</th><th>10 คน</th><th>20 คน</th><th>50 คน</th></tr><tr><td>ได้ต่อเดือน (บาท)</td>{earn}</tr></table>
<p class="sub" style="font-size:13px;margin-top:6px">* คำนวณจาก {RATE} บาท × จำนวนคนที่จ่ายในเดือนนั้น ไม่รวมเดือนทดลองฟรี เป็นตัวอย่างการคำนวณ ไม่ใช่การรับประกันรายได้</p></div>
<h2>เพื่อนชวนเพื่อน ก็เข้าคุณด้วย</h2>
<div class="card"><p>ลูกค้าที่ใช้โค้ดของคุณ ถ้าพิมพ์ “ชวนเพื่อน” แล้วเพื่อนใช้โค้ดของเขา <b>เพื่อนคนนั้นก็นับเป็นสายของคุณ</b> และเพื่อนของเพื่อนต่อไปอีก <b>ทุกชั้น ไม่จำกัด</b> ทุกคนที่จ่าย คุณได้ {RATE} บาท/เดือน (ลูกค้าที่ชวนเพื่อนไม่ได้เงินสด แต่ได้ใช้ฟรีเพิ่ม 7 วัน)</p>
<div class="chain"><div class="node me">คุณ<br>(โค้ดของคุณ)</div><span class="ar">→</span><div class="node">ลูกค้า A</div><span class="ar">→</span><div class="node">เพื่อน B</div><span class="ar">→</span><div class="node">เพื่อนของ B</div><span class="ar">→</span><div class="node">…ต่อไป</div></div>
<p style="text-align:center;color:#16794A;font-weight:700">A, B, … จ่ายทุกคน = คุณได้ {RATE} บาททุกคน</p></div>
<div class="foot">ตัวเลขและเงื่อนไขอาจเปลี่ยนได้โดยแจ้งล่วงหน้า · เอกสารนี้ไม่ใช่สัญญา</div></div>

<div class="pg"><h1 style="font-size:30px">เริ่มทำงานใน 4 ขั้นตอน</h1>
<div class="step"><div class="n">1</div><div><b>รับโค้ดและรหัสผ่านจากผู้ดูแล</b><br>โค้ดของคุณเป็นตัวอักษรอังกฤษ/ตัวเลข เช่น KRUPLOY และรหัสผ่านสำหรับเข้าดูยอด (ผู้ดูแลส่งให้เองเท่านั้น ห้ามแชร์ต่อ)</div></div>
<div class="step"><div class="n">2</div><div><b>ส่งข้อความชวนให้แม่ค้า</b><br>ก๊อปข้อความสำเร็จรูปจากหน้าตัวแทน หรือพิมพ์เองว่า “ใช้ AI เขียนแคปชั่นขายของ ลองฟรี {TRIAL} วัน เพิ่มเพื่อน LINE {OA} แล้วพิมพ์ <b>โค้ด ของคุณ</b>”</div></div>
<div class="step"><div class="n">3</div><div><b>ลูกค้าเพิ่มเพื่อนและพิมพ์โค้ด</b><br>ลูกค้าใหม่ได้ทดลองฟรีเพิ่ม 7 วัน ระบบผูกลูกค้ากับคุณทันที ไม่ต้องกรอกอะไรอีก</div></div>
<div class="step"><div class="n">4</div><div><b>ลูกค้าสมัครสมาชิก คุณได้ส่วนแบ่ง</b><br>ทุกครั้งที่ลูกค้าในสายของคุณจ่ายค่าสมาชิก ระบบบันทึกส่วนแบ่งให้อัตโนมัติ ดูได้ที่หน้าตัวแทน</div></div>
<div class="row" style="margin-top:12px"><div class="card"><b class="ok">✓ นับเป็นส่วนแบ่ง</b><ul><li>ลูกค้าที่ใช้โค้ดคุณและจ่ายเงินจริง</li><li>เพื่อนที่ลูกค้าชวนต่อ ทุกชั้น</li><li>ทุกเดือนที่ลูกค้ายังต่ออายุ</li></ul></div>
<div class="card"><b class="no">✗ ไม่นับ</b><ul><li>ช่วงทดลองใช้ฟรี</li><li>เดือนที่ผู้ดูแลแจกให้ฟรี</li><li>ลูกค้าที่เคยจ่ายแล้วก่อนใช้โค้ด (โค้ดใช้ได้เฉพาะลูกค้าใหม่)</li></ul></div></div>
<h2>หน้าตัวแทน: ดูยอดได้ทุกเมื่อ</h2>
<div class="row"><div style="flex:0 0 220px"><img src="{PH}" style="width:220px;border-radius:18px;border:1px solid #d7e8dc;box-shadow:0 10px 24px rgba(30,90,60,.15)"></div>
<div><ul><li>เปิดลิงก์ <b>/partner</b> ที่ผู้ดูแลให้ แล้วใส่รหัสผ่าน</li><li><b>ยอดค้างโอน</b> = ที่คุณได้ แต่ผู้ดูแลยังไม่ได้โอน</li><li>เห็นจำนวนคนในสาย กี่คนจ่ายอยู่ และได้เท่าไรต่อเดือน</li><li>ตารางลูกค้าแสดงเป็น “เบอร์ลำดับ” ไม่แสดงชื่อหรือข้อมูลส่วนตัว</li><li>มีข้อความสำเร็จรูปให้คัดลอกส่งต่อ</li><li>ลืมรหัสผ่าน ให้ผู้ดูแลออกรหัสใหม่ให้ (รหัสเดิมใช้ไม่ได้ทันที)</li></ul></div></div>
<div class="foot">เก็บรหัสผ่านเป็นความลับ ใครมีรหัสนี้ดูยอดของคุณได้</div></div>

<div class="pg"><h1 style="font-size:30px">การรับเงินและข้อควรรู้</h1>
<div class="card"><b>รับเงินยังไง</b><ul><li>ผู้ดูแลโอนส่วนแบ่งให้คุณเอง (ระบบแค่คำนวณและบันทึกให้) ตามรอบที่ตกลงกัน เช่น เดือนละครั้ง</li><li>เมื่อโอนแล้ว ผู้ดูแลบันทึกในระบบ ยอดค้างโอนบนหน้าตัวแทนจะลดลงตามจริง</li><li>แจ้งเลขบัญชีพร้อมเพย์ของคุณให้ผู้ดูแลล่วงหน้า</li></ul></div>
<div class="card"><b>กติกาที่ควรทำตาม</b><ul><li>บอกข้อมูลจริง: ทดลองฟรี {TRIAL} วัน แล้ว {PRICE} บาท/เดือน ไม่โฆษณาเกินจริง ไม่รับประกันว่าขายดีหรือได้เงินแน่นอน</li><li>ห้ามสแปมแชท/กลุ่ม ห้ามสมัครแทนคนอื่นโดยไม่ได้รับอนุญาต</li><li>ห้ามสมัครผ่านโค้ดตัวเองเพื่อเอาส่วนแบ่ง หรือสร้างบัญชีปลอม ถ้าพบ ผู้ดูแลอาจงดจ่ายและยกเลิกการเป็นตัวแทน</li><li>ห้ามเก็บเงินจากลูกค้าแทนระบบ ลูกค้าจ่ายผ่านบอทเท่านั้น</li></ul></div>
<h2>คำถามที่พบบ่อย</h2>
<div class="card"><b>ต้องจ่ายอะไรไหม?</b> ไม่ต้อง สมัครตัวแทนฟรี<br><b>ลูกค้าเลิกใช้แล้วเป็นยังไง?</b> เดือนที่ไม่จ่ายก็ไม่มีส่วนแบ่ง กลับมาจ่ายเมื่อไร ได้ต่อเมื่อนั้น<br>
<b>เพื่อนของลูกค้าที่ฉันไม่รู้จัก นับให้ด้วยไหม?</b> นับ ถ้าเขาใช้โค้ดชวนเพื่อนของคนในสายคุณ ระบบผูกให้เอง<br>
<b>ลูกค้าลืมพิมพ์โค้ด ทำยังไง?</b> โค้ดใช้ได้ครั้งเดียวและเฉพาะลูกค้าใหม่ที่ยังไม่เคยจ่าย ถ้าลูกค้าจ่ายแล้วจะเพิ่มโค้ดย้อนหลังไม่ได้<br>
<b>ส่วนแบ่งจะเปลี่ยนไหม?</b> ผู้ดูแลอาจปรับเงื่อนไขได้โดยแจ้งล่วงหน้า สายที่หามาแล้วจะยังคงได้ตามเงื่อนไขที่แจ้ง</div>
<div class="card" style="display:flex;gap:20px;align-items:center"><img src="{Q}" style="width:130px;height:130px"><div><b style="font-size:19px;color:#16794A">ลองใช้บอทด้วยตัวเองก่อนขาย</b><br>สแกนเพิ่มเพื่อน LINE {OA} แล้วส่งรูปสินค้าสักรูป จะเข้าใจและขายได้มั่นใจขึ้น</div></div>
<div class="warn">เอกสารนี้เป็นคู่มือแนะนำ ไม่ใช่สัญญา เงื่อนไขการเป็นตัวแทนและการจ่ายเงินให้เป็นไปตามข้อตกลงที่ตกลงกับผู้ดูแล</div>
<div class="foot">แคปชั่นขายดี AI · LINE {OA}</div></div>"""
open("caption-agent-kit.html", "w", encoding="utf-8").write(html)
