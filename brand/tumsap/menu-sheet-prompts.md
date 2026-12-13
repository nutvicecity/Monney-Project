# Prompt สร้างภาพเมนูร้านเติมทรัพย์ (ตามสั่ง อ.ท่าคันโท) — 3 ภาพ 30 เมนู

ภาพละ **10 เมนูรวมในภาพเดียว** (ประหยัดโควต้า) ผมจะตัดแยกเป็น 30 รูปให้เอง เอาไปให้ AI ตัวไหนก็ได้ (ChatGPT, Gemini, Midjourney, Flux, Ideogram)
prompt เป็นภาษาอังกฤษเพราะโมเดลภาพเข้าใจแม่นกว่า ส่วนคำอธิบายเป็นภาษาไทย

> เมนูและราคายังเป็นร่างที่รอคุณยืนยัน ถ้าแก้เมนู ให้แก้ prompt ของช่องนั้นให้ตรงกัน

---

## 1. กติกา (สำคัญกว่าตัว prompt)

| เรื่อง | ต้องเป็นแบบนี้ | เพราะ |
|---|---|---|
| **ผัง** | **5 คอลัมน์ × 2 แถว = 10 ช่อง** เท่ากันทุกช่อง ช่องละ 1 จาน | ผมตัดตามเส้นตารางตายตัว |
| **สัดส่วนภาพ** | **5:2** (กว้างกว่าสูง เช่น 3200×1280 หรือ 2560×1024) ทำให้แต่ละช่องเป็นจัตุรัส | ถ้าเครื่องมือทำ 5:2 ไม่ได้ ดูข้อ 4 |
| **มุมถ่าย** | **มองตรงจากด้านบน (top-down 90°)** ทุกจาน รวมทั้งชามซุป | ให้ทุกช่องดูเป็นชุดเดียวกันและตัดง่าย |
| **ตำแหน่งจาน** | จานอยู่กึ่งกลางช่อง เหลือขอบว่าง 15% รอบจาน ห้ามจานล้ำเส้นช่อง | แอปแสดงรูปเป็น **วงกลม** ขอบจะโดนตัด |
| **ขนาดจาน** | ทุกจานขนาดใกล้เคียงกัน | ถ้าจานใหญ่เล็กต่างกันมาก ภาพในแอปจะดูไม่เป็นชุด |
| **พื้นหลัง** | โต๊ะไม้อุ่นเรียบๆ ผืนเดียวกันทั้งภาพ ไม่มีเส้นแบ่ง ไม่มีกรอบ | ตัดแล้วขอบสะอาด |
| **ห้ามมี** | ตัวหนังสือ ตัวเลข โลโก้ ลายน้ำ มือ คน ใบหน้า ป้ายชื่อเมนู | ใช้ซ้ำได้ ไม่แปลก |
| **จาน** | จานเมลามีนหรือเซรามิกขาวเรียบๆ แบบร้านตามสั่ง ไม่หรูเกินจริง | ลูกค้าได้ของจริงต้องไม่ต่างจากภาพมาก |

### 1.1 ข้อความโครงภาพ (ใส่ต้นทุก prompt)

```
A single photorealistic overhead food photograph arranged as a strict grid of exactly 10 separate dishes:
5 columns and 2 rows, all 10 cells equal in size, each cell holding exactly one dish served on its own plate or bowl.
Dishes are evenly spaced with wide gaps of plain warm wooden table between them, none touching, none overlapping,
every dish centered in its cell with about 15% empty margin around it, all plates a similar size.
Shot straight down at 90 degrees, same soft natural window light and same warm wooden table across the whole image.
Plain white melamine or ceramic plates and bowls, simple Thai street-restaurant style.
Cells in reading order, left to right, top row first:
```

### 1.2 ข้อความสไตล์ (ใส่ท้ายทุก prompt)

```
professional food photography, photorealistic, appetizing, fresh, steam rising from hot dishes,
glistening sauces, rich natural warm colors, sharp focus on every dish, consistent lighting across all cells,
no text, no numbers, no labels, no logo, no watermark, no people, no hands, no utensils in hands
```

### 1.3 Negative prompt (ถ้ามีช่อง)

```
text, letters, numbers, labels, watermark, logo, hands, people, faces, cartoon, illustration, painting, 3d render,
plastic look, oversaturated, blurry, merged plates, dishes touching, more or fewer than 10 dishes,
duplicated dish, plate cut off by the edge, grid lines, borders, harsh flash, dark mood
```

