# ย้ายบอท 2 ตัว (แคปชั่นขายดี + อสังหา) จาก Railway ไป DigitalOcean

เครื่อง: droplet **monney-bots** (สิงคโปร์, 1 vCPU / 2 GB) แยกจากเครื่องแอปสั่งอาหาร **food-order-app-2 (ห้ามแตะ)**
ไม่ต้องเข้า Console: ทุกอย่างทำผ่าน GitHub Actions (กุญแจ SSH ของเครื่องนี้รันได้แค่สคริปต์ `deploy/bots-ssh.sh`)

## ส่วนประกอบ
| ไฟล์ | หน้าที่ |
|---|---|
| `deploy/docker-compose.yml`, `Caddyfile` | บอท 2 ตัว + Caddy (HTTPS อัตโนมัติด้วยโดเมน sslip.io ตาม IP เครื่อง) |
| `deploy/bots-cloud-init.yaml` + `make-cloud-init.py` | ตั้งเครื่องใหม่ครั้งแรก (Docker, swap, ใส่กุญแจสาธารณะ) |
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
