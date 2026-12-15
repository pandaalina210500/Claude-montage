"""Offline tests for tools/wan22.py (no network, nothing is charged).

Run: python3 -m unittest discover -s tests -v
"""

import argparse
import io
import json
import sys
import tempfile
import unittest
import urllib.error
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import wan22  # noqa: E402

# Trimmed copies of the fal.ai input schemas (fields and limits as fal publishes them).
PRO_T2V = {
    "required": ["prompt"],
    "properties": {
        "prompt": {"type": "string"},
        "negative_prompt": {"type": "string", "default": ""},
        "num_frames": {"type": "integer", "default": 81, "minimum": 17, "maximum": 161},
        "frames_per_second": {"default": 16, "anyOf": [{"type": "integer", "minimum": 4, "maximum": 60}, {"type": "null"}]},
        "resolution": {"type": "string", "default": "720p", "enum": ["480p", "580p", "720p"]},
        "aspect_ratio": {"type": "string", "default": "16:9", "enum": ["16:9", "9:16", "1:1"]},
        "seed": {"anyOf": [{"type": "integer"}, {"type": "null"}]},
        "guidance_scale": {"type": "number", "default": 3.5, "minimum": 1, "maximum": 10},
        "enable_prompt_expansion": {"type": "boolean", "default": False},
        "num_interpolated_frames": {"type": "integer", "default": 1, "minimum": 0, "maximum": 4},
        "adjust_fps_for_interpolation": {"type": "boolean", "default": True},
    },
}
TURBO_I2V = {
    "required": ["prompt", "image_url"],
    "properties": {
        "prompt": {"type": "string"},
        "image_url": {"type": "string"},
        "end_image_url": {"anyOf": [{"type": "string"}, {"type": "null"}]},
        "aspect_ratio": {"type": "string", "default": "auto", "enum": ["auto", "16:9", "9:16", "1:1"]},
        "resolution": {"type": "string", "default": "720p", "enum": ["480p", "580p", "720p"]},
    },
}
TURBO_T2V = {
    "required": ["prompt"],
    "properties": {
        "prompt": {"type": "string"},
        "aspect_ratio": {"type": "string", "default": "16:9", "enum": ["16:9", "9:16", "1:1"]},
    },
}
SCHEMAS = {
    "fal-ai/wan/v2.2-a14b/text-to-video": PRO_T2V,
    "fal-ai/wan/v2.2-a14b/image-to-video/turbo": TURBO_I2V,
    "fal-ai/wan/v2.2-a14b/text-to-video/turbo": TURBO_T2V,
}


def args_for(argv):
    return wan22.parse_args(argv)


def build(argv):
    return wan22.build_request(args_for(argv), schema_loader=SCHEMAS.get)


class FramesAndCost(unittest.TestCase):
    def test_frames_follow_4n_plus_1(self):
        self.assertEqual(wan22.frames_for_seconds(5, 16), 81)    # fal default
        self.assertEqual(wan22.frames_for_seconds(10, 16), 161)  # fal maximum
        self.assertEqual(wan22.frames_for_seconds(5, 24), 121)
        self.assertEqual(wan22.frames_for_seconds(0.1, 16), 5)

    def test_length_and_cost(self):
        secs = wan22.estimate_seconds({"num_frames": 81}, PRO_T2V)
        self.assertAlmostEqual(secs, 81 / 16)
        self.assertAlmostEqual(wan22.estimate_cost(0.08, "seconds", secs), 0.405, places=3)
        self.assertEqual(wan22.estimate_cost(0.10, "videos", None), 0.10)
        self.assertIsNone(wan22.estimate_cost(None, None, 5))
        self.assertIsNone(wan22.estimate_seconds({}, TURBO_T2V))

    def test_interpolation_without_fps_adjust_makes_clip_longer(self):
        payload = {"num_frames": 81, "adjust_fps_for_interpolation": False, "num_interpolated_frames": 1}
        self.assertAlmostEqual(wan22.estimate_seconds(payload, PRO_T2V), 161 / 16)


