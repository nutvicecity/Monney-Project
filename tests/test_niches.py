import asyncio
import json

import httpx2
import pytest

from app import media
from app.config import Settings, load_settings
from app.db import Database
from app.deepseek import DeepSeekGenerator
from app.handlers import BotHandler
from app.line_api import LineClient
from app.niches import NICHES, REALESTATE, SELLER, get_niche
from tests.test_bot import FakeGenerator, settings


def test_every_niche_is_complete():
    for n in NICHES.values():
        assert "{line_id}" in n.marketing_prompt and "{trial_days}" in n.marketing_prompt
        assert len(n.deliverables) >= 3 and n.marketing_categories and n.content_prompt
        assert len(media.rich_menu_buttons(n)) == 4


def test_unknown_niche_fails_loudly():
    with pytest.raises(ValueError):
        get_niche("bakery")


def test_line_bot_id_default_only_for_seller(monkeypatch):
    monkeypatch.delenv("LINE_BOT_ID", raising=False)
    monkeypatch.setenv("NICHE", "realestate")
    s = load_settings()
    assert s.profile is REALESTATE and s.line_bot_id == ""
    monkeypatch.setenv("NICHE", "seller")
    assert load_settings().line_bot_id == "@543tmnev"


def test_realestate_texts_and_prompt():
    s = settings(niche="realestate", line_bot_id="@estate")
    h = BotHandler(s, Database(":memory:"), LineClient("t"), FakeGenerator())
    assert "ประกาศอสังหา AI" in h.welcome_text() and "BTS อ่อนนุช" in h.welcome_text()
    assert "อังกฤษ" in h.help_text() and "แคปชันขาย" not in h.help_text()
    from app import growth
    assert "3 ภาษา" in growth.share_text("ABC123", "@estate", s.profile)


def test_deepseek_uses_niche_prompt_and_token_budget():
    captured = []

    def handler(request):
        captured.append(json.loads(request.content))
        return httpx2.Response(200, json={"choices": [{"message": {"content": "ok"}, "finish_reason": "stop"}]})

    gen = DeepSeekGenerator("k", http=httpx2.AsyncClient(transport=httpx2.MockTransport(handler)),
                            system=REALESTATE.content_prompt, max_tokens=REALESTATE.max_tokens)
    asyncio.run(gen.generate(text="คอนโด"))
    assert captured[0]["messages"][0]["content"] == REALESTATE.content_prompt
    assert captured[0]["max_tokens"] == 7000


def test_realestate_images_render():
    for img in (media.scene_input("คอนโด 1 นอน ให้เช่า 12,000", "@estate", REALESTATE),
                media.scene_output("ให้เช่าคอนโด ใกล้ BTS", ["a", "Fully furnished"], 2, "@estate", REALESTATE),
                media.scene_cta("@estate", 7, REALESTATE), media.rich_menu_image(REALESTATE),
                media.logo_image(400, REALESTATE)):
        assert img.size[0] > 0
    # Brand colour is used, not the seller's green.
    assert media.scene_cta("@estate", 7, REALESTATE).getpixel((5, 5)) != media.scene_cta("@x", 7, SELLER).getpixel((5, 5))


def test_blank_or_quoted_env_values_fall_back_to_defaults(monkeypatch):
    for name, value in {"NICHE": '""', "DEEPSEEK_MODEL": "", "DEEPSEEK_VISION": '""', "TRIAL_DAYS": " ",
                        "OMISE_SECRET_KEY": '" skey_test_abc "', "PUBLIC_BASE_URL": "'https://a.b/'"}.items():
        monkeypatch.setenv(name, value)
    s = load_settings()
    assert s.niche == "seller" and s.deepseek_model == "deepseek-flash" and s.deepseek_vision is True
    assert s.trial_days == 7 and s.omise_secret_key == "skey_test_abc" and s.public_base_url == "https://a.b"
    monkeypatch.setenv("DEEPSEEK_VISION", "false")
    assert load_settings().deepseek_vision is False


def test_cover_images_render_for_every_niche():
    for n in NICHES.values():
        img = media.cover_image(n)
        assert img.size == media.COVER_SIZE
        # Bottom-left stays plain for LINE's profile overlay: no illustration there.
        assert img.getpixel((40, media.COVER_SIZE[1] - 40)) == img.getpixel((200, media.COVER_SIZE[1] - 40))


def test_public_base_url_gets_https(monkeypatch):
    monkeypatch.setenv("PUBLIC_BASE_URL", "bot.up.railway.app/")
    assert load_settings().public_base_url == "https://bot.up.railway.app"
    monkeypatch.setenv("PUBLIC_BASE_URL", "https://bot.up.railway.app")
    assert load_settings().public_base_url == "https://bot.up.railway.app"


def test_realestate_prompt_keeps_listing_post_ready():
    p = REALESTATE.content_prompt
    assert "ห้ามเว้นช่อง [ระบุ...] ในตัวประกาศ" in p and "เติมข้อมูลเพิ่ม" in p
    assert "ห้ามมีเว้นวรรคในแท็ก" in p and "ห้ามมีเว้นวรรคในแท็ก" in SELLER.content_prompt


def test_fix_hashtags():
    from app.handlers import fix_hashtags
    text = "#️⃣ แฮชแท็ก\n#คอนโด # condoอ่อนนุช #  ห้องเช่า\nราคา 12,000 # 1"
    assert fix_hashtags(text) == "#️⃣ แฮชแท็ก\n#คอนโด #condoอ่อนนุช #ห้องเช่า\nราคา 12,000 # 1"
