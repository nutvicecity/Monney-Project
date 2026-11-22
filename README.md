# บอท LINE เขียนคอนเทนต์ขายของ (Claude AI)

บอท LINE OA แบบสมัครสมาชิกรายเดือน สำหรับแม่ค้าออนไลน์ที่ขายบน Shopee, Lazada และ TikTok Shop
ลูกค้าส่ง **รูปสินค้า** หรือ **คำอธิบายสินค้า** แล้วได้รับกลับมาทันที:

- 📌 ชื่อสินค้าติด SEO 3 แบบ
- 📝 แคปชันขาย
- 🎬 สคริปต์คลิปสั้น 15–30 วินาที
- #️⃣ แฮชแท็ก 10–15 แท็ก

## ระบบที่ทำงานให้อัตโนมัติ

| ส่วน | สิ่งที่ระบบทำ |
|---|---|
| ลูกค้าใหม่ | กดเพิ่มเพื่อนแล้วได้ทดลองใช้ฟรี 7 วันทันที |
| ให้บริการ | ส่งรูปหรือข้อความไปให้ Claude แล้วตอบกลับในแชท |
| รับเงิน | ลูกค้าพิมพ์ `สมัคร` แล้วได้ลิงก์ QR PromptPay จาก Omise พอจ่ายเสร็จระบบเปิดสิทธิ์และแจ้งใน LINE เอง |
| หมดอายุ | แจ้งให้ลูกค้าพิมพ์ `สมัคร` (ถ้ายังไม่ได้ตั้งค่า Omise ระบบจะใช้โหมดตรวจสลิปเอง) |
| คุมต้นทุน | จำกัดการใช้ต่อวัน (ทดลอง 10 ครั้ง, สมาชิก 60 ครั้ง) |
| รายงาน | `/admin/stats` แสดงจำนวนผู้ใช้ สมาชิกที่จ่ายเงิน รายได้เดือนนี้ และ token ที่ใช้ |

คำสั่งในแชท: `สถานะ`, `สมัคร`, `ช่วยเหลือ`

## ติดตั้ง

