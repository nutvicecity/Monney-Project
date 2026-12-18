"""สร้าง static/prices.json จาก pricing.py ให้หน้าเว็บใช้ราคาเดียวกับเซิร์ฟเวอร์.

รันหลังแก้ราคา: python -m shortfilm.build_prices (เทสต์จะเตือนถ้าลืม)
"""

import json
from pathlib import Path

from . import pricing

OUT = Path(__file__).parent / "static" / "prices.json"


def build() -> dict:
    return {
        "thb_per_usd": pricing.thb_per_usd(),
        "packages": {
            key: {"label": pk["label"], "desc": pk["desc"],
                  "lengths": {str(sec): {**pricing.estimate(sec, key),
                                         "video_shot_numbers": pricing.video_shot_numbers(sec // pricing.SHOT_SECONDS, key)}
                              for sec in pricing.lengths(key)}}
            for key, pk in pricing.PACKAGES.items()
        },
        "default": pricing.DEFAULT_PACKAGE,
    }


def main() -> None:
    OUT.write_text(json.dumps(build(), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
