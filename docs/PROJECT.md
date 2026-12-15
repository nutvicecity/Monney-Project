# สถานะโปรเจกต์ (อ่านไฟล์นี้ก่อนเริ่มงานทุกครั้ง)

อัปเดตล่าสุด: 2026-12-13 · ไฟล์นี้ **ห้ามใส่รหัสผ่าน / token / channel secret / กุญแจส่วนตัว** ใส่ได้แค่ชื่อที่ตั้งและที่เก็บ

## 1. ผลิตภัณฑ์ 4 อย่าง (อย่าปนกัน)

| # | ชื่อ | คืออะไร | โค้ดอยู่ที่ | รันที่ไหน | ขึ้นเซิร์ฟเวอร์ยังไง |
|---|------|---------|-------------|-----------|---------------------|
| A | **ครัวอร่อยสั่งง่าย** (LINE OA @897rxcqa) | ลูกค้าสั่งอาหารใน LINE, ร้านรับออเดอร์ผ่านหน้า /shop, หลายร้านในระบบเดียว | `app/food/`, `Dockerfile.food`, `deploy/` | Droplet `food-order-app-2` (146.190.97.206) `/opt/food/` ผ่าน Docker + Caddy | merge เข้า `main` -> GitHub Actions `deploy-food.yml` สั่ง `update.sh` อัตโนมัติ |
| B | **แคปชั่นขายดี AI** (LINE OA @543tmnev) | บอท LINE เขียนแคปชั่นให้แม่ค้า สมาชิก 299/เดือน ทดลอง 7 วัน | `app/` (ยกเว้น `app/food/`), `Dockerfile` | Railway | merge เข้า `main` -> Railway deploy เอง |
| C | **แอปหลังร้าน (APK)** | WebView ของ A หน้า /shop | `android/`, `.github/workflows/build-apk.yml` | มือถือร้าน | Actions > Build shop APK > ดาวน์โหลด artifact `shop-apk` |
| D | **ชุดขาย/ตัวแทน** | ใบปลิว คู่มือ PDF (ตัวแทน, ร้านค้า) | `brand/sales/` (สร้างด้วย `brand/sales/src/build_*.py` + `shot_*.js`) | ไฟล์ PDF/PNG | ส่งไฟล์ให้คนใช้ |

เว็บ A: https://kruaaroi.duckdns.org (โดเมนฟรี DuckDNS ชี้ 146.190.97.206) · โดเมนเก่า `146-190-97-206.sslip.io` ยังใช้ได้คู่กัน
หน้า A: `/food` (ลูกค้า) · `/shop` (เจ้าของระบบ/ร้าน/ตัวแทน) · `/apply` (สมัครร้านใหม่) · webhook `/callback`
หน้า B: `/partner` (ตัวแทนดูยอด) บน Railway

## 2. กฎเงิน (ธุรกิจ)
- ร้านจ่าย **299 บาท/เดือน**, ไม่มี GP, ใช้ฟรี 1 เดือนนับจากออเดอร์แรก
- ตัวแทนขาย (S) ได้ **99 บาท/ร้าน/เดือน** ทุกร้านในสายบอกต่อ ทุกชั้น (A->B->C...) จ่ายเฉพาะ S คนบนสุด; ร้านที่บอกต่อไม่ได้เงิน
- ร้านใหม่ที่มาจากลิงก์ต้องให้เจ้าของระบบ **อนุมัติ** ก่อนเปิด; สายผูกตอนสมัครเท่านั้น
- ตัวแทน inactive -> 99 กลับเป็นของเจ้าของ
- บอท B ใช้กฎเดียวกัน: ตัวแทนได้ 99 บาทต่อคนที่จ่ายจริง/30 วัน ทุกชั้น; ตัวแทนที่เป็น % แบบเก่า (rate_thb NULL) ยังทำงาน

