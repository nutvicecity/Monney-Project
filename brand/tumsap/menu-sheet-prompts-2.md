# Prompt สร้างภาพเมนูร้านเติมทรัพย์ ชุดที่ 2 — 3 ภาพ 30 เมนูใหม่

ชุดนี้ต่อจากชุดแรก (`menu-sheet-prompts.md`, ภาพที่ 1–3 / เมนู 1–30) เพิ่มอีก **3 ภาพ ภาพละ 10 เมนู** รวม 30 เมนูใหม่ (เมนูที่ 31–60)
เอาไปให้ AI ตัวไหนก็ได้ (ChatGPT, Gemini, Midjourney, Flux, Ideogram) prompt เป็นภาษาอังกฤษเพราะโมเดลภาพเข้าใจแม่นกว่า

> **ต้องให้ภาพ "เหมือนเดิม" กับชุดแรก:** ผัง 5×2, มุมถ่ายตรงจากด้านบน, โต๊ะไม้อุ่นผืนเดิม, จานขาวเรียบ, แสงหน้าต่างนุ่ม ทุกอย่างอยู่ในข้อ 1.1–1.2 ด้านล่าง (ตัวเดียวกับชุดแรก) ห้ามแก้
> ถ้าเจนในแชตเดิมที่ทำชุดแรกไว้ ให้พิมพ์ว่า "ทำต่อในสไตล์เดียวกับ 3 ภาพแรก เป๊ะ ๆ ทั้งโต๊ะ แสง และขนาดจาน" ก่อนวาง prompt
> เมนูและราคายังเป็นร่างที่รอเจ้าของร้านยืนยัน ถ้าแก้เมนู ให้แก้ prompt ของช่องนั้นให้ตรงกัน

---

## 1. กติกา (เหมือนชุดแรกทุกข้อ)

| เรื่อง | ต้องเป็นแบบนี้ | เพราะ |
|---|---|---|
| **ผัง** | **5 คอลัมน์ × 2 แถว = 10 ช่อง** เท่ากันทุกช่อง ช่องละ 1 จาน | ตัดตามเส้นตารางตายตัว |
| **สัดส่วนภาพ** | **5:2** (เช่น 3200×1280 หรือ 2560×1024) ให้แต่ละช่องเป็นจัตุรัส | ถ้าทำ 5:2 ไม่ได้ ดูข้อ 5 |
| **มุมถ่าย** | **มองตรงจากด้านบน (top-down 90°)** ทุกจาน รวมทั้งชามซุป | ทุกช่องดูเป็นชุดเดียวกันและตัดง่าย |
| **ตำแหน่งจาน** | กึ่งกลางช่อง เหลือขอบว่าง 15% ห้ามล้ำเส้น | แอปแสดงรูปเป็นวงกลม ขอบจะโดนตัด |
| **ขนาดจาน** | ทุกจานขนาดใกล้เคียงกัน | ให้ดูเป็นชุดเดียวกัน |
| **พื้นหลัง** | โต๊ะไม้อุ่นเรียบ ๆ ผืนเดียวกันทั้งภาพ ไม่มีเส้นแบ่ง ไม่มีกรอบ | ตัดแล้วขอบสะอาด |
| **ห้ามมี** | ตัวหนังสือ ตัวเลข โลโก้ ลายน้ำ มือ คน ใบหน้า ป้ายชื่อเมนู | ใช้ซ้ำได้ ไม่แปลก |
| **จาน** | จานเมลามีนหรือเซรามิกขาวเรียบ แบบร้านตามสั่ง | ของจริงต้องไม่ต่างจากภาพมาก |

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

### 1.3 Negative prompt (ถ้ามีช่อง)

```
text, letters, numbers, labels, watermark, logo, hands, people, faces, cartoon, illustration, painting, 3d render,
plastic look, oversaturated, blurry, merged plates, dishes touching, more or fewer than 10 dishes,
duplicated dish, plate cut off by the edge, grid lines, borders, harsh flash, dark mood
```

> Midjourney: ต่อท้าย `--ar 5:2 --style raw --v 7 --no text, numbers, labels, watermark, hands, people`
> ChatGPT / Gemini: บอกขนาด "wide 5:2 aspect ratio" และต่อท้ายว่า "Exactly 10 dishes, no text anywhere, photorealistic photo, not an illustration."

