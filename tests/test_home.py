"""Nutlab homepage rendering (no web server needed). Routing is tested in test_site.py."""

from app import home
from app.config import Settings, load_settings


def make(**kw):
    base = dict(line_channel_secret="s", line_channel_access_token="t", claude_model="m", claude_effort="low",
                db_path=":memory:", trial_days=7, monthly_price_thb=299, promptpay_id="0", admin_token="a")
    base.update(kw)
    return Settings(**base)


def test_home_host_names():
    s = make()
    assert home.is_home_host(s, "nutlab.in.th") and home.is_home_host(s, "WWW.Nutlab.in.th:443")
    assert not home.is_home_host(s, "caption.nutlab.in.th") and not home.is_home_host(s, "")
    assert not home.is_home_host(make(niche="realestate"), "nutlab.in.th")
    assert home.is_home_host(make(home_hosts=("example.com",)), "example.com.")


def test_home_hosts_from_env(monkeypatch):
    monkeypatch.setenv("HOME_HOSTS", "Nutlab.in.th, new.example")
    assert load_settings().home_hosts == ("nutlab.in.th", "new.example")
    monkeypatch.delenv("HOME_HOSTS")
    assert "nutlab.in.th" in load_settings().home_hosts


def test_homepage_shows_real_products_prices_and_owner():
    page = home.page(make(line_bot_id="@543tmnev", deepseek_api_key="x", owner_name="สมชาย <ใจดี>",
                          contact_email="me@example.com", trial_days=5, monthly_price_thb=349))
    assert "แคปชันขายดี AI" in page and "ประกาศอสังหา AI" in page and "ครัวอร่อยสั่งง่าย" in page
    assert "349 บาท / 30 วัน" in page and "ฟรี 5 วัน" in page and "https://line.me/R/ti/p/@543tmnev" in page
    assert "สมชาย &lt;ใจดี&gt;" in page and "mailto:me@example.com" in page and "DeepSeek" in page
    assert 'id="service"' in page and "48 ชั่วโมง" in page and "ไม่ต่ออายุและไม่ตัดเงินอัตโนมัติ" in page
    # plain type on the site: no chat emoji, no external fonts or scripts
    assert "📌" not in page and "🇬🇧" not in page and "<script" not in page and "fonts.googleapis" not in page


def test_homepage_without_owner_or_contact_still_reads():
    page = home.page(make(line_bot_id="@x"))
    assert "Nutlab เขียนและดูแลระบบทั้งหมดเอง" in page and "ผู้ให้บริการ AI ภายนอก" in page
    assert 'href="https://line.me/R/ti/p/@x"' in page


def test_answer_parts_match_the_bot_prompt():
    # The homepage spells out what one answer holds; keep it in step with what the bot is told to write.
    from app.niches import SELLER_PROMPT
    for needle in ("100 ตัวอักษร", "4–6 บรรทัด", "15–30 วินาที", "10–15 แท็ก", "[ใส่ราคา]"):
        assert needle in SELLER_PROMPT
    text = " ".join(t for _, t in home.ANSWER_PARTS)
    for needle in ("100 ตัวอักษร", "4–6 บรรทัด", "15–30 วินาที", "10–15 แท็ก"):
        assert needle in text


def test_homepage_motion_runs_once_and_respects_reduced_motion():
    page = home.page(make(line_bot_id="@x"))
    assert "prefers-reduced-motion: no-preference" in page and "infinite" not in page
    assert "ภาพตัวอย่าง" in page  # sample screens are labelled as samples
