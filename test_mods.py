"""Synthetic tests plus optional integration checks on user-supplied stock files."""
import hashlib
import os
from pathlib import Path
import tempfile
import unittest
from zipfile import ZipFile

import mods
from durability import build
from stock import STOCK


class ModTests(unittest.TestCase):
    def test_resolution(self):
        # Hashes of the two texts after independent comparison with all 16 reviewed writes.
        for width, digest in (
            (1920, "2ab89f30185ef20729db57cb59c25bb0daaed325715b6d524cb1e1cd1995bde8"),
            (2560, "16d54057b29eac84af065897b6ade1be102129d40471c7ec4e1b2681c55cea06"),
        ):
            self.assertEqual(hashlib.sha256(mods.resolution(width)).hexdigest(), digest)

    def test_retry(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            output = folder / "mod.zip"
            stale = folder / "mod.partial"
            stale.write_bytes(b"unrelated")
            mods.write_zip(output, {"a": b"one"}, False)
            first = output.read_bytes()
            with self.assertRaises(FileExistsError):
                mods.write_zip(output, {"a": b"two"}, False)
            self.assertEqual(output.read_bytes(), first)
            with self.assertRaises(TypeError):
                mods.write_zip(output, {"bad": None}, True)
            self.assertEqual(output.read_bytes(), first)
            mods.write_zip(output, {"a": b"two"}, True)
            with ZipFile(output) as archive:
                self.assertEqual(archive.read("a"), b"two")
            self.assertEqual(stale.read_bytes(), b"unrelated")
            self.assertEqual(set(folder.iterdir()), {stale, output})

    def test_bad_input(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            with self.assertRaises(FileNotFoundError):
                build(folder, False, False, "mod")
            (folder / (next(iter(STOCK)) + ".sbactorpack")).write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "unmodified"):
                build(folder, False, False, "mod")

    @unittest.skipUnless(os.getenv("BOTW_PACKS"), "Set BOTW_PACKS for stock-file tests")
    def test_optional_actors(self):
        for wolf, goron in ((False, False), (True, False), (False, True), (True, True)):
            files = build(Path(os.environ["BOTW_PACKS"]), wolf, goron, "mod")
            self.assertEqual(len(files), 187 + wolf + goron)
            self.assertEqual("mod/romfs/Actor/Pack/WolfLink.sbactorpack" in files, wolf)
            self.assertEqual("mod/romfs/Actor/Pack/Weapon_Goron_Knuckle.sbactorpack" in files, goron)


if __name__ == "__main__":
    unittest.main()
