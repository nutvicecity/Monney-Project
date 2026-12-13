"""Demo menu loaded when the database is empty, so a fresh shop has something to show.
The shop replaces it from /shop (names, prices, photos)."""

import hashlib
import shutil
from pathlib import Path

from .db import FoodDB

DEMO_PHOTOS = Path(__file__).parent / "demo_photos"   # AI-generated demo pictures -- real shops upload their own in /shop

# fingerprints of the first (illustrated) demo pictures: a dish still showing one of these gets the new photo,
# while a picture the shop uploaded itself is never touched
OLD_DEMO_PICS = {"6a26424d", "7aacac13", "9f4d82e5", "3cedcf31", "581ced9c", "84e6e292", "833adff6"}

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
    ("kaomankai", "ข้าวมันไก่เจ๊อ้อ", "ไก่นุ่ม ข้าวมันหอม น้ำจิ้มสูตรเด็ด",
     dict(address="12 ถ.สุขุมวิท 101 กรุงเทพฯ", phone="081-234-5678", delivery_fee=15), [
        dict(id="set", name="ข้าวมันไก่ต้ม", price=50, kind="rice", tag="ขายดี", prep_min=5,
             description="ไก่ต้มนุ่ม ข้าวมันหอม พร้อมน้ำซุปและน้ำจิ้ม"),
        dict(id="fried", name="ข้าวมันไก่ทอด", price=55, kind="rice", prep_min=7,
             description="ไก่ทอดกรอบ เสิร์ฟกับข้าวมันและน้ำจิ้มหวาน"),
        dict(id="mix", name="ข้าวมันไก่รวม ต้ม+ทอด", price=65, kind="rice", prep_min=8, description="ได้ทั้งไก่ต้มและไก่ทอด"),
        dict(id="soup", name="น้ำซุปฟัก ใส่หมูสับ", price=25, kind="stew", prep_min=4,
             description="น้ำซุปใสหอมหวานจากฟัก โรยต้นหอมผักชี เสิร์ฟพร้อมน้ำจิ้มเต้าเจี้ยว")],
     [("chicken", "เพิ่มไก่", 20), ("rice", "ข้าวพิเศษ", 10), ("egg", "ไข่ต้ม", 10)]),
    ("noodle", "ก๋วยเตี๋ยวเรือป้าแดง", "น้ำซุปเข้มข้น เส้นเหนียวนุ่ม",
     dict(address="48 ซ.ลาดพร้าว 71 กรุงเทพฯ", phone="082-345-6789", delivery_fee=20), [
        dict(id="boat", name="ก๋วยเตี๋ยวเรือหมู", price=45, category="pasta", kind="stew", tag="แนะนำ", prep_min=6,
             description="น้ำตกเข้มข้น หมูสไลซ์ ลูกชิ้น กากหมู และผักบุ้ง"),
        dict(id="boatbeef", name="ก๋วยเตี๋ยวเรือเนื้อ", price=55, category="pasta", kind="stew", prep_min=7,
             description="เนื้อสไลซ์นุ่ม ลูกชิ้นเนื้อ ผักบุ้ง น้ำซุปเข้มหอมเครื่องเทศ"),
        dict(id="tomyum", name="เส้นต้มยำ", price=55, category="pasta", kind="pasta", prep_min=8,
             description="ต้มยำรสจัดจ้าน ใส่หมูสับ ถั่วลิสง")],
     [("meatball", "ลูกชิ้นเพิ่ม", 10), ("noodle", "เส้นพิเศษ", 10), ("egg", "ไข่ต้ม", 10)]),
    ("tea", "ชานมไข่มุก ครัวเมือง", "ชาเข้ม นมสด ไข่มุกเหนียวหนึบ",
     dict(address="5 ถ.ประชาชื่น นนทบุรี", phone="083-456-7890", delivery_fee=15), [
        dict(id="milktea", name="ชานมไข่มุก", price=39, category="drink", kind="stew", tag="ขายดี", prep_min=4,
             description="ชาไทยเข้ม นมสด ไข่มุกต้มใหม่"),
        dict(id="thai", name="ชาไทยเย็น", price=35, category="drink", kind="stew", prep_min=3,
             description="ชาไทยสีส้มสด หอมมัน ราดนมข้นจืด"),
        dict(id="greentea", name="ชาเขียวมัทฉะ", price=45, category="drink", kind="salad", prep_min=4,
             description="มัทฉะแท้ นมสด หวานน้อย"),
        dict(id="cocoa", name="โกโก้เย็น", price=40, category="drink", kind="stew", prep_min=4,
             description="โกโก้เข้ม นมสด โปะวิปครีมโรยผงโกโก้")],
     [("pearl", "ไข่มุกเพิ่ม", 10), ("cream", "วิปครีม", 15)]),
]


