from fastapi.testclient import TestClient

from app.db import Database
from app.handlers import BotHandler
from app.line_api import LineClient
from app.main import create_app
from tests.test_bot import FakeGenerator, settings


def client_for(**kw):
    h = BotHandler(settings(**kw), Database(":memory:"), LineClient("t"), FakeGenerator())
    return TestClient(create_app(h))


def test_pages_render_with_price_policies_and_links():
    c = client_for(line_bot_id="@543tmnev", deepseek_api_key="x")
    home = c.get("/")
    assert home.status_code == 200 and "text/html" in home.headers["content-type"]
    assert "299 บาท" in home.text and "https://line.me/R/ti/p/@543tmnev" in home.text
    for path in ("/terms", "/privacy", "/refund"):
        assert f'href="{path}"' in home.text and c.get(path).status_code == 200
    privacy = c.get("/privacy").text
    assert "DeepSeek" in privacy and "Anthropic" not in privacy and "ไม่บันทึกเนื้อหาข้อความหรือรูป" in privacy
    assert "ไม่ต่ออายุ" in c.get("/refund").text


def test_contact_details_only_when_configured_and_escaped():
    c = client_for(line_bot_id="@x")
    assert "mailto:" not in c.get("/").text
    c = client_for(line_bot_id="@x", business_name="ร้าน <ต้น>", contact_email="me@example.com", contact_phone="080")
    page = c.get("/privacy").text
    assert "mailto:me@example.com" in page and "ร้าน &lt;ต้น&gt;" in page and "080" in page


def test_address_shown_on_every_page_when_set():
    c = client_for(line_bot_id="@x", business_address="1 ถนน <สุข> กรุงเทพ")
    for path in ("/", "/terms", "/privacy", "/refund"):
        assert "ที่อยู่: 1 ถนน &lt;สุข&gt; กรุงเทพ" in c.get(path).text
    assert "ที่อยู่:" not in client_for(line_bot_id="@x").get("/").text


def test_realestate_site_uses_its_brand():
    page = client_for(niche="realestate", line_bot_id="@estate").get("/").text
    assert "ประกาศอสังหา AI" in page and "rgb(29,78,216)" in page and "แคปชันขายดี" not in page


def test_owner_name_on_every_page_and_service_details():
    c = client_for(line_bot_id="@x", business_name="Nutlab", owner_name="สมชาย <ใจดี>")
    for path in ("/", "/terms", "/privacy", "/refund", "/checkout"):
        assert "สมชาย &lt;ใจดี&gt;" in c.get(path).text
    home = c.get("/").text
    assert 'id="service"' in home and 'href="/checkout"' in home
    assert "ผู้ให้บริการ:" not in client_for(line_bot_id="@x").get("/").text


def test_refund_policy_has_clear_time_frames():
    page = client_for(line_bot_id="@x").get("/refund").text
    assert "48 ชั่วโมง" in page and "24 ชั่วโมง" in page and "3 วันทำการ" in page and "14 วัน" in page


def test_checkout_disabled_without_omise():
    c = client_for(line_bot_id="@x")
    page = c.get("/checkout").text
    assert "299" in page and 'name="accept"' in page and "disabled" in page
    assert c.post("/checkout", data={"months": "1", "accept": "1"}).status_code == 503


def test_site_shows_niche_texts_without_chat_emoji_and_summarises_refunds():
    home = client_for(line_bot_id="@x").get("/").text
    assert "📌" not in home and "#️⃣" not in home and "📷" not in home
    assert "ชื่อสินค้าติด SEO 3 แบบ" in home and "แฮชแท็กที่ใช่" in home
    assert "48 ชั่วโมง" in home and 'href="/refund"' in home and "ไม่ต่ออายุอัตโนมัติ" in home
    estate = client_for(niche="realestate", line_bot_id="@x").get("/").text
    assert "ฉบับภาษาอังกฤษ + ภาษาจีน" in estate and "🇬🇧" not in estate


def test_nutlab_homepage_on_its_own_domain_keeps_what_omise_checks():
    c = client_for(line_bot_id="@543tmnev", business_name="Nutlab AI Tools", owner_name="สมชาย <ใจดี>")
    home = c.get("/", headers={"host": "nutlab.in.th"})
    assert home.status_code == 200 and "เครื่องมืออื่นจาก Nutlab" in home.text
    for link in ('href="/caption"', 'href="/checkout"', 'href="/refund"', 'href="/terms"', 'href="/privacy"'):
        assert link in home.text
    assert 'id="service"' in home.text and "299 บาท" in home.text and "ทดลองใช้ฟรี 7 วัน" in home.text
    assert "ให้บริการโดย Nutlab AI Tools (สมชาย &lt;ใจดี&gt;)" in home.text and "📌" not in home.text
    # the product page moves to /caption on that host, and its own links follow it
    caption = c.get("/caption", headers={"host": "nutlab.in.th"}).text
    assert "แคปชันขายดี AI" in caption and 'href="/caption#service"' in caption and "สมชาย &lt;ใจดี&gt;" in caption
    for path in ("/checkout", "/refund", "/terms", "/privacy"):
        assert c.get(path, headers={"host": "nutlab.in.th"}).status_code == 200


def test_bot_domain_still_shows_the_product_page():
    c = client_for(line_bot_id="@543tmnev")
    for host in ("caption.nutlab.in.th", "testserver"):
        page = c.get("/", headers={"host": host}).text
        assert "ที่ Nutlab ทำอยู่ตอนนี้" not in page and 'href="/#service"' in page and "ชื่อสินค้าติด SEO 3 แบบ" in page


def test_homepage_only_for_the_caption_bot():
    page = client_for(niche="realestate", line_bot_id="@x").get("/", headers={"host": "nutlab.in.th"}).text
    assert "ประกาศอสังหา AI" in page and "ที่ Nutlab ทำอยู่ตอนนี้" not in page
