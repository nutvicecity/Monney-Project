# Prompt สร้างภาพอาหารร้านตัวอย่าง (สมจริง น่ากิน)

เอาไปให้ AI สร้างภาพตัวไหนก็ได้ (Midjourney, DALL·E / ChatGPT, Imagen / Gemini, Flux, Ideogram ฯลฯ)
ทุก prompt เขียนเป็นภาษาอังกฤษ เพราะแม่นกว่าสำหรับโมเดลภาพ ส่วนคำอธิบายรอบๆ เป็นภาษาไทย

---

## 1. กติกาที่ต้องทำให้ครบ (สำคัญกว่า prompt)

| เรื่อง | ต้องเป็นแบบนี้ | เพราะ |
|---|---|---|
| **สัดส่วน** | จัตุรัส **1:1** (เช่น 1600×1600) | แอปตัดเป็นสี่เหลี่ยมจัตุรัสอยู่แล้ว |
| **ตำแหน่งจาน** | จานอยู่กลางภาพ เหลือขอบรอบๆ อย่างน้อย 10–12% | แอปแสดงรูปเป็น **วงกลม** ถ้าจานชิดขอบ มุมจะถูกตัด |
| **ไฟล์** | JPG, ใหญ่ได้ ระบบย่อเป็น 800×800 ให้เอง | |
| **ห้ามมี** | ตัวหนังสือ โลโก้ ลายน้ำ มือคน ใบหน้า | ใช้ซ้ำได้ ไม่ติดลิขสิทธิ์ ไม่แปลก |
| **พื้นหลัง** | โต๊ะไม้อุ่นหรือหินอ่อนสีครีม เรียบๆ แสงนุ่มจากหน้าต่างด้านข้าง | ให้ทุกจานดูเป็นชุดเดียวกัน |
| **โทนสี** | อุ่น อาหารเด่น ไม่ซีดไม่อมเขียว | เข้ากับธีมแดง-ขาว-เขียวของแอป |

### 1.1 ข้อความสไตล์กลาง (ต่อท้ายทุก prompt)

```
professional food photography, photorealistic, shot on a full-frame camera, 50mm lens,
soft natural window light from the left, gentle shadows, shallow depth of field,
appetizing and fresh, steam rising where the dish is hot, glistening sauce,
warm color grading, rich natural colors, sharp focus on the food,
square 1:1 composition, subject centered with generous empty margin around it,
clean uncluttered background, no text, no logo, no watermark, no people, no hands
```

### 1.2 Negative prompt (ใส่ในช่อง negative ถ้ามี)

```
text, letters, watermark, logo, hands, people, face, cartoon, illustration, painting, 3d render,
plastic look, oversaturated, blurry, low resolution, deformed food, extra utensils,
cropped plate, plate touching the edge, messy background, harsh flash, dark mood
```

> ใช้ Midjourney: เติม `--ar 1:1 --style raw --v 7` ต่อท้าย และใช้ข้อความ negative ผ่าน `--no text, watermark, hands, people`
> ใช้ ChatGPT / Gemini (ไม่มีช่อง negative): ใส่ท้ายข้อความว่า "No text, no watermark, no hands, no people, photorealistic photo, not an illustration."

---

## 2. Prompt ต่อจาน (ชื่อไฟล์คือชื่อที่ระบบใช้ ดูหัวข้อ 4)

วิธีใช้: คัดลอก prompt ของจาน แล้วต่อด้วยข้อความสไตล์กลางในข้อ 1.1

### ร้าน 1: ข้าวมันไก่เจ๊อ้อ (`kaomankai`)

**`set.jpg` ข้าวมันไก่ต้ม** (ขายดี)
```
Top-down view of Thai Khao Man Gai: a neat mound of glossy fragrant chicken-fat rice on a white ceramic plate,
next to it generous slices of tender poached Hainanese-style chicken with pale glistening skin,
fresh cucumber slices and a small sprig of coriander on the side,
a small bowl of clear chicken broth with chopped spring onion and a small saucer of dark brown fermented-soybean ginger dipping sauce with sliced red chili placed beside the plate,
on a warm wooden table
```

