import asyncio
import json
import shutil

import httpx2
import pytest
from fastapi.testclient import TestClient

from app import media
from app.db import Database
from app.handlers import BotHandler
from app.line_api import LineClient
from app.main import create_app
from app.marketing import MarketingStudio, _extract_json
from tests.test_bot import FakeGenerator, post_events, replies, settings, text_event

SCRIPT = {
    "product": "กระเป๋าผ้าแคนวาส สีครีม ใส่โน้ตบุ๊ก 14 นิ้ว ราคา 259",
    "hook": "ขายของออนไลน์ แต่คิดแคปชันไม่ออก?",
    "pain": "พิมพ์ชื่อสินค้าทีละชิ้น เสียเวลาเป็นชั่วโมง",
    "title": "กระเป๋าผ้าแคนวาส ใส่โน้ตบุ๊ก 14 นิ้ว มีซิป สีครีม มินิมอล",
    "caption": ["ของเยอะ ใบเดียวจบ", "ผ้าหนา ทนทาน", "มีซิป ของไม่หล่น", "กดใส่ตะกร้าเลย"],
    "post_caption": "แม่ค้าคนไหนคิดแคปชันไม่ออก ลองเลย เพิ่มเพื่อน LINE @543tmnev",
    "hashtags": ["#แม่ค้าออนไลน์", "ขายของออนไลน์"],
}
needs_tools = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg not installed")


class ScriptGenerator(FakeGenerator):
    def __init__(self, reply):
        super().__init__()
        self.reply = reply

    async def complete(self, system, user, max_tokens=4000):
        self.calls.append({"system": system, "user": user})
        return self.reply


def test_extract_json_handles_fences_and_string_caption():
    data = _extract_json("นี่คือ\n```json\n" + json.dumps({**SCRIPT, "caption": "a\nb"}) + "\n```")
    assert data["caption"] == ["a", "b"]
    with pytest.raises(ValueError):
        _extract_json('{"hook": "x"}')


def test_wrap_never_splits_words_when_asked():
    f = media.font(60)
    assert media.wrap("ไม่ออก", f, 50, break_words=False) is None
    lines = media.wrap("ขายของออนไลน์ แต่คิดแคปชันไม่ออก?", f, 700)
    assert lines == ["ขายของออนไลน์", "แต่คิดแคปชันไม่ออก?"]
    assert media.clean("ขายดี ✨🔥 มาก") == "ขายดี มาก"


@needs_tools
def test_make_clip_renders_video(tmp_path):
    gen = ScriptGenerator("```json\n" + json.dumps(SCRIPT, ensure_ascii=False) + "\n```")
    studio = MarketingStudio(gen, tmp_path, "https://bot.example.com", "@543tmnev", 7)
    script = asyncio.run(studio.make_clip())
    name = script["file"]
    assert (tmp_path / f"{name}.mp4").stat().st_size > 50_000
    assert (tmp_path / f"{name}.jpg").is_file() and studio.made_today()
    assert studio.urls(script) == (f"https://bot.example.com/media/{name}.mp4",
                                   f"https://bot.example.com/media/{name}.jpg")
    text = studio.post_text(script)
    assert "#แม่ค้าออนไลน์ #ขายของออนไลน์" in text and "@543tmnev" in text
    assert "หมวดสินค้าวันนี้" in gen.calls[0]["user"]


def test_rich_menu_and_logo_images():
    assert media.rich_menu_image().size == media.RICH_MENU_SIZE
    assert media.logo_image(320).size == (320, 320)


@pytest.fixture
def admin_env(tmp_path):
    sent, api = [], []

    def transport(request: httpx2.Request):
        path = request.url.path
        if path.endswith(("/reply", "/push")):
            sent.append(json.loads(request.content))
            return httpx2.Response(200, json={})
        api.append((request.method, path))
        if path == "/v2/bot/richmenu":
            return httpx2.Response(200, json={"richMenuId": "rm-new"})
        if path == "/v2/bot/richmenu/list":
            return httpx2.Response(200, json={"richmenus": [{"richMenuId": "rm-old"}, {"richMenuId": "rm-new"}]})
        return httpx2.Response(200, json={})

    line = LineClient("tok", http=httpx2.AsyncClient(transport=httpx2.MockTransport(transport)))
    gen = ScriptGenerator(json.dumps(SCRIPT, ensure_ascii=False))
    studio = MarketingStudio(gen, tmp_path, "https://bot.example.com", "@543tmnev", 7)
    s = settings(admin_line_user_id="UADMIN", public_base_url="https://bot.example.com")
    handler = BotHandler(s, Database(":memory:"), line, gen, studio=studio)
    return TestClient(create_app(handler)), handler, sent, api, tmp_path


def texts(sent):
    return [m["text"] for b in sent for m in b["messages"] if m["type"] == "text"]


def test_myid_and_admin_commands_are_admin_only(admin_env):
    client, handler, sent, api, _ = admin_env
    post_events(client, text_event("ไอดีฉัน", user="U1"), text_event("รายงาน", user="U1"))
    assert "U1" in texts(sent)[0]
    assert handler.gen.calls[-1] == {"text": "รายงาน"}  # normal user: treated as a product request
    post_events(client, text_event("รายงาน", user="UADMIN"))
    assert "รายงานเดือนนี้" in texts(sent)[-1]


def test_admin_sets_rich_menu(admin_env):
    client, _, sent, api, _ = admin_env
    post_events(client, text_event("ตั้งเมนู", user="UADMIN"))
    assert ("POST", "/v2/bot/richmenu/rm-new/content") in api
    assert ("POST", "/v2/bot/user/all/richmenu/rm-new") in api
    assert ("DELETE", "/v2/bot/richmenu/rm-old") in api
    assert "ติดตั้งเมนู" in texts(sent)[-1]


@needs_tools
def test_admin_clip_is_pushed_and_served(admin_env):
    client, _, sent, _, tmp_path = admin_env
    post_events(client, text_event("คลิป", user="UADMIN"))
    video = next(m for b in sent for m in b["messages"] if m["type"] == "video")
    assert video["originalContentUrl"].startswith("https://bot.example.com/media/")
    path = video["originalContentUrl"].removeprefix("https://bot.example.com")
    r = client.get(path)
    assert r.status_code == 200 and r.headers["content-type"] == "video/mp4"
    assert client.get("/media/../secret.mp4").status_code == 404
    assert client.get("/media/nope.txt").status_code == 404