> Midjourney: ต่อท้าย `--ar 5:2 --style raw --v 7 --no text, numbers, labels, watermark, hands, people`
> ChatGPT / Gemini: บอกขนาด "wide 5:2 aspect ratio" และต่อท้ายว่า "Exactly 10 dishes, no text anywhere, photorealistic photo, not an illustration."

---

## 2. ภาพที่ 1: จานเดียวขายดี (เมนู 1–10) → ไฟล์ `sheet1.jpg`

```
[ใส่ข้อความโครงภาพข้อ 1.1]

1. (top row, column 1) Pad kra pao moo sap: stir-fried minced pork with holy basil and red chili over steamed white rice, topped with a crispy fried egg with a runny golden yolk, deep brown glossy sauce.
2. (top row, column 2) Pad kra pao gai: stir-fried minced chicken with holy basil and chili over rice with a crispy fried egg, a few green long beans.
3. (top row, column 3) Pad kra pao moo krob: stir-fried crispy pork belly cubes with holy basil and chili over rice with a crispy fried egg, visibly crunchy golden pork.
4. (top row, column 4) Pad kra pao nuea: stir-fried sliced beef with holy basil, chili and red pepper strips over rice with a crispy fried egg.
5. (top row, column 5) Thai pork fried rice (khao pad moo): golden fried rice with pork pieces and egg, a few cucumber slices, a wedge of lime and a pinch of sliced spring onion on the side.
6. (bottom row, column 1) Thai shrimp fried rice (khao pad goong): golden fried rice with plump shrimp, egg, a cucumber slice and a lime wedge.
7. (bottom row, column 2) Pad prik gaeng moo: stir-fried pork with red curry paste, long beans and finely sliced kaffir lime leaf over rice, deep red-orange glossy sauce.
8. (bottom row, column 3) Khao kana moo krob: crispy pork belly stir-fried with Chinese kale (kana) in dark sauce over rice, bright green leaves.
9. (bottom row, column 4) Khao moo tod kratiem: crispy fried garlic pork slices over rice, scattered golden fried garlic, a few cucumber slices and a small cup of chili dipping sauce.
10. (bottom row, column 5) Khao khai jiao moo sap: a puffy golden Thai omelet with minced pork over steamed rice, with a small drizzle of chili sauce.

[ใส่ข้อความสไตล์ข้อ 1.2]
```

---

## 3. ภาพที่ 2: ผัดเส้นและผัดผัก (เมนู 11–20) → ไฟล์ `sheet2.jpg`

```
[ใส่ข้อความโครงภาพข้อ 1.1]

1. (top row, column 1) Pad see ew moo: wide flat rice noodles stir-fried with pork, egg and Chinese kale in dark soy sauce, charred edges, served on a white plate.
2. (top row, column 2) Rad na moo: crispy pan-fried flat noodles topped with a thick glossy gravy, sliced pork and Chinese kale.
3. (top row, column 3) Pad thai goong sod: stir-fried thin rice noodles with large fresh shrimp, tofu, egg and bean sprouts, crushed peanuts, a lime wedge and chives on the side.
4. (top row, column 4) Pad kee mao moo: spicy drunken noodles, wide rice noodles with pork, holy basil, fresh red chili, baby corn and bell pepper, glossy dark sauce.
5. (top row, column 5) Suki nam moo: Thai suki soup in a white bowl, glass noodles, pork slices, egg, cabbage, Chinese kale and spring onion in a clear broth.
6. (bottom row, column 1) Pad pak boong fai daeng: morning glory stir-fried over high heat with garlic and chili, crispy pork pieces, glossy sauce, served on a white oval plate.
7. (bottom row, column 2) Pad kra pao talay: stir-fried mixed seafood (shrimp, squid, mussels) with holy basil, chili and red pepper strips, served over steamed rice.
8. (bottom row, column 3) Khao pad boo: golden crab fried rice with generous lumps of white crab meat, egg, a cucumber slice and a lime wedge.
9. (bottom row, column 4) Mama pad moo sap: stir-fried instant noodles with minced pork, egg and green onion, glossy and slightly spicy looking.
10. (bottom row, column 5) Khao khai khon goong: rice topped with creamy soft-scrambled eggs and plump shrimp, a light brown sauce, spring onion on top.

[ใส่ข้อความสไตล์ข้อ 1.2]
```

---

## 4. ภาพที่ 3: กับข้าว (เมนู 21–30) → ไฟล์ `sheet3.jpg`

กับข้าวเป็นจานกลางที่ลูกค้าสั่งคู่กับข้าวสวย ให้ใช้จานเมลามีนวงรีหรือชามขาวเรียบๆ ไม่ต้องมีข้าวในภาพ

