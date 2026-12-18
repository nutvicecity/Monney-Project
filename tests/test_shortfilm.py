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
        self.assertEqual(s["package"], pricing.DEFAULT_PACKAGE)

    def test_economy_marks_still_shots(self):
        with mock.patch.dict(os.environ, {"DEEPSEEK_API_KEY": ""}):
            s = script_writer.write_script("แมวหลงทาง", 15, "comedy", "9:16", "economy")
            bad_len = script_writer.write_script("แมวหลงทาง", 90, "comedy", "9:16", "economy")
        self.assertEqual([x["kind"] for x in s["shots"]], ["video", "still", "still"])
        self.assertIn(bad_len["length_sec"], pricing.lengths("economy"))

    def test_rejects_bad_ai_output(self):
        with self.assertRaises(script_writer.ScriptError):
            script_writer.validate_script({"shots": []}, 60)
        with self.assertRaises(script_writer.ScriptError):
            script_writer.validate_script({"shots": [{"no": 1}]}, 30)

    def test_deepseek_path(self):
        replies = [{"ok": True, "reason_th": ""}, SAMPLE["script"]]

        sent = []

        def fake_urlopen(req, timeout):
            body = json.loads(req.data)
            sent.append(body["messages"][1]["content"])
            self.assertEqual(body["response_format"], {"type": "json_object"})
            content = json.dumps(replies.pop(0), ensure_ascii=False)
            return io.BytesIO(json.dumps({"choices": [{"message": {"content": content}}]}).encode())

        with mock.patch.dict(os.environ, {"DEEPSEEK_API_KEY": "test"}), \
                mock.patch("shortfilm.script_writer.urllib.request.urlopen", fake_urlopen):
            s = script_writer.write_script(SAMPLE["idea"], 60, "comedy", "9:16", "economy")
        self.assertFalse(s["demo"])
        self.assertEqual(s["title"], "ส้มฉุน กลับบ้าน")
        self.assertIn("ช็อตที่เป็นวิดีโอจริง: 1, 5, 8, 12", sent[1])
        self.assertEqual(sum(x["kind"] == "still" for x in s["shots"]), 8)


class PricingTest(unittest.TestCase):
    def test_every_package_makes_money(self):
        for e in pricing.price_table():
            self.assertGreater(e["profit_thb"], 0, e)
            self.assertGreaterEqual(e["margin_pct"], 50, e)
        self.assertTrue(200 < pricing.estimate(60, "premium")["cost_thb"] < 280)

    def test_economy_is_mostly_stills_and_cheap(self):
        e = pricing.estimate(30, "economy")
        self.assertEqual((e["video_shots"], e["still_shots"]), (2, 4))
        self.assertLess(e["cost_thb"], 40)
        self.assertLess(e["price_thb"], pricing.estimate(30, "standard")["price_thb"])
        self.assertEqual(pricing.video_shot_numbers(12, "economy"), [1, 5, 8, 12])
        self.assertEqual(pricing.video_shot_numbers(3, "economy"), [1])
        self.assertEqual(pricing.video_shot_numbers(6, "premium"), [1, 2, 3, 4, 5, 6])

    def test_static_prices_match(self):
        from shortfilm import build_prices
        with mock.patch.dict(os.environ, {"THB_PER_USD": "35"}):
            fresh = build_prices.build()
        saved = json.loads(build_prices.OUT.read_text("utf-8"))
        self.assertEqual(saved, fresh, "ราคาเปลี่ยนแล้ว รัน python -m shortfilm.build_prices")


class StitchTest(unittest.TestCase):
    @unittest.skipUnless(shutil.which("ffmpeg"), "ต้องมี ffmpeg")
    def test_still_clip_moves(self):
        d = Path(tempfile.mkdtemp())
        try:
            img = d / "a.jpg"
            stitch.run(stitch.placeholder_image_cmd(img, "9:16", "0x264653"))
            for move in stitch.MOVES:
                out = d / f"{move}.mp4"
                stitch.run(stitch.still_clip_cmd(img, out, 2, "9:16", move))
                self.assertGreater(out.stat().st_size, 1000)
        finally:
            shutil.rmtree(d, ignore_errors=True)

    def test_srt_timing(self):
        srt = stitch.build_srt([{"seconds": 5, "narration_th": "สวัสดี"}, {"seconds": 5, "narration_th": ""},
                                {"seconds": 5, "narration_th": "ลาก่อน"}])
        self.assertIn("00:00:00,200 --> 00:00:04,800\nสวัสดี", srt)
        self.assertIn("2\n00:00:10,200 --> 00:00:14,800\nลาก่อน", srt)