**`fried.jpg` ข้าวมันไก่ทอด**
```
Top-down view of Thai fried chicken rice: golden crispy fried chicken thigh pieces cut in chunks, crackling skin,
fragrant oily rice mound, cucumber slices, coriander, on a white plate,
a small bowl of clear soup and a saucer of sweet red chili sauce beside the plate,
on a warm wooden table
```

**`mix.jpg` ข้าวมันไก่รวม ต้ม+ทอด**
```
Top-down view of Thai chicken rice combo plate: half sliced poached chicken, half golden crispy fried chicken,
glossy chicken-fat rice, cucumber slices, coriander sprig, on a white ceramic plate,
a small soup bowl and two small dipping sauce saucers (brown ginger sauce and sweet chili) beside the plate,
on a warm wooden table
```

**`soup.jpg` น้ำซุปไก่ต้ม** (ถ้าจะมีในเมนู)
```
Top-down view of a bowl of clear Thai chicken broth with white winter melon (or daikon) chunks and chopped spring onion and coriander,
light golden broth, steam rising, white ceramic bowl with a blue rim, metal soup spoon beside it,
a small saucer of brown dipping sauce, on a warm wooden table
```

### ร้าน 2: ก๋วยเตี๋ยวเรือป้าแดง (`noodle`)

**`boat.jpg` ก๋วยเตี๋ยวเรือหมู** (แนะนำ)
```
Top-down view of Thai boat noodles (kuay teow reua) with pork in a small ceramic bowl: rich dark brown aromatic broth,
thin rice noodles, tender pork slices, pork meatballs, morning glory (water spinach) stems, crispy pork rind pieces,
fried garlic, chopped spring onion and coriander on top, a lime wedge and a metal spoon and chopsticks beside the bowl,
steam rising, on a warm wooden table
```

**`boatbeef.jpg` ก๋วยเตี๋ยวเรือเนื้อ**
```
Top-down view of Thai beef boat noodles in a small ceramic bowl: dark brown rich broth,
thin rice noodles, thin slices of tender beef and beef balls, morning glory stems, fried garlic, spring onion, coriander,
a few red chili flakes, lime wedge and spoon beside the bowl, steam rising, on a warm wooden table
```

**`tomyum.jpg` เส้นต้มยำ**
```
Top-down view of Thai Tom Yum noodle soup in a white bowl: fiery orange-red broth with chili oil shimmering on the surface,
thin rice noodles, minced pork, pork slices, crushed roasted peanuts, chili flakes, fried garlic,
chopped spring onion and coriander, a lime wedge on the side, steam rising, on a warm wooden table
```

### ร้าน 3: ชานมไข่มุก ครัวเมือง (`tea`)

เครื่องดื่มถ่ายมุมหน้า ไม่ใช่มุมบน: ให้แก้วอยู่กลางภาพ เหลือพื้นที่ซ้ายขวาและเหนือแก้ว

**`milktea.jpg` ชานมไข่มุก** (ขายดี)
```
Front view of a tall clear plastic cup of Thai milk tea with tapioca pearls: layered deep amber tea and creamy milk swirl,
glossy black tapioca pearls settled at the bottom, ice cubes, condensation droplets on the cup,
a red-and-white striped paper straw, standing on a light wooden table with a soft blurred cafe background,
cup centered with empty space around it
```

**`greentea.jpg` ชาเขียวมัทฉะ**
```
Front view of a tall clear cup of iced matcha green tea latte: vivid green matcha layered with milk, ice cubes,
condensation droplets, a straw, a small bamboo whisk blurred in the background,
light wooden table, soft blurred cafe background, cup centered with empty space around it
```

