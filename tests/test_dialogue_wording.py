import json
import unittest
from contextlib import nullcontext
from types import SimpleNamespace
from unittest.mock import patch

import geiru_web_ai as ai


class DialogueWordingTests(unittest.TestCase):
    def test_speech_is_opt_in_and_tagged_line_can_end_a_draft(self):
        spoken = "She (S1) says, <d>[English] That water looks chilly!</d>"
        quiet = "She gestures toward the waves."
        for mode in ("generated", "reduce_voices", "silent"):
            with self.subTest(mode=mode):
                wording = spoken if mode == "generated" else quiet
                response = {"message": {"content": json.dumps({"draft": wording})}, "done": True}
                with patch.object(ai, "_model_chat", return_value=response) as chat, \
                        patch.object(ai, "draft_session", return_value=nullcontext(SimpleNamespace(last_device="CPU"))):
                    result = ai.draft("She makes a playful remark about the water.", "her", False, audio_mode=mode)
                rule = chat.call_args.args[0]["messages"][0]["content"]
                self.assertIn("only if explicitly requested" if mode == "generated" else "omit spoken lines", rule)
                self.assertEqual(result["draft"], wording)
                self.assertEqual(ai._shot_prose({"shots": [{"prompt": wording}]}), wording)