```
[ใส่ข้อความโครงภาพข้อ 1.1]

1. (top row, column 1) Pla muek pad khai khem: stir-fried squid rings and flesh with salted egg yolk, a golden creamy crumbly coating, a few chili slices and spring onion, on a white oval plate.
2. (top row, column 2) Yum woon sen: Thai glass noodle salad with minced pork and shrimp, red onion, tomato, celery, chili and a lime-chili dressing, fresh and glossy, on a white plate.
3. (top row, column 3) Tom yum goong: red-orange Thai hot-and-sour soup in a white bowl with large river prawns, mushrooms, lemongrass, galangal, kaffir lime leaves and red chili, steam rising.
4. (top row, column 4) Gaeng jued tao hoo moo sap: clear mild soup with soft tofu, minced pork and glass noodles, spring onion and coriander on top, in a white bowl.
5. (top row, column 5) Pla nin tod kratiem: whole fried tilapia, golden and crispy, topped generously with crispy fried garlic and fresh coriander, on a white oval plate.
6. (bottom row, column 1) Pad pak ruam: mixed vegetable stir-fry with broccoli, carrot, baby corn, cabbage and mushrooms and a little pork, glossy bright colors, on a white plate.
7. (bottom row, column 2) Khai yat sai: stuffed Thai omelet folded around minced pork, tomato and onion, golden and puffy, with a small drizzle of chili sauce.
8. (bottom row, column 3) Peek gai tod nam pla: fried chicken wings glazed with fish sauce, dark golden and glossy, with crispy fried shallots on top.
9. (bottom row, column 4) Tom kha gai: creamy white coconut soup in a white bowl with chicken pieces, mushrooms, galangal slices, lemongrass and a few red chili, coriander on top.
10. (bottom row, column 5) Gaeng keow wan gai: Thai green curry in a white bowl with chicken, Thai eggplant, pea eggplant and a sprig of sweet basil and red chili slices, pale green coconut sauce with a thin oil sheen.

[ใส่ข้อความสไตล์ข้อ 1.2]
```

---

## 5. ถ้า AI ทำตามผังไม่ได้

ลองตามลำดับ

1. **เจนทีละครึ่งภาพ (5 เมนู)** ใช้ผัง 5 คอลัมน์ × 1 แถว สัดส่วน 5:1 ใส่เฉพาะ 5 เมนูของแถวนั้น ได้ 6 ภาพรวม ยังประหยัดกว่าเจนทีละจาน แต่ละภาพต้องมีโต๊ะไม้และแสงเหมือนกัน
2. **ถ้า 5:2 ทำไม่ได้** ใช้ 3:2 หรือ 16:9 ได้ แต่ต้องบอกให้ "5 columns × 2 rows with a lot of empty table space between rows" แล้วภาพต่อจานจะเล็กลง ผมยังตัดได้แต่ความละเอียดต่ำกว่า
3. **ถ้าจานหาย/เกิน/ซ้ำ** เจนใหม่ทั้งภาพ อย่าแก้บางช่อง เพราะแสงจะไม่เข้ากัน
4. **ถ้ารายละเอียดจานเบลอ** ใช้เครื่องมือขยายภาพ (upscale 2×) ก่อนส่งให้ผม

### ความละเอียดที่ควรได้
ต่อ 1 จานจะเหลือประมาณ 400–700 พิกเซล พอสำหรับในแอป (แสดงไม่เกิน ~520px) ถ้าได้ภาพยาว 3000px ขึ้นไปจะคมกว่า

---

## 6. เช็กลิสต์ก่อนส่งให้ผม (ภาพละครั้ง)

- [ ] มีครบ **10 จาน** แยกกัน ไม่ติดกัน
- [ ] จานอยู่กลางช่อง เหลือขอบ ไม่ล้ำเส้นช่อง
- [ ] ไม่มีตัวหนังสือ ตัวเลข ป้าย ลายน้ำ
- [ ] จานทุกใบมองตรงจากด้านบน แสงและโต๊ะเหมือนกัน
- [ ] **ลำดับตรงตามตาราง** (ซ้ายไปขวา แถวบนก่อน) ถ้าจานสลับตำแหน่ง ส่งมาพร้อมบอกว่าช่องไหนเป็นเมนูอะไร ผมจะจับคู่ให้เอง
- [ ] อาหารหน้าตาเหมือนของที่ร้านทำจริง (ดูข้อ 8)

---

## 7. ส่งภาพให้ผม

ส่ง `sheet1.jpg`, `sheet2.jpg`, `sheet3.jpg` ในแชท ผมจะตัดเป็น 30 รูป ย่อเป็น 800×800 แล้วตั้งชื่อตามตาราง