**`thai.jpg` ชาไทยเย็น**
```
Front view of a tall clear glass of Thai iced tea (cha yen): vivid orange tea with creamy white milk swirling at the top,
crushed ice, condensation droplets, a straw, light wooden table, soft blurred cafe background,
glass centered with empty space around it
```

**`cocoa.jpg` โกโก้เย็น**
```
Front view of a tall clear glass of iced chocolate: rich dark cocoa layered with milk, ice cubes, light whipped cream on top,
condensation droplets, a straw, light wooden table, soft blurred cafe background, glass centered with empty space around it
```

### ร้านหลัก (`main`, ถ้าจะใช้โชว์ด้วย)

ใช้ชื่อไฟล์ตามชื่อรหัสเมนูในระบบ: `rice.jpg`, `pasta.jpg`, `salad.jpg`, `stew.jpg`

**`rice.jpg` ข้าวอบเครื่องเทศ ไก่ย่าง**
```
Top-down view of spiced baked rice with grilled herb-marinated chicken thigh, roasted cherry tomatoes and a runny-yolk fried egg,
on a rustic ceramic plate, fresh herbs, on a warm wooden table
```
**`pasta.jpg` สปาเก็ตตี้ขี้เมากุ้ง**
```
Top-down view of Thai drunken spaghetti with fresh prawns, holy basil leaves, red and green chili and young green peppercorns,
glossy spicy sauce, on a dark ceramic plate, on a warm wooden table
```
**`salad.jpg` สลัดผักสวน น้ำสลัดงาญี่ปุ่น**
```
Top-down view of a fresh garden salad with mixed lettuce, cherry tomatoes, sweet corn, cucumber, toasted sesame seeds
and Japanese sesame dressing drizzled on top, in a white ceramic bowl, on a warm wooden table
```
**`stew.jpg` สตูว์เนื้อ ซอสครีมเห็ด**
```
Top-down view of beef stew in creamy mushroom sauce with baked carrots and fresh herbs in a rustic bowl,
a slice of crusty bread on the side, steam rising, on a warm wooden table
```

---

## 3. เช็กลิสต์ก่อนเลือกภาพ (กันภาพที่ AI พลาด)

เปิดดูแต่ละภาพก่อนเก็บ ถ้าเจอข้อนี้ให้สร้างใหม่:

- [ ] จานชิดขอบหรือถูกตัด (ต้องมีขอบว่างรอบจาน เพราะแอปตัดเป็นวงกลม)
- [ ] มีตัวหนังสือ ลายน้ำ หรือโลโก้แปลกๆ
- [ ] มีมือ นิ้ว ช้อนส้อมเกินหรือเบี้ยว
- [ ] อาหารผิดชนิด เช่น ข้าวมันไก่ที่ไม่มีแตงกวา/น้ำจิ้ม/ซุป หรือก๋วยเตี๋ยวเรือที่น้ำซุปใสเกินไป
- [ ] สีผิดธรรมชาติ ซีด อมเขียว หรืออิ่มตัวเกิน
- [ ] ดูเป็นภาพวาดหรือ 3D มากกว่าภาพถ่าย
- [ ] ชุดเดียวกันทั้งร้าน: แสง สี และพื้นหลังต้องใกล้เคียงกัน (ถ้าไม่ใช่ ใส่ข้อความ "same warm wooden table and lighting" ซ้ำ หรือสร้างทีละร้านในบทสนทนาเดียวกัน)

---

## 4. ใส่ภาพเข้าระบบ (ทำเองได้ ไม่ต้องแก้โค้ด)

**วิธี ก (ง่ายสุด): อัปโหลดผ่านหลังร้าน**
1. เข้า `/shop` ด้วยรหัสผู้ดูแล
2. แท็บ **เมนู** เลือกร้านจากรายการ
3. แตะกรอบรูปหน้าชื่อเมนู เลือกไฟล์ ระบบตัดเป็นสี่เหลี่ยมและย่อให้อัตโนมัติ