class FalProviderTest(unittest.TestCase):
    def _run(self, provider, job, result):
        calls = []

        def fake_urlopen(req, timeout):
            calls.append((req.get_method(), req.full_url, req.data and json.loads(req.data), req.headers))
            if req.get_method() == "POST":
                return io.BytesIO(b'{"request_id": "abc"}')
            if req.full_url.endswith("/status"):
                return io.BytesIO(b'{"status": "COMPLETED"}')
            return io.BytesIO(json.dumps(result).encode())

        with mock.patch("shortfilm.video.urllib.request.urlopen", fake_urlopen):
            rid = provider.submit(job)
            st = provider.status(rid, job["model"])
        return rid, st, calls

    def test_kling_text_to_video(self):
        job = {"kind": "video", "model": "kling3-std", "prompt": "a cat", "seconds": 5, "aspect": "9:16",
               "image_url": None}
        rid, st, calls = self._run(video.FalProvider("k"), job, {"video": {"url": "https://example.com/v.mp4"}})
        self.assertEqual(rid, "abc")
        self.assertEqual(calls[0][1], "https://queue.fal.run/fal-ai/kling-video/v3/standard/text-to-video")
        self.assertEqual(calls[0][2]["duration"], "5")
        self.assertFalse(calls[0][2]["generate_audio"])
        self.assertEqual(calls[0][3]["Authorization"], "Key k")
        self.assertEqual(calls[1][1], "https://queue.fal.run/fal-ai/kling-video/requests/abc/status")
        self.assertEqual((st.state, st.url), ("done", "https://example.com/v.mp4"))

    def test_economy_image_then_motion(self):
        p = video.FalProvider("k")
        img_job = {"kind": "image", "model": "flux-2", "prompt": "a cat", "seconds": 5, "aspect": "9:16",
                   "image_url": None}
        _, st, calls = self._run(p, img_job, {"images": [{"url": "https://example.com/a.jpg"}],
                                              "has_nsfw_concepts": [False]})
        self.assertEqual(calls[0][1], "https://queue.fal.run/fal-ai/flux-2")
        self.assertEqual(calls[0][2]["image_size"], {"width": 720, "height": 1280})
        self.assertEqual(calls[1][1], "https://queue.fal.run/fal-ai/flux-2/requests/abc/status")
        self.assertEqual(st.url, "https://example.com/a.jpg")
        vid_job = {**img_job, "kind": "video", "model": "h3-turbo-i2v", "image_url": st.url}
        _, st2, calls2 = self._run(p, vid_job, {"video": {"url": "https://example.com/v.mp4"}})
        self.assertEqual(calls2[0][1], "https://queue.fal.run/minimax/h3-max-turbo/image-to-video")
        self.assertEqual(calls2[0][2]["image_url"], "https://example.com/a.jpg")
        self.assertEqual(calls2[0][2]["resolution"], "768P")
        self.assertNotIn("aspect_ratio", calls2[0][2])
        self.assertEqual(calls2[1][1], "https://queue.fal.run/minimax/h3-max-turbo/requests/abc/status")
        self.assertEqual(st2.state, "done")
        with self.assertRaises(ValueError):
            p.payload({**vid_job, "image_url": None})

    def test_flagged_image_fails(self):
        job = {"kind": "image", "model": "flux-2", "prompt": "x", "seconds": 5, "aspect": "16:9", "image_url": None}
        _, st, _ = self._run(video.FalProvider("k"), job, {"images": [{"url": "u"}], "has_nsfw_concepts": [True]})
        self.assertEqual(st.state, "failed")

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

    @unittest.skipUnless(shutil.which("ffmpeg"), "ต้องมี ffmpeg")
    def test_stub_economy_film_end_to_end(self):
        app = self.app = App(self.dir, video.StubProvider())
        code, d = app.make_script({"idea": "แมวหลงทาง", "length_sec": 30, "package": "economy"}, "1.1.1.1")
        self.assertEqual(code, 200)
        self.assertEqual(d["estimate"]["package"], "economy")
        _, f = app.make_film({"script_id": d["script_id"]})
        for _ in range(10):
            app.store.step(app.provider)
            if app.store.get(f["film_id"])["status"] in ("done", "failed"):
                break
        film = app.store.get(f["film_id"])
        self.assertEqual(film["status"], "done", film)
        self.assertEqual([s["kind"] for s in film["shots"]], ["video", "still", "still", "still", "still", "video"])
        self.assertEqual({s["stage"] for s in film["shots"] if s["kind"] == "video"}, {"video"})
        self.assertEqual({s["stage"] for s in film["shots"] if s["kind"] == "still"}, {"image"})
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
