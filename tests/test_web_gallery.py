"""Phone gallery: listing, safe file lookup, previews and access checks. Synthetic files only."""
import asyncio
from pathlib import Path
import os
import tempfile
import unittest
from unittest.mock import Mock, patch

from aiohttp.test_utils import TestClient, TestServer
from PIL import Image

import geiru_web as web
import geiru_web_gallery as gallery


class GalleryTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.flat = self.root / "Stills"
        self.deep = self.root / "tests"
        (self.flat / "_work").mkdir(parents=True)
        (self.deep / "run one").mkdir(parents=True)
        Image.new("RGB", (1200, 1600), "teal").save(self.flat / "older.png")
        Image.new("RGB", (1600, 900), "navy").save(self.flat / "newer picture.png")
        Image.new("RGB", (64, 64), "red").save(self.flat / "_work" / "scratch.png")
        Image.new("RGB", (800, 600), "olive").save(self.deep / "run one" / "cafe_00001_.png")
        (self.flat / "notes.txt").write_text("not media", encoding="utf-8")
        (self.flat / "empty.png").write_bytes(b"")
        (self.root / "secret.png").write_bytes(b"outside every listed folder")
        os.utime(self.flat / "older.png", (1_700_000_000, 1_700_000_000))
        os.utime(self.flat / "newer picture.png", (1_700_000_500, 1_700_000_500))
        self.groups = {"pictures": ("Pictures you made", self.flat, False),
                       "tests": ("Test pictures", self.deep, True),
                       "missing": ("Not there", self.root / "absent", True)}

    def test_listing_is_newest_first_and_skips_other_files(self):
        listed = {group["id"]: group for group in gallery.listing(self.groups)}
        pictures = listed["pictures"]
        self.assertEqual([item["title"] for item in pictures["items"]], ["newer picture", "older"])
        self.assertEqual(pictures["total"], 2)
        self.assertEqual(pictures["items"][0]["url"], "/gallery/file/pictures/newer%20picture.png")
        self.assertEqual(pictures["items"][0]["thumb"], "/gallery/thumb/pictures/newer%20picture.png")
        self.assertEqual(pictures["items"][0]["kind"], "picture")
        self.assertEqual(listed["tests"]["items"][0]["title"], "run one · cafe")
        self.assertEqual(listed["tests"]["items"][0]["url"], "/gallery/file/tests/run%20one/cafe_00001_.png")
        self.assertEqual(listed["missing"]["items"], [])

    def test_listing_keeps_only_the_newest_items(self):
        with patch.object(gallery, "LIMIT", 1):
            pictures = gallery.listing(self.groups)[0]
        self.assertEqual([item["title"] for item in pictures["items"]], ["newer picture"])
        self.assertEqual(pictures["total"], 2)

    def test_find_serves_only_listed_media(self):
        self.assertEqual(gallery.find("pictures", "older.png", self.groups), (self.flat / "older.png").resolve())
        self.assertEqual(gallery.find("tests", "run one/cafe_00001_.png", self.groups),
                         (self.deep / "run one" / "cafe_00001_.png").resolve())
        for group, name in (("pictures", "../secret.png"), ("pictures", "..\\secret.png"),
                            ("pictures", str(self.root / "secret.png")), ("pictures", "notes.txt"),
                            ("pictures", "_work/scratch.png"), ("pictures", "gone.png"), ("pictures", ""),
                            ("tests", "../Stills/older.png"), ("unknown", "older.png"), ("missing", "a.png")):
            with self.subTest(group=group, name=name):
                self.assertIsNone(gallery.find(group, name, self.groups))

    def test_thumbnail_is_small_cached_and_leaves_the_original_alone(self):
        source = self.flat / "older.png"
        before = source.read_bytes()
        cache = self.root / "thumbs"
        preview = gallery.thumbnail(source, cache)
        with Image.open(preview) as image:
            self.assertEqual(image.format, "JPEG")
            self.assertEqual(image.size, (480, 640))
        self.assertEqual(gallery.thumbnail(source, cache), preview)
        self.assertEqual([path.name for path in cache.iterdir()], [preview.name])
        self.assertEqual(source.read_bytes(), before)
        broken = self.flat / "broken.png"
        broken.write_bytes(b"not a picture")
        self.assertIsNone(gallery.thumbnail(broken, cache))
        self.assertEqual([path.name for path in cache.iterdir()], [preview.name])

    def test_routes_need_the_owner_and_serve_files(self):
        config = {"authority": "fixture.ts.net:443", "login": "fixture@example.com", "port": 9999}
        owner = {"Host": config["authority"], "Tailscale-User-Login": config["login"]}

        async def scenario():
            with patch.object(web, "load_identity_presets", return_value={}), \
                    patch.object(gallery, "GROUPS", self.groups), \
                    patch.object(gallery, "THUMBS", self.root / "route-thumbs"):
                client = TestClient(TestServer(web.create_app(config, Mock(), Mock())))
                await client.start_server()
                try:
                    for url in ("/gallery", "/gallery.js", "/api/gallery", "/gallery/file/pictures/older.png",
                                "/gallery/thumb/pictures/older.png"):
                        stranger = await client.get(url, headers={"Host": config["authority"],
                                                                  "Tailscale-User-Login": "someone@example.com"})
                        self.assertEqual(stranger.status, 403, url)
                        self.assertEqual((await client.get(url, headers=owner)).status, 200, url)
                    listed = await (await client.get("/api/gallery", headers=owner)).json()
                    item = listed["groups"][0]["items"][0]
                    full = await client.get(item["url"], headers=owner)
                    self.assertEqual(full.headers["Content-Type"], "image/png")
                    self.assertEqual(await full.read(), (self.flat / "newer picture.png").read_bytes())
                    small = await client.get(item["thumb"], headers=owner)
                    self.assertEqual(small.headers["Content-Type"], "image/jpeg")
                    self.assertEqual(small.headers["Cache-Control"], "private, no-store")
                    for url in ("/gallery/file/pictures/%2E%2E/secret.png", "/gallery/file/pictures/notes.txt",
                                "/gallery/file/pictures/_work/scratch.png", "/gallery/thumb/unknown/older.png",
                                "/gallery/file/missing/a.png"):
                        self.assertEqual((await client.get(url, headers=owner)).status, 404, url)
                    page = await (await client.get("/", headers=owner)).text()
                    self.assertIn('href="/gallery"', page)
                finally:
                    await client.close()

        asyncio.run(scenario())


if __name__ == "__main__":
    unittest.main()