## 3. โครงโค้ดที่ต้องรู้
- A: FastAPI + SQLite (`app/food/db.py` `FoodDB`), บริการ `service.py`, เส้นทาง `main.py`, หน้าเว็บ `static/{index,shop,apply,rider}.html`
  - ตาราง `applications` (ใบสมัครร้าน), ร้านมี `referred_by`/`agent_id`; รับรหัส: เจ้าของระบบ = `ADMIN_TOKEN` (ใน `/opt/food/.env`), ร้าน = รหัสร้าน, ตัวแทน = รหัสตัวแทน (`who_is()` ใน main.py)
  - ตั้งรหัสเองได้ (เจ้าของ + ร้าน): ปุ่ม "ตั้งรหัสผ่านเอง" → `POST /admin/food/password`; เข้าระบบด้วย ชื่อผู้ใช้ `admin` หรือรหัสร้าน + รหัสที่ตั้ง (ส่งเป็น `ชื่อ:รหัส`), เก็บแบบ scrypt (`shops.pw_hash`, kv `owner_pw`); ผิด 30 ครั้ง/15 นาที/IP = ล็อก
  - ตั้งค่าระบบในแดชบอร์ด (ไม่ต้องเข้า Console): แท็บ ร้านทั้งหมด → ⚙️ ตั้งค่าระบบ = ชื่อระบบ, เลขพร้อมเพย์, LINE userId เจ้าของ (เก็บใน kv `sys_*` ชนะค่าใน .env; เว้นว่าง = กลับไปใช้ .env)
  - ลืมรหัส: ร้าน → เจ้าของกดรีเซ็ตรหัสร้าน; เจ้าของ → เปลี่ยน `ADMIN_TOKEN` ใน .env แล้ว `sh /opt/food/apply.sh` (รหัสที่ตั้งเองจะถูกยกเลิก ใช้ ADMIN_TOKEN ใหม่เข้า แล้วตั้งรหัสใหม่)
  - ลบร้านได้ (`DELETE /admin/food/shops/{id}`; ห้ามมีออเดอร์ค้าง, ห้ามลบร้านสุดท้าย) และแก้ชื่อ/ข้อมูลร้านจากหน้า "ร้านทั้งหมด"
  - ร้านตัวอย่าง: `app/food/seed.py` (kaomankai, noodle, tea); ร้านจริง "เติมทรัพย์" (`tumsap`): `app/food/tumsap.py` + `real_photos/tumsap/` (60 เมนู: ชุดแรก 30 + ชุดที่ 2 อีก 30 มีรูปครบ สร้างจาก brand/tumsap/menu-sheet-prompts-2.md). seed ไม่ทับรูปที่ร้านอัปโหลดเอง
  - หน้าลูกค้ามีปุ่มย้อนกลับของมือถือ (history API)
  - สมัครร้านผ่าน QR: `/api/food/apply-qr.png?ref=` (ref ว่าง = ตรงถึงเจ้าของ ไม่มีตัวแทน, `shop:<id>`, `agent:<id>`), ใบปิดพิมพ์ `/apply/poster?ref=`; QR แสดงในหน้า ร้านทั้งหมด / ตั้งค่าร้าน / หน้าตัวแทน
  - backup: `app/food/backup.py` (zip = food.db + photos/), `deploy/backup.sh`, cron ติดตั้งโดย `update.sh`
- B: `app/db.py` (users.agent, partners.rate_thb/paid_thb/token_hash), `app/handlers.py` (คำสั่งแอดมินใน LINE: `ตัวแทน`, `ตัวแทน เพิ่ม CODE ชื่อ`, `ตัวแทน จ่าย CODE จำนวน`, `ตัวแทน รีเซ็ต CODE`), `app/partner_page.py`
- ทดสอบ: `python -m pytest -q` (141 ผ่าน ณ วันที่อัปเดต)
- README.md มีรายละเอียดการติดตั้ง/การตั้งค่าเพิ่มเติม

- **บอท 2 ตัว (แคปชั่น/อสังหา) กำลังย้ายจาก Railway ไป DigitalOcean (droplet monney-bots)**: รายละเอียดทั้งหมดใน `docs/BOTS-DEPLOY.md` (ผ่าน GitHub Actions ไม่ต้องเข้า Console) · Railway ทดลองหมดราว 22 ธ.ค. · ห้ามแตะ food-order-app-2

## 4. คำสั่งที่ใช้บ่อย (บนดรอปเล็ต หรือ `ssh` จาก PowerShell)
- อัปเดตแอป: `sh /opt/food/update.sh` (ดึง `main`) -- ปกติ Actions ทำให้เอง
- backup เอง: `sh /opt/food/backup.sh` (ปกติ cron รันทุกคืน 20:17 เวลาเซิร์ฟเวอร์ UTC = ตี 3 ไทย, เก็บ `/opt/food/backups/` 14 วัน, log `backup.log`); เจ้าของดาวน์โหลดสำเนาได้ที่ /shop > ร้านทั้งหมด > ดาวน์โหลด backup
- เปลี่ยนโดเมน: `sh /opt/food/set-domain.sh ชื่อโดเมน` แล้ว `docker compose -f /opt/food/docker-compose.yml restart caddy` ถ้า HTTPS ยังไม่ขึ้น
- ดู log: `docker compose -f /opt/food/docker-compose.yml logs --tail 60 app` (หรือ `caddy`)
- seed ร้านจริง: `docker compose -f /opt/food/docker-compose.yml exec app python -m app.food.seed tumsap` (รหัสร้านแสดงครั้งเดียว)