---

## 2. ภาพที่ 4: จานเดียว ข้าวราดและข้าวผัด (เมนู 31–40) → ไฟล์ `sheet4.jpg`

```
[ใส่ข้อความโครงภาพข้อ 1.1]

1. (top row, column 1) Pad kra pao pla muek: stir-fried squid with holy basil and red chili over steamed rice, topped with a crispy fried egg, glossy brown sauce.
2. (top row, column 2) Pad kra pao goong: stir-fried large shrimp with holy basil and chili over rice with a crispy fried egg.
3. (top row, column 3) Pad kra pao sai krok isan: sliced Isan fermented pork sausage stir-fried with holy basil and chili over rice with a crispy fried egg.
4. (top row, column 4) Thai chicken fried rice: golden fried rice with chicken pieces and egg, cucumber slices and a lime wedge.
5. (top row, column 5) Khao pad naem: fried rice with pink fermented pork sausage, egg, spring onion and dried chili, cucumber slices and lime on the side.
6. (bottom row, column 1) Khao pad kra pao moo: fried rice with minced pork, holy basil, fresh chili and long beans, topped with a crispy fried egg.
7. (bottom row, column 2) Pad prik gaeng gai: stir-fried chicken with red curry paste, long beans and finely sliced kaffir lime leaf over rice, red-orange glossy sauce.
8. (bottom row, column 3) Khao moo daeng: sliced Chinese red barbecued pork with glossy sweet sauce over rice, half a boiled egg, cucumber slices and a little sausage.
9. (bottom row, column 4) Khao moo krob: crispy pork belly slices over steamed rice with dark sweet sauce, cucumber slices and a small cup of chili dip.
10. (bottom row, column 5) Khao gai tod kratiem: golden fried garlic chicken pieces over rice, crispy fried garlic on top, cucumber slices and a small cup of sweet chili sauce.

[ใส่ข้อความสไตล์ข้อ 1.2]
```

---

## 3. ภาพที่ 5: เส้น ก๋วยเตี๋ยว ผัดและราดหน้า (เมนู 41–50) → ไฟล์ `sheet5.jpg`

ก๋วยเตี๋ยวน้ำ 2 ชามแรกให้ใช้ชามขาวและเห็นน้ำซุปจากด้านบน

```
[ใส่ข้อความโครงภาพข้อ 1.1]

1. (top row, column 1) Kuay tiew tom yum moo: red-orange spicy-sour noodle soup in a white bowl with thin rice noodles, minced pork, pork balls, crushed peanuts, morning glory and a lime wedge.
2. (top row, column 2) Kuay tiew nam sai moo: clear-broth noodle soup in a white bowl with rice noodles, sliced pork, pork balls, bean sprouts, spring onion and fried garlic.
3. (top row, column 3) Pad mee korat: thin rice noodles stir-fried in a dark tamarind sauce with pork belly slices, tomato and bean sprouts, on a white plate.
4. (top row, column 4) Pad woon sen: stir-fried glass noodles with egg, minced pork, cabbage, carrot and spring onion, on a white plate.
5. (top row, column 5) Spaghetti kee mao talay: spaghetti stir-fried Thai drunken style with shrimp, squid, holy basil, fresh red chili and baby corn, glossy dark sauce.
6. (bottom row, column 1) Pad see ew gai: wide flat rice noodles stir-fried with chicken, egg and Chinese kale in dark soy sauce, charred edges, on a white plate.
7. (bottom row, column 2) Rad na talay: wide fried noodles topped with thick glossy gravy, shrimp, squid and Chinese kale, in a white bowl.
8. (bottom row, column 3) Pad kana moo krob: Chinese kale stir-fried with crispy pork belly, garlic and red chili in glossy oyster sauce, on a white oval plate.
9. (bottom row, column 4) Pad tua ngok tao hoo: bean sprouts stir-fried with fried tofu cubes, garlic chives and a little egg, on a white plate.
10. (bottom row, column 5) Pad ped pla duk: crispy fried catfish pieces stir-fried in red curry paste with krachai (fingerroot), holy basil and red chili slices, on a white plate.

[ใส่ข้อความสไตล์ข้อ 1.2]
```

---