| ภาพ | ช่อง | ชื่อไฟล์ที่ได้ (รหัสเมนู) | เมนู | ราคา |
|---|---|---|---|---|
| 1 | 1 | `kapao-moo` | ผัดกะเพราหมูสับ ไข่ดาว | 50 |
| 1 | 2 | `kapao-gai` | ผัดกะเพราไก่ ไข่ดาว | 50 |
| 1 | 3 | `kapao-moo-krob` | ผัดกะเพราหมูกรอบ ไข่ดาว | 60 |
| 1 | 4 | `kapao-nuea` | ผัดกะเพราเนื้อ ไข่ดาว | 65 |
| 1 | 5 | `khao-pad-moo` | ข้าวผัดหมู | 50 |
| 1 | 6 | `khao-pad-goong` | ข้าวผัดกุ้ง | 65 |
| 1 | 7 | `prik-gaeng-moo` | ผัดพริกแกงหมู | 50 |
| 1 | 8 | `kana-moo-krob` | ข้าวคะน้าหมูกรอบ | 60 |
| 1 | 9 | `moo-tod-kratiem` | ข้าวหมูทอดกระเทียม | 50 |
| 1 | 10 | `khai-jiao` | ข้าวไข่เจียวหมูสับ | 40 |
| 2 | 1 | `pad-see-ew` | ผัดซีอิ๊วหมู | 50 |
| 2 | 2 | `rad-na` | ราดหน้าหมู | 55 |
| 2 | 3 | `pad-thai` | ผัดไทยกุ้งสด | 65 |
| 2 | 4 | `kee-mao` | ผัดขี้เมาหมู | 55 |
| 2 | 5 | `suki-nam` | สุกี้น้ำหมู | 55 |
| 2 | 6 | `pak-boong` | ผัดผักบุ้งไฟแดงหมูกรอบ | 60 |
| 2 | 7 | `kapao-talay` | ผัดกะเพราทะเล | 75 |
| 2 | 8 | `khao-pad-boo` | ข้าวผัดปู | 75 |
| 2 | 9 | `mama-pad` | มาม่าผัดหมูสับ | 50 |
| 2 | 10 | `khai-khon-goong` | ข้าวไข่ข้นกุ้ง | 70 |
| 3 | 1 | `pla-muek-khai-khem` | ปลาหมึกผัดไข่เค็ม | 120 |
| 3 | 2 | `yum-woon-sen` | ยำวุ้นเส้นหมูสับกุ้ง | 80 |
| 3 | 3 | `tom-yum-goong` | ต้มยำกุ้ง (ชาม) | 120 |
| 3 | 4 | `gaeng-jued` | แกงจืดเต้าหู้หมูสับ | 60 |
| 3 | 5 | `pla-nin-tod` | ปลานิลทอดกระเทียม | 120 |
| 3 | 6 | `pad-pak-ruam` | ผัดผักรวมมิตร | 70 |
| 3 | 7 | `khai-yat-sai` | ไข่ยัดไส้ | 70 |
| 3 | 8 | `peek-gai-tod` | ปีกไก่ทอดน้ำปลา | 90 |
| 3 | 9 | `tom-kha-gai` | ต้มข่าไก่ (ชาม) | 90 |
| 3 | 10 | `gaeng-keow-wan` | แกงเขียวหวานไก่ | 80 |

ตัวเสริม (ไม่ต้องมีรูป): ไข่ดาว +10, ไข่เจียว +15, พิเศษ +10, ข้าวสวย 10

---

## 8. ข้อควรระวัง (ร้านจริง)

- ภาพ AI เป็น **ภาพตั้งต้น** เพื่อให้เมนูดูครบก่อนเปิดร้าน ลูกค้าจะได้ของจริงจากครัวร้านเติมทรัพย์ ถ้าหน้าตาต่างจากภาพมาก (เช่น ปริมาณ จาน ผักที่ใส่) ลูกค้าจะรู้สึกไม่ตรงปก
- เมื่อร้านเริ่มขาย แนะนำให้ร้านถ่ายรูปจริง **อย่างน้อยเมนูขายดี 5–10 อย่าง** แล้วอัปโหลดทับในหลังร้าน (แท็บ เมนู แตะกรอบรูป) รูปที่ร้านอัปโหลดจะไม่ถูกระบบเขียนทับ
- ตรวจเงื่อนไขใช้เชิงพาณิชย์ของเครื่องมือสร้างภาพที่ใช้ก่อนนำไปเผยแพร่
