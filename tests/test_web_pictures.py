"""Phone picture maker: library listing, validation, one picture at a time, uploads and routes.

A stand-in engine script replaces geiru_still.py, so no renderer or graphics card is used.
"""
import asyncio
import json
from pathlib import Path
import sys
import tempfile
import time
import unittest
from unittest.mock import Mock, patch

from aiohttp import FormData
from aiohttp.test_utils import TestClient, TestServer
from PIL import Image

import geiru_web as web
import geiru_web_gallery as gallery
from geiru_web_pictures import PictureMaker

ENGINE = r'''
import argparse, json, sys, time
from pathlib import Path
root = Path(__file__).resolve().parent
parser = argparse.ArgumentParser()
parser.add_argument("--prompt-file"); parser.add_argument("--pictures-file"); parser.add_argument("--shape")
parser.add_argument("--same-person", action=argparse.BooleanOptionalAction, default=True)
args = parser.parse_args()
runs = root / "runs.txt"
runs.write_text(str(int(runs.read_text()) + 1 if runs.exists() else 1))
(root / "received.json").write_text(json.dumps({
    "prompt": Path(args.prompt_file).read_text(encoding="utf-8"), "work": str(Path(args.prompt_file).parent),
    "photos": json.loads(Path(args.pictures_file).read_text(encoding="utf-8")),
    "shape": args.shape, "same_person": args.same_person}))
if (root / "busy-once").exists() or (root / "busy").exists():
    (root / "busy-once").unlink(missing_ok=True)
    print("ERROR Another long video is already rendering. Its window shows progress.", file=sys.stderr)
    sys.exit(1)
if (root / "fail").exists():
    print("ERROR Cannot contact C:\\secret\\server", file=sys.stderr)
    sys.exit(1)
print("STATUS Preparing your photos", flush=True)
print("STATUS C:\\private\\folder is not a stage", flush=True)
deadline = time.time() + 10
while (root / "hold").exists() and time.time() < deadline:
    time.sleep(0.02)
print("PROGRESS 3/6", flush=True)
stills = root / "clips" / "Stills"
stills.mkdir(parents=True, exist_ok=True)
target = stills / "2026-01-02 03-04-05-abcd.png"
target.write_bytes(b"finished picture")
print("OUTPUT " + str(target), flush=True)
'''


class PictureMakerTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        (self.root / "geiru_still.py").write_text(ENGINE, encoding="utf-8")
        self.her = self.root / "Photo library" / "Her"
        self.her.mkdir(parents=True)
        for name in ("10 last.png", "2 second.png", "1 first.png"):
            Image.new("RGB", (40, 30), "teal").save(self.her / name)
        (self.her / "notes.txt").write_text("not a photo", encoding="utf-8")
        (self.root / "Photo library" / "Empty").mkdir()
        (self.root / "outside.png").write_bytes(b"outside the library")
        self.maker = PictureMaker(self.root)
        self.maker.python = sys.executable
        self.maker.retry_seconds = 0.01

    def finish(self):
        self.maker._thread.join(20)
        self.assertFalse(self.maker._thread.is_alive())
        return self.maker.state()["job"]

    def make(self, photos=("1 first.png", "2 second.png")):
        return self.maker.start("Her", list(photos), "  A calm portrait.  ", "wide", True)

    def test_state_lists_folders_with_photos_in_filename_order(self):
        state = self.maker.state()
        self.assertEqual(state["folders"], [{"name": "Her", "label": "Her",
                                             "photos": ["1 first.png", "2 second.png", "10 last.png"]}])
        self.assertEqual((state["max"], state["default"]), (8, 4))
        self.assertEqual([shape["id"] for shape in state["shapes"]], ["tall", "wide", "widescreen"])
        self.assertEqual(state["time_hints"][0], [0, "under a minute"])
        self.assertIsNone(state["job"])

    def test_start_rejects_bad_requests_without_running_anything(self):
        good = ("Her", ["1 first.png"], "A portrait.", "tall", True)
        for index, value in ((0, "Missing"), (0, "../Her"), (0, None), (1, ["gone.png"]), (1, ["../outside.png"]),
                             (1, ["1 first.png", "1 first.png"]), (1, "1 first.png"), (1, ["1 first.png"] * 9),
                             (2, "   "), (2, None), (2, "x" * 4001), (3, "square"), (4, "yes")):
            arguments = list(good)
            arguments[index] = value
            with self.subTest(index=index, value=str(value)[:30]), self.assertRaises(ValueError):
                self.maker.start(*arguments)
        self.assertIsNone(self.maker.state()["job"])
        self.assertFalse((self.root / "runs.txt").exists())

    def test_makes_a_picture_and_reports_only_known_stages(self):
        (self.root / "hold").write_text("", encoding="utf-8")
        started = self.make()
        self.assertEqual((started["status"], started["photos"], started["picture"]), ("running", 2, None))
        with self.assertRaises(RuntimeError):
            self.make()
        deadline = time.monotonic() + 10
        while self.maker.state()["job"]["message"] != "Preparing your photos" and time.monotonic() < deadline:
            time.sleep(0.02)
        self.assertEqual(self.maker.state()["job"]["message"], "Preparing your photos")
        (self.root / "hold").unlink()
        job = self.finish()
        self.assertEqual((job["status"], job["step"], job["steps"]), ("done", 6, 6))
        self.assertEqual(job["picture"], {"name": "2026-01-02 03-04-05-abcd.png",
                                          "url": "/gallery/file/pictures/2026-01-02%2003-04-05-abcd.png",
                                          "thumb": "/gallery/thumb/pictures/2026-01-02%2003-04-05-abcd.png"})
        received = json.loads((self.root / "received.json").read_text(encoding="utf-8"))
        self.assertEqual(received["prompt"], "A calm portrait.")
        self.assertEqual(received["photos"], [str(self.her / "1 first.png"), str(self.her / "2 second.png")])
        self.assertEqual((received["shape"], received["same_person"]), ("wide", True))
        self.assertFalse(Path(received["work"]).exists())
        self.assertEqual((self.root / "runs.txt").read_text(), "1")
        self.make(photos=())  # A finished picture does not block the next one, and photos are optional.
        self.assertEqual(self.finish()["status"], "done")

    def test_failure_keeps_the_reason_on_the_pc(self):
        (self.root / "fail").write_text("", encoding="utf-8")
        self.make()
        job = self.finish()
        self.assertEqual((job["status"], job["picture"]), ("failed", None))
        self.assertEqual(job["message"], "The picture did not finish. Nothing was changed. Try again.")
        self.assertIn("secret", (self.root / "session" / "web-pictures" / "last-error.txt").read_text(encoding="utf-8"))
        self.assertEqual((self.root / "runs.txt").read_text(), "1")

    def test_a_brief_lock_probe_is_retried_but_a_real_video_is_reported(self):
        (self.root / "busy-once").write_text("", encoding="utf-8")
        self.make()
        self.assertEqual(self.finish()["status"], "done")
        self.assertEqual((self.root / "runs.txt").read_text(), "2")
        (self.root / "busy").write_text("", encoding="utf-8")
        self.make()
        job = self.finish()
        self.assertEqual(job["status"], "failed")
        self.assertEqual(job["message"], "A video is rendering right now. Try again when the current shot finishes.")
        self.assertEqual((self.root / "runs.txt").read_text(), "5")

    def test_output_outside_the_pictures_folder_is_not_accepted(self):
        engine = ENGINE.replace('root / "clips" / "Stills"', 'root / "elsewhere"')
        (self.root / "geiru_still.py").write_text(engine, encoding="utf-8")
        self.make()
        self.assertEqual(self.finish()["status"], "failed")

    def test_photo_lookup_and_adding_photos(self):
        self.assertEqual(self.maker.photo("Her", "1 first.png"), self.her / "1 first.png")
        for folder, name in (("Her", "notes.txt"), ("Her", "../../outside.png"), ("..", "outside.png"),
                             ("Missing", "1 first.png"), ("Her", ""), (None, "1 first.png")):
            with self.subTest(folder=folder, name=name):
                self.assertIsNone(self.maker.photo(folder, name))

        def upload(filename, folder="Her", content=None):
            temp = self.root / "pending"
            if content is None:
                Image.new("RGB", (20, 20), "navy").save(temp, "JPEG")
            else:
                temp.write_bytes(content)
            return self.maker.add_photo(folder, temp, filename)

        self.assertEqual(upload("IMG_0001.JPG"), "IMG_0001.jpg")
        self.assertEqual(upload("IMG_0001.jpg"), "IMG_0001 (2).jpg")
        self.assertEqual(upload("..\\..\\evil:name?.jpg"), "evilname.jpg")
        self.assertEqual(upload("CON.jpg"), "Photo.jpg")
        self.assertEqual(upload("first.jpg", folder="Empty"), "first.jpg")
        self.assertEqual(upload("root.jpg", folder=""), "root.jpg")
        self.assertTrue((self.root / "Photo library" / "root.jpg").is_file())
        for filename, folder, content in (("script.exe", "Her", None), ("fake.jpg", "Her", b"not a picture"),
                                          ("ok.jpg", "Missing", None), ("ok.jpg", "../..", None)):
            with self.subTest(filename=filename, folder=folder), self.assertRaises(ValueError):
                upload(filename, folder, content)
        self.assertFalse((self.her / "fake.jpg").exists())
        folders = {folder["label"]: folder["photos"] for folder in self.maker.state()["folders"]}
        self.assertEqual(list(folders), ["Photo library", "Empty", "Her"])
        self.assertIn("IMG_0001 (2).jpg", folders["Her"])

    def test_finished_picture_becomes_a_starting_photo_upload(self):
        self.make()
        name = self.finish()["picture"]["name"]
        uploads = self.root / "uploads"
        handle = self.maker.use_as_start(name, uploads)
        self.assertRegex(handle, r"^p[0-9a-f]{32}\.png$")
        self.assertEqual((uploads / handle).read_bytes(), b"finished picture")
        for bad in ("../outside.png", "2026-01-02 03-04-05-ffff.png", "settings", None, ""):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                self.maker.use_as_start(bad, uploads)

    def test_routes(self):
        config = {"authority": "fixture.ts.net:443", "login": "fixture@example.com", "port": 9999}
        owner = {"Host": config["authority"], "Tailscale-User-Login": config["login"]}
        sender = dict(owner, Origin="https://" + config["authority"])
        groups = {"pictures": ("Pictures you made", self.maker.stills, False)}

        async def scenario():
            with patch.object(web, "load_identity_presets", return_value={}), \
                    patch.object(web, "UPLOADS", self.root / "uploads"), \
                    patch.object(gallery, "GROUPS", groups), patch.object(gallery, "THUMBS", self.root / "thumbs"):
                client = TestClient(TestServer(web.create_app(config, Mock(), Mock(), self.maker)))
                await client.start_server()
                try:
                    for url in ("/picture", "/picture.js", "/viewer.js", "/api/picture",
                                "/picture/photo?folder=Her&name=1%20first.png"):
                        stranger = await client.get(url, headers={"Host": config["authority"],
                                                                  "Tailscale-User-Login": "someone@example.com"})
                        self.assertEqual(stranger.status, 403, url)
                        self.assertEqual((await client.get(url, headers=owner)).status, 200, url)
                    preview = await client.get("/picture/photo?folder=Her&name=1%20first.png", headers=owner)
                    self.assertEqual(preview.headers["Content-Type"], "image/jpeg")
                    for url in ("/picture/photo?folder=Her&name=notes.txt", "/picture/photo?folder=..&name=outside.png",
                                "/picture/photo"):
                        self.assertEqual((await client.get(url, headers=owner)).status, 404, url)

                    body = {"folder": "Her", "photos": ["1 first.png"], "prompt": "A portrait.", "shape": "tall",
                            "same_person": True}
                    self.assertEqual((await client.post("/api/picture", json=body, headers=owner)).status, 403)
                    refused = await client.post("/api/picture", json=dict(body, photos=["gone.png"]), headers=sender)
                    self.assertEqual(refused.status, 400)
                    self.assertIn("no longer in the library", (await refused.json())["error"])
                    (self.root / "hold").write_text("", encoding="utf-8")
                    started = await client.post("/api/picture", json=body, headers=sender)
                    self.assertEqual(started.status, 202)
                    self.assertEqual((await started.json())["status"], "running")
                    self.assertEqual((await client.post("/api/picture", json=body, headers=sender)).status, 409)
                    (self.root / "hold").unlink()
                    await asyncio.to_thread(self.maker._thread.join, 20)
                    job = (await (await client.get("/api/picture", headers=owner)).json())["job"]
                    self.assertEqual(job["status"], "done")
                    full = await client.get(job["picture"]["url"], headers=owner)
                    self.assertEqual(await full.read(), b"finished picture")

                    used = await client.post("/api/picture/use", json={"name": job["picture"]["name"]}, headers=sender)
                    self.assertEqual(used.status, 201)
                    handle = (await used.json())["id"]
                    self.assertEqual(web.uploaded(handle, "p").read_bytes(), b"finished picture")
                    missing = await client.post("/api/picture/use", json={"name": "../outside.png"}, headers=sender)
                    self.assertEqual(missing.status, 400)

                    def form(content, filename):
                        data = FormData(quote_fields=False)  # Browsers send the filename as typed.
                        data.add_field("file", content, filename=filename, content_type="image/png")
                        return data

                    photo = (self.her / "1 first.png").read_bytes()
                    added = await client.post("/api/picture/photos?folder=Her", data=form(photo, "From phone.png"),
                                              headers=sender)
                    self.assertEqual((added.status, (await added.json())["name"]), (201, "From phone.png"))
                    self.assertEqual((self.her / "From phone.png").read_bytes(), photo)
                    for folder, content, filename in (("Her", b"not a picture", "bad.png"), ("Missing", photo, "a.png"),
                                                      ("Her", photo, "a.exe")):
                        refused = await client.post("/api/picture/photos?folder=" + folder,
                                                    data=form(content, filename), headers=sender)
                        self.assertEqual(refused.status, 400, filename)
                    blocked = await client.post("/api/picture/photos?folder=Her", data=form(photo, "x.png"),
                                                headers=owner)
                    self.assertEqual(blocked.status, 403)
                    leftovers = [path.name for path in self.maker.work.iterdir() if path.name.startswith("pending-")]
                    self.assertEqual(leftovers, [])
                    page = await (await client.get("/", headers=owner)).text()
                    self.assertIn('href="/picture"', page)
                    self.assertIn('href="/gallery"', page)
                finally:
                    await client.close()

        asyncio.run(scenario())


if __name__ == "__main__":
    unittest.main()
