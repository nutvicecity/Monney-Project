# Prompt สร้างรูปพื้นหลัง (Cover) LINE OA — แคปชันขายดี AI

ใช้กับเครื่องมือสร้างภาพด้วย AI ได้ทุกตัว เช่น Gemini, ChatGPT, Midjourney, Ideogram, Leonardo
**แนะนำให้วาง prompt ภาษาอังกฤษ** เพราะเครื่องมือส่วนใหญ่เข้าใจภาษาอังกฤษแม่นกว่า

---

## ขนาดและข้อกำหนด

| รายการ | ค่า |
|---|---|
| ขนาดที่ใช้สร้าง | แนวนอน ประมาณ **1080 × 878 px** (หรือสัดส่วนใกล้ 5:4 เช่น 1280 × 1024) |
| ไฟล์ | JPG หรือ PNG ไม่เกิน 10 MB |
| พื้นที่ว่าง | เว้น **มุมซ้ายล่าง** ให้โล่ง เพราะ LINE วางรูปโปรไฟล์และชื่อบัญชีทับตรงนั้น |
| ตัวอักษร | **ไม่ใส่ตัวอักษรในภาพ** เพราะ AI มักเขียนภาษาไทยเพี้ยน |

> ขนาดที่ LINE แนะนำอาจเปลี่ยนได้ ให้ดูตัวเลขบนหน้าอัปโหลดอีกครั้งก่อนสร้างภาพ

---

## Prompt หลัก (แนะนำ)

คัดลอกทั้งกล่องไปวาง:

```
A bright, joyful, colorful lifestyle illustration for the cover banner of a Thai online-selling
helper service. On the right side, a cheerful Thai woman online seller in her late 20s, wearing a
casual pastel shirt, smiling widely and celebrating with one fist raised, holding a smartphone that
shows a green chat app conversation and a "new order" notification. Around her, floating playfully
in the air, a colorful variety of products sold online: a canvas tote bag, white sneakers, a summer
dress on a hanger, skincare bottles, lipstick, sunglasses, a wristwatch, a coffee mug, a potted
succulent, a plush toy, a snack box, and wireless earbuds. Small cardboard parcels with ribbons,
shopping bags, sparkles, hearts, stars and confetti add a festive feeling. Background: soft gradient
from fresh green (#06C755) to warm yellow (#FFD60A) with gentle bokeh light. Style: modern 3D
cartoon illustration, soft lighting, high detail, vibrant but clean, friendly and optimistic.
Composition: wide horizontal banner, main subject on the right half, the bottom-left area kept
simple and uncluttered with soft background only. No text, no letters, no logos, no watermarks.
```

---

## Prompt แบบอื่น (เลือกได้ตามสไตล์ที่ชอบ)

### แบบ 2: ภาพถ่ายสมจริง

```
A vibrant, high-quality lifestyle photo for a wide banner. A happy Thai woman online seller sitting
at a bright home workspace, laughing with joy while looking at her smartphone, a laptop beside her.
On the table and shelves around her: neatly packed parcels ready to ship, clothes on a rack, a tote
bag, sneakers, skincare products, cosmetics, a scented candle, snacks and small toys, all colorful
and well organized. Warm natural sunlight, green and yellow color accents, shallow depth of field.
Subject on the right side; left-bottom area softly blurred and simple. Photorealistic, cheerful,
clean, professional. No text, no logos, no brand names, no watermark.
```

### แบบ 3: แบนเนอร์ 3D สีสดใส (ไม่มีคน)

```
A playful 3D render banner, wide horizontal format. A large smartphone in the center-right with a
green chat bubble icon glowing, surrounded by a joyful explosion of colorful online-shop products:
fashion clothes, bags, shoes, cosmetics, skincare, gadgets, home decor, toys and snacks, plus gift
boxes, shopping bags, coins, stars, hearts and confetti. Background gradient fresh green to sunny
yellow with soft clouds. Clay-like 3D style, soft shadows, bright pastel highlights, happy and
energetic mood. Bottom-left area left empty and smooth. No text, no letters, no logos.
```

### แบบ 4: ภาพประกอบแบนสไตล์มินิมอล

```
Flat vector illustration, wide banner. Two cheerful Thai online sellers (a woman and a man) high-fiving
next to a pile of parcels, with smartphones showing green chat messages. Colorful product icons around
them: dress, bag, sneaker, lipstick, cream jar, watch, plant, mug, teddy bear. Fresh green and warm
yellow color palette with coral accents, simple shapes, clean modern design, lots of joy and energy.
Characters on the right half; bottom-left area plain. No text, no logos.
```

---

## สิ่งที่ไม่ต้องการในภาพ (Negative prompt)

เครื่องมือบางตัว เช่น Leonardo และ Stable Diffusion มีช่องให้ใส่สิ่งที่ไม่ต้องการแยกไว้ ให้วางข้อความนี้:

```
text, letters, words, watermark, logo, brand name, LINE logo, Shopee logo, Lazada logo, TikTok logo,
distorted hands, extra fingers, deformed face, blurry, dark, gloomy, messy, cluttered bottom-left
```

---

## เคล็ดลับ

1. **สร้าง 4 ภาพขึ้นไป** แล้วเลือกภาพที่หน้าคนและมือดูเป็นธรรมชาติที่สุด
2. **ห้ามมีโลโก้แบรนด์จริง** เช่น LINE, Shopee, Lazada หรือ TikTok ในภาพ เพื่อเลี่ยงปัญหาเครื่องหมายการค้า
3. **ถ้าภาพไม่ใช่แนวนอน** ให้เติมท้าย prompt ว่า `aspect ratio 5:4, landscape` (หรือ `--ar 5:4` ใน Midjourney)
4. **ถ้าสีอ่อนหรือเข้มไป** แก้คำว่า `vibrant` / `soft pastel` ใน prompt แล้วสร้างใหม่
5. **ก่อนอัปโหลด** ลองดูตัวอย่างในหน้า LINE OA Manager ว่ารูปโปรไฟล์ไม่ทับจุดสำคัญของภาพ
6. **อยากใส่ข้อความบนภาพ** เช่น "ทดลองฟรี 7 วัน" ให้ไปใส่เองใน Canva หลังได้ภาพแล้ว จะได้ตัวอักษรไทยที่ถูกต้อง

---

## วิธีอัปโหลด

LINE OA Manager → **โปรไฟล์** → **รูปพื้นหลัง** → **เลือกไฟล์** → **บันทึก** แล้วกด **เผยแพร่**
