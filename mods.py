"""Local BotW 1.9.0 mod generator."""
import argparse
import os
import struct
from pathlib import Path
from tempfile import NamedTemporaryFile
from zipfile import BadZipFile, ZipFile, ZipInfo

TITLE = "01007EF00011E000"
BUILD = "CD57B23FA4BBAD65803D9788C01821EE"


def resolution(render_width):
    """Encode the two docked presets as little-endian AArch64 move-wide instructions."""
    if render_width not in (1920, 2560):
        raise ValueError("Render width must be 1920 or 2560")
    width, height = 2560, 1440
    mov_w, mov_x, keep_x = 0x52800000, 0xD2800000, 0xF2800000
    writes = {}

    def emit(offset, opcode, register, immediate, shift=0):
        if offset in writes or not 0 <= immediate <= 0xFFFF:
            raise ValueError("Invalid instruction or duplicate patch location")
        word = opcode | (shift // 16 << 21) | (immediate << 5) | register
        writes[offset] = word.to_bytes(4, "little").hex().upper()

    # Heap sizes in MiB, encoded in units of 64 KiB.
    for offset, register, mib in (
        (0x71C, 0, 3632), (0xC617C0, 8, 3600),
        (0xC61B14, 0, 80), (0x1261704, 10, 192),
    ):
        emit(offset, mov_w, register, mib * 16, 16)

    for start in (0xC61EE8, 0xC61F1C, 0x12618B8):
        emit(start, mov_x, 9, width)
        emit(start + 12, keep_x, 9, height, 32)

    # Two packed floats with zero low halves, followed by integer dimensions.
    def high_half(value):
        return int.from_bytes(struct.pack("<f", value)[2:], "little")

    emit(0x12660BC, mov_x, 8, high_half(width), 16)
    emit(0x12660C8, keep_x, 8, high_half(render_width), 48)
    emit(0x12660D0, mov_x, 8, width)
    emit(0x12660D4, keep_x, 8, height, 32)
    emit(0x12660F0, mov_w, 4, height)
    emit(0x1266104, mov_w, 3, width)
    lines = [f"@nsobid-{BUILD}", "", "// Docked, 6 GB. Enable only one resolution preset.",
             "// Reference patches by Fl4sh_#9174. See README for provenance.",
             "@flag offset_shift 0x100", "@enabled"]
    lines.extend(f"{address:08X} {value}" for address, value in sorted(writes.items()))
    return ("\n".join(lines + ["@stop", ""])).encode("ascii")


def write_zip(destination, entries, replace):
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.exists() and not replace:
        raise FileExistsError(f"{destination} already exists. Use --replace to update it.")
    temp = NamedTemporaryFile(dir=destination.parent, suffix=".partial", delete=False)
    path = Path(temp.name)
    try:
        with temp, ZipFile(temp, "w") as archive:
            for name, payload in sorted(entries.items()):
                archive.writestr(ZipInfo(name), payload)
        with ZipFile(path) as archive:
            if sorted(archive.namelist()) != sorted(entries) or archive.testzip():
                raise ValueError("Archive integrity check failed")
            for name, expected in entries.items():
                if archive.read(name) != expected:
                    raise ValueError(f"Archive verification failed for {name}")
        if replace:
            os.replace(path, destination)
        elif os.name == "nt":
            path.rename(destination)
        else:
            # Atomic creation without overwriting another concurrent build.
            os.link(path, destination)
    finally:
        path.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("mod", choices=("durability", "native", "split"))
    parser.add_argument("--input", type=Path, help="Stock Actor/Pack or RomFS folder")
    parser.add_argument("--wolf-link", action="store_true")
    parser.add_argument("--goron-knuckle", action="store_true")
    parser.add_argument("--atmosphere", action="store_true", help="Durability SD card layout")
    parser.add_argument("--out", type=Path, default=Path("output"), help="Output directory")
    parser.add_argument("--replace", action="store_true", help="Replace the same output ZIP")
    args = parser.parse_args()
    if args.mod == "durability":
        if not args.input:
            parser.error("durability requires --input")
        from durability import build
        label = "BoTW Infinite Durability 1.9.0"
        folder = f"atmosphere/contents/{TITLE}" if args.atmosphere else label
        entries = build(args.input, args.wolf_link, args.goron_knuckle, folder)
        if args.atmosphere:
            label += " - Atmosphere"
    else:
        if args.input or args.wolf_link or args.goron_knuckle or args.atmosphere:
            parser.error("Input, extra actors and Atmosphere apply only to durability")
        native = args.mod == "native"
        label = "2560x1440 v1.9.0" if native else "1440p Output - 1080p Render v1.9.0"
        entries = {f"{label}/exefs/1.9.0.pchtxt": resolution(2560 if native else 1920)}
    destination = args.out / (label + ".zip")
    write_zip(destination, entries, args.replace)
    print(f"Verified {len(entries)} files in {destination}")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, BadZipFile, ImportError, RuntimeError) as error:
        raise SystemExit(f"Build failed: {error}") from None