def add_demo_photos(db: FoodDB, photos_dir: Path, sid: str, src_dir: Path | None = None) -> int:
    """Give a demo shop's dishes their pictures (copied into the same folder the upload feature uses).
    Dishes that already have a picture are left alone, so a shop's own upload is never overwritten."""
    n = 0
    for item in db.menu(sid, include_hidden=True):
        slug = item["id"].split(".", 1)[-1]
        src = (src_dir or DEMO_PHOTOS) / f"{slug}.jpg"
        if not src.is_file():
            continue
        name = f"{slug}-{hashlib.md5(src.read_bytes()).hexdigest()[:8]}.jpg"
        old = item["img_url"]
        if old and not (old.endswith(".jpg") and old.rsplit("-", 1)[-1][:-4] in OLD_DEMO_PICS) or old == f"/media/food/{sid}/{name}":
            continue
        (photos_dir / sid).mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, photos_dir / sid / name)
        db.upsert_item({"id": item["id"], "shop_id": sid, "img_url": f"/media/food/{sid}/{name}"})
        if old:
            (photos_dir / sid / old.rsplit("/", 1)[-1]).unlink(missing_ok=True)     # the replaced illustration
        n += 1
    return n


def seed_demo_shops(db: FoodDB, photos_dir: Path | None = None) -> dict[str, str]:
    """A few sample shops to show a prospect what the shop list looks like. Returns {shop_id: password}.
    With photos_dir the dishes get demo pictures too (also for demo shops created earlier without them)."""
    tokens = {}
    for n, (sid, name, tagline, fields, items, extras) in enumerate(DEMO_SHOPS):
        if not db.shop(sid):
            _, tokens[sid] = db.create_shop(sid, name, tagline=tagline, sort=n + 1, **fields)
        have = {i["id"] for i in db.menu(sid, include_hidden=True)}      # top up dishes added in later releases;
        for i, item in enumerate(items):                                  # never touch ones the shop already has
            if f"{sid}.{item['id']}" not in have:
                db.upsert_item({"category": "main", **item, "id": f"{sid}.{item['id']}", "shop_id": sid, "sort": i})
        have = {e["id"] for e in db.extras(sid, include_hidden=True)}
        for i, (eid, label, price) in enumerate(extras):
            if f"{sid}.{eid}" not in have:
                db.upsert_extra({"id": f"{sid}.{eid}", "shop_id": sid, "label": label, "price": price, "sort": i})
        if photos_dir is not None:
            add_demo_photos(db, photos_dir, sid)
    return tokens


if __name__ == "__main__":  # python -m app.food.seed  -> add the demo shops to the live database
    from ..config import load_settings
    import sys
    cfg = load_settings()
    photos = Path(cfg.db_path).resolve().parent / "photos"
    if sys.argv[1:] == ["tumsap"]:          # the real shop (not a demo): python -m app.food.seed tumsap
        from .tumsap import setup_tumsap
        tk = setup_tumsap(FoodDB(cfg.db_path), photos)
        print(f"tumsap: shop password {tk}" if tk else "tumsap: shop already exists; menu and photos topped up")
    else:
        for sid, tk in seed_demo_shops(FoodDB(cfg.db_path), photos).items():
            print(f"{sid}: shop password {tk}")