## 4. ภาพที่ 6: ยำ ตำ ลาบ ของย่าง และแกง (เมนู 51–60) → ไฟล์ `sheet6.jpg`

เป็นกับข้าวจานกลาง ใช้จานเมลามีนวงรีหรือชามขาวเรียบ ๆ ไม่ต้องมีข้าวในภาพ

```
[ใส่ข้อความโครงภาพข้อ 1.1]

1. (top row, column 1) Som tam thai: green papaya salad with tomato, long beans, dried shrimp and peanuts in a white bowl, fresh and glossy.
2. (top row, column 2) Tam pu pla ra: Isan papaya salad with salted black crab and fermented fish sauce, darker brown color, long beans, with raw cabbage and cucumber on the side, white plate.
3. (top row, column 3) Larb moo: Isan minced pork salad with toasted rice powder, chili flakes, shallots, mint leaves and spring onion, with cabbage and long beans on the side, white plate.
4. (top row, column 4) Nam tok moo: grilled pork neck slices tossed with lime-chili dressing, toasted rice powder, shallots and mint, served on a white plate with fresh vegetables.
5. (top row, column 5) Yum talay: Thai mixed seafood salad with shrimp, squid and mussels, shallots, lemongrass, tomato, celery and chili in a lime dressing, on a white plate.
6. (bottom row, column 1) Gai tod samunphrai: golden herb-marinated fried chicken pieces topped with crispy fried shallots, with a small cup of spicy dipping sauce, on a white plate.
7. (bottom row, column 2) Kor moo yang: sliced charcoal-grilled pork neck with charred edges, served on a white plate with a small cup of spicy jaew dipping sauce and fresh cucumber.
8. (bottom row, column 3) Tom saap kra duk moo: Isan spicy-sour pork rib soup in a white bowl, clear reddish broth, galangal, lemongrass, kaffir lime leaves, chili flakes, mint and spring onion on top.
9. (bottom row, column 4) Gaeng som cha om goong: orange-yellow Thai sour curry in a white bowl with fresh shrimp, acacia omelet squares and vegetables, steam rising.
10. (bottom row, column 5) Khai look koei: deep-fried boiled eggs cut in half, golden crispy skin, drizzled with brown tamarind sauce, topped with crispy shallots, cilantro and dried chili, on a white plate.

[ใส่ข้อความสไตล์ข้อ 1.2]
```

---

## 5. ถ้า AI ทำตามผังไม่ได้

1. **เจนทีละครึ่งภาพ (5 เมนู)** ผัง 5 คอลัมน์ × 1 แถว สัดส่วน 5:1 ได้ 6 ภาพ โต๊ะไม้และแสงต้องเหมือนกัน
2. **ถ้า 5:2 ทำไม่ได้** ใช้ 3:2 หรือ 16:9 และบอกให้ "5 columns × 2 rows with a lot of empty table space between rows"
3. **ถ้าจานหาย เกิน หรือซ้ำ** เจนใหม่ทั้งภาพ อย่าแก้บางช่อง เพราะแสงจะไม่เข้ากัน
4. **ถ้ารายละเอียดเบลอ** ขยายภาพ (upscale 2×) ก่อนส่ง

## 6. เช็กลิสต์ก่อนส่ง (ภาพละครั้ง)

- [ ] มีครบ **10 จาน** แยกกัน ไม่ติดกัน
- [ ] จานอยู่กลางช่อง ไม่ล้ำเส้นช่อง
- [ ] ไม่มีตัวหนังสือ ตัวเลข ป้าย ลายน้ำ
- [ ] ทุกจานมองตรงจากด้านบน แสงและโต๊ะเหมือน 3 ภาพแรก
- [ ] **ลำดับตรงตามตาราง** (ซ้ายไปขวา แถวบนก่อน) ถ้าสลับ ให้บอกว่าช่องไหนเป็นเมนูอะไร

## 7. ส่งภาพให้ผม

ส่ง `sheet4.jpg`, `sheet5.jpg`, `sheet6.jpg` ในแชต ผมจะตัดเป็น 30 รูป ย่อเป็น 800×800 ตั้งชื่อตามตารางนี้ และใส่เข้า `app/food/real_photos/tumsap/`