**วิธี ข: ใส่ในโปรเจกต์ (ให้เป็นค่าเริ่มต้นของร้านตัวอย่างทุกครั้งที่รัน seed)**
1. บันทึกไฟล์ในโฟลเดอร์ `app/food/demo_photos/` ด้วยชื่อตามตารางด้านล่าง (ขนาดไม่เกิน 800×800 ก็ได้ ระบบไม่บังคับ)
2. ส่งไฟล์มาให้ผม หรือ commit เอง แล้วรัน `sh /opt/food/update.sh`
3. ถ้าบนเซิร์ฟเวอร์เคยรัน seed ไปแล้ว จะไม่ทับรูปเดิม ให้ใช้วิธี ก สำหรับเมนูที่มีรูปอยู่แล้ว

| ไฟล์ | เมนู | ร้าน |
|---|---|---|
| `set.jpg` | ข้าวมันไก่ต้ม | ข้าวมันไก่เจ๊อ้อ |
| `fried.jpg` | ข้าวมันไก่ทอด | ข้าวมันไก่เจ๊อ้อ |
| `mix.jpg` | ข้าวมันไก่รวม | ข้าวมันไก่เจ๊อ้อ |
| `soup.jpg` | น้ำซุปไก่ต้ม (เมนูใหม่) | ข้าวมันไก่เจ๊อ้อ |
| `boat.jpg` | ก๋วยเตี๋ยวเรือหมู | ก๋วยเตี๋ยวเรือป้าแดง |
| `boatbeef.jpg` | ก๋วยเตี๋ยวเรือเนื้อ (เมนูใหม่) | ก๋วยเตี๋ยวเรือป้าแดง |
| `tomyum.jpg` | เส้นต้มยำ | ก๋วยเตี๋ยวเรือป้าแดง |
| `milktea.jpg` | ชานมไข่มุก | ชานมไข่มุก ครัวเมือง |
| `greentea.jpg` | ชาเขียวมัทฉะ | ชานมไข่มุก ครัวเมือง |
| `thai.jpg` | ชาไทยเย็น (เมนูใหม่) | ชานมไข่มุก ครัวเมือง |
| `cocoa.jpg` | โกโก้เย็น (เมนูใหม่) | ชานมไข่มุก ครัวเมือง |

ตอนนี้ในระบบมีเมนูร้านตัวอย่างเพียง 7 จาน (ไม่รวม `soup`, `boatbeef`, `thai`, `cocoa`) ถ้าได้ภาพครบแล้วบอกผม ผมจะเพิ่มเมนูใหม่ 4 จานพร้อมท็อปปิ้ง ที่อยู่ เบอร์โทรร้าน และผูกรูปให้ครบ

---

## 5. ข้อควรระวังเรื่องความซื่อสัตย์ต่อลูกค้า

- ภาพ AI ใช้ได้กับ **ร้านตัวอย่างที่ไว้โชว์เท่านั้น** อย่าใช้เป็นรูปอาหารของร้านจริง เพราะลูกค้าจะได้อาหารไม่ตรงปกและเป็นปัญหากับร้าน
- ตอนโชว์ ให้บอกเจ้าของร้านว่า "ภาพในร้านตัวอย่างเป็นภาพตัวอย่าง ร้านพี่ใช้รูปถ่ายจริงของร้านเอง ถ่ายจากมือถืออัปโหลดได้เลย"
- ตรวจเงื่อนไขการใช้งานเชิงพาณิชย์ของเครื่องมือที่ใช้สร้างภาพก่อนนำไปแจกในเอกสารขาย (บางเครื่องมือในแผนฟรีจำกัดการใช้เชิงพาณิชย์)
- รูปถ่ายจริงจากร้านที่ใช้งานจริงดีที่สุดสำหรับยอดขาย ถ้าไปเสนอร้านจริง ให้ถ่ายอาหารของร้านนั้น 3–5 จานตั้งแต่วันแรก แล้วตั้งร้านให้เห็นของจริงทันที