class BuildRequest(unittest.TestCase):
    def test_default_is_turbo_text_to_video(self):
        req = build(["a boat", "--aspect", "9:16"])
        self.assertEqual(req["endpoint"], "fal-ai/wan/v2.2-a14b/text-to-video/turbo")
        self.assertEqual(req["payload"], {"prompt": "a boat", "aspect_ratio": "9:16"})

    def test_pro_seconds_and_types(self):
        req = build(["x", "--preset", "pro", "--seconds", "8", "--seed", "7",
                     "--param", "guidance_scale=5", "--param", "enable_prompt_expansion=yes"])
        p = req["payload"]
        self.assertEqual(p["num_frames"], 129)
        self.assertEqual(p["seed"], 7)
        self.assertEqual(p["guidance_scale"], 5.0)
        self.assertIs(p["enable_prompt_expansion"], True)

    def test_local_image_becomes_data_uri(self):
        with tempfile.TemporaryDirectory() as tmp:
            img = Path(tmp) / "frame.png"
            img.write_bytes(b"\x89PNG\r\n\x1a\nfake")
            req = build(["zoom in", "--image", str(img)])
        self.assertEqual(req["endpoint"], "fal-ai/wan/v2.2-a14b/image-to-video/turbo")
        self.assertTrue(req["payload"]["image_url"].startswith("data:image/png;base64,"))
        self.assertEqual(wan22.printable(req["payload"])["image_url"], "data:image/png;base64,<base64 omitted>")

    def test_errors_before_paying(self):
        cases = [
            (["x", "--preset", "fast", "--image", "https://e.com/a.jpg"], "no image-to-video"),
            (["x", "--seconds", "5"], "fixed length"),
            (["x", "--preset", "pro", "--resolution", "1080p"], "allowed ['480p'"),
            (["x", "--preset", "pro", "--param", "guidance_scale=20"], "allowed range 1..10"),
            (["x", "--preset", "pro", "--param", "foo=1"], "does not take 'foo'"),
            (["x", "--end-image", "https://e.com/a.jpg"], "needs --image"),
            (["x", "--image", "/no/such/file.png"], "file not found"),
            (["x", "--param", "novalue"], "key=value"),
        ]
        for argv, message in cases:
            with self.subTest(argv=argv):
                with self.assertRaises(wan22.WanError) as ctx:
                    build(argv)
                self.assertIn(message, str(ctx.exception))

    def test_unknown_schema_is_sent_with_a_note(self):
        req = wan22.build_request(args_for(["x", "--endpoint", "fal-ai/other"]), schema_loader=lambda _: None)
        self.assertEqual(req["payload"], {"prompt": "x"})
        self.assertTrue(req["notes"])


class Network(unittest.TestCase):
    def test_credentials_only_go_to_fal(self):
        with self.assertRaises(wan22.WanError):
            wan22.fal_request("GET", "https://example.com/x")

    def _http_429(self, *a, **k):
        raise urllib.error.HTTPError("https://queue.fal.run/x", 429, "Too Many", {}, io.BytesIO(b"{}"))

    def test_post_is_never_retried(self):
        with mock.patch.object(wan22, "RETRY_WAITS", (0, 0)), \
             mock.patch("urllib.request.urlopen", side_effect=self._http_429) as op:
            with self.assertRaises(wan22.WanError):
                wan22.fal_request("POST", "https://queue.fal.run/fal-ai/x", {"prompt": "x"})
        self.assertEqual(op.call_count, 1)

    def test_get_is_retried(self):
        with mock.patch.object(wan22, "RETRY_WAITS", (0, 0)), \
             mock.patch("urllib.request.urlopen", side_effect=self._http_429) as op:
            with self.assertRaises(wan22.WanError):
                wan22.fal_request("GET", "https://api.fal.ai/v1/models/pricing")
        self.assertEqual(op.call_count, 3)

    def test_prices_fall_back_when_api_fails(self):
        with mock.patch.object(wan22, "CACHE", wan22.MetaCache(None)), \
             mock.patch.object(wan22, "fal_request", side_effect=wan22.WanError("down")):
            price, unit, src = wan22.fetch_price("fal-ai/wan/v2.2-a14b/text-to-video")
            self.assertEqual((price, unit), (0.08, "seconds"))
            self.assertIn("2026-12-15", src)
            self.assertIsNone(wan22.fetch_price("fal-ai/unknown")[0])