1. สร้าง Messaging API channel ที่ [LINE Developers Console](https://developers.line.biz/console/)
   แล้วคัดลอก **Channel secret** และ **Channel access token**
2. สร้าง API key ที่ [Claude Console](https://console.anthropic.com/)
3. คัดลอก `.env.example` เป็น `.env` แล้วกรอกค่าให้ครบ (ตั้ง `ADMIN_TOKEN` เป็นข้อความสุ่มยาว ๆ)
4. รันบนเครื่อง:

   ```bash
   python -m venv .venv && . .venv/bin/activate
   pip install -r requirements.txt
   set -a && . ./.env && set +a
   uvicorn app.main:app --port 8000
   ```

5. เปิดให้ LINE เข้าถึงเครื่องได้ (เช่น `ngrok http 8000`) แล้วตั้ง **Webhook URL** ใน LINE Console เป็น
   `https://<โดเมน>/callback` จากนั้นเปิด "Use webhook" และปิด "Auto-reply messages"

### Deploy ขึ้นเซิร์ฟเวอร์จริง

มี `Dockerfile` ให้แล้ว ใช้ได้กับ Railway, Render, Fly.io หรือ Google Cloud Run
ต้องต่อ volume ไว้ที่ `/data` เพื่อให้ฐานข้อมูล SQLite ไม่หายตอน deploy ใหม่

## รับเงินอัตโนมัติด้วย Omise

1. สมัคร [Omise](https://dashboard.omise.co/) แล้วเปิดใช้ PromptPay
2. ตั้งค่าใน `.env`
   - `OMISE_SECRET_KEY`: ช่วงทดสอบใช้ `skey_test_...` พอใช้จริงค่อยเปลี่ยนเป็น `skey_...`
   - `PUBLIC_BASE_URL`: ที่อยู่ HTTPS ของเซิร์ฟเวอร์ เช่น `https://mybot.example.com`
3. ใน Omise Dashboard ตั้ง Webhook endpoint เป็น `https://<โดเมน>/webhooks/omise`

ขั้นตอนที่เกิดขึ้น:

```
ลูกค้าพิมพ์ "สมัคร" → ระบบสร้าง charge PromptPay ที่ Omise → ส่งลิงก์ /pay/<token> ให้ลูกค้าใน LINE
ลูกค้าเปิดลิงก์ → เห็น QR → สแกนจ่ายด้วยแอปธนาคาร
Omise ส่ง webhook มา → ระบบถาม Omise อีกรอบว่าจ่ายแล้วจริงไหม → เปิดสิทธิ์ 30 วัน → แจ้งลูกค้าใน LINE
```

ระบบความปลอดภัยและกันพลาด:
- **ไม่เชื่อข้อมูลใน webhook:** ระบบใช้แค่ charge id จาก webhook แล้วดึงสถานะจริงจาก Omise ด้วย secret key ทุกครั้ง
  และต้องตรงกับที่ระบบบันทึกไว้ทั้งยอดเงิน (สตางค์) สกุลเงิน และ LINE user id ถึงจะเปิดสิทธิ์
- **ไม่เปิดสิทธิ์ซ้ำ:** ถ้า Omise ส่ง webhook ซ้ำ charge เดิมจะไม่ถูกนับเป็นเงินเข้าสองครั้ง
- **ถ้า webhook ไม่มา:** หน้า `/pay/<token>` จะเช็กสถานะกับ Omise เองทุก 10 วินาที
  และแอดมินเรียก `/admin/reconcile` เพื่อเช็ก charge ที่ค้างอยู่ทั้งหมดได้
- **พิมพ์ `สมัคร` ซ้ำ:** ภายใน 60 นาที ระบบจะส่ง QR เดิมให้ ไม่สร้าง charge ใหม่

> ⚠️ ตอนเขียนโค้ดนี้ผมเปิดเอกสาร Omise ไม่ได้ (เครือข่ายถูกปิด) จึงเขียนตาม Omise API มาตรฐาน
> (`POST /charges` ที่มี `source[type]=promptpay`, QR อยู่ที่ `source.scannable_code.image.download_uri`, webhook `charge.complete`)
> **ก่อนเปิดใช้จริง ให้ทดสอบด้วย test key ให้ครบหนึ่งรอบ** ตั้งแต่สร้าง QR ไปจนถึงทำให้ charge เป็นสถานะจ่ายแล้วในโหมดทดสอบของ Omise
> แล้วดูว่าบอทแจ้ง "ได้รับชำระเงินแล้ว" ใน LINE จริง

## สั่งงานแอดมินผ่านแชท LINE

1. พิมพ์ `ไอดีฉัน` ในแชทบอท แล้วคัดลอกไอดีที่ได้ (ขึ้นต้นด้วย `U`)
2. ใส่ใน Railway → Variables: `ADMIN_LINE_USER_ID` = ไอดีนั้น แล้ว Redeploy
3. จากนั้นพิมพ์คำสั่งเหล่านี้ในแชทบอทได้ (เฉพาะไอดีแอดมินเท่านั้น):

| คำสั่ง | ทำอะไร |
|---|---|
| `แอดมิน` | ดูรายการคำสั่ง |
| `รายงาน` | สมาชิก รายได้ และการใช้งานเดือนนี้ |
| `คลิป` | สร้างคลิปการตลาดใหม่ทันที (1–2 นาที) |
| `ตั้งเมนู` | ติดตั้งเมนู 3 ปุ่มด้านล่างแชท (วิธีใช้ · สถานะ · สมัครสมาชิก) |

## คลิปการตลาดอัตโนมัติ

ทุกวันเวลา `MARKETING_HOUR` (ค่าเริ่มต้น 08:00 น. เวลาไทย) บอทจะ:
1. ให้ AI คิดสคริปต์เดโม 15 วินาที เปลี่ยนหมวดสินค้าทุกวันและไม่ซ้ำของเดิม
2. วาดภาพและทำวิดีโอแนวตั้ง 9:16 (เปิดด้วยประโยคดึงความสนใจ → ตัวอย่างข้อความที่แม่ค้าพิมพ์ → ผลลัพธ์จาก AI → ชวนเพิ่มเพื่อน LINE)
3. ส่งวิดีโอพร้อมแคปชันและแฮชแท็กสำหรับโพสต์ ไปที่ LINE ของแอดมิน

งานที่เหลือให้แอดมินทำ: กดค้างที่วิดีโอ → บันทึก → อัปโหลดลง TikTok / Reels / Shorts แล้ววางแคปชัน
(การโพสต์อัตโนมัติต้องได้รับอนุมัติ TikTok Content Posting API ก่อน ระบบจึงยังไม่ได้ทำส่วนนี้)
คลิปเก็บอยู่ใน Volume ที่ `/data/media/`

## ไฟล์แบรนด์

- `brand/logo-1040.png` — รูปโปรไฟล์ LINE OA (อัปโหลดเองใน LINE OA Manager → ตั้งค่าบัญชี)
- `brand/rich-menu.png` — ภาพเมนูด้านล่างแชท (คำสั่ง `ตั้งเมนู` ติดตั้งให้อัตโนมัติ)

## งานแอดมิน (เดือนละ ~20 นาที)

```bash
# ดูภาพรวม
curl -H "Authorization: Bearer $ADMIN_TOKEN" https://<โดเมน>/admin/stats

# เช็ก charge Omise ที่ค้างอยู่ (กันกรณี webhook หาย)
curl -X POST -H "Authorization: Bearer $ADMIN_TOKEN" https://<โดเมน>/admin/reconcile

# โหมดไม่มี Omise: ดูสลิปที่รอตรวจ (ตรวจยอดเงินในแอปธนาคาร)
curl -H "Authorization: Bearer $ADMIN_TOKEN" https://<โดเมน>/admin/slips

# เปิดสิทธิ์ 1 เดือน (ระบบจะแจ้งลูกค้าใน LINE ให้เอง)
curl -X POST -H "Authorization: Bearer $ADMIN_TOKEN" -H "Content-Type: application/json" \
  -d '{"user_id": "Uxxxxxxxx", "months": 1}' https://<โดเมน>/admin/activate
```

`/admin/activate` ยังใช้ได้เสมอ เช่น ตอนลูกค้าโอนตรงหรือตอนแจกสิทธิ์ฟรี

## ตั้งค่าโมเดล AI

ใส่ key อย่างน้อย 1 ตัว:

| ตั้งค่า | ข้อความ | รูปภาพ |
|---|---|---|
| `DEEPSEEK_API_KEY` อย่างเดียว | DeepSeek (`deepseek-flash`) | DeepSeek (`deepseek-flash`) |
| `DEEPSEEK_API_KEY` + `DEEPSEEK_VISION=false` | DeepSeek | ❌ บอทขอให้ลูกค้าพิมพ์คำอธิบายแทน |
| `DEEPSEEK_API_KEY` + `ANTHROPIC_API_KEY` | DeepSeek | Claude (หรือ DeepSeek ก่อน ถ้าเปิด `DEEPSEEK_VISION`) |
| `ANTHROPIC_API_KEY` อย่างเดียว | Claude | Claude |

- ค่าเริ่มต้น `DEEPSEEK_MODEL=deepseek-flash` และ `DEEPSEEK_VISION=true` ส่งรูปให้ DeepSeek ในรูปแบบ OpenAI (`image_url` + base64 data URL)
- ถ้ารูปใช้โมเดลคนละตัวกับข้อความ ให้ตั้ง `DEEPSEEK_VISION_MODEL`
- ถ้า DeepSeek อ่านรูปไม่สำเร็จ ระบบจะลองต่อด้วย Claude (ถ้ามี key) ถ้าไม่มี key จะขอให้ลูกค้าพิมพ์คำอธิบายแทน


- ค่าเริ่มต้นคือ `CLAUDE_MODEL=claude-opus-5-5` และ `CLAUDE_EFFORT=low` เพราะงานนี้สั้นและต้องการตอบให้เร็ว
- ถ้าอยากลดต้นทุนต่อครั้ง ลองเปลี่ยนเป็น `claude-sonnet-5-5` หรือ `claude-haiku-5-5` แล้วเทียบคุณภาพงานกับตัวอย่างจริงก่อนใช้
- ถ้าตัวกรองความปลอดภัยปฏิเสธคำขอ ระบบจะลองซ้ำกับโมเดลสำรองให้เอง (server-side fallback)

## ทดสอบ

```bash
pip install -r requirements.txt
python -m pytest -q
```

## โครงสร้างโค้ด

```
app/
  main.py      FastAPI: /callback (LINE webhook), /webhooks/omise, /pay/*, /admin/*
  handlers.py  ตรรกะบอท: คำสั่ง ช่วงทดลองใช้ การจำกัดการใช้ และสลิป
  ai.py        prompt และการเรียก Claude API
  marketing.py คลิปการตลาดรายวัน: AI เขียนสคริปต์ → ทำวิดีโอ → ส่งให้แอดมิน
  media.py     วาดภาพและทำวิดีโอ (ฟอนต์ไทย + ffmpeg), เมนูด้านล่างแชท และโลโก้
  payments.py  ขั้นตอนรับเงิน: สร้าง QR ตรวจสอบการจ่าย และเปิดสิทธิ์
  omise.py     ตัวเรียก Omise API
  line_api.py  ตรวจลายเซ็น LINE, reply/push และโหลดรูป
  db.py        SQLite: ผู้ใช้ การชำระเงิน สลิป และสถิติ
  config.py    อ่านค่าจาก environment variables
tests/         pytest (จำลอง LINE, Claude และ Omise API)
```
