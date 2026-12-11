"""CPU-only model selection, native workflow and timeline compatibility checks."""
from contextlib import ExitStack, nullcontext
from dataclasses import replace
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import geiru_app_engine as engine
import geiru_project as project
from geiru_models import (DEFAULT_MODEL, FAST_H3_OMNI_CHECKPOINT, HER_MODEL, HER_LORA,
                          HER_LORA_STRENGTH, HER_TRIGGER, MODEL_LABELS, W6A8_MODEL, W6A8_CHECKPOINT)
from geiru_references import ReferenceSet, VideoReference


class ModelSelectionTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="geiru-model-test-")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.input = self.root / "input"
        self.clips = self.root / "clips"
        self.input.mkdir()
        self.clips.mkdir()
        for module, values in ((project, {"ROOT": self.root, "INPUT": self.input, "CLIPS": self.clips}),
                               (engine, {"INPUT": self.input, "OUTPUT": self.clips})):
            for name, value in values.items():
                setting = patch.object(module, name, value)
                setting.start()
                self.addCleanup(setting.stop)
        self.photo = self.file("input/photo.png")

    def file(self, relative):
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"CPU fixture; no user media")
        return path

    def timeline(self, model=DEFAULT_MODEL):
        video = self.file("clips/previous.mp4")
        latent = self.file("clips/previous.safetensors")
        state = project.Timeline(self.photo, latent, latent, 1, 124, False, model=model)
        project.write_manifest(video, state, video.stat().st_size)
        return video

    def test_legacy_defaults_and_manifest_roundtrip(self):
        self.assertEqual(MODEL_LABELS, {"triprism": "TriPRISM TurboFusion",
                                       W6A8_MODEL: "TriPRISM TurboFusion W6A8",
                                       HER_MODEL: "TriPRISM + her trained likeness", "fast_h3_omni": "FastH3 Omni"})
        self.assertEqual(project.begin_take(self.photo).model, DEFAULT_MODEL)
        video = self.timeline("fast_h3_omni")
        self.assertEqual(project.load_timeline(video).model, "fast_h3_omni")
        manifest = video.with_suffix(".geiru.json")
        data = json.loads(manifest.read_text())
        data.pop("model")
        manifest.write_text(json.dumps(data))
        before = manifest.read_bytes()
        self.assertEqual(project.load_timeline(video).model, DEFAULT_MODEL)
        self.assertEqual(project.begin_take(video).model, DEFAULT_MODEL)
        self.assertEqual(manifest.read_bytes(), before)

    def test_continuation_inherits_model_and_explicit_override_preserves_parent(self):
        for original, override in (("fast_h3_omni", "triprism"), ("triprism", "fast_h3_omni"),
                                   (HER_MODEL, "triprism"), (DEFAULT_MODEL, W6A8_MODEL)):
            video = self.timeline(original)
            before = video.with_suffix(".geiru.json").read_bytes()
            inherited = project.begin_take(video)
            self.assertEqual(inherited.model, original)
            self.assertEqual(inherited.shot_number, 2)
            self.assertEqual(inherited.latent_dir.joinpath("clip_00001.safetensors").read_bytes(),
                             project.load_timeline(video).first_latent.read_bytes())
            self.assertEqual(project.begin_take(video, model=override).model, override)
            self.assertEqual(video.with_suffix(".geiru.json").read_bytes(), before)

    def test_invalid_model_rejected_before_creating_a_take(self):
        before = set(self.clips.iterdir())
        for bad in ("unknown", "FastH3 Omni", [], 1):
            with self.subTest(model=bad), self.assertRaisesRegex(ValueError, "Model must be"):
                project.begin_take(self.photo, model=bad)
        self.assertEqual(set(self.clips.iterdir()), before)
        video = self.timeline()
        manifest = video.with_suffix(".geiru.json")
        data = json.loads(manifest.read_text())
        data["model"] = "unknown"
        manifest.write_text(json.dumps(data))
        with self.assertRaisesRegex(ValueError, "Model must be"):
            project.load_timeline(video)

    def test_legacy_take_graph_keeps_existing_model_and_attention(self):
        take = project.begin_take(self.photo)
        values = vars(take).copy()
        values.pop("model")
        graph = engine.build_graph(take, 141, "She waves.", 3)
        self.assertEqual(graph, engine.build_graph(SimpleNamespace(**values), 141, "She waves.", 3))
        saved = json.loads((engine.SESSION / "geiru-desktop-api.json").read_text(encoding="utf-8-sig"))
        for key in ("92:84", "92:79", "92:80", "92:81", "92:83", "101", "16", "17"):
            self.assertEqual(graph[key], saved[key])
        self.assertNotIn("omni_vsa", graph)

    def test_w6a8_continuation_swaps_checkpoint_and_adds_sparse_attention(self):
        take = project.begin_take(self.timeline())
        prior = engine.build_graph(take, 277, "She waves.", 4)
        graph = engine.build_graph(replace(take, model=W6A8_MODEL), 277, "She waves.", 4)
        self.assertEqual(graph["92:84"]["inputs"]["unet_name"], W6A8_CHECKPOINT)
        sparse = graph.pop("omni_vsa")["inputs"]
        self.assertEqual((sparse["model"], sparse["selection"], sparse["selection.keep_percent"]),
                         (["92:83", 0], "vsa", 10))
        self.assertEqual(sparse["sink_conditioning"], "exact_kv_and_rows")
        for node_id in ("17", "99"):
            self.assertEqual(graph[node_id]["inputs"]["model"], ["omni_vsa", 0])
            graph[node_id]["inputs"]["model"] = ["92:83", 0]
        # The chain's brightness protection is left on.
        self.assertTrue(graph["101"]["inputs"]["enabled"])
        prior["92:84"]["inputs"]["unet_name"] = W6A8_CHECKPOINT
        self.assertEqual(graph, prior)

    def test_w6a8_without_sparse_only_swaps_checkpoint(self):
        take = project.begin_take(self.timeline())
        prior = engine.build_graph(take, 277, "She waves.", 4)
        with patch.object(engine, "W6A8_SPARSE", False):
            graph = engine.build_graph(replace(take, model=W6A8_MODEL), 277, "She waves.", 4)
        prior["92:84"]["inputs"]["unet_name"] = W6A8_CHECKPOINT
        self.assertEqual(graph, prior)

    def test_omni_graph_uses_native_checkpoint_and_trained_attention(self):
        take = project.begin_take(self.photo, model="fast_h3_omni")
        graph = engine.build_graph(take, 243, "She waves.", 4)
        self.assertEqual(graph["92:84"]["inputs"],
                         {"unet_name": FAST_H3_OMNI_CHECKPOINT, "weight_dtype": "default"})
        self.assertEqual(graph["16"]["inputs"]["sampler_name"], "euler")
        schedule = graph["17"]["inputs"]
        self.assertEqual((schedule["scheduler"], schedule["steps"], schedule["denoise"]), ("simple", 8, 1))
        self.assertEqual(graph["92:80"]["inputs"]["shift_video"], 12)
        self.assertEqual(graph["92:80"]["inputs"]["shift_audio"], 3)
        sparse = graph["omni_vsa"]["inputs"]
        self.assertEqual((sparse["selection"], sparse["selection.keep_percent"]), ("vsa", 10))
        self.assertEqual((sparse["start_percent"], sparse["end_percent"]), (0, 1))
        self.assertEqual(sparse["sink_conditioning"], "exact_kv_and_rows")
        self.assertEqual(schedule["model"], ["omni_vsa", 0])
        self.assertEqual(graph["99"]["inputs"]["model"], ["omni_vsa", 0])
        self.assertFalse(graph["101"]["inputs"]["enabled"])
        self.assertEqual(graph["14"]["class_type"], "BasicGuider")
        self.assertEqual(graph["14"]["inputs"]["model"], ["101", 0])

    def test_trained_likeness_changes_only_model_patch_and_prompt(self):
        take = project.begin_take(self.photo)
        action = "She raises her hand.\nShe lowers it and turns."
        prompt = engine.native_prompt(action, ReferenceSet("her"), audio_mode="silent")
        baseline = engine.build_graph(take, 141, prompt, 7)
        variant = engine.build_graph(replace(take, model=HER_MODEL), 141, prompt, 7)
        self.assertEqual(variant.pop("her_identity_lora")["inputs"], {
            "model": ["92:84", 0], "lora_name": HER_LORA, "strength_model": HER_LORA_STRENGTH})
        self.assertEqual(variant["92:79"]["inputs"]["model"], ["her_identity_lora", 0])
        variant["92:79"]["inputs"]["model"] = ["92:84", 0]
        rendered_prompt = variant["77"]["inputs"]["prompt"]
        self.assertIn("[Shot 1] " + HER_TRIGGER + ". " + action, rendered_prompt)
        variant["77"]["inputs"]["prompt"] = rendered_prompt.replace(HER_TRIGGER + ". ", "", 1)
        self.assertEqual(variant, baseline)
        manual = "subject_definitions:\nKeep her face.\n\ndetailed_description:\n" + action
        for original in (manual, action, HER_TRIGGER + ". " + action):
            rendered = engine.build_graph(replace(take, model=HER_MODEL), 141, original, 7)["77"]["inputs"]["prompt"]
            self.assertEqual(rendered.count(HER_TRIGGER), 1)
            self.assertIn(action, rendered)

    def test_omni_preserves_opening_references_and_continuations_in_all_audio_modes(self):
        references = ReferenceSet(pictures=(self.file("input/person.png"),),
                                  videos=(VideoReference(self.file("input/motion.mp4"), True),),
                                  audios=(self.file("input/sound.wav"),))
        first = replace(project.begin_take(self.photo, model="fast_h3_omni"), references=references)
        for mode in project.AUDIO_MODES:
            for continuing in (False, True):
                take = replace(first, audio_mode=mode, shot_number=2 if continuing else 1,
                               parent=self.clips / "previous.mp4" if continuing else None,
                               prior_full_tail=continuing)
                with self.subTest(mode=mode, continuing=continuing):
                    graph = engine.build_graph(take, 141, "She waves.", 8)
                    self.assertEqual("opening_guide" in graph, not continuing)
                    self.assertEqual(graph["27"]["inputs"]["ref_images.ref_image_1"], ["ref_picture_2", 0])
                    self.assertIn("ref_videos.ref_video_0", graph["27"]["inputs"])
                    self.assertEqual("ref_audios.ref_audio_0" in graph["27"]["inputs"], mode != "silent")
                    self.assertEqual(graph["94"]["inputs"]["clip_index"], take.shot_number - 1)
                    self.assertEqual(graph["95"]["inputs"]["latent"], ["8", 0])
                    self.assertEqual(graph["93"]["inputs"]["head_frames"], 22 if continuing else 39)
                    self.assertTrue(graph["100"]["inputs"]["enabled"])
                    # Every graph link still resolves, including the silent audio path.
                    for node in graph.values():
                        for value in node["inputs"].values():
                            if isinstance(value, list):
                                self.assertIn(value[0], graph)

    def test_finish_take_records_selected_model(self):
        take = project.begin_take(self.photo, model="fast_h3_omni")
        raw = take.folder / "raw.mp4"
        raw.write_bytes(b"render fixture")
        latent = take.latent_dir / "clip_00001.safetensors"
        latent.write_bytes(b"latent fixture")
        video = {"nb_frames": "124", "avg_frame_rate": "24/1", "width": 64, "height": 64}
        def assemble(parts, work, destination, count):
            destination.write_bytes(b"finished fixture")
        def media(command):
            Path(command[-1]).write_bytes(b"audio fixture")
        with patch.object(project, "streams"), patch.object(project, "video_stream", return_value=video), \
                patch.object(project, "prepare_part", return_value=124), \
                patch.object(project, "assemble", side_effect=assemble), patch.object(project, "media", side_effect=media):
            output = project.finish_take(take, raw, latent, 141)
        self.assertEqual(project.load_timeline(output).model, "fast_h3_omni")

    def test_cli_model_is_optional_and_accepts_both_stable_ids(self):
        prompt = self.file("prompt.txt")
        args = ["--source", str(self.photo), "--frames", "141", "--prompts-file", str(prompt)]
        for model in (None, *MODEL_LABELS):
            with self.subTest(model=model), patch.object(engine, "render") as render:
                self.assertEqual(engine.main(args + (["--model", model] if model else [])), 0)
                self.assertEqual(render.call_args.args[0].model, model)

    def test_render_forwards_and_records_model_choice(self):
        take = project.begin_take(self.photo, model="fast_h3_omni")
        prompt = self.file("prompt.txt")
        prompt.write_text("She waves.")
        output = self.file(str((take.folder / "Long video.mp4").relative_to(self.root)))
        graph = engine.build_graph(take, 141, "She waves.", 4)
        async def rendered(_graph, _base):
            return {}
        with ExitStack() as stack:
            begin = stack.enter_context(patch.object(project, "begin_take", return_value=take))
            stack.enter_context(patch.object(project, "finish_take", return_value=output))
            stack.enter_context(patch("photo_video_chain.single_run", return_value=nullcontext()))
            stack.enter_context(patch.object(engine, "build_graph", return_value=graph))
            stack.enter_context(patch.object(engine, "ensure_server"))
            stack.enter_context(patch.object(engine, "wait_for_gpu"))
            stack.enter_context(patch.object(engine, "submit_and_wait", side_effect=rendered))
            stack.enter_context(patch.object(engine, "queue_idle", return_value=False))
            stack.enter_context(patch.object(engine, "_find_output", return_value=output))
            engine.render(SimpleNamespace(source=self.photo, prompts_file=prompt, frames=141, seed=4,
                                          model="fast_h3_omni"))
        self.assertEqual(begin.call_args.kwargs["model"], "fast_h3_omni")
        settings = json.loads((take.folder / "engine-settings.json").read_text())
        self.assertEqual(settings["model"], "fast_h3_omni")
        self.assertEqual(settings["diffusion_checkpoint"], FAST_H3_OMNI_CHECKPOINT)

    def test_a_failed_shot_is_tried_again_in_place(self):
        calls = []

        async def submit(graph, base):
            calls.append(graph["id"])
            if len(calls) == 1:
                raise RuntimeError("HostBuffer.read_file_slice failed")
            return {"done": True}

        take = SimpleNamespace(folder=self.root / "take", latent_dir=self.root / "latents", shot_number=3)
        with patch.object(engine, "submit_and_wait", side_effect=submit), \
                patch.object(engine, "queue_idle", return_value=True), \
                patch.object(engine, "ensure_server"), \
                patch.object(engine, "wait_for_gpu"), \
                patch.object(engine, "api"), \
                patch.object(engine, "_restart_w6a8_if_idle") as restart, \
                patch.object(engine.time, "sleep"):
            history, cut, latent = engine.submit_same_shot({"id": "same"}, engine.W6A8_URL, take, attempts=3)
        self.assertEqual((history, cut, latent), ({"done": True}, None, None))
        self.assertEqual(calls, ["same", "same"])
        restart.assert_not_called()

    def test_a_stopped_shot_is_not_started_again(self):
        calls = []

        async def submit(graph, base):
            calls.append(graph)
            raise RuntimeError("Render was interrupted.")

        take = SimpleNamespace(folder=self.root / "take", latent_dir=self.root / "latents", shot_number=3)
        with patch.object(engine, "submit_and_wait", side_effect=submit), \
                patch.object(engine, "queue_idle", return_value=True), \
                patch.object(engine.time, "sleep"):
            with self.assertRaisesRegex(RuntimeError, "interrupted"):
                engine.submit_same_shot({"id": "same"}, engine.W6A8_URL, take, attempts=3)
        self.assertEqual(calls, [{"id": "same"}])

    def test_a_busy_renderer_does_not_get_a_second_copy(self):
        calls = []
        clock = {"now": 0.0}

        async def submit(graph, base):
            calls.append(graph)
            raise RuntimeError("HostBuffer.read_file_slice failed")

        def sleep(seconds):
            clock["now"] += seconds

        take = SimpleNamespace(folder=self.root / "take", latent_dir=self.root / "latents", shot_number=3)
        with patch.object(engine, "submit_and_wait", side_effect=submit), \
                patch.object(engine, "queue_idle", return_value=False), \
                patch.object(engine.time, "sleep", side_effect=sleep), \
                patch.object(engine.time, "monotonic", lambda: clock["now"]):
            with self.assertRaisesRegex(RuntimeError, "another copy was not started"):
                engine.submit_same_shot({"id": "same"}, engine.W6A8_URL, take, attempts=3)
        self.assertEqual(len(calls), 1)

    def test_a_finished_shot_is_kept_when_the_app_loses_track_of_it(self):
        calls = []
        handoff = self.root / "take" / "handoff"
        handoff.mkdir(parents=True)
        video = handoff / "clip_00001-audio.mp4"
        video.write_bytes(b"video")
        latent_dir = self.root / "latents"
        latent_dir.mkdir()
        latent = latent_dir / "clip_00004.safetensors"
        latent.write_bytes(b"latent")

        async def submit(graph, base):
            calls.append(graph)
            raise RuntimeError("timed out")

        take = SimpleNamespace(folder=self.root / "take", latent_dir=latent_dir, shot_number=4)
        with patch.object(engine, "submit_and_wait", side_effect=submit), \
                patch.object(engine, "queue_idle", return_value=True), \
                patch.object(engine, "_release_renderer") as release, \
                patch.object(engine.time, "sleep"):
            history, cut, found = engine.submit_same_shot({"id": "same"}, engine.W6A8_URL, take, attempts=3)
        self.assertIsNone(history)
        self.assertEqual((cut, found), (video, latent))
        self.assertEqual(len(calls), 1)
        release.assert_not_called()

    def test_a_slow_status_check_does_not_count_as_a_free_renderer(self):
        clock = {"now": 0.0}

        def sleep(seconds):
            clock["now"] += seconds

        with patch.object(engine, "queue_idle", side_effect=TimeoutError("timed out")), \
                patch.object(engine.time, "sleep", side_effect=sleep), \
                patch.object(engine.time, "monotonic", lambda: clock["now"]):
            self.assertFalse(engine._wait_until_idle(engine.W6A8_URL, 30))

    def test_renderer_restart_waits_while_a_shot_is_running(self):
        with patch.object(engine, "queue_idle", return_value=False), \
                patch.object(engine.subprocess, "run") as run:
            engine._restart_w6a8_if_idle()
        run.assert_not_called()


if __name__ == "__main__":
    unittest.main()
