"""Demo menu loaded when the database is empty, so a fresh shop has something to show.
The shop replaces it from /shop (names, prices, photos)."""

from .db import FoodDB

ITEMS = [
    dict(id="rice", name="ข้าวอบเครื่องเทศ ไก่ย่าง", price=159, category="main", kind="rice", tag="ขายดี", prep_min=15,
         description="ข้าวหอมอบเครื่องเทศ เสิร์ฟกับไก่ย่างหมักสมุนไพร มะเขือเทศคั่ว และไข่ยางมะตูม"),
    dict(id="pasta", name="สปาเก็ตตี้ขี้เมากุ้ง", price=189, category="pasta", kind="pasta", tag="เผ็ดถึงใจ", prep_min=12,
         description="เส้นสปาเก็ตตี้ผัดพริกแกงกะเพรา กุ้งสด พริกไทยอ่อน และใบกะเพรากรอบ"),
    dict(id="salad", name="สลัดผักสวน น้ำสลัดงาญี่ปุ่น", price=119, category="salad", kind="salad", tag="คลีน", prep_min=8,
         description="ผักสลัดออร์แกนิก มะเขือเทศเชอร์รี่ ข้าวโพด และงาคั่ว ราดน้ำสลัดงาญี่ปุ่น"),
    dict(id="stew", name="สตูว์เนื้อ ซอสครีมเห็ด", price=229, category="main", kind="stew", tag="แนะนำ", prep_min=18,
         description="เนื้อตุ๋นนุ่มในซอสครีมเห็ด แครอทอบ และสมุนไพรสด เสิร์ฟพร้อมขนมปัง"),
]
EXTRAS = [("egg", "ไข่ดาวเพิ่ม", 15), ("cheese", "ชีสมอสซาเรลลา", 25), ("meat", "เพิ่มเนื้อสัตว์", 40)]


def seed_demo_menu(db: FoodDB, shop_id: str) -> None:
    for i, item in enumerate(ITEMS):
        db.upsert_item({**item, "id": f"{shop_id}.{item['id']}", "shop_id": shop_id, "sort": i})
    for i, (eid, label, price) in enumerate(EXTRAS):
        db.upsert_extra({"id": f"{shop_id}.{eid}", "shop_id": shop_id, "label": label, "price": price, "sort": i})


DEMO_SHOPS = [
    ("kaomankai", "ข้าวมันไก่เจ๊อ้อ", "ไก่นุ่ม ข้าวมันหอม น้ำจิ้มสูตรเด็ด", [
        dict(id="set", name="ข้าวมันไก่ต้ม", price=50, kind="rice", tag="ขายดี", prep_min=5,
             description="ไก่ต้มนุ่ม ข้าวมันหอม พร้อมน้ำซุปและน้ำจิ้ม"),
        dict(id="fried", name="ข้าวมันไก่ทอด", price=55, kind="rice", prep_min=7,
             description="ไก่ทอดกรอบ เสิร์ฟกับข้าวมันและน้ำจิ้มหวาน"),
        dict(id="mix", name="ข้าวมันไก่รวม ต้ม+ทอด", price=65, kind="rice", prep_min=8, description="ได้ทั้งไก่ต้มและไก่ทอด")]),
    ("noodle", "ก๋วยเตี๋ยวเรือป้าแดง", "น้ำซุปเข้มข้น เส้นเหนียวนุ่ม", [
        dict(id="boat", name="ก๋วยเตี๋ยวเรือหมู", price=45, category="pasta", kind="stew", tag="แนะนำ", prep_min=6,
             description="น้ำตกเข้มข้น หมูสไลซ์ ลูกชิ้น และผักบุ้ง"),
        dict(id="tomyum", name="เส้นต้มยำ", price=55, category="pasta", kind="pasta", prep_min=8,
             description="ต้มยำรสจัดจ้าน ใส่หมูสับ ถั่วลิสง")]),
    ("tea", "ชานมไข่มุก ครัวเมือง", "ชาเข้ม นมสด ไข่มุกเหนียวหนึบ", [
        dict(id="milktea", name="ชานมไข่มุก", price=39, category="drink", kind="stew", tag="ขายดี", prep_min=4,
             description="ชาไทยเข้ม นมสด ไข่มุกต้มใหม่"),
        dict(id="greentea", name="ชาเขียวมัทฉะ", price=45, category="drink", kind="salad", prep_min=4,
             description="มัทฉะแท้ นมสด หวานน้อย")]),
]


def seed_demo_shops(db: FoodDB) -> dict[str, str]:
    """A few sample shops to show a prospect what the shop list looks like. Returns {shop_id: password}."""
    tokens = {}
    for n, (sid, name, tagline, items) in enumerate(DEMO_SHOPS):
        if db.shop(sid):
            continue
        _, tokens[sid] = db.create_shop(sid, name, tagline=tagline, sort=n + 1)
        for i, item in enumerate(items):
            db.upsert_item({"category": "main", **item, "id": f"{sid}.{item['id']}", "shop_id": sid, "sort": i})
    return tokens


if __name__ == "__main__":  # python -m app.food.seed  -> add the demo shops to the live database
    from ..config import load_settings
    for sid, tk in seed_demo_shops(FoodDB(load_settings().db_path)).items():
        print(f"{sid}: shop password {tk}")
