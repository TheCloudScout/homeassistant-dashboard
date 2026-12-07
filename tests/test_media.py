import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import media  # noqa: E402


def write(root: Path, rel: str, data: bytes = b"x") -> Path:
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(data)
    return p


class MediaTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        base = Path(self._tmp.name)
        self.repo, self.dest = base / "repo", base / "dest"
        self.repo.mkdir()
        self.manifest = self.repo / "media-manifest.tsv"

    def tearDown(self):
        self._tmp.cleanup()

    def test_find_media_skips_screenshots_but_not_tour_videos(self):
        write(self.repo, "www/house/world/day/views/car.png")
        write(self.repo, "docs/screenshots/day/car.png")
        write(self.repo, "docs/tour/tour.mp4")
        write(self.repo, ".git/objects/x.png")
        write(self.repo, "tools/__pycache__/a.png")
        write(self.repo, "tools/media.py")
        # The tour is uploaded to GitHub as an attachment, so it stays out of git like other media.
        self.assertEqual(media.find_media(self.repo), ["docs/tour/tour.mp4", "www/house/world/day/views/car.png"])

    def test_find_media_skips_2d_card_files_but_not_the_3d_world(self):
        for rel in ["www/house/driveway.png", "stills/canal.png", "art/masters/pergola.png",
                    "art/overlays/dutch-flag.png", "art/sources/flag-prop.png", "art/sources/kliko/blue.png",
                    "www/house/world/day/views/car.png", "art/world/textures/brick.png", "previews/kliko-blue.png"]:
            write(self.repo, rel)
        self.assertEqual(media.find_media(self.repo), ["art/world/textures/brick.png", "previews/kliko-blue.png",
                                                       "www/house/world/day/views/car.png"])
        self.assertTrue(media.is_published("stills/canal.png"))
        self.assertFalse(media.is_published("www/house/world/day/views/car.png"))

    def test_manifest_roundtrip_with_spaces(self):
        entries = [media.Entry("previews/world-review/Camera viewpoint - car.blend", 12, "ab" * 32, "_superseded")]
        media.write_manifest(self.manifest, entries)
        self.assertEqual(media.read_manifest(self.manifest), entries)

    def test_push_copies_and_superseded_location(self):
        write(self.repo, "art/world/house.blend", b"scene")
        write(self.repo, "previews/world-review/Camera viewpoint - sun shades.blend1", b"autosave")
        entries = media.push(self.repo, self.dest, self.manifest)
        self.assertEqual((self.dest / "art/world/house.blend").read_bytes(), b"scene")
        self.assertTrue((self.dest / "_superseded/previews/world-review/Camera viewpoint - sun shades.blend1").exists())
        self.assertFalse((self.dest / "previews/world-review/Camera viewpoint - sun shades.blend1").exists())
        self.assertEqual({e.location for e in entries}, {"main", "_superseded"})
        self.assertTrue((self.repo / "art/world/house.blend").exists(), "push must never delete")
        self.assertEqual(media.verify(self.dest, self.manifest), [])

    def test_prune_skips_hash_mismatch(self):
        write(self.repo, "www/a.mp4", b"good")
        media.push(self.repo, self.dest, self.manifest)
        (self.dest / "www/a.mp4").write_bytes(b"corrupt")
        deleted, skipped = media.prune(self.repo, self.dest, self.manifest, keep=[])
        self.assertEqual(deleted, [])
        self.assertEqual(skipped, ["www/a.mp4"])
        self.assertTrue((self.repo / "www/a.mp4").exists())

    def test_prune_only_manifest_entries(self):
        write(self.repo, "www/a.mp4", b"a")
        media.push(self.repo, self.dest, self.manifest)
        write(self.repo, "previews/tour-v4.mp4", b"new")
        deleted, skipped = media.prune(self.repo, self.dest, self.manifest, keep=[])
        self.assertEqual(deleted, ["www/a.mp4"])
        self.assertIn("previews/tour-v4.mp4", skipped)
        self.assertTrue((self.repo / "previews/tour-v4.mp4").exists())
        self.assertFalse((self.repo / "www/a.mp4").exists())

    def test_prune_keep_glob(self):
        write(self.repo, "previews/huis-wall-panel-tour-v3.mp4", b"t")
        write(self.repo, "www/b.png", b"b")
        media.push(self.repo, self.dest, self.manifest)
        deleted, _ = media.prune(self.repo, self.dest, self.manifest, keep=["previews/huis-wall-panel-tour*"])
        self.assertEqual(deleted, ["www/b.png"])
        self.assertTrue((self.repo / "previews/huis-wall-panel-tour-v3.mp4").exists())

    def test_push_after_prune_keeps_manifest_entries(self):
        write(self.repo, "www/a.mp4", b"a")
        write(self.repo, "www/b.png", b"b")
        media.push(self.repo, self.dest, self.manifest)
        media.prune(self.repo, self.dest, self.manifest, keep=[])
        write(self.repo, "www/new.mp4", b"n")
        media.push(self.repo, self.dest, self.manifest)
        self.assertEqual([e.path for e in media.read_manifest(self.manifest)], ["www/a.mp4", "www/b.png", "www/new.mp4"])
        self.assertEqual(media.verify(self.dest, self.manifest), [])

    def test_push_forget_missing_drops_absent_entries(self):
        write(self.repo, "www/a.mp4", b"a")
        media.push(self.repo, self.dest, self.manifest)
        (self.repo / "www/a.mp4").unlink()
        write(self.repo, "www/new.mp4", b"n")
        media.push(self.repo, self.dest, self.manifest, forget_missing=True)
        self.assertEqual([e.path for e in media.read_manifest(self.manifest)], ["www/new.mp4"])

    def test_pull_restores(self):
        write(self.repo, "www/c.jpg", b"c")
        media.push(self.repo, self.dest, self.manifest)
        os.remove(self.repo / "www/c.jpg")
        media.pull(self.repo, self.dest, self.manifest)
        self.assertEqual((self.repo / "www/c.jpg").read_bytes(), b"c")


if __name__ == "__main__":
    unittest.main()
