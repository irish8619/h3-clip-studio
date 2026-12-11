"""CPU-only silent backend checks using disposable ffmpeg media, never user clips."""
from array import array
from contextlib import ExitStack, nullcontext
from dataclasses import replace
import json
from pathlib import Path
import shutil
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import geiru_app_engine as engine
import geiru_project as project
from geiru_references import ReferenceSet, VideoReference


class BackendFixture(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="geiru-silent-test-")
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
        path.write_bytes(b"CPU fixture, not a personal reference")
        return path


class SilentBackendTests(BackendFixture):
    def test_modes_and_legacy_constructors(self):
        take = project.Take(self.clips / "take", self.photo, 1, None, False, self.clips / "take/latents")
        self.assertEqual(take.audio_mode, "generated")
        self.assertEqual(replace(take, reduce_voices=True).audio_mode, "reduce_voices")
        self.assertEqual(replace(take, audio_mode="silent").audio_mode, "silent")
        for mode in project.AUDIO_MODES:
            selected = project.begin_take(self.photo, audio_mode=mode)
            self.assertEqual(selected.audio_mode, mode)
            self.assertEqual(selected.reduce_voices, mode == "reduce_voices")
        with self.assertRaises(ValueError):
            project.begin_take(self.photo, audio_mode="mute")

    def test_silent_graph_keeps_joint_latent_but_removes_audio_work(self):
        take = project.Take(self.clips / "take", self.photo, 2, self.clips / "previous.mp4", False,
                            self.clips / "take/latents", audio_mode="silent", references=ReferenceSet(
                                videos=(VideoReference(self.file("input/motion.mp4"), True),),
                                audios=(self.file("input/sound.wav"),)))
        graph = engine.build_graph(take, 141, "Gesture.", 22)
        self.assertNotIn("50", graph)
        self.assertNotIn("audio", graph["97"]["inputs"])
        self.assertNotIn("audio", graph["102"]["inputs"])
        self.assertFalse(graph["93"]["inputs"]["hold_audio"])
        self.assertEqual(graph["95"]["inputs"]["latent"], ["8", 0])
        self.assertNotIn("audio_vae", graph["27"]["inputs"])  # Silent mode has no audio references to encode.
        self.assertIn("ref_videos.ref_video_0", graph["27"]["inputs"])
        self.assertFalse(any("ref_audio" in key or "ref_video_audio" in key for key in graph))
        self.assertFalse(any(key.startswith(("ref_audios.", "ref_video_audios."))
                             for key in graph["27"]["inputs"]))
        # Switching sound back on restores its normal decode and mux path.
        audible = engine.build_graph(replace(take, audio_mode="generated"), 141, "Gesture.", 22)
        self.assertIn("50", audible)
        self.assertEqual(audible["102"]["inputs"]["audio"], ["97", 1])
        resumed = engine.build_graph(replace(take, audio_mode="generated", prior_audio_mode="silent"),
                                     141, "Gesture.", 22)
        self.assertFalse(resumed["93"]["inputs"]["hold_audio"])

    def test_silent_prompt_adds_affirmative_visual_cue(self):
        for text in ("She lifts her hand.", "detailed_description:\nShe lifts her hand.\noverall_soundscape:\nBirds."):
            prompt = engine.native_prompt(text, audio_mode="silent")
            visual = prompt.partition("detailed_description:")[2].partition("overall_soundscape:")[0]
            self.assertIn("lips gently together and their jaw still", visual.partition("She lifts her hand.")[2])
            self.assertIn("She lifts her hand.", prompt)

    def test_cli_mode_and_legacy_flags(self):
        prompt = self.file("prompt.txt")
        base = ["--source", str(self.photo), "--frames", "141", "--prompts-file", str(prompt)]
        for mode in project.AUDIO_MODES:
            with self.subTest(mode=mode), patch.object(engine, "render") as render:
                self.assertEqual(engine.main(base + ["--audio-mode", mode]), 0)
                self.assertEqual(render.call_args.args[0].audio_mode, mode)
        with patch.object(engine, "render") as render:
            self.assertEqual(engine.main(base + ["--no-reduce-voices"]), 0)
            self.assertIsNone(render.call_args.args[0].audio_mode)
            self.assertFalse(render.call_args.args[0].reduce_voices)

    def test_render_skips_voice_separation_for_silence(self):
        take = project.begin_take(self.photo, audio_mode="silent")
        cut = take.folder / "cut.mp4"
        cut.write_bytes(b"raw video fixture")
        latent = take.latent_dir / "clip_00001.safetensors"
        latent.write_bytes(b"joint latent fixture")
        output = take.folder / "Long video.mp4"
        output.write_bytes(b"assembled fixture")
        prompt = self.file("prompt.txt")
        prompt.write_text("She waves.")
        args = SimpleNamespace(source=self.photo, prompts_file=prompt, frames=141, seed=4,
                               audio_mode="silent", reduce_voices=True)
        async def rendered(_graph, _base):
            return {}
        with ExitStack() as stack:
            stack.enter_context(patch.object(engine, "STUDIO", self.root))
            begin = stack.enter_context(patch.object(project, "begin_take", return_value=take))
            finish = stack.enter_context(patch.object(project, "finish_take", return_value=output))
            stack.enter_context(patch("photo_video_chain.single_run", return_value=nullcontext()))
            stack.enter_context(patch.object(engine, "build_graph", return_value={}))
            stack.enter_context(patch.object(engine, "ensure_server"))
            stack.enter_context(patch.object(engine, "wait_for_gpu"))
            stack.enter_context(patch.object(engine, "submit_and_wait", side_effect=rendered))
            stack.enter_context(patch.object(engine, "queue_idle", return_value=False))
            stack.enter_context(patch.object(engine, "_find_output", side_effect=[cut, latent]))
            separate = stack.enter_context(patch("geiru_dialogue.reduce_voices"))
            engine.render(args)
        separate.assert_not_called()
        self.assertEqual(begin.call_args.kwargs["audio_mode"], "silent")
        self.assertEqual(finish.call_args.args[1], cut)
        self.assertEqual(json.loads((take.folder / "engine-settings.json").read_text())["audio_mode"], "silent")


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "ffmpeg and ffprobe required")
class SilentMediaTests(BackendFixture):
    def shot(self, source, mode, *, raw_sound=True):
        take = project.begin_take(source, audio_mode=mode)
        frames = 124 if take.parent is None else 102
        raw = take.folder / "raw.mp4"
        command = ["ffmpeg", "-v", "error", "-nostdin", "-y", "-f", "lavfi", "-i",
                   "color=c=blue:s=64x64:r=24"]
        if raw_sound:
            command += ["-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000", "-ac", "2", "-c:a", "aac"]
        command += ["-t", str(frames / 24), "-c:v", "libx264", "-pix_fmt", "yuv420p", str(raw)]
        project.media(command)
        latent = take.latent_dir / f"clip_{take.shot_number:05}.safetensors"
        latent.write_bytes(b"synthetic native joint latent fixture")
        return project.finish_take(take, raw, latent, 141)

    def pcm(self, path):
        return project.media(["ffmpeg", "-v", "error", "-i", str(path), "-map", "0:a:0",
                              "-f", "s16le", "-acodec", "pcm_s16le", "-ar", "48000", "-ac", "2", "pipe:1"], True)

    def assert_silence(self, pcm):
        samples = array("h")
        samples.frombytes(pcm)
        self.assertTrue(samples)
        self.assertLessEqual(max(abs(sample) for sample in samples), 1)

    def assert_tone(self, pcm):
        samples = array("h")
        samples.frombytes(pcm)
        self.assertGreater(max(abs(sample) for sample in samples), 100)

    def test_all_silent_continuations_have_no_audio_stream_or_master(self):
        with patch.object(project, "media", wraps=project.media) as media:
            first = self.shot(self.photo, "silent", raw_sound=False)
            second = self.shot(first, None, raw_sound=True)  # Unexpected raw audio must still be discarded.
        for path, frames in ((first, 124), (second, 226)):
            info = project.streams(path)
            self.assertFalse(any(stream["codec_type"] == "audio" for stream in info))
            self.assertEqual(int(project.video_stream(info)["nb_frames"]), frames)
            state = project.load_timeline(path)
            self.assertEqual(state.audio_mode, "silent")
            self.assertIsNone(state.audio_master)
        processing = [call.args[0] for call in media.call_args_list if "raw.mp4" not in str(call.args[0][-1])]
        self.assertFalse(any("anullsrc" in str(command) or "-c:a" in command for command in processing))
        self.assertEqual(project.begin_take(second).audio_mode, "silent")
        self.assertEqual(project.begin_take(second, reduce_voices=False).audio_mode, "generated")

    def test_mixed_chain_preserves_approved_audio_and_can_restore_sound(self):
        first = self.shot(self.photo, "generated")
        original = self.pcm(project.load_timeline(first).audio_master)
        first_bytes = first.read_bytes()
        second = self.shot(first, "silent")
        second_state = project.load_timeline(second)
        muted = self.pcm(second_state.audio_master)
        self.assertEqual(muted[:len(original)], original)
        self.assert_silence(muted[len(original):])
        self.assertEqual(second_state.audio_mode, "silent")
        self.assertEqual(first.read_bytes(), first_bytes)
        third = self.shot(second, "generated")
        restored = self.pcm(project.load_timeline(third).audio_master)
        self.assertEqual(restored[:len(muted)], muted)
        self.assert_tone(restored[len(muted):])
        self.assertEqual(project.load_timeline(third).frames, 328)

    def test_generated_after_silent_prefix_and_legacy_audio_without_master(self):
        first = self.shot(self.photo, "silent", raw_sound=False)
        sounded = self.shot(first, "generated")
        state = project.load_timeline(sounded)
        pcm = self.pcm(state.audio_master)
        prefix_bytes = 124 * 2000 * 4
        self.assert_silence(pcm[:prefix_bytes])
        self.assert_tone(pcm[prefix_bytes:])
        # Older saved timelines may carry audio only in the MP4.
        manifest = sounded.with_suffix(".geiru.json")
        data = json.loads(manifest.read_text())
        data.pop("audio_master")
        data["reduce_voices"] = True
        manifest.write_text(json.dumps(data))
        self.assertEqual(project.load_timeline(sounded).audio_mode, "reduce_voices")
        self.assertEqual(project.begin_take(sounded).audio_mode, "reduce_voices")
        silent = self.shot(sounded, "silent")
        final = self.pcm(project.load_timeline(silent).audio_master)
        self.assert_tone(final[prefix_bytes:226 * 2000 * 4 - 4000])
        self.assert_silence(final[226 * 2000 * 4:])


if __name__ == "__main__":
    unittest.main()
