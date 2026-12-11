"""A voice sample used in a shot is defined and given a retention marker."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from geiru_app_engine import native_prompt  # noqa: E402

SPOKEN = "She waves. She (S1), in the voice of <Audio 1>, says: <d>[English] Hello there.</d> She closes her lips."


class AudioReferenceSectionTests(unittest.TestCase):
    def sections(self, prompt):
        definitions = prompt.partition("subject_definitions:\n")[2].partition("\n\nsummary:")[0]
        retention = prompt.partition("retention_analysis:\n")[2].partition("\n\ndetailed_description:")[0]
        return definitions, retention

    def test_opening_shot_defines_and_retains_the_voice_sample(self):
        prompt = native_prompt(SPOKEN)
        definitions, retention = self.sections(prompt)
        self.assertIn("\n<Audio 1> is a voice sample", "\n" + definitions)
        self.assertIn("\n<Audio 1>: reference - ", retention)
        self.assertIn("summary:\n[keyframe completion + reference generation + audio reference]\n", prompt)
        self.assertEqual(prompt.count(SPOKEN), 1)

    def test_continuation_shot_keeps_its_directive(self):
        prompt = native_prompt(SPOKEN, shot_number=3)
        definitions, retention = self.sections(prompt)
        self.assertIn("\n<Audio 1> is a voice sample", "\n" + definitions)
        self.assertIn("\n<Audio 1>: reference - ", retention)
        self.assertIn("summary:\n[reference generation]\n", prompt)

    def test_shots_without_a_voice_sample_are_unchanged(self):
        prompt = native_prompt("She waves.")
        self.assertNotIn("<Audio", prompt)
        self.assertIn("summary:\n[keyframe completion + reference generation]\n", prompt)

    def test_quiet_and_silent_shots_get_no_voice_lines(self):
        for mode in ("silent", "reduce_voices"):
            with self.subTest(mode=mode):
                definitions, retention = self.sections(native_prompt(SPOKEN, audio_mode=mode))
                self.assertNotIn("<Audio 1>", definitions)
                self.assertNotIn("<Audio 1>", retention)


if __name__ == "__main__":
    unittest.main()
