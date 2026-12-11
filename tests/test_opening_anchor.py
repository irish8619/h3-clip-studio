"""CPU-only regression checks for scene anchoring without running ComfyUI."""
from dataclasses import replace
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import geiru_app_engine as engine
import geiru_project as project
from geiru_references import ReferenceSet, VideoReference


class OpeningAnchorTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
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

    def file(self, relative):
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"CPU graph fixture; no media decoding")
        return path

    def take(self):
        scene = self.file("input/scene.png")
        return project.Take(self.clips / "take", scene, 1, None, False,
                            self.clips / "take/latents")

    def test_scene_guide_preserves_all_other_graph_inputs_and_references(self):
        take = replace(self.take(), references=ReferenceSet(
            subject="both", pictures=(self.file("input/person.png"),), picture_roles=("her",),
            videos=(VideoReference(self.file("input/motion.mp4"), True),),
            audios=(self.file("input/sound.wav"),)))
        graph = engine.build_graph(take, 243, "The scene moves.", 123)
        ordinary = engine.build_graph(replace(take, anchor_opening=False), 243, "The scene moves.", 123)
        fit = graph["opening_fit"]["inputs"]
        guide = graph["opening_guide"]["inputs"]
        native = graph["27"]["inputs"]
        self.assertEqual(fit["image"], ["65", 0])
        self.assertEqual((fit["target_width"], fit["target_height"]),
                         (native["width"], native["height"]))
        self.assertEqual((guide["positive"], guide["latent"], guide["vae"], guide["frame_idx"]),
                         (["27", 0], ["27", 1], native["vae"], 0))
        self.assertEqual(guide["image"], ["opening_fit", 0])
        self.assertEqual(graph["14"]["inputs"]["conditioning"], ["opening_guide", 0])
        self.assertEqual(native["ref_images.ref_image_0"], ["65", 0])
        self.assertEqual(native["ref_images.ref_image_1"], ["ref_picture_2", 0])
        self.assertIn("ref_videos.ref_video_0", native)
        self.assertIn("ref_video_audios.ref_video_audio_0", native)
        self.assertIn("ref_audios.ref_audio_0", native)
        # The guide must be the only difference from an otherwise identical take.
        graph.pop("opening_fit")
        graph.pop("opening_guide")
        graph["14"]["inputs"]["conditioning"] = ["27", 0]
        self.assertEqual(graph, ordinary)

    def test_voice_reduced_continuations_keep_visual_context_and_regenerate_audio(self):
        take = replace(self.take(), shot_number=2, parent=self.clips / "parent.mp4")
        ordinary = engine.build_graph(take, 141, "Motion.", 1)
        reduced = engine.build_graph(replace(take, reduce_voices=True), 141, "Motion.", 1)
        self.assertIs(ordinary["93"]["inputs"]["hold_audio"], True)
        self.assertIs(reduced["93"]["inputs"]["hold_audio"], False)
        reduced["93"]["inputs"]["hold_audio"] = True
        self.assertEqual(reduced, ordinary)

    def test_continuations_never_get_a_guide_even_with_default_or_explicit_true(self):
        take = self.take()
        for change in ({"shot_number": 2}, {"parent": self.clips / "parent.mp4"},
                       {"anchor_opening": False}):
            with self.subTest(change=change):
                graph = engine.build_graph(replace(take, **change), 141, "Motion.", 1)
                self.assertNotIn("opening_guide", graph)
                self.assertNotIn("opening_fit", graph)
                self.assertEqual(graph["14"]["inputs"]["conditioning"], ["27", 0])

    def test_legacy_take_without_flag_still_anchors_fresh_photo(self):
        values = vars(self.take()).copy()
        values.pop("anchor_opening")
        graph = engine.build_graph(SimpleNamespace(**values), 141, "Motion.", 1)
        self.assertIn("opening_guide", graph)

    def test_ordinary_photo_keeps_scene_intent_after_managed_copy(self):
        source = self.file("uploads/new scene.jpg")
        with patch("geiru_identity_presets.load_identity_presets", side_effect=AssertionError("unneeded preset read")):
            take = project.begin_take(source)
        self.assertTrue(take.anchor_opening)
        self.assertNotEqual(take.reference, source)
        self.assertEqual(take.reference.read_bytes(), source.read_bytes())

    def test_only_configured_preset_starts_skip_the_opening_anchor(self):
        portrait = self.file("identity-presets/portrait.png")
        scene = self.file("identity-presets/explicit-scene.png")
        (portrait.parent / "presets.json").write_text(json.dumps({
            "version": 1, "profiles": {"her": {"start": "portrait.png", "pictures": []}},
        }), encoding="utf-8")
        self.assertFalse(project.begin_take(portrait).anchor_opening)
        self.assertTrue(project.begin_take(scene).anchor_opening)

    def test_continuation_takes_record_no_opening_anchor(self):
        source = self.file("clips/previous.mp4")
        reference = self.file("input/old-photo.png")
        latent = self.file("clips/previous.safetensors")
        previous = project.Timeline(reference, latent, latent, 1, 124, False)
        with patch.object(project, "load_timeline", return_value=previous), \
                patch.object(project, "_scene_photo", side_effect=AssertionError("continuation must not inspect photo")):
            take = project.begin_take(source)
        self.assertFalse(take.anchor_opening)
        self.assertEqual(take.parent, source)
        self.assertEqual(take.shot_number, 2)


if __name__ == "__main__":
    unittest.main()
