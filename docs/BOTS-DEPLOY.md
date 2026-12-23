# ย้ายบอท 2 ตัว (แคปชั่นขายดี + อสังหา) จาก Railway ไป DigitalOcean

เครื่อง: droplet **monney-bots** (สิงคโปร์, 1 vCPU / 2 GB) แยกจากเครื่องแอปสั่งอาหาร **food-order-app-2 (ห้ามแตะ)**
ไม่ต้องเข้า Console: ทุกอย่างทำผ่าน GitHub Actions (กุญแจ SSH ของเครื่องนี้รันได้แค่สคริปต์ `deploy/bots-ssh.sh`)

## ส่วนประกอบ
| ไฟล์ | หน้าที่ |
|---|---|
| `deploy/docker-compose.yml`, `Caddyfile` | บอท 2 ตัว + Caddy (HTTPS อัตโนมัติด้วยโดเมน sslip.io ตาม IP เครื่อง) |
| `deploy/bots-cloud-init.yaml` + `make-cloud-init.py` | ตั้งเครื่องใหม่ครั้งแรก (Docker, swap, ใส่กุญแจสาธารณะ) |
| `/opt/caddy-extra/*.caddy` (บนเครื่อง ไม่อยู่ใน repo) | เว็บอื่นที่รันบนเครื่องนี้ด้วย เช่น HydroPulse · deploy ไม่ทับโฟลเดอร์นี้ |
| `deploy/domains.conf` | ชื่อโดเมนจริงของแต่ละบอท (ใช้เมื่อ DNS ชี้มาแล้ว) |
| `deploy/bots-ssh.sh` | คำสั่งเดียวที่กุญแจ GitHub ทำได้: `deploy`, `env`, `restore`, `status`, `logs` |
| `.github/workflows/deploy-bots.yml` | ส่งโค้ด/ค่าลับขึ้นเครื่อง (ทำเองเมื่อ merge โค้ดบอทเข้า main) |
| `.github/workflows/move-bot-db.yml` | ดึงฐานข้อมูลจาก Railway (`/admin/backup`) ไปใส่เครื่องใหม่ |

## GitHub Secrets ที่ต้องมี
`BOTS_HOST` (IP เครื่อง) · `BOTS_SSH_KEY` (กุญแจส่วนตัว) · `BOTS_ENV_SELLER` · `BOTS_ENV_REALESTATE` (ข้อความจาก Railway → Variables → Raw Editor ของแต่ละบอท)
ย้ายฐานข้อมูลใช้ `ADMIN_TOKEN` ที่อยู่ใน `BOTS_ENV_*` อยู่แล้ว (ตัวแปรต้องชื่อ `ADMIN_TOKEN` ตรง ๆ)

## โหมดทดสอบ / โหมดจริง
ตอนส่งค่าลับโดยไม่ติ๊ก `live` ระบบปิด `MARKETING_DAILY` และ `REMINDERS_DAILY` ให้ เพราะ Railway ยังรันบอทตัวเดียวกันอยู่
ไม่งั้นลูกค้าจะได้ข้อความเตือน/คลิปซ้ำสองชุด ติ๊ก `live` เฉพาะหลังย้าย Webhook ของ LINE มาแล้ว และ `PUBLIC_BASE_URL` ถูกตั้งเป็นโดเมนใหม่ให้อัตโนมัติ

## ลำดับย้าย
1. สร้างเครื่อง + secrets → รัน **Deploy bots** (ติ๊ก send_env, ไม่ติ๊ก live) → เปิด `https://seller.<IP>.sslip.io/health`
2. รัน **Move bot database** ของแต่ละบอท (ทดสอบ)
3. ย้าย Webhook: LINE `/callback` และ Omise `/webhooks/omise` ไปโดเมนใหม่ (ทีละบอท) ทดสอบส่งข้อความ
4. รัน **Move bot database** อีกรอบ แล้วรัน **Deploy bots** พร้อมติ๊ก `live`
5. ดูผ่านอย่างน้อย 2–3 วัน แล้วค่อยปิด Railway

## ใช้โดเมนของตัวเอง (nutlab.in.th)
ชื่อโดเมนจริงอยู่ใน `deploy/domains.conf` ตอนนี้: แคปชั่นขายดี = `caption.nutlab.in.th` และ `nutlab.in.th`, อสังหา = `baan.nutlab.in.th`
`nutlab.in.th` เปิดมาเจอโฮมเพจ Nutlab (`app/home.py`) ส่วนหน้าแคปชั่นขายดีบนชื่อนี้อยู่ที่ `/caption` (`/checkout` `/refund` `/terms` `/privacy` ใช้ได้เหมือนเดิม) ชื่อที่เป็นโฮมเพจตั้งด้วย `HOME_HOSTS` (ค่าเริ่มต้น `nutlab.in.th www.nutlab.in.th`) ถ้าอยากให้ `nutlab.in.th` กลับไปเป็นหน้าแคปชั่นเหมือนเดิม ใส่ `HOME_HOSTS=none` ใน `BOTS_ENV_SELLER_EXTRA` แล้วรัน Deploy bots
1. ตั้ง A record ที่ THNIC: `caption`, `baan` และ `@` ชี้ไปที่ IP เครื่อง (ค่าเดียวกับ secret `BOTS_HOST`)
2. รัน **Deploy bots** ติ๊ก `send_env` (ติ๊ก `live` ด้วยถ้าบอทรันจริงบนเครื่องนี้อยู่แล้ว) ชื่อที่ DNS ยังไม่ชี้มาจะถูกข้ามพร้อมคำเตือน ชื่อ sslip.io เดิมยังใช้ได้ตลอด
3. เปิด `https://caption.nutlab.in.th/health` แล้วย้าย Webhook: LINE `/callback` ของแต่ละบอท และ Omise `/webhooks/omise` ไปชื่อใหม่
ที่อยู่บนหน้าเว็บมาจาก `BUSINESS_ADDRESS` และชื่อ-นามสกุลเจ้าของมาจาก `OWNER_NAME` ใน `BOTS_ENV_SELLER` / `BOTS_ENV_REALESTATE` (หรือ `BOTS_ENV_SELLER_EXTRA`)
