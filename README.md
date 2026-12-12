---
lang: en-GB
---

# BotW Mods for Switch 1.9.0

Generate three mods locally for Breath of the Wild, title ID `01007EF00011E000`. The resolution presets target executable build `CD57B23FA4BBAD65803D9788C01821EE`.

| Command | Result | Requirements |
| --- | --- | --- |
| `durability` | Infinite durability for 187 stock equipment packs | Unmodified Switch 1.9.0 actor packs |
| `native` | 2560 × 1440 base render and output | Docked mode, 6 GB emulator memory layout |
| `split` | 1920 × 1080 base render and 2560 × 1440 output | Docked mode, 6 GB emulator memory layout |

Enable **one resolution preset at a time**. Both write the same 16 locations. The base render width differs at `0x012660C8`. Dynamic resolution can still lower the internal resolution. Durability can accompany either preset. Check for conflicts with mods that replace the same actor packs or modify the same executable locations.

## Generate

Use Python 3.10 x64 on Windows, the tested environment. Run these commands in the source directory.

```powershell
python -m pip install -r requirements.txt
python mods.py durability --input ".\romfs\Actor\Pack"
python mods.py native
python mods.py split
```

Replace the example path with your own extracted, updated RomFS or its Actor/Pack directory. The generator verifies the compressed stock files against the 1.9.0 SHA-256 list before editing. Modified, recompressed, missing or different-version inputs can fail this check. It reads the original packs and writes separate ZIPs in `output`. Use `--out DIRECTORY` for another destination and `--replace` to replace an existing output after verification.

Durability targets 25 bows, 41 two-handed swords, 33 shields, 38 spears and 50 swords. Add `--wolf-link` and/or `--goron-knuckle` to opt into the two additional actors. Both flags together reproduce the earlier 189-pack selection. Only the Boolean reference for `General.IsLifeInfinite` changes. The original life values are preserved.

## Install and remove

- **Emulator** — Open the game's mod directory and extract each selected ZIP there. The resulting layout should be `<mod name>/romfs/Actor/Pack` or `<mod name>/exefs/1.9.0.pchtxt`. Enable the selected mods, then restart the game. Remove the old durability folder before switching actor selections so optional files cannot linger.
- **Atmosphère, durability only** — Append `--atmosphere` to the durability command. The ZIP contains `atmosphere/contents/01007EF00011E000/romfs/Actor/Pack`. Back up existing overrides before merging at the SD card root. Keep the installed ZIP or its file list before rebuilding with `--replace`. When switching actor selections or uninstalling, use the previous list to remove only files still belonging to that installation and restore any overrides you backed up. Then extract the new ZIP if upgrading. Extracting a smaller selection over a larger one leaves omitted actors active.
- Disable emulator mods in the game's properties or remove their individual folders. No custom emulator build is required.

## Verification and Windows packaging

```powershell
python -m unittest -v
python -m pip install pyinstaller==6.22.3
python -m PyInstaller --onefile --name BotW-Mods mods.py
.\dist\BotW-Mods.exe --help
```

Use the executable in place of `python mods.py` with the same arguments. Set the environment variable `BOTW_PACKS` to a stock pack directory to include all four durability combinations in the tests.

The generated resolution writes match the previously gameplay-tested patches. The generated actor files match the individually checked 1.9.0 edits. Gameplay durability, optional actor behaviour and console installation still await testing. For an in-game check, compare identical equipment with and without the mod from the same save, including a near-breaking item, a bow and a shield.

## Credits and distribution

- [pablo67340's 1.6.0 mod](https://github.com/pablo67340/BoTW-Durability-Mod) informed the target selection. The generator uses local stock files and the [oead library](https://github.com/zeldamods/oead).
- Fl4sh_#9174's resolution patches informed the patch locations. The generator encodes new move instructions for the two presets. The [MacNativeGames port notes](https://github.com/ly05010419/MacNativeGames/blob/main/docs/botw-v1.9.0-port.md) informed the memory settings.
- Keep game files, generated archives, executables and private configuration local. The durability output contains complete game-derived actor packs. Redistribution permission for the original third-party patches remains unconfirmed. Review dependency licences and corresponding source obligations before distributing any bundled executable.
