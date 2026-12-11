"""CPU-only checks for the explicit, per-shot supporting-person departure."""
from types import SimpleNamespace
import unittest

from geiru_app_engine import native_prompt


MARKER = "shot_cast: supporting_person_exits"
DEPARTURE = "The supporting person leaves through the door. The selected person remains by the table."


class NativeShotCastTests(unittest.TestCase):
    def references(self, subject="her", roles=()):
        return SimpleNamespace(subject=subject, picture_roles=roles)

    def test_explicit_departure_is_scoped_to_each_solo_shot(self):
        for subject in ("me", "her"):
            for newline in ("\n", "\r\n"):
                with self.subTest(subject=subject, newline=newline):
                    refs = self.references(subject)
                    prompt = native_prompt(MARKER + newline + DEPARTURE, refs)
                    self.assertNotIn("Show exactly one person", prompt)
                    self.assertNotIn(MARKER, prompt)
                    self.assertIn(f'the person the user identifies as "{subject}"', prompt)
                    self.assertIn("allow one additional supporting person solely for the departure", prompt)
                    self.assertIn("After the supporting person exits, show only the selected person", prompt)
                    self.assertIn("do not bring the supporting person back", prompt)
                    self.assertIn("[Shot 1] " + DEPARTURE + "\n\noverall_soundscape:", prompt)
                    # The next call models a continuation; no cast state persists.
                    hold = native_prompt("The selected person remains by the table.", refs)
                    self.assertIn("Show exactly one person", hold)
                    self.assertNotIn("allow one additional", hold)

    def test_labeled_identity_references_and_starting_scene_are_retained(self):
        prompt = native_prompt(MARKER + "\n" + DEPARTURE,
                               self.references(roles=("her", "me", "her")))
        self.assertIn('"me" = <Picture 3>', prompt)
        self.assertIn('"her" = <Picture 2>, <Picture 4>', prompt)
        self.assertIn("Use <Picture 1> for the starting scene and composition", prompt)
        self.assertNotIn("Show exactly one person", prompt)

    def test_native_structured_content_survives_marker_consumption(self):
        for heading in (True, False):
            with self.subTest(existing_subject_heading=heading):
                original = "style_definitions:\nSoft daylight.\n\n"
                if heading:
                    original += "subject_definitions:\nKeep the selected identity.\n\n"
                original += "summary:\nA departure.\n\ndetailed_description:\n" + DEPARTURE
                prompt = native_prompt(MARKER + "\n" + original, self.references())
                selection = next(line for line in prompt.splitlines()
                                 if line.startswith("Subject selection: "))
                restored = prompt.replace(selection + "\n", "", 1)
                if heading:
                    # Insertion adds one newline after the existing heading.
                    restored = restored.replace("subject_definitions:\n\n", "subject_definitions:\n", 1)
                else:
                    restored = restored.removeprefix("subject_definitions:\n\n")
                self.assertEqual(restored, original)
                self.assertEqual(prompt.count("subject_definitions:"), 1)
                self.assertNotIn(MARKER, prompt)

    def test_unmarked_manual_wording_never_changes_the_cast(self):
        for description in (DEPARTURE, "A man leaves while she stays.",
                            "A woman waits by the table.", "Two people walk past."):
            for roles in ((), ("her",)):
                with self.subTest(description=description, roles=roles):
                    prompt = native_prompt(description, self.references(roles=roles))
                    self.assertIn("Show exactly one person", prompt)
                    self.assertNotIn("allow one additional", prompt)
                    self.assertIn("[Shot 1] " + description + "\n\noverall_soundscape:", prompt)

    def test_auto_and_dual_cast_keep_their_existing_selection(self):
        for subject, selection in (("auto", "Follow the requested subjects"),
                                   ("both", "Show exactly two people")):
            for roles in ((), ("her", "me")):
                with self.subTest(subject=subject, roles=roles):
                    prompt = native_prompt(MARKER + "\n" + DEPARTURE,
                                           self.references(subject, roles))
                    self.assertIn(selection, prompt)
                    self.assertNotIn("allow one additional", prompt)
                    self.assertIn("[Shot 1] " + MARKER + "\n" + DEPARTURE + "\n\noverall_soundscape:", prompt)

    def test_only_the_exact_first_line_marker_opts_in(self):
        for description in ("Quoted " + MARKER + "\n" + DEPARTURE,
                            "\n" + MARKER + "\n" + DEPARTURE,
                            " " + MARKER + "\n" + DEPARTURE,
                            MARKER + " \n" + DEPARTURE,
                            "shot_cast: everyone_enters\n" + DEPARTURE):
            with self.subTest(description=description):
                prompt = native_prompt(description, self.references())
                self.assertIn("Show exactly one person", prompt)
                self.assertNotIn("allow one additional", prompt)
                self.assertIn("[Shot 1] " + description + "\n\noverall_soundscape:", prompt)

    def test_solo_marker_needs_a_nonempty_description(self):
        for subject in ("me", "her"):
            for suffix in ("", "\n", "\r\n  \n"):
                with self.subTest(subject=subject, suffix=suffix):
                    with self.assertRaisesRegex(ValueError, "Enter a prompt"):
                        native_prompt(MARKER + suffix, self.references(subject))

    def test_manual_auto_native_prompt_is_returned_unchanged(self):
        original = "summary:\nA person waits.\n\ndetailed_description:\nStill camera."
        self.assertEqual(native_prompt(original), original)

    def test_scene_and_portrait_roles_change_with_the_shot(self):
        refs = self.references("both", ("me", "her", "me", "her"))
        for shot, anchored, scene, directive in (
                (1, True, "Begin in the photographed pose", "[keyframe completion + reference generation]"),
                (1, False, "as an appearance reference", "[reference generation]"),
                (2, False, "previous clip's final scene", "[reference generation]")):
            with self.subTest(shot=shot, anchored=anchored):
                text = "[Shot 1] They turn toward the window.\nShe waves."
                prompt = native_prompt(text, refs, shot_number=shot, anchor_opening=anchored)
                self.assertIn(scene, prompt)
                self.assertIn("summary:\n" + directive, prompt)
                self.assertIn('"me" = <Picture 2>, <Picture 4>', prompt)
                self.assertIn('"her" = <Picture 3>, <Picture 5>', prompt)
                self.assertEqual(prompt.count("[Shot 1]"), 1)
                self.assertIn(text, prompt)
                if shot > 1:
                    self.assertNotIn("starting scene and composition", prompt)


if __name__ == "__main__":
    unittest.main()
