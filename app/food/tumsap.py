"""ร้านเติมทรัพย์ (ร้านจริง, อาหารตามสั่ง อ.ท่าคันโท): shop + 30-dish menu + starter photos.
Run on the server:  python -m app.food.seed tumsap   (safe to repeat: never overwrites edits or the shop's own photos).
The AI photos are only a starting point -- the shop should replace them with real ones from /shop."""

from pathlib import Path

from .db import FoodDB
from .seed import add_demo_photos

PHOTOS = Path(__file__).parent / "real_photos" / "tumsap"
SHOP_ID = "tumsap"
SHOP = dict(name="เติมทรัพย์", tagline="อาหารตามสั่ง ท่าคันโท", address="อ.ท่าคันโท จ.กาฬสินธุ์", delivery_fee=20)

ONE, FRY, SIDE = "จานเดียว", "ผัดเส้น-ผัดผัก", "กับข้าว"
# (slug = photo filename, name, price, category, kind, prep minutes, description, tag)
MENU = [
    ("kapao-moo", "ผัดกะเพราหมูสับ ไข่ดาว", 50, ONE, "rice", 8, "หมูสับผัดกะเพราพริกสด เสิร์ฟกับข้าวสวยและไข่ดาวกรอบไข่แดงเยิ้ม", "ขายดี"),
    ("kapao-gai", "ผัดกะเพราไก่ ไข่ดาว", 50, ONE, "rice", 8, "ไก่สับผัดกะเพราถั่วฝักยาว กับข้าวสวยและไข่ดาว", ""),
    ("kapao-moo-krob", "ผัดกะเพราหมูกรอบ ไข่ดาว", 60, ONE, "rice", 9, "หมูกรอบผัดกะเพรา กรอบนอกนุ่มใน กับข้าวสวยและไข่ดาว", "แนะนำ"),
    ("kapao-nuea", "ผัดกะเพราเนื้อ ไข่ดาว", 65, ONE, "rice", 9, "เนื้อสไลซ์ผัดกะเพราพริกชี้ฟ้า กับข้าวสวยและไข่ดาว", ""),
    ("khao-pad-moo", "ข้าวผัดหมู", 50, ONE, "rice", 8, "ข้าวผัดหอมกระทะ ใส่หมูและไข่ เสิร์ฟพร้อมแตงกวาและมะนาว", ""),
    ("khao-pad-goong", "ข้าวผัดกุ้ง", 65, ONE, "rice", 9, "ข้าวผัดกุ้งตัวโต ใส่ไข่ เสิร์ฟพร้อมแตงกวา มะเขือเทศ และมะนาว", ""),
    ("prik-gaeng-moo", "ผัดพริกแกงหมู", 50, ONE, "rice", 8, "หมูผัดพริกแกงถั่วฝักยาว ใบมะกรูดซอย เผ็ดหอม เสิร์ฟกับข้าวสวย", ""),
    ("kana-moo-krob", "ข้าวคะน้าหมูกรอบ", 60, ONE, "rice", 9, "คะน้าผัดหมูกรอบน้ำมันหอย เสิร์ฟกับข้าวสวย", ""),
    ("moo-tod-kratiem", "ข้าวหมูทอดกระเทียม", 50, ONE, "rice", 9, "หมูทอดกระเทียมพริกไทย โรยกระเทียมเจียว พร้อมน้ำจิ้มและแตงกวา", ""),
    ("khai-jiao", "ข้าวไข่เจียวหมูสับ", 40, ONE, "rice", 6, "ไข่เจียวฟูใส่หมูสับ ราดซอสพริก เสิร์ฟกับข้าวสวย", ""),
    ("pad-see-ew", "ผัดซีอิ๊วหมู", 50, FRY, "pasta", 10, "เส้นใหญ่ผัดซีอิ๊วดำกับหมู ไข่ และคะน้า หอมกลิ่นกระทะ", ""),
    ("rad-na", "ราดหน้าหมู", 55, FRY, "pasta", 10, "เส้นหมี่กรอบหรือเส้นใหญ่ราดน้ำเกรวีข้น หมูนุ่ม คะน้ากรอบ", ""),
    ("pad-thai", "ผัดไทยกุ้งสด", 65, FRY, "pasta", 12, "ผัดไทยเส้นจันท์ กุ้งสด เต้าหู้ ถั่วงอก ถั่วลิสงป่น พร้อมมะนาว", ""),
    ("kee-mao", "ผัดขี้เมาหมู", 55, FRY, "pasta", 10, "เส้นใหญ่ผัดกะเพรา พริกสด ข้าวโพดอ่อน รสจัดจ้าน", "เผ็ด"),
    ("suki-nam", "สุกี้น้ำหมู", 55, FRY, "pasta", 10, "วุ้นเส้นสุกี้น้ำ หมู ไข่ ผักกาดขาว น้ำซุปใส ราดน้ำจิ้มสุกี้", ""),
    ("pak-boong", "ผัดผักบุ้งไฟแดงหมูกรอบ", 60, FRY, "salad", 8, "ผักบุ้งผัดไฟแรง กระเทียม พริก หมูกรอบ", ""),
    ("kapao-talay", "ผัดกะเพราทะเล", 75, FRY, "rice", 10, "กุ้ง หมึก หอยแมลงภู่ ผัดกะเพราพริกสด เสิร์ฟกับข้าวสวย", ""),
    ("khao-pad-boo", "ข้าวผัดปู", 75, FRY, "rice", 10, "ข้าวผัดเนื้อปูก้อนโต ใส่ไข่ เสิร์ฟพร้อมแตงกวาและมะนาว", ""),
    ("mama-pad", "มาม่าผัดหมูสับ", 50, FRY, "pasta", 8, "มาม่าผัดหมูสับ ไข่ และผัก รสเข้ม", ""),
    ("khai-khon-goong", "ข้าวไข่ข้นกุ้ง", 70, FRY, "rice", 9, "ไข่ข้นนุ่มราดข้าวสวย กุ้งตัวโต ซอสหอมๆ โรยต้นหอม", ""),
    ("pla-muek-khai-khem", "ปลาหมึกผัดไข่เค็ม", 120, SIDE, "stew", 12, "ปลาหมึกสดผัดไข่แดงเค็ม หอมมัน พริกชี้ฟ้า ต้นหอม", "แนะนำ"),
    ("yum-woon-sen", "ยำวุ้นเส้นหมูสับกุ้ง", 80, SIDE, "salad", 10, "ยำวุ้นเส้น หมูสับ กุ้ง หอมแดง มะเขือเทศ น้ำยำรสจัด", ""),
    ("tom-yum-goong", "ต้มยำกุ้ง (ชาม)", 120, SIDE, "stew", 12, "ต้มยำน้ำข้นกุ้งแม่น้ำ เห็ด ตะไคร้ ข่า ใบมะกรูด เปรี้ยวเผ็ดหอมสมุนไพร", "ขายดี"),
    ("gaeng-jued", "แกงจืดเต้าหู้หมูสับ", 60, SIDE, "stew", 8, "น้ำซุปใส เต้าหู้ไข่ หมูสับ วุ้นเส้น ผักกาดขาว", ""),
    ("pla-nin-tod", "ปลานิลทอดกระเทียม", 120, SIDE, "stew", 15, "ปลานิลทอดกรอบ โรยกระเทียมเจียวและผักชี", ""),
    ("pad-pak-ruam", "ผัดผักรวมมิตร", 70, SIDE, "salad", 8, "บรอกโคลี แครอท ข้าวโพดอ่อน เห็ด หมู ผัดน้ำมันหอย", ""),
    ("khai-yat-sai", "ไข่ยัดไส้", 70, SIDE, "stew", 10, "ไข่เจียวห่อไส้หมูสับ มะเขือเทศ หัวหอม ราดซอสพริก", ""),
    ("peek-gai-tod", "ปีกไก่ทอดน้ำปลา", 90, SIDE, "stew", 12, "ปีกไก่ทอดเคลือบน้ำปลา โรยหอมเจียว", ""),
    ("tom-kha-gai", "ต้มข่าไก่ (ชาม)", 90, SIDE, "stew", 12, "ต้มข่าไก่น้ำกะทิหอม เห็ด ข่า ตะไคร้ พริกสด", ""),
    ("gaeng-keow-wan", "แกงเขียวหวานไก่", 80, SIDE, "stew", 12, "แกงเขียวหวานกะทิสด ไก่ มะเขือเปราะ พริกชี้ฟ้า ใบโหระพา", ""),
]
EXTRAS = [("egg", "ไข่ดาว", 10), ("omelet", "ไข่เจียว", 15), ("special", "พิเศษ", 10), ("rice", "ข้าวสวย", 10)]


