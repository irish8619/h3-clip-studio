"""CPU-only web sound settings and exact exports using synthetic media only."""
import asyncio
from contextlib import ExitStack
from pathlib import Path
import shutil
import subprocess
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch
from uuid import uuid4

from aiohttp.test_utils import TestClient, TestServer

import geiru_web as web
from geiru_references import ReferenceSet
from geiru_web_export import export_video, verify_export
from geiru_web_jobs import JobRunner, normalize_audio_mode
from geiru_web_plans import PlanStore


class WebAudioModeTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.source = self.root / "scene.png"
        self.source.write_bytes(b"synthetic submission fixture")
        self.runner = JobRunner(self.root)
        # Do not start a real worker or acquire the production queue's lock.
        self.runner._owner = object()

    def test_normalize_and_validate_choices(self):
        for mode in (None, "auto", "inherit"):
            self.assertIsNone(normalize_audio_mode(mode))
        for mode in ("generated", "reduce_voices", "silent"):
            self.assertEqual(normalize_audio_mode(mode), mode)
        for mode in (False, 1, [], {}, "muted", ""):
            with self.subTest(mode=mode), self.assertRaises(ValueError):
                normalize_audio_mode(mode)

    def test_queue_persists_choice_and_checks_duplicate_request(self):
        key = str(uuid4())
        self.runner.submit(self.source, None, 141, ["scene"], audio_mode="silent", request_id=key)
        loaded = JobRunner(self.root)
        self.assertEqual(loaded._records[0]["audio_mode"], "silent")
        self.runner.submit(self.source, None, 141, ["scene"], audio_mode="silent", request_id=key)
        with self.assertRaises(ValueError):
            self.runner.submit(self.source, None, 141, ["scene"], audio_mode="generated", request_id=key)
        legacy = str(uuid4())
        self.runner.submit(self.source, None, 141, ["scene"], request_id=legacy)
        self.runner.submit(self.source, None, 141, ["scene"], request_id=legacy, audio_mode="inherit")
        self.assertNotIn("audio_mode", JobRunner(self.root)._records[1])

    def test_cli_only_receives_explicit_mode_for_every_shot(self):
        for mode in (None, "auto", "inherit", "generated", "reduce_voices", "silent"):
            for completed in (0, 1):
                with self.subTest(mode=mode, completed=completed):
                    job = {"id": uuid4().hex, "source": str(self.source), "output": None,
                           "references": None, "frames": 141, "prompts": ["one", "two"],
                           "completed": completed, "pause": False, "audio_mode": mode}
                    process = Mock(stdout=[], pid=123)
                    process.wait.return_value = 1
                    popen = Mock()
                    popen.return_value.__enter__ = Mock(return_value=process)
                    popen.return_value.__exit__ = Mock(return_value=False)
                    with patch("geiru_web_jobs.subprocess.Popen", popen), patch.object(self.runner, "_save"):
                        self.runner._render(job)
                    command = popen.call_args.args[0]
                    if mode in (None, "auto", "inherit"):
                        self.assertNotIn("--audio-mode", command)
                    else:
                        self.assertEqual(command[command.index("--audio-mode") + 1], mode)

    def test_plan_media_normalizes_legacy_choices(self):
        for mode in (None, "auto", "inherit", "silent"):
            settings = web.plan_media({"audio_mode": mode})
            self.assertEqual(settings["audio_mode"], "silent" if mode == "silent" else None)

    def test_plan_writer_receives_new_choice_and_keeps_legacy_input(self):
        for mode in (None, "silent", "reduce_voices", "generated"):
            with self.subTest(mode=mode):
                store = PlanStore(self.root / "plans")
                record = {"id": str(uuid4()), "status": "working", "brief": "scene", "subject": "me",
                          "total": 1, "schedule": [], "existing_shots": 0, "outline_shots": [],
                          "full_frames": 120, "target_seconds": 5}
                if mode is not None:
                    record["audio_mode"] = mode
                store.get = Mock(return_value=record)
                store._progress = Mock()
                store.work.put((record["id"], None))
                store.work.put(None)
                with patch("geiru_web_ai.plan_shots", return_value=["scene"]) as generate:
                    store._run()
                if mode is None:
                    self.assertNotIn("audio_mode", generate.call_args.kwargs)
                else:
                    self.assertEqual(generate.call_args.kwargs["audio_mode"], mode)

    def test_http_fresh_continuation_and_approved_plan(self):
        asyncio.run(self._http_scenarios())

    async def _http_scenarios(self):
        plan_id = str(uuid4())
        plan = {"id": plan_id, "status": "ready", "frames": 141, "total": 1,
                "subject": "me", "source_clip": None, "start_upload": None,
                "references": {}, "target_seconds": 5, "audio_mode": "silent"}
        plans = Mock()
        plans.get.return_value = plan
        preset = SimpleNamespace(start=self.source, references=ReferenceSet("me"))
        self.runner.jobs = Mock(return_value=[])
        config = {"authority": "fixture.ts.net:443", "login": "fixture@example.com", "port": 9999}
        with ExitStack() as stack:
            stack.enter_context(patch.object(web, "load_identity_presets", return_value={"me": preset}))
            stack.enter_context(patch.object(web, "clip_file", return_value=self.source))
            stack.enter_context(patch.object(web, "load_timeline", return_value=SimpleNamespace(
                references=ReferenceSet("me"), frames=124, shot_number=1)))
            draft = stack.enter_context(patch.object(web, "draft", return_value={"draft": "scene"}))
            client = TestClient(TestServer(web.create_app(config, self.runner, plans)))
            await client.start_server()
            try:
                headers = {"Host": "fixture.ts.net:443", "Tailscale-User-Login": config["login"],
                           "Origin": "https://fixture.ts.net:443"}
                base = {"preset": "me", "frames": 141, "prompts": ["scene"]}
                for continuing in (False, True):
                    for mode in (None, "auto", "inherit", "generated", "reduce_voices", "silent"):
                        body = dict(base, request_id=str(uuid4()))
                        if continuing:
                            body["source_clip"] = "fixture"
                        if mode is not None:
                            body["audio_mode"] = mode
                        response = await client.post("/api/jobs", json=body, headers=headers)
                        self.assertEqual(response.status, 201, await response.text())
                        self.assertEqual(self.runner._records[-1].get("audio_mode"), normalize_audio_mode(mode))
                body = dict(base, plan_id=plan_id, target_seconds=5, audio_mode="silent")
                response = await client.post("/api/jobs", json=body, headers=headers)
                self.assertEqual(response.status, 201, await response.text())
                self.assertEqual(self.runner._records[-1]["audio_mode"], "silent")
                response = await client.post("/api/jobs", json=dict(body, audio_mode="generated"), headers=headers)
                self.assertEqual(response.status, 400)
                # Old plans with no sound field still submit unchanged.
                plan.pop("audio_mode")
                plan["id"] = str(uuid4())
                body.pop("audio_mode")
                body["plan_id"] = plan["id"]
                response = await client.post("/api/jobs", json=body, headers=headers)
                self.assertEqual(response.status, 201, await response.text())
                self.assertNotIn("audio_mode", self.runner._records[-1])
                response = await client.post("/api/jobs", json=dict(base, audio_mode="invalid"), headers=headers)
                self.assertEqual(response.status, 400)
                for mode in (None, "silent", "reduce_voices", "generated"):
                    body = {"idea": "scene", "subject": "me", "continuation": False}
                    if mode:
                        body["audio_mode"] = mode
                    response = await client.post("/api/draft", json=body, headers=headers)
                    self.assertEqual(response.status, 200, await response.text())
                    self.assertEqual(draft.call_args.kwargs["audio_mode"], mode or "generated")
                response = await client.post("/api/draft", json={"idea": "scene", "audio_mode": "invalid"}, headers=headers)
                self.assertEqual(response.status, 400)
                settings = web.plan_settings(dict(base, subject="me", brief="scene", target_seconds=5,
                                                  audio_mode="silent"), {"me": preset})
                self.assertEqual(settings["audio_mode"], "silent")
            finally:
                await client.close()


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "FFmpeg is required")
class SyntheticExportTests(unittest.TestCase):
    def test_silent_and_original_sound_exports_have_exact_duration(self):
        with tempfile.TemporaryDirectory() as temporary:
            for sound, rate in ((False, 24), (False, 25), (True, 24)):
                with self.subTest(sound=sound, rate=rate):
                    directory = Path(temporary) / f"{sound}-{rate}"
                    directory.mkdir()
                    source = directory / "Long video.mp4"
                    command = ["ffmpeg", "-v", "error", "-nostdin", "-y", "-f", "lavfi",
                               "-i", f"color=c=blue:s=64x64:r={rate}:d=3"]
                    if sound:
                        command += ["-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000:duration=3"]
                    command += ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-g", "48"]
                    command += ["-c:a", "aac"] if sound else ["-an"]
                    subprocess.run(command + [str(source)], check=True, capture_output=True)
                    original = source.read_bytes()
                    output = export_video(source, 1.5)
                    result = verify_export(output, 1.5, has_audio=sound)
                    self.assertEqual({s["codec_type"] for s in result["streams"]},
                                     {"video", "audio"} if sound else {"video"})
                    self.assertEqual(source.read_bytes(), original)
                    # Retry verifies/reuses the completed export without rewriting it.
                    stamp = output.stat().st_mtime_ns
                    self.assertEqual(export_video(source, 1.5), output)
                    self.assertEqual(output.stat().st_mtime_ns, stamp)
                    with self.assertRaises(ValueError):
                        verify_export(output, 1.5, has_audio=not sound)


if __name__ == "__main__":
    unittest.main()
