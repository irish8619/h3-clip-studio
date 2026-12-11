import unittest

from geiru_web_ai import (_resolve_outline_sources, _source_passages,
                         _source_timeline, _validate_outline)


class OutlineSourceTests(unittest.TestCase):
    def setUp(self):
        self.brief = "fixed wide view, she lifts the blue cup then she sets it on the table"
        self.sources = _source_passages(self.brief)
        self.outline = {
            "opening_state": "She stands by the table.",
            "ending_state": "The cup rests on the table.",
            "scene_requirements": [{"source_id": "S1", "excerpt": ""}],
            "beats": [
                {"source_id": "S2", "action": "Raise the vessel.", "ending_state": "She holds the cup."},
                {"source_id": "S3", "action": "Put the vessel down.", "ending_state": "It rests on the table."},
            ],
        }

    def test_paraphrased_actions_keep_original_evidence_across_29_slots(self):
        resolved = _resolve_outline_sources(self.outline, self.sources)
        outline = _validate_outline(resolved, 29, 29, self.brief)
        self.assertEqual(outline["scene_requirements"], ["fixed wide view,"])
        first, last = outline["beats"]
        self.assertEqual(first["evidence"], "she lifts the blue cup")
        self.assertEqual(last["evidence"], "then she sets it on the table")
        self.assertEqual((first["first_index"], last["last_index"]), (1, 29))
        self.assertEqual(first["last_index"] + 1, last["first_index"])

    def test_invented_reference_or_constraint_cannot_enter_shot_context(self):
        self.outline["scene_requirements"].append({"source_id": "S2", "excerpt": "golden light"})
        resolved = _resolve_outline_sources(self.outline, self.sources)
        self.assertEqual(resolved["scene_requirements"], ["fixed wide view,"])
        self.outline["beats"][0]["source_id"] = "S99"
        with self.assertRaisesRegex(ValueError, "unknown source"):
            _resolve_outline_sources(self.outline, self.sources)

    def test_long_unpunctuated_brief_retains_every_word(self):
        brief = " ".join(f"word{i}" for i in range(850))
        sources = _source_passages(brief)
        self.assertEqual(" ".join(sources.values()), brief)
        self.assertLessEqual(max(map(len, sources.values())), 400)

    def plan(self, brief, slots=29, reverse=False):
        sources = _source_passages(brief)
        events = _source_timeline(sources)
        entries = [{"source_id": event["source_id"], "action": "Invented action ignored.",
                    "ending_state": f"Visible state {index}."}
                   for index, event in enumerate(events)]
        value = {"opening_state": "The requested opening.", "ending_state": "The requested ending.",
                 "scene_requirements": [], "beats": entries[::-1] if reverse else entries}
        resolved = _resolve_outline_sources(value, sources)
        return _validate_outline(resolved, slots, len(events), brief)

    def test_conjunctions_cover_each_action_once_despite_model_order_and_29_slots(self):
        outline = self.plan("She lifts the cup and rotates it and sets it down then she waves.", reverse=True)
        beats = outline["beats"]
        self.assertEqual([beat["source_id"] for beat in beats], ["S1", "S2", "S3", "S4"])
        self.assertTrue(all(len(beat["transitions"]) == 1 for beat in beats))
        self.assertNotIn("Invented", str(beats))
        self.assertEqual(sum(beat["last_index"] - beat["first_index"] + 1 for beat in beats), 29)

    def test_missing_duplicate_and_extra_actions_are_rejected(self):
        for change in (lambda beats: beats.pop(), lambda beats: beats.append(dict(beats[-1])),
                       lambda beats: beats.append({"source_id": "S1", "action": "Pause.",
                                                  "ending_state": "Still frame."})):
            with self.subTest(change=change):
                outline = {**self.outline, "beats": [dict(beat) for beat in self.outline["beats"]]}
                change(outline["beats"])
                with self.assertRaisesRegex(ValueError, "exactly once"):
                    _resolve_outline_sources(outline, self.sources)

    def test_explicit_dependencies_override_text_order(self):
        for brief in ("Before opening the box, she removes the ribbon.",
                      "She opens the box after removing the ribbon."):
            with self.subTest(brief=brief):
                events = _source_timeline(_source_passages(brief))
                self.assertIn("remov", events[0]["action"])
                self.assertIn("open", events[1]["action"])
        events = _source_timeline(_source_passages("Before doing B, do A and do C then do D."))
        self.assertEqual([event["source_id"] for event in events], ["S2", "S3", "S1", "S4"])

    def test_scarce_slots_group_all_transitions_in_order(self):
        outline = self.plan("She opens the box and lifts the cup then sets it down and closes the lid.", slots=2)
        self.assertEqual(len(outline["beats"]), 2)
        self.assertEqual([source for beat in outline["beats"] for source in beat["source_ids"]],
                         ["S1", "S2", "S3", "S4"])
        self.assertEqual([len(beat["ordered_actions"]) for beat in outline["beats"]], [2, 2])
        self.assertEqual(outline["beats"][-1]["transitions"][-1]["ending_state"], outline["ending_state"])

    def test_once_and_done_qualifiers_keep_all_requested_stages(self):
        brief = "She opens the box then lifts the cup. Once done, she sets it down. After that, she closes the lid."
        outline = self.plan(brief)
        self.assertEqual(len(outline["beats"]), 4)
        self.assertIn("Once done,", outline["beats"][2]["evidence"])

    def test_continuous_and_simultaneous_actions_share_one_unit(self):
        for brief in ("She holds the cup while he pours water and smiles.",
                      "She keeps smiling and waving then she sets the cup down."):
            with self.subTest(brief=brief):
                outline = self.plan(brief)
                self.assertTrue(outline["beats"][0]["sustained"])
                if len(outline["beats"]) == 2:
                    self.assertEqual(outline["beats"][0]["last_index"], 28)
                    self.assertEqual(outline["beats"][1]["first_index"], 29)

    def test_numbering_stays_in_evidence_and_not_action_labels(self):
        outline = self.plan("1. She opens the lid. 2. She lifts the cup.")
        self.assertTrue(outline["beats"][0]["evidence"].startswith("1."))
        self.assertEqual(outline["beats"][0]["action"], "She opens the lid.")

    def test_blank_and_quoted_mixed_action_constraints_are_not_global(self):
        for brief in ("Fixed wide view she dances and twirls.", "Fixed wide view Alex juggles."):
            sources = _source_passages(brief)
            for excerpt in ("", brief):
                value = {"scene_requirements": [{"source_id": "S1", "excerpt": excerpt}],
                         "beats": [{"source_id": "S1", "action": "Move.", "ending_state": "A still pose."}]}
                self.assertEqual(_resolve_outline_sources(value, sources)["scene_requirements"], [])

    def test_spoken_chain_preserves_condition_boundaries_actor_and_sustained_time(self):
        brief = (
            "Man gets up and leaves frame, then the woman turns her body while sitting and faces the camera, "
            "then she spreads her arms and takes off her shoes and shows her feet, then she stands up "
            "and does a dance and takes off her coat, once she is in a tee she dances in a circle "
            "then when done dancing she squats down and picks up a ball then after pickup she drops "
            "it in a bowl and waves again"
        )
        outline = self.plan(brief, reverse=True)
        beats = outline["beats"]
        self.assertEqual([beat["source_id"] for beat in beats], [f"S{i}" for i in range(1, 14)])
        self.assertIn("gets up and leaves", beats[0]["action"])
        self.assertFalse(beats[1]["sustained"])
        self.assertEqual(beats[1]["last_index"], beats[1]["first_index"])
        self.assertEqual(beats[3]["action"], "she takes off her shoes")
        self.assertIn("once she is in a tee", beats[8]["action"])
        self.assertTrue(beats[8]["sustained"])
        self.assertIn("when done dancing", beats[9]["action"])
        self.assertFalse(beats[9]["sustained"])
        self.assertIn("after pickup", beats[11]["action"])
        self.assertEqual(beats[11]["last_index"], beats[11]["first_index"])

    def test_model_sustained_classification_cannot_extend_a_finite_transition(self):
        sources = _source_passages("She turns while sitting then she hums a tune.")
        value = {"scene_requirements": [], "beats": [
            {"source_id": "S1", "action": "Turn.", "ending_state": "She faces forward.", "sustained": True},
            {"source_id": "S2", "action": "Hum.", "ending_state": "She continues humming.", "sustained": True},
        ]}
        beats = _resolve_outline_sources(value, sources)["beats"]
        self.assertFalse(beats[0]["sustained"])
        self.assertTrue(beats[1]["sustained"])

    def test_reflexive_and_repeated_activity_verbs_split_without_splitting_noun_lists(self):
        brief = ("When done dancing she squats down on her tiptoes and steadies herself to a stop "
                 "then after the stop she draws a stream of water into a bowl and whistles again.")
        outline = self.plan(brief)
        beats = outline["beats"]
        self.assertEqual(len(beats), 4)
        self.assertIn("When done dancing", beats[0]["action"])
        # A condition can precede the first explicit subject.
        self.assertIn("steadies herself", beats[1]["action"])
        self.assertFalse(beats[1]["sustained"])
        self.assertIn("after the stop", beats[2]["action"])
        self.assertIn("whistles again", beats[3]["action"])
        sources = _source_passages("She holds a cup and saucer while he watches and smiles.")
        self.assertEqual(len(sources), 1)

    def test_explicit_actor_after_conjunction_replaces_prior_actor(self):
        events = _source_timeline(_source_passages("She lifts the cup and he opens the box and closes it."))
        self.assertEqual([event["action"] for event in events],
                         ["She lifts the cup", "he opens the box", "he closes it."])


if __name__ == "__main__":
    unittest.main()
