"""Headless desktop queue/export tests: no Tk windows, GPU, or media processes."""
import json
from pathlib import Path
import queue
import tempfile
import unittest
from unittest.mock import Mock, patch

import geiru_desktop as desktop


class Value:
    def __init__(self, value=""):
        self.value = value

    def get(self, *args):
        return self.value

    def set(self, value):
        self.value = value


class Editor(Value):
    def configure(self, **kwargs):
        pass

    def delete(self, *args):
        self.value = ""

    def insert(self, index, text):
        self.value += text


class DesktopExportTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.photo = self.file("original.png")
        app = self.app = desktop.GeiruApp.__new__(desktop.GeiruApp)
        app.root = self.root
        app.window = Mock()
        app.engine_path = self.file("geiru_app_engine.py")
        app.events = queue.Queue()
        app.running = app.exporting = False
        app.result_path = app.viewing_path = app.pending_export = None
        app.last_request = app.active_request = None
        app.queue_window = Mock()
        app.queue_items = []
        app.queue_index = 0
        app.queue_frames = app.queue_audio_mode = app.queue_model = None
        app.queue_name = app.queue_target_seconds = None
        app.queue_waiting = app.pause_requested = False
        app.source = Value(str(self.photo))
        app.frames = Value("277")
        app.sound_label = Value("Silent")
        app.model_label = Value(desktop.MODEL_LABELS["triprism"])
        for name in ("queue_status", "status", "result_label", "reroll_hint"):
            setattr(app, name, Value())
        app.queue_text = Editor()
        app.prompts = Mock()
        app.input_widgets = ()
        for name in ("frame_choice", "sound_choice", "model_choice", "start_button", "reroll_button",
                     "continue_button", "queue_run_button", "queue_latest_button", "queue_break_button",
                     "queue_pause_button", "play_button", "progress"):
            setattr(app, name, Mock())
        app.source_changed = Mock()
        app.bind_references = Mock()
        app.references_for = Mock(return_value=None)
        app.show_audio_mode = Mock()
        app.show_model = Mock()
        app.open_queue = Mock()
        app.append = Mock()
        app.open_path = Mock()
        # Simulate engine launch while exercising the real queue and finish paths.
        def begin(request):
            app.running = True
            app.active_request = request
        app.begin_render = Mock(side_effect=begin)
        thread_patch = patch.object(desktop.threading, "Thread")
        self.thread = thread_patch.start()
        self.addCleanup(thread_patch.stop)
        message_patch = patch.object(desktop.messagebox, "showinfo")
        message_patch.start()
        self.addCleanup(message_patch.stop)

    def file(self, name):
        path = self.root / name
        path.write_bytes(b"synthetic fixture")
        return path

    def load(self, count=2, **fields):
        data = dict(name="Exact queue", source=str(self.photo), frames=277,
                    prompts=[f"Action {index}." for index in range(count)], audio_mode="silent")
        data.update(fields)
        project = self.root / "queue.json"
        project.write_text(json.dumps(data), encoding="utf-8")
        self.app.load_queue_project(project)

    def complete_shot(self, index):
        output = self.file(f"timeline-{index}.mp4")
        self.app.finish(0, output)
        return output

    def finish_export(self):
        app = self.app
        output = self.file("Planned video.mp4")
        with patch("geiru_web_export.export_video", return_value=output) as export:
            app.run_export(*app.pending_export)
            export.assert_called_once_with(*app.pending_export)
        # The worker only queues an event. Tk state changes in poll on the main thread.
        self.assertTrue(app.exporting)
        self.assertNotEqual(app.result_label.get(), str(output))
        app.poll()
        return output

    def test_load_validates_positive_integer_before_changing_project(self):
        for target in (None, False, True, 0, -1, 300.0, "300", [], {}):
            with self.subTest(target=target), self.assertRaisesRegex(ValueError, "positive integer"):
                self.load(target_seconds=target)
            self.assertIsNone(self.app.queue_name)
            self.assertEqual(self.app.source.get(), str(self.photo))
        self.load(target_seconds=300)
        self.assertEqual(self.app.queue_target_seconds, 300)
        self.assertIn("exactly 300 seconds", self.app.status.get())
        self.app.begin_render.assert_not_called()
        self.thread.assert_not_called()

    def test_31_shots_export_only_after_final_shot_and_continue_full_timeline(self):
        app = self.app
        self.load(count=31, target_seconds=300)
        app.run_queue()
        first = app.begin_render.call_args.args[0]
        self.assertEqual((first.source, first.frames), (self.photo, 277))
        # 260 first-shot frames + 30 * 238 continuation frames = 7400, enough for 7200.
        self.assertEqual(desktop.usable_frames(first.frames, False) + 30 *
                         desktop.usable_frames(first.frames, True), 7400)
        for index in range(31):
            output = self.complete_shot(index)
            if index < 30:
                self.thread.assert_not_called()
                self.assertEqual(app.begin_render.call_args.args[0].source, output)
        self.assertEqual(app.begin_render.call_count, 31)
        self.assertEqual(app.pending_export, (output, 300))
        self.assertTrue(app.exporting)
        self.assertTrue(app.running)
        self.assertEqual(self.thread.call_args.kwargs["target"], app.run_export)
        self.assertEqual(self.thread.call_args.kwargs["args"], (output, 300))
        self.thread.return_value.start.assert_called_once()
        app.run_queue()
        self.assertEqual(self.thread.call_count, 1)
        app.close()
        app.window.destroy.assert_not_called()
        exported = self.finish_export()
        self.assertFalse(app.running)
        self.assertIsNone(app.pending_export)
        self.assertEqual(app.result_path, output)
        self.assertEqual(app.result_label.get(), str(exported))
        app.open_video()
        app.open_path.assert_called_once_with(exported)
        app.validate_source = Mock(return_value=None)
        app.continue_clip()
        app.validate_source.assert_called_once_with(output)
        self.assertEqual(app.selected_source(), output)

    def test_fresh_photo_preflight_uses_edited_count_and_selected_frames(self):
        app = self.app
        for count, frames in ((30, 277), (31, 243), (1, 277)):
            with self.subTest(count=count, frames=frames):
                self.load(count=31, target_seconds=300)
                app.queue_text.set("\n---\n".join(f"Action {index}." for index in range(count)))
                app.frames.set(str(frames))
                with patch.object(desktop.messagebox, "showerror") as error:
                    app.run_queue()
                error.assert_called_once()
                self.assertIn("the target is 300 seconds", error.call_args.args[1])
                self.assertFalse(app.queue_items)
                self.assertFalse(app.running)
                app.begin_render.assert_not_called()
                self.thread.assert_not_called()
        # A resumed timeline already contains footage; remaining prompts alone are not its duration.
        app.source.set(str(self.file("resumed.mp4")))
        app.validate_render = Mock(return_value=277)
        with patch.object(desktop.messagebox, "showerror") as error:
            app.run_queue()
        error.assert_not_called()
        app.begin_render.assert_called_once()
        self.assertEqual(app.active_request.source, app.selected_source())

    def test_pause_resume_and_render_failure_keep_target_and_remaining_prompts(self):
        app = self.app
        self.load(count=3, target_seconds=20)
        app.run_queue()
        app.pause_queue()
        first = self.complete_shot(0)
        self.assertEqual(app.queue_text.get(), "Action 1.\n---\nAction 2.")
        self.assertEqual(app.queue_target_seconds, 20)
        self.thread.assert_not_called()
        app.validate_render = Mock(return_value=277)
        app.run_queue()
        self.assertEqual(app.active_request.source, first)
        failed = app.active_request
        app.finish(1, None)
        self.assertEqual(app.queue_text.get(), "Action 1.\n---\nAction 2.")
        self.assertEqual(app.queue_target_seconds, 20)
        self.assertEqual(app.selected_source(), first)
        self.assertEqual(app.queue_index, 0)
        self.assertIs(app.active_request, failed)
        delay, resume = app.window.after.call_args.args
        self.assertEqual(delay, 20000)
        resume()
        self.assertEqual(app.active_request.prompt, "Action 1.")
        self.assertEqual(app.active_request.source, first)
        self.complete_shot(1)
        final = self.complete_shot(2)
        self.assertEqual(app.pending_export, (final, 20))
        self.assertEqual(app.begin_render.call_count, 4)

    def test_a_failed_shot_stays_first_after_its_retries(self):
        app = self.app
        self.load(count=2, target_seconds=20)
        app.validate_render = Mock(return_value=277)
        app.run_queue()
        for _ in range(desktop.QUEUE_SHOT_TRIES - 1):
            app.finish(1, None)
            app.window.after.call_args.args[1]()
        app.finish(1, None)
        self.assertEqual(app.queue_text.get(), "Action 0.\n---\nAction 1.")
        self.assertFalse(app.queue_items)
        self.assertEqual(app.queue_index, 0)
        self.assertIn("shot 1 of 2", app.queue_status.get())

    def test_export_failure_retry_uses_saved_source_without_rendering(self):
        app = self.app
        self.load(count=1, target_seconds=5)
        app.run_queue()
        full = self.complete_shot(0)
        with patch("geiru_web_export.export_video", side_effect=ValueError("Verification failed")):
            app.run_export(*app.pending_export)
        app.poll()
        self.assertFalse(app.running)
        self.assertFalse(app.exporting)
        self.assertEqual(app.pending_export, (full, 5))
        self.assertEqual(app.result_path, full)
        self.assertEqual(app.result_label.get(), str(full))
        self.assertIn("Retry export", app.status.get())
        self.assertEqual(app.queue_run_button.configure.call_args.kwargs["text"], "Retry export")
        app.run_queue()
        self.assertEqual(app.begin_render.call_count, 1)
        self.assertTrue(app.exporting)
        self.assertEqual(self.thread.call_count, 2)
        self.finish_export()
        self.assertEqual(app.begin_render.call_count, 1)

    def test_legacy_and_new_project_clear_target_and_pending_retry(self):
        app = self.app
        self.load(count=1, target_seconds=5)
        app.run_queue()
        self.complete_shot(0)
        app.finish_export(None, "failure")
        self.load(count=1)
        self.assertIsNone(app.queue_target_seconds)
        self.assertIsNone(app.pending_export)
        self.thread.reset_mock()
        app.run_queue()
        output = self.complete_shot(1)
        self.thread.assert_not_called()
        self.assertEqual(app.result_path, output)
        self.assertEqual(app.result_label.get(), str(output))
        app.open_video()
        app.open_path.assert_called_once_with(output)

    def test_new_individual_render_abandons_failed_export_retry(self):
        app = self.app
        app.pending_export = (self.file("full.mp4"), 5)
        app.queue_target_seconds = 5
        app.reference_selection = None
        app.log = Mock()
        desktop.GeiruApp.begin_render(app, desktop.ShotRequest(self.photo, 277, "New action."))
        self.assertIsNone(app.pending_export)
        self.assertIsNone(app.queue_target_seconds)
        self.assertEqual(self.thread.call_args.kwargs["target"], app.run_engine)
        self.assertTrue(app.running)


if __name__ == "__main__":
    unittest.main()
