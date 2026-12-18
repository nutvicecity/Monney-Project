"""ทดสอบต้นแบบหนังสั้น AI (ใช้แค่ไลบรารีมาตรฐาน: python -m unittest tests.test_shortfilm)."""

import io
import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from shortfilm import jobs, moderation, pricing, script_writer, stitch, video
from shortfilm.server import App

SAMPLE = json.loads((Path(__file__).parent.parent / "shortfilm" / "static" / "sample_script.json").read_text("utf-8"))


class ModerationTest(unittest.TestCase):
    def test_normal_story_passes(self):
        self.assertTrue(moderation.check_prompt(SAMPLE["idea"]).ok)
        self.assertTrue(moderation.check_prompt("ทหารเกณฑ์กลับบ้านมาเจอแฟนที่รออยู่ แต่เข้าใจผิดกัน").ok)

    def test_blocks(self):
        cases = {
            "ฉากโป๊ของสาวออฟฟิศ": "sexual",
            "หนังเปลือ ย แบบ nsfw": "sexual",
            "นักเรียนประถมในชุดเซ็กซี่ sexy": "minor_sexual",
            "deepfake หน้าดาราดังร้องเพลง": "real_person",
            "สไปเดอร์แมนช่วยแมวที่สยาม": "copyright",
        }
        for text, cat in cases.items():
            r = moderation.check_prompt(text)
            self.assertFalse(r.ok, text)
            self.assertIn(cat, r.categories, text)

    def test_minor_message_replaces_generic_sexual(self):
        r = moderation.check_prompt("เด็ก ม.ต้น ฉากโป๊")
        self.assertEqual(r.categories, ["minor_sexual"])

    def test_empty_and_long(self):
        self.assertFalse(moderation.check_prompt("   ").ok)
        self.assertFalse(moderation.check_prompt("ก" * 2000).ok)


class ScriptTest(unittest.TestCase):
    def test_sample_script_is_valid(self):
        s = script_writer.validate_script(SAMPLE["script"], 60)
        self.assertEqual(len(s["shots"]), 12)
        self.assertEqual(s["length_sec"], 60)

    def test_demo_without_key(self):
        with mock.patch.dict(os.environ, {"DEEPSEEK_API_KEY": ""}):
            s = script_writer.write_script("แมวหลงทาง", 30, "comedy", "16:9")
        self.assertTrue(s["demo"])
        self.assertEqual(len(s["shots"]), 6)
        self.assertEqual(s["aspect"], "16:9")

    def test_rejects_bad_ai_output(self):
        with self.assertRaises(script_writer.ScriptError):
            script_writer.validate_script({"shots": []}, 60)
        with self.assertRaises(script_writer.ScriptError):
            script_writer.validate_script({"shots": [{"no": 1}]}, 30)

    def test_deepseek_path(self):
        replies = [{"ok": True, "reason_th": ""}, SAMPLE["script"]]

        def fake_urlopen(req, timeout):
            body = json.loads(req.data)
            self.assertEqual(body["response_format"], {"type": "json_object"})
            content = json.dumps(replies.pop(0), ensure_ascii=False)
            return io.BytesIO(json.dumps({"choices": [{"message": {"content": content}}]}).encode())

        with mock.patch.dict(os.environ, {"DEEPSEEK_API_KEY": "test"}), \
                mock.patch("shortfilm.script_writer.urllib.request.urlopen", fake_urlopen):
            s = script_writer.write_script(SAMPLE["idea"], 60, "comedy", "9:16")
        self.assertFalse(s["demo"])
        self.assertEqual(s["title"], "ส้มฉุน กลับบ้าน")


class PricingTest(unittest.TestCase):
    def test_every_length_makes_money(self):
        for length in script_writer.LENGTHS:
            e = pricing.estimate(length)
            self.assertGreater(e["profit_thb"], 0, e)
        self.assertTrue(200 < pricing.estimate(60)["cost_thb"] < 280)


class StitchTest(unittest.TestCase):
    def test_srt_timing(self):
        srt = stitch.build_srt([{"seconds": 5, "narration_th": "สวัสดี"}, {"seconds": 5, "narration_th": ""},
                                {"seconds": 5, "narration_th": "ลาก่อน"}])
        self.assertIn("00:00:00,200 --> 00:00:04,800\nสวัสดี", srt)
        self.assertIn("2\n00:00:10,200 --> 00:00:14,800\nลาก่อน", srt)


