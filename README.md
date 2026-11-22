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
| หมดอายุ | แจ้งวิธีโอน PromptPay ให้เอง และถ้าลูกค้าส่งรูปมา ระบบจะบันทึกเป็นสลิปรอตรวจ |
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

## งานแอดมิน (เดือนละ ~20 นาที)

```bash
# ดูภาพรวม
curl -H "Authorization: Bearer $ADMIN_TOKEN" https://<โดเมน>/admin/stats

# ดูสลิปที่รอตรวจ (ตรวจยอดเงินในแอปธนาคาร)
curl -H "Authorization: Bearer $ADMIN_TOKEN" https://<โดเมน>/admin/slips

# เปิดสิทธิ์ 1 เดือน (ระบบจะแจ้งลูกค้าใน LINE ให้เอง)
curl -X POST -H "Authorization: Bearer $ADMIN_TOKEN" -H "Content-Type: application/json" \
  -d '{"user_id": "Uxxxxxxxx", "months": 1}' https://<โดเมน>/admin/activate
```

> ตอนนี้ยังต้องตรวจสลิปและกดเปิดสิทธิ์เอง ขั้นต่อไปคือต่อระบบรับเงินอัตโนมัติ (เช่น Omise PromptPay webhook)
> เพื่อตัดงานส่วนนี้ออก

## ตั้งค่าโมเดล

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
  main.py      FastAPI: /callback (LINE webhook), /admin/*
  handlers.py  ตรรกะบอท: คำสั่ง ช่วงทดลองใช้ การจำกัดการใช้ และสลิป
  ai.py        prompt และการเรียก Claude API
  line_api.py  ตรวจลายเซ็น LINE, reply/push และโหลดรูป
  db.py        SQLite: ผู้ใช้ การชำระเงิน สลิป และสถิติ
  config.py    อ่านค่าจาก environment variables
tests/         pytest (จำลอง LINE และ Claude API)
```
