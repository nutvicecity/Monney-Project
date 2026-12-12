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


def seed_demo_menu(db: FoodDB) -> None:
    for i, item in enumerate(ITEMS):
        db.upsert_item({**item, "sort": i})
    for i, (eid, label, price) in enumerate(EXTRAS):
        db.upsert_extra({"id": eid, "label": label, "price": price, "sort": i})
