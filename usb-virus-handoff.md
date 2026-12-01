# ส่งต่องาน: กำจัดไวรัส USB.EXE และป๊อปอัพ

> คัดลอกทั้งไฟล์นี้ไปวางใน session ใหม่ที่รันบนคอมที่มีปัญหา (แอป Claude desktop → Code)

## สถานการณ์

- เครื่องหลักที่ติดหนักที่สุด: **คอมชื่อ YUTHSARD** (Windows) มี**ป๊อปอัพเด้งตลอด**
- ต้นเหตุคือเสียบแฟลชไดรฟ์ที่มีไวรัสไฟล์ **`USB.EXE`** แล้วไวรัสติดไปยัง**แฟลชไดรฟ์อีกหลายตัว**
- อาการบนแฟลชไดรฟ์: เปิดเข้าไปจะเห็นแค่ `USB` (ไฟล์ .exe ที่ใช้ไอคอนโฟลเดอร์) ต้องกด `USB.EXE` ก่อนถึงจะเห็นไฟล์จริง
- ลักษณะตรงกับไวรัสกลุ่ม **USB worm / shortcut virus / ไวรัสซ่อนไฟล์** ซึ่งทำงานแบบนี้:
  - ซ่อนไฟล์จริง (ตั้งค่า Hidden + System หรือย้ายไปไว้ในโฟลเดอร์ที่ไม่มีชื่อ)
  - สร้าง `USB.EXE` ไว้หลอกให้กด เมื่อกดจะรันไวรัสก่อน แล้วค่อยเปิดโฟลเดอร์จริงให้ดู
  - ฝังตัวในเครื่อง (Run keys, Startup, Task Scheduler, AppData/Temp) และติดไปยังแฟลชไดรฟ์ทุกตัวที่เสียบ
  - บางสายพันธุ์ขโมยรหัสผ่านหรือแอบขุดคริปโต
- **ยังไม่รู้ชื่อสายพันธุ์ที่แน่นอน** และยังไม่ได้ตรวจเครื่องจริงเลย (session เดิมอยู่บนคลาวด์ เข้าถึงเครื่องนี้ไม่ได้)

## สิ่งที่ต้องการให้ทำ

1. **ตรวจเครื่องนี้หาจุดที่ไวรัสฝังตัว** (ให้ดูอย่างเดียวก่อน รายงานผล แล้วถามผู้ใช้ก่อนลบอะไรทุกครั้ง)
   ```
   reg query HKCU\Software\Microsoft\Windows\CurrentVersion\Run
   reg query HKLM\Software\Microsoft\Windows\CurrentVersion\Run
   reg query HKLM\Software\WOW6432Node\Microsoft\Windows\CurrentVersion\Run
   dir "%appdata%\Microsoft\Windows\Start Menu\Programs\Startup" /a
   dir "%programdata%\Microsoft\Windows\Start Menu\Programs\Startup" /a
   schtasks /query /fo LIST /v
   tasklist /v
   wmic process get name,executablepath,commandline
   ```
   ไฟล์ที่ควรสงสัย: `.exe`, `.vbs`, `.js`, `.bat` ใน `%AppData%`, `%LocalAppData%`, `%Temp%`, `%ProgramData%` ที่มีชื่อแปลกๆ หรือถูกเรียกผ่าน `wscript`/`cscript`

2. **หาต้นเหตุของป๊อปอัพ**
   - ถ้าเป็นการแจ้งเตือนจากเว็บ ให้ลบเว็บแปลกๆ ใน `chrome://settings/content/notifications` และ `edge://settings/content/notifications`
   - ตรวจส่วนขยายเบราว์เซอร์ที่ไม่รู้จัก
   - ตรวจโปรแกรมที่เพิ่งติดตั้งใน Apps & features

3. **คำนวณ hash ของ `USB.EXE`** (อย่ารันไฟล์) เพื่อนำไปเช็กที่ virustotal.com ว่าเป็นไวรัสสายพันธุ์ไหน
   ```
   certutil -hashfile E:\USB.EXE SHA256
   ```

4. **กู้ไฟล์ในแฟลชไดรฟ์ทีละตัว** (เปลี่ยน `E:` ให้ตรงกับไดรฟ์จริง)
   ```
   dir E:\ /a /s
   attrib -h -r -s /s /d E:\*.*
   ```
   จากนั้นลบ `USB.EXE`, `autorun.inf` และไฟล์ `.lnk`/`.vbs`/`.js` ที่ผู้ใช้ไม่ได้สร้างเอง ย้ายไฟล์ออกจากโฟลเดอร์ที่ไม่มีชื่อ ก๊อปไฟล์งาน (ไม่เอาไฟล์ .exe) ออกมาเก็บ แล้วฟอร์แมตแฟลชไดรฟ์

5. **แนะนำให้สแกนด้วยโปรแกรมเฉพาะทาง**
   - Microsoft Defender **Offline scan**
   - Malwarebytes และ AdwCleaner (สำหรับป๊อปอัพ)
   - UsbFix (สำหรับไวรัสแฟลชไดรฟ์)

## ข้อควรระวัง

- **ห้ามรัน `USB.EXE`** หรือไฟล์ที่น่าสงสัยเด็ดขาด
- ล้าง**คอมให้เสร็จก่อน** แล้วค่อยล้างแฟลชไดรฟ์ ไม่อย่างนั้นจะติดซ้ำ
- หลังล้างเสร็จ ให้เปลี่ยนรหัสผ่านอีเมล ธนาคาร และโซเชียล **จากเครื่องอื่นหรือมือถือ**
- ปิด AutoPlay และเปิดให้แสดงนามสกุลไฟล์ (File Explorer → View → File name extensions)
- ถ้าล้างแล้วไวรัสยังกลับมา ให้สำรองไฟล์งานแล้วติดตั้ง Windows ใหม่
