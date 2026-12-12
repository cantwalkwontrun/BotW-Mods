"""Build verified overlays using stock Switch actor packs."""
import hashlib
import struct

import oead

from stock import STOCK

FLAG = "IsLifeInfinite"
FLAG_HASH = oead.aamp.Name(FLAG).hash


def unpack(raw):
    archive = bytes(oead.yaz0.decompress(raw))
    sarc = oead.Sarc(archive)
    members = {file.name: bytes(file.data) for file in sarc.get_files()}
    if len(members) != sarc.get_num_files():
        raise ValueError("Actor pack contains duplicate file names")
    return archive, sarc.get_endianness(), members


def rebind_boolean(data):
    """Point the flag to an existing true Boolean without rewriting shared data."""
    root, lists, objects, params = struct.unpack_from("<4I", data, 0x14)
    first = 0x30 + root + lists * 12 + objects * 8
    data_start = first + params * 8
    data_size = struct.unpack_from("<I", data, 0x24)[0]
    target = None
    true_values = set()
    for at in range(first, data_start, 8):
        name, metadata = struct.unpack_from("<2I", data, at)
        if metadata >> 24:
            continue
        value = at + 4 * metadata
        if not data_start <= value <= data_start + data_size - 4:
            raise ValueError("Invalid AAMP Boolean pointer")
        word = struct.unpack_from("<I", data, value)[0]
        if name == FLAG_HASH:
            if target is not None or word != 0:
                raise ValueError("Expected one disabled durability flag")
            target = at
        if word == 1:
            true_values.add(value)
    if target is None or not true_values:
        raise ValueError("Expected a durability flag and an existing true value")
    true_pos = min(true_values)
    result = bytearray(data)
    struct.pack_into("<I", result, target + 4, (true_pos - target) // 4)
    return bytes(result), target + 4



def patch_actor(raw, actor):
    original, order, members = unpack(raw)
    if order != oead.Endianness.Little:
        raise ValueError(f"Expected a Switch pack for {actor}")
    name = f"Actor/GeneralParamList/{actor}.bgparamlist"
    payload = members[name]
    start = original.find(payload)
    if start < 0 or original.find(payload, start + 1) >= 0:
        raise ValueError(f"Ambiguous parameter location for {actor}")
    expected = oead.aamp.ParameterIO.from_binary(payload)
    general = expected.objects["General"].params
    if general[FLAG].v is not False:
        raise ValueError(f"Expected a stock durability flag for {actor}")
    general[FLAG] = oead.aamp.Parameter(True)
    modified, field = rebind_boolean(payload)
    patched = original[:start] + modified + original[start + len(payload):]
    compressed = bytes(oead.yaz0.compress(patched))
    checked, _, decoded = unpack(compressed)
    offset = start + field
    if (len(checked) != len(original) or checked[:offset] != original[:offset]
            or checked[offset + 4:] != original[offset + 4:]
            or oead.aamp.ParameterIO.from_binary(decoded[name]) != expected):
        raise ValueError(f"Unexpected changes in {actor}")
    return compressed


def build(root, wolf_link, goron_knuckle, folder):
    packs = root / "Actor" / "Pack"
    if not packs.is_dir():
        packs = root
    entries = {}
    for actor, digest in STOCK.items():
        if actor == "WolfLink" and not wolf_link:
            continue
        if actor == "Weapon_Goron_Knuckle" and not goron_knuckle:
            continue
        filename = actor + ".sbactorpack"
        path = packs / filename
        if path.stat().st_size > 1024 * 1024:
            raise ValueError(f"Unexpected file size for {filename}")
        raw = path.read_bytes()
        if hashlib.sha256(raw).hexdigest() != digest:
            raise ValueError(f"Expected an unmodified Switch 1.9.0 file for {filename}")
        entries[f"{folder}/romfs/Actor/Pack/{filename}"] = patch_actor(raw, actor)
    if len(entries) != 187 + int(wolf_link) + int(goron_knuckle):
        raise ValueError("Incomplete actor list")
    return entries
