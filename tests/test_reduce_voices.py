"""CPU-only persistence, desktop and render-hook checks; never decode personal media."""
from contextlib import ExitStack, nullcontext
import json
from pathlib import Path
import queue
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import geiru_app_engine as engine
import geiru_desktop as desktop
import geiru_project as project


class Value:
    def __init__(self, value):
        self.value = value

    def get(self):
        return self.value

    def set(self, value):
        self.value = value


class ReduceVoicesTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.input = self.root / "input"
        self.clips = self.root / "clips"
        self.input.mkdir()
        self.clips.mkdir()
        for name, value in {"ROOT": self.root, "INPUT": self.input, "CLIPS": self.clips}.items():
            setting = patch.object(project, name, value)
            setting.start()
            self.addCleanup(setting.stop)

    def file(self, name):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"CPU fixture, not real media")
        return path

    def timeline(self, enabled=False):
        path = self.file("clips/previous.mp4")
        photo = self.file("input/photo.png")
        latent = self.file("clips/previous.safetensors")
        state = project.Timeline(photo, latent, latent, 1, 124, False, reduce_voices=enabled)
        project.write_manifest(path, state, path.stat().st_size)
        return path

    def test_manifest_roundtrip_and_missing_legacy_field(self):
        path = self.timeline(True)
        self.assertTrue(project.load_timeline(path).reduce_voices)
        manifest = path.with_suffix(".geiru.json")
        data = json.loads(manifest.read_text())
        data.pop("reduce_voices")
        manifest.write_text(json.dumps(data))
        before = manifest.read_bytes()
        self.assertFalse(project.load_timeline(path).reduce_voices)
        self.assertEqual(manifest.read_bytes(), before)
        for bad in ("false", 1, None, []):
            data["reduce_voices"] = bad
            manifest.write_text(json.dumps(data))
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                project.load_timeline(path)

    def test_begin_take_inherits_and_can_explicitly_disable_again(self):
        path = self.timeline(True)
        before = path.with_suffix(".geiru.json").read_bytes()
        self.assertTrue(project.begin_take(path).reduce_voices)
        disabled = project.begin_take(path, reduce_voices=False)
        self.assertFalse(disabled.reduce_voices)
        self.assertEqual(path.with_suffix(".geiru.json").read_bytes(), before)
        photo = self.file("upload/scene.png")
        self.assertFalse(project.begin_take(photo).reduce_voices)
        self.assertTrue(project.begin_take(photo, reduce_voices=True).reduce_voices)

    def test_finish_take_persists_choice_without_touching_prior_audio(self):
        parent = self.timeline(True)
        take = project.begin_take(parent, reduce_voices=False)
        raw = self.file(str((take.folder / "reduced.mp4").relative_to(self.root)))
        latent = take.latent_dir / "clip_00002.safetensors"
        latent.write_bytes(b"latent")
        video = {"nb_frames": "102", "avg_frame_rate": "24/1", "width": 64, "height": 64}
        def assemble(parts, work, destination, count):
            destination.write_bytes(b"finished")
        def media(command):
            Path(command[-1]).write_bytes(b"lossless audio fixture")
        with patch.object(project, "streams"), patch.object(project, "video_stream", return_value=video), \
                patch.object(project, "has_timeline_timing", return_value=True), \
                patch.object(project, "prepare_part", side_effect=[124, 102]) as prepare, \
                patch.object(project, "assemble", side_effect=assemble), patch.object(project, "media", side_effect=media):
            output = project.finish_take(take, raw, latent, 141)
        self.assertFalse(project.load_timeline(output).reduce_voices)
        self.assertEqual([call.args[0] for call in prepare.call_args_list], [parent, raw])
        self.assertTrue(project.load_timeline(parent).reduce_voices)

    def test_prompt_cue_keeps_actions_and_natural_sound_text(self):
        description = "She sets down the cup. A chair creaks and birds sing outside."
        ordinary = engine.native_prompt(description)
        self.assertEqual(ordinary, engine.native_prompt(description, reduce_voices=False))
        cue = "lips gently together and their jaw still"
        self.assertNotIn(cue, ordinary)
        for text in (description, "detailed_description:\n[Shot 1] " + description + "\n\noverall_soundscape:\nWind.",
                     "summary:\n" + description + "\n\noverall_soundscape:\nWind."):
            with self.subTest(text=text):
                prompt = engine.native_prompt(text, reduce_voices=True)
                visual = prompt.partition("detailed_description:")[2].partition("overall_soundscape:")[0]
                self.assertIn("[Shot 1]", visual)
                self.assertIn(cue, visual.partition("[Shot 1]")[2])
                self.assertIn(description, prompt)
                self.assertEqual(prompt.count("detailed_description:"), 1)
                if "Wind." in text:
                    self.assertIn("overall_soundscape:\nWind.", prompt)

    def render_fixture(self, enabled, legacy_args=False, audio_mode=None):
        source = self.timeline(enabled)
        take = project.begin_take(source, audio_mode=audio_mode)
        cut = take.folder / "overlap-trimmed.mp4"
        cut.write_bytes(b"original generated sound")
        latent = take.latent_dir / "clip_00002.safetensors"
        latent.write_bytes(b"motion")
        output = take.folder / "Long video.mp4"
        output.write_bytes(b"assembled fixture")
        prompt_file = self.file("prompt.txt")
        prompt_file.write_text("She moves a chair. Keep the chair creak.")
        args = SimpleNamespace(source=source, prompts_file=prompt_file, frames=141, seed=4)
        if not legacy_args:
            args.reduce_voices = None
        if audio_mode is not None:
            args.audio_mode = audio_mode
        events = []
        separate = Mock(side_effect=AssertionError("Rendering must never run speech separation"))
        def finish(take, source, latent, frames):
            events.append(("finish", source))
            return output
        async def rendered(_graph, _base):
            return {}
        with ExitStack() as stack:
            stack.enter_context(patch.object(engine, "STUDIO", self.root))
            stack.enter_context(patch.object(project, "begin_take", return_value=take))
            stack.enter_context(patch.object(project, "finish_take", side_effect=finish))
            stack.enter_context(patch("photo_video_chain.single_run", return_value=nullcontext()))
            stack.enter_context(patch.object(engine, "build_graph", return_value={}))
            stack.enter_context(patch.object(engine, "ensure_server"))
            stack.enter_context(patch.object(engine, "wait_for_gpu"))
            stack.enter_context(patch.object(engine, "submit_and_wait", side_effect=rendered))
            stack.enter_context(patch.object(engine, "queue_idle", return_value=False))
            stack.enter_context(patch.object(engine, "_find_output", side_effect=[cut, latent]))
            stack.enter_context(patch.dict("sys.modules", {"geiru_dialogue": SimpleNamespace(reduce_voices=separate)}))
            progress = stack.enter_context(patch.object(engine, "status"))
            engine.render(args)
        separate.assert_not_called()
        self.assertFalse(any("filter" in call.args[0].lower() or "speech separation" in call.args[0].lower()
                             for call in progress.call_args_list))
        self.assertEqual(cut.read_bytes(), b"original generated sound")
        self.assertFalse((take.folder / "voice-reduced-shot.mp4").exists())
        return events, cut, take

    def test_inherited_legacy_mode_assembles_native_cut_without_filtering(self):
        events, cut, take = self.render_fixture(True, legacy_args=True)
        self.assertEqual(events, [("finish", cut)])
        settings = json.loads((take.folder / "engine-settings.json").read_text())
        self.assertTrue(settings["reduce_voices"])
        self.assertEqual(settings["audio_mode"], "reduce_voices")

    def test_disabled_engine_retains_original_audio_path(self):
        events, cut, _ = self.render_fixture(False)
        self.assertEqual(events, [("finish", cut)])

    def test_all_explicit_modes_assemble_native_cut_without_filtering(self):
        for mode in project.AUDIO_MODES:
            with self.subTest(mode=mode):
                events, cut, take = self.render_fixture(True, audio_mode=mode)
                self.assertEqual(events, [("finish", cut)])
                settings = json.loads((take.folder / "engine-settings.json").read_text())
                self.assertEqual(settings["audio_mode"], mode)
                self.assertEqual(settings["reduce_voices"], mode == "reduce_voices")

    def test_desktop_and_web_labels_keep_legacy_mode_id(self):
        label = "Background only"
        self.assertEqual(desktop.SOUND_MODES[label], "reduce_voices")
        html = (Path(engine.__file__).parent / "geiru_web_static/index.html").read_text(encoding="utf-8")
        self.assertIn(f'<option value="reduce_voices">{label}</option>', html)

    def test_cli_three_states(self):
        source = self.file("source.png")
        prompt = self.file("prompt.txt")
        base = ["--source", str(source), "--frames", "141", "--prompts-file", str(prompt)]
        for flags, expected in (([], None), (["--reduce-voices"], True), (["--no-reduce-voices"], False)):
            with self.subTest(flags=flags), patch.object(engine, "render") as render:
                self.assertEqual(engine.main(base + flags), 0)
                self.assertIs(render.call_args.args[0].reduce_voices, expected)

    def test_desktop_inherits_but_manual_disable_survives_same_source_refresh(self):
        path = self.timeline(True)
        app = desktop.GeiruApp.__new__(desktop.GeiruApp)
        app.root = self.root
        app.source = Value(str(path))
        app.sound_source = None
        app.sound_label = Value("Picture and sound")
        app.inherit_sound_setting()
        self.assertEqual(desktop.SOUND_MODES[app.sound_label.get()], "reduce_voices")
        app.sound_label.set("Silent")
        app.inherit_sound_setting()
        self.assertEqual(app.sound_label.get(), "Silent")
        app.source.set(str(self.timeline(False)))
        app.sound_source = None
        app.inherit_sound_setting()
        self.assertEqual(app.sound_label.get(), "Picture and sound")

    def test_desktop_command_preserves_legacy_omit_and_explicit_off(self):
        app = desktop.GeiruApp.__new__(desktop.GeiruApp)
        app.root = self.root
        app.engine_path = self.root / "geiru_app_engine.py"
        app.events = queue.Queue()
        process = Mock()
        process.__enter__ = Mock(return_value=process)
        process.__exit__ = Mock(return_value=False)
        process.stdout = []
        process.wait.return_value = 0
        for value in (None, "generated", "reduce_voices", "silent"):
            with self.subTest(value=value), patch.dict("os.environ", {"LOCALAPPDATA": str(self.root)}), \
                    patch.object(desktop.subprocess, "Popen", return_value=process) as popen:
                request = desktop.ShotRequest(self.root / "source.png", 141, "Action.", audio_mode=value)
                app.run_engine(request)
                command = popen.call_args.args[0]
                if value is None:
                    self.assertNotIn("--audio-mode", command)
                else:
                    self.assertEqual(command[command.index("--audio-mode") + 1], value)

    def test_queue_snapshots_choice_for_every_shot_and_after_current_shot(self):
        for running in (False, True):
            with self.subTest(already_running=running):
                source = self.timeline(True)
                app = desktop.GeiruApp.__new__(desktop.GeiruApp)
                app.root = self.root
                app.source = Value(str(source))
                app.sound_label = Value("Silent")
                app.model_label = Value("TriPRISM TurboFusion")
                app.queue_items = []
                app.queue_window = object()
                app.queue_text = Mock()
                app.queue_text.get.return_value = "First.\n---\nSecond.\n---\nThird."
                app.queue_waiting = False
                app.queue_status = Value("")
                app.running = running
                app.active_request = desktop.ShotRequest(source, 141, "Current.", audio_mode="silent")
                app.validate_render = Mock(return_value=141)
                app.references_for = Mock(return_value=None)
                app.begin_render = Mock()
                app.set_controls = Mock()
                app.source_changed = Mock()
                app.bind_references = Mock()
                app.append = Mock()
                app.result_label = Value("")
                app.status = Value("")
                app.play_button = Mock()
                app.progress = Mock()
                app.run_queue()
                app.sound_label.set("Picture and sound")  # Later widget changes cannot alter this queue.
                if running:
                    self.assertTrue(app.queue_waiting)
                    app.begin_render.assert_not_called()
                    app.finish(0, source)
                    self.assertFalse(app.queue_waiting)
                else:
                    self.assertEqual(app.begin_render.call_args.args[0].audio_mode, "silent")
                # Simulate two finished shots, verifying every continuation keeps the selected sound.
                for _ in range(2):
                    request = app.begin_render.call_args.args[0]
                    self.assertEqual(request.audio_mode, "silent")
                    app.active_request = request
                    app.finish(0, source)
                self.assertEqual(app.begin_render.call_args.args[0].audio_mode, "silent")


if __name__ == "__main__":
    unittest.main()