def setup_tumsap(db: FoodDB, photos_dir: Path | None = None) -> str | None:
    """Create the shop if missing (returns its password, shown once) and fill in any missing dishes, extras and photos."""
    token = None
    if not db.shop(SHOP_ID):
        _, token = db.create_shop(SHOP_ID, SHOP["name"], tagline=SHOP["tagline"], address=SHOP["address"],
                                  delivery_fee=SHOP["delivery_fee"], sort=10)
    have = {i["id"] for i in db.menu(SHOP_ID, include_hidden=True)}
    for n, (slug, name, price, cat, kind, prep, desc, tag) in enumerate(MENU):
        if f"{SHOP_ID}.{slug}" not in have:
            db.upsert_item({"id": f"{SHOP_ID}.{slug}", "shop_id": SHOP_ID, "name": name, "price": price, "category": cat,
                            "kind": kind, "prep_min": prep, "description": desc, "tag": tag, "sort": n})
    have = {e["id"] for e in db.extras(SHOP_ID, include_hidden=True)}
    for n, (eid, label, price) in enumerate(EXTRAS):
        if f"{SHOP_ID}.{eid}" not in have:
            db.upsert_extra({"id": f"{SHOP_ID}.{eid}", "shop_id": SHOP_ID, "label": label, "price": price, "sort": n})
    if photos_dir is not None:
        add_demo_photos(db, photos_dir, SHOP_ID, PHOTOS)
    return token
