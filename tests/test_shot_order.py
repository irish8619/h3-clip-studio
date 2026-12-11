import unittest
from unittest.mock import patch

import geiru_web_ai as ai


class ShotOrderTests(unittest.TestCase):
    def setUp(self):
        self.state = "The seated woman is already facing the lens."
        self.stage = {"first_index": 2, "last_index": 3, "action": "Turn to face the lens.",
                      "ordered_actions": ["Turn to face the lens."], "sustained": False}

    def test_later_slot_holds_completed_pose_without_replaying_the_turn(self):
        slot = ai._slot_contract(self.stage, {"index": 3}, self.state)
        self.assertEqual(slot["phase"], "hold completed state")
        self.assertNotIn("turn", slot["assigned_action"].lower())
        text = ai._source_shot(slot, self.state, ["Fixed wide view."])
        self.assertEqual(text, "Fixed wide view. The seated woman is already facing the lens.")

    def test_event_observation_overrides_inconsistent_pass(self):
        slot = {"phase": "complete transition", "ordered_actions": ["She waves."]}
        response = {"observed": [{"visible_change": "She turns to face the lens.", "match": "replay"}],
                    "all_assigned_actions_covered": True, "verdict": "pass", "correction": "",
                    "visible_state": self.state, "supporting_exit": False}
        with patch.object(ai, "_plan_json", return_value=response):
            with self.assertRaisesRegex(ValueError, "turns to face"):
                ai._check_visible_order(slot, "She turns and waves.", self.state, "her",
                                        [["Turn to face the lens."], ["She waves."]], 1, [])

    def test_fallback_only_contains_current_actions_in_order(self):
        slot = {"phase": "complete transition", "ordered_actions": ["He opens the box,", "then removes the key."]}
        self.assertEqual(ai._source_shot(slot, "He picks up the box.", []),
                         "He opens the box. Then removes the key.")

    def test_explicit_supporting_departure_is_scoped_to_the_assigned_change(self):
        slot = {"phase": "complete transition", "ordered_actions": ["Man gets up and leaves frame,"]}
        prompt = "A man rises beside the seated woman and walks out of the frame."
        self.assertTrue(ai._explicit_supporting_departure(slot, prompt, "her"))
        self.assertFalse(ai._explicit_supporting_departure(slot, prompt, "both"))
        self.assertFalse(ai._explicit_supporting_departure(slot, "The man stays seated.", "her"))
        slot["phase"] = "hold completed state"
        self.assertFalse(ai._explicit_supporting_departure(slot, prompt, "her"))


if __name__ == "__main__":
    unittest.main()
