"""CPU-only model UI tests; all queues and Tk windows use synthetic temporary inputs."""
import asyncio
from contextlib import ExitStack
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import tkinter as tk
import unittest
from unittest.mock import Mock, patch
from uuid import uuid4

from aiohttp.test_utils import TestClient, TestServer

import geiru_desktop as desktop
import geiru_web as web
from geiru_models import HER_MODEL, MODEL_LABELS
from geiru_references import ReferenceSet
from geiru_web_jobs import JobRunner, normalize_model


class ModelTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.photo = self.root / "original.png"
        self.photo.write_bytes(b"synthetic photo")
        self.runner = JobRunner(self.root)
        self.runner._owner = object()  # Never start a renderer or acquire production locks.

    def test_model_validation_default_and_persistent_queue(self):
        for value in (None, "auto", "inherit"):
            self.assertIsNone(normalize_model(value))
        for value in (False, [], {}, 1, "", "unknown"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                normalize_model(value)
        for model in MODEL_LABELS:
            key = str(uuid4())
            self.runner.submit(self.photo, None, 345, ["One", "Two"], request_id=key, model=model)
            self.assertEqual(JobRunner(self.root)._records[-1]["model"], model)
            self.runner.submit(self.photo, None, 345, ["One", "Two"], request_id=key, model=model)
            with self.assertRaises(ValueError):
                self.runner.submit(self.photo, None, 345, ["One", "Two"], request_id=key,
                                   model="triprism" if model != "triprism" else "fast_h3_omni")
        self.runner.submit(self.photo, None, 141, ["Legacy default"])
        self.assertEqual(self.runner._records[-1]["model"], "triprism")

    def test_resume_model_preserves_checkpoint_other_jobs_and_persists(self):
        self.runner.submit(self.photo, None, 141, ["One", "Two"], model="triprism")
        self.runner.submit(self.photo, None, 141, ["Other queue"], model="triprism")
        job, other = self.runner._records
        other_before = dict(other)
        checkpoint = {"completed": 1, "output": str(self.root / "confirmed.mp4")}
        for status in ("paused", "failed", "interrupted"):
            with self.subTest(status=status):
                job.update(checkpoint, status=status, model="triprism", pause=True, step=7)
                result = self.runner.action(job["id"], "resume", model="triprism_w6a8")
                self.assertEqual(result["model"], "triprism_w6a8")
                self.assertEqual((job["status"], job["step"], job["pause"]), ("queued", 0, False))
                for key, value in checkpoint.items():
                    self.assertEqual(job[key], value)
                self.assertEqual(other, other_before)
                saved = json.loads(self.runner.state_file.read_text(encoding="utf-8"))["jobs"]
                self.assertEqual(saved[0], job)
                self.assertEqual(saved[1], other_before)

    def test_resume_rejects_model_changes_for_active_or_completed_queues(self):
        self.runner.submit(self.photo, None, 141, ["One", "Two"], model="triprism")
        job = self.runner._records[0]
        for status in ("queued", "waiting", "running", "pausing", "completed"):
            with self.subTest(status=status):
                job.update(status=status, pause=False)
                before = dict(job)
                with self.assertRaises(ValueError):
                    self.runner.action(job["id"], "resume", model="triprism_w6a8")
                self.assertEqual(job, before)
        job["status"] = "paused"
        before = dict(job)
        for model in (False, [], {}, 1, "", "unknown"):
            with self.subTest(model=model), self.assertRaises(ValueError):
                self.runner.action(job["id"], "resume", model=model)
            self.assertEqual(job, before)
        with self.assertRaises(ValueError):
            self.runner.action(job["id"], "pause", model="triprism_w6a8")
        self.assertEqual(job, before)

    def test_legacy_pause_resume_and_inherited_model_keep_existing_choice(self):
        self.runner.submit(self.photo, None, 141, ["One", "Two"], model="triprism_w6a8")
        job = self.runner._records[0]
        for model in (None, "auto", "inherit"):
            self.runner.action(job["id"], "pause")
            self.assertEqual(job["status"], "paused")
            self.runner.action(job["id"], "resume", model=model)
            self.assertEqual((job["status"], job["model"]), ("queued", "triprism_w6a8"))
        job["status"] = "pausing"
        self.runner.action(job["id"], "resume")
        self.assertEqual((job["status"], job["model"]), ("running", "triprism_w6a8"))
        self.runner.action(job["id"], "resume", model="triprism_w6a8")
        self.assertEqual(job["status"], "running")
        job.pop("model")
        # A legacy continuation can inherit a different model from its saved video.
        with self.assertRaises(ValueError):
            self.runner.action(job["id"], "resume", model="triprism")
        self.assertNotIn("model", job)
        job["status"] = "paused"
        self.runner.action(job["id"], "resume")
        self.assertNotIn("model", job)

    def test_trained_solo_starts_with_selected_photo_and_accepts_manual_references(self):
        presets = {"her": SimpleNamespace(start=self.root / "default.png",
            references=ReferenceSet("her", (self.root / "saved-face.png",), picture_roles=("her",)))}
        data = {"preset": "her", "model": HER_MODEL, "start_upload": "opening", "frames": 141,
                "prompts": ["She turns.", "She waves."]}
        with patch.object(web, "uploaded", side_effect=lambda name, kind: self.root / (name + ".png")):
            source, refs, frames, prompts = web.build_submission(data, presets)
            self.assertEqual((source, refs, frames, prompts), (self.root / "opening.png",
                             presets["her"].references, 141, data["prompts"]))
            refs = web.build_submission(dict(data, references={"pictures": ["manual"]}), presets)[1]
            self.assertEqual(refs.pictures, (self.root / "saved-face.png", self.root / "manual.png"))
            self.assertEqual(refs.picture_roles, ("her", ""))
            self.assertEqual(web.build_submission(dict(data, model="triprism"), presets)[1], presets["her"].references)

    def test_legacy_web_queue_without_model_loads_and_runs_default(self):
        self.runner.submit(self.photo, None, 141, ["Legacy default"])
        self.runner._records[0].pop("model")
        self.runner._save()
        loaded = JobRunner(self.root)
        self.assertEqual(loaded.jobs()[0]["model"], "triprism")
        job = loaded._records[0]
        process = Mock(stdout=[], pid=123)
        process.wait.return_value = 1
        popen = Mock()
        popen.return_value.__enter__ = Mock(return_value=process)
        popen.return_value.__exit__ = Mock(return_value=False)
        with patch("geiru_web_jobs.subprocess.Popen", popen):
            loaded._render(job)
        command = popen.call_args.args[0]
        self.assertEqual(command[command.index("--model") + 1], "triprism")
        self.assertEqual(JobRunner(self.root)._records[0]["model"], "triprism")

    def test_continuation_inheritance_frozen_for_every_web_shot(self):
        clip = self.root / "saved.mp4"
        clip.write_bytes(b"synthetic video")
        with patch("geiru_project.load_timeline", return_value=SimpleNamespace(model="fast_h3_omni")):
            self.runner.submit(clip, None, 345, ["One", "Two"])
        job = self.runner._records[-1]
        self.assertEqual(job["model"], "fast_h3_omni")
        for completed in (0, 1):
            job["completed"] = completed
            process = Mock(stdout=[], pid=123)
            process.wait.return_value = 1
            popen = Mock()
            popen.return_value.__enter__ = Mock(return_value=process)
            popen.return_value.__exit__ = Mock(return_value=False)
            with patch("geiru_web_jobs.subprocess.Popen", popen):
                self.runner._render(job)
            command = popen.call_args.args[0]
            self.assertEqual(command[command.index("--model") + 1], "fast_h3_omni")

    def test_http_models_fresh_continuation_and_plan(self):
        asyncio.run(self.http_models())

    async def http_models(self):
        plan = {"id": str(uuid4()), "status": "ready", "frames": 345, "total": 2,
                "subject": "me", "source_clip": None, "start_upload": None,
                "references": {}, "target_seconds": 20, "audio_mode": None, "model": "fast_h3_omni"}
        plans = Mock()
        plans.get.return_value = plan
        preset = SimpleNamespace(start=self.photo, references=ReferenceSet("me"))
        self.runner.desktop = Mock(return_value={"busy": False})
        config = {"authority": "fixture.ts.net:443", "login": "fixture@example.com", "port": 9999}
        with ExitStack() as stack:
            stack.enter_context(patch.object(web, "load_identity_presets", return_value={"me": preset}))
            stack.enter_context(patch.object(web, "clip_file", return_value=self.photo))
            stack.enter_context(patch.object(web, "load_timeline", return_value=SimpleNamespace(
                references=ReferenceSet("me"), frames=124, shot_number=1, model="fast_h3_omni")))
            stack.enter_context(patch.object(web, "library", return_value=[]))
            stack.enter_context(patch.object(web, "ai_status", return_value={}))
            client = TestClient(TestServer(web.create_app(config, self.runner, plans)))
            await client.start_server()
            try:
                headers = {"Host": config["authority"], "Tailscale-User-Login": config["login"],
                           "Origin": "https://" + config["authority"]}
                response = await client.get("/api/state", headers=headers)
                state = await response.json()
                self.assertEqual(state["models"], MODEL_LABELS)
                self.assertEqual(state["jobs"], [])
                base = {"preset": "me", "frames": 345, "prompts": ["One", "Two"], "model": "fast_h3_omni"}
                for source in ({}, {"source_clip": "fixture"}):
                    response = await client.post("/api/jobs", json=dict(base, **source), headers=headers)
                    self.assertEqual(response.status, 201, await response.text())
                    self.assertEqual(self.runner._records[-1]["model"], "fast_h3_omni")
                    self.assertEqual(JobRunner(self.root)._records[-1]["model"], "fast_h3_omni")
                    response = await client.get("/api/state", headers=headers)
                    self.assertEqual((await response.json())["jobs"][-1]["model"], "fast_h3_omni")
                response = await client.post("/api/jobs", json=dict(base, model="invalid"), headers=headers)
                self.assertEqual(response.status, 400)
                body = dict(base, plan_id=plan["id"], target_seconds=20)
                response = await client.post("/api/jobs", json=body, headers=headers)
                self.assertEqual(response.status, 201, await response.text())
                for model in ("triprism", None):
                    response = await client.post("/api/jobs", json=dict(body, model=model), headers=headers)
                    self.assertEqual(response.status, 400)
                # Legacy records remain visible to the phone even without a saved model.
                self.runner._records[0].pop("model")
                response = await client.get("/api/state", headers=headers)
                self.assertEqual((await response.json())["jobs"][0]["model"], "triprism")
            finally:
                await client.close()

    def test_http_resume_with_model(self):
        asyncio.run(self.http_resume_with_model())

    async def http_resume_with_model(self):
        self.runner.submit(self.photo, None, 141, ["One", "Two"], model="triprism")
        job = self.runner._records[0]
        job.update(status="paused", completed=1, output=str(self.root / "confirmed.mp4"))
        config = {"authority": "fixture.ts.net:443", "login": "fixture@example.com", "port": 9999}
        with patch.object(web, "load_identity_presets", return_value={}):
            client = TestClient(TestServer(web.create_app(config, self.runner, Mock())))
            await client.start_server()
            try:
                headers = {"Host": config["authority"], "Tailscale-User-Login": config["login"],
                           "Origin": "https://" + config["authority"]}
                url = "/api/jobs/" + job["id"] + "/action"
                response = await client.post(url, json={"action": "resume", "model": "triprism_w6a8"},
                                             headers=headers)
                self.assertEqual(response.status, 200, await response.text())
                self.assertEqual((job["status"], job["model"], job["completed"]),
                                 ("queued", "triprism_w6a8", 1))
                before = dict(job)
                for model in ("triprism", "invalid", []):
                    response = await client.post(url, json={"action": "resume", "model": model},
                                                 headers=headers)
                    self.assertEqual(response.status, 400, await response.text())
                    self.assertEqual(job, before)
                response = await client.post(url, json={"action": "pause"}, headers=headers)
                self.assertEqual(response.status, 200, await response.text())
                response = await client.post(url, json={"action": "resume"}, headers=headers)
                self.assertEqual(response.status, 200, await response.text())
                self.assertEqual((job["status"], job["model"]), ("queued", "triprism_w6a8"))
            finally:
                await client.close()

    def test_real_tk_queue_project_is_ready_without_rendering_and_freezes_model(self):
        window = tk.Tk()
        window.withdraw()
        app = desktop.GeiruApp(window, root=self.root)
        window.update_idletasks()
        self.addCleanup(app.close)
        (self.root / "geiru_app_engine.py").write_text("# fixture")
        app.begin_render = Mock()
        reference = self.root / "face.png"
        reference.write_bytes(b"synthetic reference")
        data = {"name": "Omni review", "source": str(self.photo),
                "references": ReferenceSet("her", (reference,), picture_roles=("her",)).to_dict(),
                "prompts": ["First action.", "Second action."], "frames": 345,
                "audio_mode": "reduce_voices", "model": "fast_h3_omni"}
        project = self.root / "review.json"
        project.write_text(json.dumps(data), encoding="utf-8")
        with patch.object(desktop.threading, "Thread") as thread:
            app.load_queue_project(project)
            # Keep this isolated test window hidden; the real loader exposes it for review.
            self.assertEqual(app.queue_window.state(), "normal")
            app.queue_window.withdraw()
            window.update_idletasks()
            thread.assert_not_called()
        app.begin_render.assert_not_called()
        self.assertFalse(app.running)
        self.assertFalse(app.queue_items)
        self.assertEqual(app.selected_source(), self.photo)
        self.assertEqual(app.references_for(self.photo).picture_roles, ("her",))
        self.assertEqual(app.frames.get(), "345")
        self.assertEqual(app.sound_label.get(), "Background only")
        self.assertEqual(app.model_choice.get(), MODEL_LABELS["fast_h3_omni"])
        self.assertEqual(app.queue_window.title(), "Omni review — Prompt queue — Geiru")
        self.assertIn("2 shots ready to review", app.queue_status.get())
        self.assertEqual(app.queue_text.get("1.0", "end-1c"), "First action.\n---\nSecond action.")
        app.run_queue()
        first = app.begin_render.call_args.args[0]
        self.assertEqual(first.model, "fast_h3_omni")
        app.show_model("triprism")
        output = self.root / "fixture.mp4"
        output.write_bytes(b"synthetic completed receipt")
        app.active_request = first
        app.finish(0, output)
        self.assertEqual(app.begin_render.call_args.args[0].model, "fast_h3_omni")
        self.assertEqual(app.begin_render.call_args.args[0].prompt, "Second action.")
        app.queue_items = []

    def test_desktop_inherits_timeline_model_and_preserves_manual_choice(self):
        window = tk.Tk()
        window.withdraw()
        app = desktop.GeiruApp(window, root=self.root)
        window.update_idletasks()
        self.addCleanup(app.close)
        clip = self.root / "saved.mp4"
        clip.write_bytes(b"synthetic video")
        clip.with_suffix(".geiru.json").write_text("{}")
        timeline = SimpleNamespace(model="fast_h3_omni", audio_mode="generated", references=ReferenceSet())
        with patch("geiru_project.load_timeline", return_value=timeline):
            app.use_timeline(clip)
            self.assertEqual(app.selected_model(), "fast_h3_omni")
            app.show_model("triprism")
            app.source_changed()
            self.assertEqual(app.selected_model(), "triprism")

    def test_trained_desktop_keeps_opening_and_manual_reference_when_changing_photos(self):
        window = tk.Tk()
        window.withdraw()
        app = desktop.GeiruApp(window, root=self.root)
        self.addCleanup(app.close)
        app.source.set(str(self.photo))
        manual = self.root / "manual.png"
        app.bind_references(self.photo, ReferenceSet("auto", (manual,)))
        app.show_model(HER_MODEL)
        app.model_selected()
        self.assertEqual(app.selected_source(), self.photo)
        self.assertEqual(app.references_for(self.photo), ReferenceSet("her", (manual,)))
        other = self.root / "new-opening.png"
        with patch.object(desktop.filedialog, "askopenfilename", return_value=str(other)):
            app.choose_photo()
        self.assertEqual(app.references_for(other), ReferenceSet("her", (manual,)))
        self.assertEqual(app.selected_model(), HER_MODEL)


if __name__ == "__main__":
    unittest.main()