| ภาพ | ช่อง | ชื่อไฟล์ (รหัสเมนู) | เมนู | ราคา |
|---|---|---|---|---|
| 4 | 1 | `kapao-muek` | ผัดกะเพราหมึก ไข่ดาว | 70 |
| 4 | 2 | `kapao-goong` | ผัดกะเพรากุ้ง ไข่ดาว | 75 |
| 4 | 3 | `kapao-sai-krok` | ผัดกะเพราไส้กรอกอีสาน ไข่ดาว | 55 |
| 4 | 4 | `khao-pad-gai` | ข้าวผัดไก่ | 50 |
| 4 | 5 | `khao-pad-naem` | ข้าวผัดแหนม | 55 |
| 4 | 6 | `khao-pad-kapao` | ข้าวผัดกะเพราหมู | 55 |
| 4 | 7 | `prik-gaeng-gai` | ผัดพริกแกงไก่ | 50 |
| 4 | 8 | `khao-moo-daeng` | ข้าวหมูแดง | 55 |
| 4 | 9 | `khao-moo-krob` | ข้าวหมูกรอบ | 60 |
| 4 | 10 | `khao-gai-tod` | ข้าวไก่ทอดกระเทียม | 55 |
| 5 | 1 | `kuay-tiew-tom-yum` | ก๋วยเตี๋ยวต้มยำหมู | 50 |
| 5 | 2 | `kuay-tiew-nam-sai` | ก๋วยเตี๋ยวน้ำใสหมู | 45 |
| 5 | 3 | `pad-mee-korat` | ผัดหมี่โคราช | 55 |
| 5 | 4 | `pad-woon-sen` | ผัดวุ้นเส้นใส่ไข่ | 50 |
| 5 | 5 | `spaghetti-kee-mao-talay` | สปาเกตตีขี้เมาทะเล | 75 |
| 5 | 6 | `pad-see-ew-gai` | ผัดซีอิ๊วไก่ | 50 |
| 5 | 7 | `rad-na-talay` | ราดหน้าทะเล | 70 |
| 5 | 8 | `kana-moo-krob-pad` | ผัดคะน้าหมูกรอบ | 60 |
| 5 | 9 | `pad-tua-ngok-tao-hoo` | ผัดถั่วงอกเต้าหู้ | 50 |
| 5 | 10 | `pad-ped-pla-duk` | ผัดเผ็ดปลาดุกกรอบ | 80 |
| 6 | 1 | `som-tam-thai` | ส้มตำไทย | 45 |
| 6 | 2 | `tam-pu-pla-ra` | ตำปูปลาร้า | 50 |
| 6 | 3 | `larb-moo` | ลาบหมู | 70 |
| 6 | 4 | `nam-tok-moo` | น้ำตกหมู | 70 |
| 6 | 5 | `yum-talay` | ยำรวมมิตรทะเล | 100 |
| 6 | 6 | `gai-tod-samunphrai` | ไก่ทอดสมุนไพร | 70 |
| 6 | 7 | `kor-moo-yang` | คอหมูย่าง | 90 |
| 6 | 8 | `tom-saap-kra-duk-moo` | ต้มแซ่บกระดูกหมู | 100 |
| 6 | 9 | `gaeng-som-cha-om-goong` | แกงส้มชะอมกุ้ง | 100 |
| 6 | 10 | `khai-look-koei` | ไข่ลูกเขย | 60 |

## 8. ข้อควรระวัง (ร้านจริง)

- ภาพ AI เป็นภาพตั้งต้น ลูกค้าได้ของจริงจากครัวร้านเติมทรัพย์ ถ้าหน้าตาต่างจากภาพมาก (ปริมาณ จาน ผัก) ลูกค้าจะรู้สึกไม่ตรงปก ร้านควรถ่ายรูปจริงของเมนูขายดีแล้วอัปโหลดทับในหลังร้าน (แท็บ เมนู แตะกรอบรูป) รูปที่ร้านอัปโหลดจะไม่ถูกระบบเขียนทับ
- ตรวจเงื่อนไขใช้เชิงพาณิชย์ของเครื่องมือสร้างภาพที่ใช้ก่อนเผยแพร่
- ปรับราคาและเมนูตามที่ร้านทำจริงก่อนเปิด (แก้ได้ในหลังร้าน)