class Jobs(unittest.TestCase):
    def test_job_log_merges_updates_and_finds_last(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            wan22.record_job(out, {"request_id": "a", "endpoint": "e1", "state": "submitted"})
            wan22.record_job(out, {"request_id": "b", "endpoint": "e2", "state": "submitted"})
            wan22.record_job(out, {"request_id": "a", "state": "downloaded", "file": "f.mp4"})
            self.assertEqual(wan22.find_job(out, "a"), {"request_id": "a", "endpoint": "e1",
                                                         "state": "downloaded", "file": "f.mp4"})
            self.assertEqual(wan22.find_job(out, "last")["request_id"], "b")
            with self.assertRaises(wan22.WanError):
                wan22.find_job(out, "zzz")

    def test_dry_run_never_submits(self):
        with mock.patch.object(wan22, "fetch_input_schema", SCHEMAS.get), \
             mock.patch.object(wan22, "fetch_price", return_value=(0.1, "videos", "test")), \
             mock.patch.object(wan22, "submit", side_effect=AssertionError("submitted!")):
            buf = io.StringIO()
            with redirect_stdout(buf):
                code = wan22.main(["a boat"])
        self.assertEqual(code, 0)
        self.assertIn("Nothing was sent", buf.getvalue())

    def test_yes_submits_once_records_job_and_downloads(self):
        queued = {"request_id": "req-123456789", "status_url": "https://queue.fal.run/s",
                  "response_url": "https://queue.fal.run/r"}

        def fake_fal(method, url, body=None, timeout=60):
            if url.startswith("https://queue.fal.run/s"):
                return {"status": "COMPLETED"}
            if url == "https://queue.fal.run/r":
                return {"video": {"url": "https://v3.fal.media/files/x.mp4"}, "seed": 99, "prompt": "a boat"}
            raise AssertionError(url)

        def fake_download(url, dest, timeout=300):
            dest.write_bytes(b"mp4")

        with tempfile.TemporaryDirectory() as tmp, \
             mock.patch.object(wan22, "fetch_input_schema", SCHEMAS.get), \
             mock.patch.object(wan22, "fetch_price", return_value=(0.1, "videos", "test")), \
             mock.patch.object(wan22, "submit", return_value=queued) as sub, \
             mock.patch.object(wan22, "fal_request", side_effect=fake_fal), \
             mock.patch.object(wan22, "download", side_effect=fake_download), \
             mock.patch.object(wan22, "probe", return_value=""):
            with redirect_stdout(io.StringIO()):
                code = wan22.main(["a boat", "--yes", "--out", tmp, "--name", "clip1", "--poll", "0"])
            self.assertEqual(code, 0)
            self.assertEqual(sub.call_count, 1)
            self.assertTrue((Path(tmp) / "clip1.mp4").exists())
            meta = json.loads((Path(tmp) / "clip1.json").read_text())
            self.assertEqual(meta["seed"], 99)
            job = wan22.find_job(Path(tmp), "req-123456789")
            self.assertEqual(job["state"], "downloaded")
            # resuming a finished job does not download or pay again
            with mock.patch.object(wan22, "fal_request", side_effect=AssertionError("called")):
                with redirect_stdout(io.StringIO()):
                    self.assertEqual(wan22.main(["--resume", "last", "--out", tmp]), 0)


if __name__ == "__main__":
    unittest.main()
