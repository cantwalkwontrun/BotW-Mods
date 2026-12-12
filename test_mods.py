"""Synthetic tests plus optional integration checks on user-supplied stock files."""
import hashlib
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
from zipfile import ZipFile

import oead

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

    def test_unsupported_width(self):
        for width in (0, 1921, 2048, 2561):
            with self.subTest(width=width), self.assertRaises(ValueError):
                mods.resolution(width)

    def run_cli(self, directory, preset, *options):
        return subprocess.run(
            [sys.executable, str(Path(__file__).with_name("mods.py")), preset,
             "--out", str(directory), *options],
            capture_output=True, text=True,
        )

    def test_resolution_archives(self):
        for preset, label, width in (
            ("native", "2560x1440 v1.9.0", 2560),
            ("split", "1440p Output - 1080p Render v1.9.0", 1920),
        ):
            with self.subTest(preset=preset), tempfile.TemporaryDirectory() as temp:
                result = self.run_cli(temp, preset)
                self.assertEqual(result.returncode, 0, result.stderr)
                with ZipFile(Path(temp) / (label + ".zip")) as archive:
                    member = label + "/exefs/1.9.0.pchtxt"
                    self.assertEqual(archive.namelist(), [member])
                    patch = archive.read(member)
                self.assertEqual(patch, mods.resolution(width))
                lines = patch.decode("ascii").splitlines()
                writes = lines[lines.index("@enabled") + 1:lines.index("@stop")]
                self.assertEqual(len(writes), 16)
                words = {int(address, 16): int.from_bytes(bytes.fromhex(data), "little")
                         for address, data in (line.split() for line in writes)}
                self.assertEqual(len(words), 16)
                # MOVK X8 inserts the high half of the base width at bits 48..63.
                word = words[0x12660C8]
                self.assertEqual(word & 0xFFE0001F, 0xF2E00008)
                bits = ((word >> 5) & 0xFFFF) << 16
                self.assertEqual(struct.unpack("<f", bits.to_bytes(4, "little"))[0], width)
                self.assertEqual((words[0x1266104] >> 5) & 0xFFFF, 2560)
                self.assertEqual((words[0x12660F0] >> 5) & 0xFFFF, 1440)

    def test_explicit_replace_required(self):
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "2560x1440 v1.9.0.zip"
            output.write_bytes(b"original")
            for option in ("--r", "--rep", "--replac"):
                result = self.run_cli(temp, "native", option)
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertEqual(output.read_bytes(), b"original")
            result = self.run_cli(temp, "native", "--replace")
            self.assertEqual(result.returncode, 0, result.stderr)
            with ZipFile(output) as archive:
                self.assertIsNone(archive.testzip())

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
    def test_durability_content(self):
        root = Path(os.environ["BOTW_PACKS"])
        packs = root / "Actor" / "Pack" if (root / "Actor" / "Pack").is_dir() else root
        files = build(root, True, True, "mod")
        for actor in STOCK:
            with self.subTest(actor=actor):
                filename = actor + ".sbactorpack"
                before = bytes(oead.yaz0.decompress((packs / filename).read_bytes()))
                after = bytes(oead.yaz0.decompress(files["mod/romfs/Actor/Pack/" + filename]))
                self.assertEqual(len(before), len(after))
                self.assertTrue(before != after, "Actor pack was returned unchanged")
                member = f"Actor/GeneralParamList/{actor}.bgparamlist"
                original = bytes(oead.Sarc(before).get_file(member).data)
                edited = bytes(oead.Sarc(after).get_file(member).data)
                expected = oead.aamp.ParameterIO.from_binary(original)
                actual = oead.aamp.ParameterIO.from_binary(edited)
                params = expected.objects["General"].params
                self.assertIs(params["IsLifeInfinite"].v, False)
                self.assertIs(actual.objects["General"].params["IsLifeInfinite"].v, True)
                params["IsLifeInfinite"] = oead.aamp.Parameter(True)
                self.assertEqual(actual, expected)
                self.assertTrue(before.replace(original, edited, 1) == after,
                                "Unexpected changes outside the parameter list")

    @unittest.skipUnless(os.getenv("BOTW_PACKS"), "Set BOTW_PACKS for stock-file tests")
    def test_optional_actors(self):
        for wolf, goron in ((False, False), (True, False), (False, True), (True, True)):
            files = build(Path(os.environ["BOTW_PACKS"]), wolf, goron, "mod")
            self.assertEqual(len(files), 187 + wolf + goron)
            self.assertEqual("mod/romfs/Actor/Pack/WolfLink.sbactorpack" in files, wolf)
            self.assertEqual("mod/romfs/Actor/Pack/Weapon_Goron_Knuckle.sbactorpack" in files, goron)


if __name__ == "__main__":
    unittest.main()
