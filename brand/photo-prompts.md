# Prompt สร้างภาพแนวภาพถ่ายจริง: ทันสมัย มีชีวิตชีวา มีคน น่าเชื่อถือ

ใช้กับเครื่องมือสร้างภาพที่ทำภาพเหมือนจริงได้ดี เช่น **Gemini, ChatGPT, Midjourney, Ideogram, Leonardo**

- คัดลอกเฉพาะข้อความ **ในกล่อง** ไปวาง (ภาษาอังกฤษจะได้ผลแม่นกว่า)
- ไฟล์นี้มี prompt ของ 2 บอท: **ประกาศอสังหา AI** (สีน้ำเงิน) และ **แคปชันขายดี AI** (สีเขียว)

---

## กติกาสำคัญ (อ่านก่อน)

1. **ห้ามให้ AI เขียนตัวอักษรในภาพ:** AI มักเขียนภาษาไทยเพี้ยน ข้อความให้ใส่ทีหลังใน Canva
   หรือใช้ภาพปกที่มีตัวอักษรใน `brand/` ซ้อนทับ
2. **คนในภาพเป็นคนที่ AI สร้างขึ้น ไม่ใช่ลูกค้าจริง:**
   - ห้ามนำไปใช้คู่กับรีวิว ชื่อ หรือคำพูด เช่น "คุณแนน นายหน้า ใช้แล้วปิดดีลเร็วขึ้น" เพราะเป็นการสร้างรีวิวปลอม
   - ใช้เป็นภาพบรรยากาศได้ ส่วนรีวิวให้ใช้ของลูกค้าจริงที่ยินยอมแล้วเท่านั้น
3. **ห้ามมีโลโก้หรือแบรนด์จริง** เช่น LINE, Shopee, Lazada, TikTok, ชื่อโครงการคอนโด หรือโลโก้ธนาคาร
4. **มุมซ้ายล่างต้องโล่ง** (สำหรับรูปพื้นหลัง LINE) เพราะ LINE วางรูปโปรไฟล์และชื่อบัญชีทับตรงนั้น
5. **หน้าจอมือถือในภาพให้เป็นแชทสีเขียวแบบทั่วไป** ห้ามเลียนแบบหน้าตาแอป LINE จริง

### ขนาดภาพ

| ใช้ที่ | สัดส่วน | ขนาดแนะนำ |
|---|---|---|
| รูปพื้นหลัง LINE OA | 5:4 แนวนอน | 1080 × 878 |
| โพสต์ LINE VOOM / Facebook / Instagram | 1:1 | 1080 × 1080 |
| โฆษณา Facebook / IG แนวตั้ง | 4:5 | 1080 × 1350 |
| สตอรี่ / Reels / TikTok | 9:16 | 1080 × 1920 |

ถ้าเครื่องมือไม่ทำภาพตามสัดส่วนที่ต้องการ ให้เติมท้าย prompt ว่า `aspect ratio 5:4` (Midjourney ใช้ `--ar 5:4`)

---

# A. ประกาศอสังหา AI (สีน้ำเงิน)

โทนแบรนด์: น้ำเงิน `#1D4ED8` + เหลือง `#FFD60A` · อารมณ์: มืออาชีพ ทันสมัย มั่นใจ เป็นมิตร

### A1. รูปพื้นหลัง LINE: นายหน้ากับคอนโดวิวเมือง ⭐ แนะนำ

```
Photorealistic lifestyle photo, wide 5:4 banner. A confident, friendly Thai real-estate agent in
her early 30s, smart-casual navy blazer over a white top, smiling naturally while holding a
smartphone, standing in a bright, modern furnished condo living room with floor-to-ceiling windows
and a Bangkok-style city skyline view in soft daylight. On the phone screen, a generic green chat
app showing a neatly formatted property listing (unreadable small text). Subtle navy blue and warm
yellow accents in the decor (cushions, a vase). She is placed on the right third of the frame; the
left side and especially the bottom-left corner show soft, uncluttered background (blurred window
light). Shot on a full-frame camera, 35mm lens, shallow depth of field, natural skin texture,
warm and trustworthy mood, editorial real-estate magazine style, high detail.
No text, no letters, no logos, no brand names, no watermark.
```

### A2. รูปพื้นหลัง LINE: ทีมนายหน้าคุยกับลูกค้าต่างชาติ

```
Photorealistic photo, wide 5:4 banner. A Thai male real-estate agent in his 30s in a light blue
shirt showing a smartphone to a smiling young expat couple (one Western, one East Asian) in a
stylish condo lobby with plants, marble and warm lighting. Everyone looks relaxed and engaged,
genuine smiles, natural body language. Composition: people on the right half, soft blurred lobby
on the left, bottom-left corner plain. Navy and yellow accent colors. Professional, modern,
trustworthy, international. 35mm, shallow depth of field, natural light, high detail.
No text, no logos, no watermark.
```

### A3. โพสต์ 1:1: ก่อน/หลัง "จากรูปห้องเป็นประกาศ"

```
Photorealistic flat-lay photo, square 1:1. On a clean white wooden desk: a smartphone showing a
photo of a bright modern bedroom, next to it a second smartphone showing a long, neatly formatted
listing in a green chat bubble (text unreadable), a set of keys with a small house keychain, a
coffee cup, a small plant, and a floor plan printout. Soft morning light from the left, navy blue
notebook and yellow sticky notes as accent colors. Minimal, modern, organized, professional.
Top-down view, high detail. No readable text, no logos, no watermark.
```

### A4. โฆษณา 4:5: นายหน้าทำงานนอกสถานที่