## 5. สิ่งที่ตั้งไว้นอกโค้ด (ผู้ใช้ทำเอง ผมทำแทนไม่ได้)
- LINE Developers: Webhook = `https://kruaaroi.duckdns.org/callback`; **LIFF อยู่ในช่อง LINE Login เลข 2013147807** (ไม่ใช่ช่อง Messaging API) Endpoint = `https://kruaaroi.duckdns.org/food`
- GitHub Secrets (repo): `DROPLET_HOST`, `DEPLOY_SSH_KEY` (กุญแจที่ล็อกให้รันได้แค่ `update.sh` ใน `authorized_keys` ของดรอปเล็ต)
- ไฟล์ `.env` บนดรอปเล็ต: `ADMIN_TOKEN`, `PUBLIC_BASE_URL`, `PROMPTPAY_ID` (ดู "ค้างอยู่")
- Railway (บอท B): ต้องตั้ง `PUBLIC_BASE_URL` เพื่อให้ลิงก์ /partner ถูก

## 6. ค้างอยู่ (เรียงตามความสำคัญ)
1. ตั้ง `ADMIN_TOKEN` ใหม่ (ค่าเก่ารั่วในภาพหน้าจอ / ใน .env เคยว่าง) แล้วรัน `sh /opt/food/apply.sh`
2. รีเซ็ตรหัสผ่านร้านเติมทรัพย์ (รหัสเดิมรั่วในภาพ) แล้วใส่เบอร์/ที่อยู่/ค่าส่งจริง (ตอนนี้ค่าส่ง 20 เป็นค่าสมมติ), ใส่ LINE userId เจ้าของร้าน
3. PR #12 (แอป APK + ตัวบิลด์) รอ merge; รอบแรกของ `build-apk.yml` ยังไม่เคยทดสอบ ต้องดูผลใน Actions
4. ตั้ง `PROMPTPAY_ID` ใน `/opt/food/.env`
5. บอท B: ตั้ง `PUBLIC_BASE_URL` ใน Railway; พิมพ์ `ตัวแทน รีเซ็ต KRUPLOY` เพื่อออกรหัสให้ครูพลอย (ส่งส่วนตัว)
6. ทนายตรวจข้อตกลงร้าน/ตัวแทน; กำหนดรอบจ่ายค่าตอบแทนตัวแทน
7. อัปเดตระบบ Ubuntu บนดรอปเล็ต (102 รายการ) ตอนไม่มีลูกค้า
8. ตรวจโปรแกรมโดเมนฟรี THNIC (.in.th/.co.th ถึง 31 ธ.ค. 2026) ถ้าจะย้ายใช้ `set-domain.sh`
9. ร้านเติมทรัพย์ควรอัปโหลดรูปจริงแทนรูป AI; (ตัวเลือก) ตั้งให้ร้านใหม่เริ่มที่ "ปิดรับออเดอร์"

## 7. กติกาการทำงาน (ต้องทำตามเสมอ)
- ห้ามวางรหัส/token/secret ลงแชทหรือไฟล์; รหัสใส่เองบนเซิร์ฟเวอร์หรือ GitHub Secrets เท่านั้น
- ผู้ช่วย (Claude) **ไม่ merge PR เอง** และไม่เปิด PR ถ้าไม่ได้ขอ; ผู้ใช้เป็นคนกด merge
- ผู้ช่วยแตะ LINE / เซิร์ฟเวอร์ / Railway ตรง ๆ ไม่ได้ (sandbox ถูกบล็อก) ต้องให้ผู้ใช้ทำตามขั้นตอน
- สาขาทำงานปัจจุบัน `ccr-317251aa-b7n7g3`; หลัง PR merge ให้เริ่มสาขาใหม่จาก `main` ล่าสุด
- รูป AI เป็นตัวช่วยเริ่มต้นเท่านั้น ร้านจริงต้องใช้รูปจริง
- อธิบายผู้ใช้เป็นภาษาไทยง่าย ๆ ทีละขั้นสั้น ๆ (ผู้ใช้ไม่ใช่สายเทคนิค)