class FalProviderTest(unittest.TestCase):
    def test_submit_and_status_urls(self):
        calls = []

        def fake_urlopen(req, timeout):
            calls.append((req.get_method(), req.full_url, req.data and json.loads(req.data), req.headers))
            if req.get_method() == "POST":
                return io.BytesIO(b'{"request_id": "abc"}')
            if req.full_url.endswith("/status"):
                return io.BytesIO(b'{"status": "COMPLETED"}')
            return io.BytesIO(b'{"video": {"url": "https://example.com/v.mp4"}}')

        p = video.FalProvider("k", "kling3-std")
        with mock.patch("shortfilm.video.urllib.request.urlopen", fake_urlopen):
            rid = p.submit("a cat", 5, "9:16")
            st = p.status(rid)
        self.assertEqual(rid, "abc")
        self.assertEqual(calls[0][1], "https://queue.fal.run/fal-ai/kling-video/v3/standard/text-to-video")
        self.assertEqual(calls[0][2]["duration"], "5")
        self.assertFalse(calls[0][2]["generate_audio"])
        self.assertEqual(calls[0][3]["Authorization"], "Key k")
        self.assertEqual(calls[1][1], "https://queue.fal.run/fal-ai/kling-video/requests/abc/status")
        self.assertEqual(st.state, "done")
        self.assertEqual(st.video_url, "https://example.com/v.mp4")

    def test_needs_key(self):
        with self.assertRaises(ValueError):
            video.FalProvider("")


class BrokenProvider(video.StubProvider):
    name = "broken"

    def submit(self, *a, **k):
        raise ConnectionError("down")


class AppTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.env = mock.patch.dict(os.environ, {"DEEPSEEK_API_KEY": "", "ALLOW_PAID_VIDEO": ""})
        self.env.start()

    def tearDown(self):
        if getattr(self, "app", None):
            self.app.store.close()
        self.env.stop()
        shutil.rmtree(self.dir, ignore_errors=True)

    def test_script_moderation_and_rate_limit(self):
        app = self.app = App(self.dir, video.StubProvider())
        code, d = app.make_script({"idea": "ฉากโป๊"}, "1.1.1.1")
        self.assertEqual(code, 400)
        for _ in range(10):
            code, d = app.make_script({"idea": "แมวหลงทาง", "length_sec": 30}, "2.2.2.2")
            self.assertEqual(code, 200)
        code, d = app.make_script({"idea": "แมวหลงทาง"}, "2.2.2.2")
        self.assertEqual(code, 429)

    def test_paid_provider_needs_switch(self):
        app = self.app = App(self.dir, video.FalProvider("k"))
        _, d = app.make_script({"idea": "แมวหลงทาง", "length_sec": 30}, "1.1.1.1")
        code, _ = app.make_film({"script_id": d["script_id"]})
        self.assertEqual(code, 403)
        self.assertEqual(app.make_film({"script_id": "nope"})[0], 404)

    @unittest.skipUnless(shutil.which("ffmpeg"), "ต้องมี ffmpeg")
    def test_stub_film_end_to_end(self):
        app = self.app = App(self.dir, video.StubProvider())
        _, d = app.make_script({"idea": "แมวหลงทาง", "length_sec": 30, "aspect": "16:9"}, "1.1.1.1")
        code, f = app.make_film({"script_id": d["script_id"]})
        self.assertEqual(code, 200)
        for _ in range(10):
            app.store.step(app.provider)
            if app.store.get(f["film_id"])["status"] in ("done", "failed"):
                break
        film = app.store.get(f["film_id"])
        self.assertEqual(film["status"], "done", film)
        self.assertTrue(app.store.output_path(f["film_id"]).stat().st_size > 1000)

    def test_failed_shots_mark_refund(self):
        os.environ["ALLOW_PAID_VIDEO"] = "1"
        app = App(self.dir, BrokenProvider())
        self.app = app
        _, d = app.make_script({"idea": "แมวหลงทาง", "length_sec": 30}, "1.1.1.1")
        _, f = app.make_film({"script_id": d["script_id"]})
        for _ in range(jobs.MAX_ATTEMPTS * 3):
            app.store.step(app.provider)
        film = app.store.get(f["film_id"])
        self.assertEqual(film["status"], "failed")
        self.assertTrue(film["refund_due"])


if __name__ == "__main__":
    unittest.main()