```
Photorealistic candid photo, vertical 4:5. A young Thai real-estate agent in smart-casual clothes
walking out of a modern condominium building entrance, smiling while typing on a smartphone,
holding a small folder. Bright sunny day, green trees, clean modern architecture, slight motion,
energetic and productive mood. Navy blue and yellow color accents in clothing or surroundings.
Leave the top 20% of the frame as clear sky for text to be added later.
50mm lens, natural light, high detail. No text, no logos, no watermark.
```

### A5. สตอรี่ 9:16: ลูกค้าเห็นประกาศแล้วทักมา

```
Photorealistic vertical photo 9:16. Close-up of a happy Thai woman in her late 20s at a cafe,
looking at her smartphone with an excited smile, as if she just found the perfect condo for rent.
Warm cafe lighting, laptop and latte on the table, soft bokeh background. Subtle navy and yellow
accents. Leave the top third clean for text added later. Natural skin texture, authentic emotion.
No text, no logos, no watermark.
```

---

# B. แคปชันขายดี AI (สีเขียว)

โทนแบรนด์: เขียว `#06C755` + เหลือง `#FFD60A` · อารมณ์: สดใส ขยัน สนุก ประสบความสำเร็จ

### B1. รูปพื้นหลัง LINE: แม่ค้าดีใจกับออเดอร์ ⭐ แนะนำ

```
Photorealistic lifestyle photo, wide 5:4 banner. A cheerful Thai woman online seller in her late
20s, casual pastel outfit, laughing with joy while looking at her smartphone (new order
notifications in a generic green chat app, unreadable), sitting at a bright home workspace. Around
her: neatly stacked parcels ready to ship, a clothing rack with colorful clothes, a ring light,
skincare bottles and a tote bag on the table. Fresh green and warm yellow accents, plants, soft
natural window light. She is on the right half; the left side and bottom-left corner are soft and
uncluttered. 35mm, shallow depth of field, natural skin texture, authentic, energetic, modern.
No text, no letters, no logos, no brand names, no watermark.
```

### B2. รูปพื้นหลัง LINE: ร้านค้าออนไลน์ทำงานเป็นทีม

```
Photorealistic photo, wide 5:4 banner. Two young Thai online sellers (a woman and a man) in a
small, bright packing studio, high-fiving and smiling, surrounded by shelves of colorful products
(clothes, bags, cosmetics, snacks) and stacks of shipping boxes. One holds a smartphone. Green
plants, yellow tape and green accents. Lively, successful, friendly mood. People on the right,
plain softly lit wall on the left and bottom-left. 35mm, natural light, high detail.
No text, no logos, no watermark.
```

### B3. โพสต์ 1:1: ถ่ายสินค้าแล้วได้แคปชัน

```
Photorealistic photo, square 1:1. Over-the-shoulder view of a Thai woman's hands taking a photo of
a stylish canvas tote bag with her smartphone on a clean pastel table, a second phone beside it
shows a generic green chat bubble with a long formatted caption (unreadable). Soft daylight,
fresh green and yellow props (flowers, a mug). Modern, clean, real, aspirational.
No readable text, no logos, no watermark.
```

### B4. โฆษณา 4:5: ไลฟ์ขายของ

```
Photorealistic vertical photo 4:5. A confident young Thai seller presenting a summer dress to her
phone on a tripod with a ring light, mid-sentence with a big smile, bright colorful room with a
clothing rack and parcels behind her. Energetic, fun, modern social-commerce vibe, green and yellow
accents. Leave the top 20% clean for text. Natural light, high detail. No text, no logos.
```

---

## Negative prompt (สิ่งที่ไม่ต้องการ)

สำหรับเครื่องมือที่มีช่องแยก เช่น Leonardo และ Stable Diffusion:

```
text, letters, words, captions, watermark, logo, brand name, LINE logo, Shopee, Lazada, TikTok,
bank logo, real project name, distorted hands, extra fingers, deformed face, plastic skin,
over-smoothed, cartoon, 3d render, illustration, blurry, dark, gloomy, cluttered, messy background,
cluttered bottom-left corner
```

---

## เคล็ดลับให้ภาพดูจริงและน่าเชื่อถือ

1. **สร้าง 4–8 ภาพ แล้วเลือกภาพที่ดีที่สุด** ตรวจมือ นิ้ว ตา และฟันให้ดูเป็นธรรมชาติ
2. **เติมคำที่ช่วยให้ดูจริง** ถ้าภาพดูเหมือนตุ๊กตา: `natural skin texture, candid, documentary style, Fujifilm color`
3. **ถ้าภาพดูโฆษณาเกินไป** ลบคำว่า `editorial` ออก แล้วเติม `casual, authentic, everyday moment`
4. **ใช้สีแบรนด์เล็กน้อยพอ** (เสื้อ หมอน แก้ว) ภาพที่ทั้งภาพเป็นสีน้ำเงินหรือเขียวจะดูไม่จริง
5. **ใส่ตัวอักษรใน Canva:** วางภาพแล้วใส่หัวข้อด้วยฟอนต์ไทย เช่น Kanit, Prompt หรือ Sarabun
   ใช้สีขาวหรือเหลืองบนพื้นที่โล่งที่เว้นไว้ แล้วใส่ LINE ID ของบอทให้ชัด
6. **เช็กก่อนอัปโหลดรูปพื้นหลัง** ใน LINE OA Manager ว่ารูปโปรไฟล์ไม่ทับหน้าคนในภาพ
7. **ระวังเรื่องสิทธิ์:** อ่านเงื่อนไขของเครื่องมือที่ใช้ว่าอนุญาตให้ใช้ภาพเชิงพาณิชย์ได้
