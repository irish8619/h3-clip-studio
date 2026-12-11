import json
from pathlib import Path
import tempfile
import time
import tkinter as tk
import unittest
from unittest.mock import patch

from PIL import Image

import geiru_desktop as desktop
import geiru_still as still
import geiru_still_window as still_window


def photo(path, colour="#884422"):
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (64, 96), colour).save(path)
    return path


class StillEngineTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)

    def test_library_orders_by_number_and_defaults_to_first_four(self):
        folder = self.root / "Photo library" / "Her"
        for name in ("10 late.png", "2 second.jpg", "1 first.png", "3 third.png", "4 fourth.png", "notes.txt"):
            photo(folder / name) if not name.endswith(".txt") else (folder / name).write_text("x")
        self.assertEqual([p.name for p in still.library_photos(folder)],
                         ["1 first.png", "2 second.jpg", "3 third.png", "4 fourth.png", "10 late.png"])
        self.assertEqual([p.name for p in still.default_selection(folder)],
                         ["1 first.png", "2 second.jpg", "3 third.png", "4 fourth.png"])
        (self.root / "Photo library" / "Empty").mkdir()
        self.assertEqual(still.library_folders(self.root / "Photo library"), [folder])

    def test_same_person_wording_names_every_picture(self):
        self.assertEqual(still.same_person_prompt("She reads.", 0), "She reads.")
        self.assertTrue(still.same_person_prompt("She reads.", 1).startswith("<Picture 1> shows the same person. She reads."))
        four = still.same_person_prompt("She reads.", 4)
        self.assertIn("<Picture 1> to <Picture 4>, all show the same person. She reads.", four)
        self.assertTrue(four.endswith("exactly as in the pictures."))

    def test_graph_wires_pictures_in_order_at_the_models_step_count(self):
        graph = still.build_graph("prompt", ["a.png", "b.png"], 1536, 2048, 7, "Stills/_work/x/picture")
        describe = graph["describe"]["inputs"]
        self.assertEqual((describe["width"], describe["height"], describe["prompt"]), (1536, 2048, "prompt"))
        self.assertEqual(describe["images.image_0"], ["picture_1", 0])
        self.assertEqual(describe["images.image_1"], ["picture_2", 0])
        self.assertEqual(graph["picture_2"]["inputs"]["image"], "b.png")
        self.assertEqual(graph["sigmas"]["inputs"]["steps"], still.STEPS)
        self.assertEqual(graph["noise"]["inputs"]["noise_seed"], 7)
        self.assertNotIn("images.image_0", still.build_graph("p", [], 2048, 1152, 1, "x")["describe"]["inputs"])
        with self.assertRaises(ValueError):
            still.build_graph("p", ["x.png"] * (still.MAX_PICTURES + 1), 1536, 2048, 1, "x")

    def test_make_snapshots_photos_saves_one_png_and_cleans_up(self):
        studio = self.root / "studio"
        sources = [str(photo(self.root / "pick" / f"{n}.png")) for n in (1, 2)]
        prompt_file = self.root / "prompt.txt"
        prompt_file.write_text("She reads by a window.", encoding="utf-8")
        photos_file = self.root / "photos.json"
        photos_file.write_text(json.dumps(sources), encoding="utf-8")
        seen = {}

        async def fake_submit(graph):
            seen["graph"] = graph
            for name in ("picture_1", "picture_2"):  # Snapshots exist while the renderer reads them.
                assert (studio / "input" / graph[name]["inputs"]["image"]).is_file()
            saved = studio / "clips" / (graph["save"]["inputs"]["filename_prefix"] + "_00001_.png")
            photo(saved)
            return {"outputs": {"save": {"images": [{
                "filename": saved.name, "subfolder": str(saved.parent.relative_to(studio / "clips")), "type": "output"}]}}}

        class Lock:
            def __enter__(self):
                return self

            def __exit__(self, *_):
                return False

        import sys
        sys.path.insert(0, str(still.STUDIO.parent / "Photo Video Tools"))
        import photo_video_chain
        args = still.argparse.Namespace(prompt_file=prompt_file, pictures_file=photos_file, shape="tall",
                                        same_person=True, seed=5)
        with patch.object(still, "INPUT", studio / "input"), patch.object(still, "OUTPUT", studio / "clips"), \
                patch.object(still, "STILLS", studio / "clips" / "Stills"), \
                patch.object(still, "ensure_server"), patch.object(still, "wait_for_gpu"), \
                patch.object(still, "queue_idle", return_value=False), \
                patch.object(still, "submit_and_wait", fake_submit), \
                patch.object(photo_video_chain, "single_run", Lock):
            final = still.make(args)
        self.assertTrue(final.is_file())
        self.assertEqual(final.parent, studio / "clips" / "Stills")
        self.assertIn("<Picture 1> to <Picture 2>", seen["graph"]["describe"]["inputs"]["prompt"])
        settings = json.loads((final.parent / "settings" / (final.stem + ".json")).read_text(encoding="utf-8"))
        self.assertEqual((settings["seed"], settings["photos"]), (5, sources))
        self.assertNotIn("prompt", settings)
        self.assertEqual(list((studio / "input" / "Still references").iterdir()), [])
        self.assertEqual(list((studio / "clips" / "Stills" / "_work").iterdir()), [])


class StillWindowTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        for index in range(1, 11):
            photo(self.root / "Photo library" / "Her" / f"{index:02d} view.png")
        (self.root / "geiru_still.py").write_text("", encoding="utf-8")  # The window only checks it exists.
        # A real dialog would block the test run; any unexpected one fails the test instead.
        for name in ("showerror", "showinfo"):
            patcher = patch.object(still_window.messagebox, name, side_effect=AssertionError(name))
            patcher.start()
            self.addCleanup(patcher.stop)
        self.window = tk.Tk()
        self.window.withdraw()
        self.app = desktop.GeiruApp(self.window, root=self.root)
        self.window.update_idletasks()
        self.addCleanup(self.app.close)

    def open(self):
        with patch.object(still_window.threading, "Thread"):
            self.app.open_still_maker()
        maker = self.app.still_window
        maker.window.withdraw()
        return maker

    def test_opens_with_first_four_and_limits_to_eight(self):
        maker = self.open()
        self.assertEqual([p.name for p in maker.selected], [f"{n:02d} view.png" for n in range(1, 5)])
        photos = still.library_photos(self.root / "Photo library" / "Her")
        for path in photos[4:]:
            maker.toggle(path)
        self.assertEqual(len(maker.selected), still.MAX_PICTURES)
        self.assertNotIn(photos[9], maker.selected)
        self.assertIn("8 of 8", maker.count_label.get())
        maker.toggle(photos[0])
        self.assertEqual(maker.cells[photos[1]].cget("text"), "Picture 1")

    def test_remembers_ticks_and_keeps_new_library_photos_available(self):
        maker = self.open()
        photos = still.library_photos(self.root / "Photo library" / "Her")
        maker.clear_selection()
        maker.toggle(photos[6])
        maker.toggle(photos[2])
        maker.close()
        photo(self.root / "Photo library" / "Her" / "11 new.png")
        maker = self.open()
        self.assertEqual([p.name for p in maker.selected], ["07 view.png", "03 view.png"])
        self.assertEqual(len(maker.cells), 11)
        maker.use_stock()
        self.assertEqual(len(maker.selected), still.DEFAULT_PICTURES)

    def test_picture_and_video_do_not_start_together(self):
        maker = self.open()
        maker.prompt.insert("1.0", "She reads by a window.")
        self.app.running = True
        with patch.object(still_window.messagebox, "showinfo") as told, \
                patch.object(still_window.threading, "Thread") as thread:
            maker.make()
        told.assert_called_once()
        self.assertIn("video is rendering", told.call_args.args[0])
        thread.assert_not_called()
        self.app.running = False
        with patch.object(still_window.threading, "Thread") as thread:
            maker.make()
        thread.assert_called_once()
        self.assertTrue(self.app.making_picture())
        with self.assertRaisesRegex(ValueError, "picture is being made"):
            self.app.validate_render(self.root / "anything.png")
        output = photo(self.root / "clips" / "Stills" / "done.png")
        maker.finish(0, output, "")
        self.assertFalse(self.app.making_picture())
        maker.use_as_start()
        self.assertEqual(Path(self.app.source.get()), output)

    def test_thumbnails_arrive_from_the_loader(self):
        self.app.open_still_maker()
        maker = self.app.still_window
        maker.window.withdraw()
        deadline = time.monotonic() + 10
        while len(maker.thumbs) < 10 and time.monotonic() < deadline:
            self.window.update()
            time.sleep(0.02)
        self.assertEqual(len(maker.thumbs), 10)


if __name__ == "__main__":
    unittest.main()
