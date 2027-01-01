"""Everything that touches the Cemu installation: finding it, installing the pack, starting the game."""
import os
import pkgutil
import re
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

PACK = "ColorSplashArchipelago"
SAVES = "ColorSplashSaves_EU"  # the store of the 0.9.32 and older versions, ColorSplashSaves, is left alone
NORMAL_SAVE = "normal"
OTHER_PACKS = re.compile(r"graphicPacks[/\\](ColorSplashRandomizer_[^/\\]+|ColorSplash_QoL_Archipelago)[/\\]rules\.txt$", re.I)
SHUFFLES = {"shuffle_pickups": "pickups", "shuffle_block_cards": "blocks",
            "shuffle_paint_spot_cards": "whitespots", "shuffle_reward_cards": "rewards"}
RULES = """[Definition]
titleIds = 000500001F600B00
name = Archipelago
path = "Paper Mario: Color Splash/Mods/Archipelago"
description = Installed by the Archipelago client for {who}. Saves that were not started with this seed are not changed.
default = 1
version = 7
"""


def user_folder(exe: str) -> Path:
    """Where this Cemu keeps settings.xml and graphicPacks. Same rules as Cemu itself."""
    home = Path(exe).parent
    if (home / "portable").is_dir():
        return home / "portable"
    if (home / "settings.xml").exists():
        return home
    return Path(os.environ.get("APPDATA", home)) / "Cemu"


def memory_hint(folder: Path) -> int | None:
    """Cemu logs where it put the game's memory, which saves searching for it."""
    try:
        with open(folder / "log.txt", encoding="utf-8", errors="replace") as f:
            m = re.search(r"Init Wii U memory space \(base: 0x([0-9a-fA-F]+)\)", f.read(4096))
    except OSError:
        return None
    return int(m[1], 16) if m else None


def make_patch(options: dict[str, Any], key: int) -> str:
    text = pkgutil.get_data(__package__, "patch_template.asm").decode()
    values = {"$skipmode": int(options.get("cutscene_skip", 1)), "$newgame": int(bool(options.get("skip_opening", 1))),
              "$apmode": 1, "$seed": key,
              "$ablock": 15 if options.get("ability_lock") else 0,
              "$hintprice": int(options.get("hint_price", 50))}  # older seeds do not have the newer options
    values["$progprice"] = int(options.get("progression_hint_price", 5000)) if values["$hintprice"] else 0
    values["$medals"] = int(bool(options.get("roshambo_medallions")))
    values["$leave"] = int(bool(options.get("leave_level_anytime", 1)))  # seeds from before it existed get it too
    values["$slots"] = int(bool(options.get("card_slot_shuffle", 0)))
    values["$hp"] = int(options.get("starting_hp", 0))  # 0: the game's own (seeds before 0.9.2)
    # bit i: the patch's key item i is shuffled (0.9.0 seeds have six, the Sharp Spike joined in 0.9.1)
    values["$keys"] = (0x3F | (0x40 if options.get("sharp_spike") else 0)) if options.get("key_item_shuffle") else 0
    from .data import START_LEVELS
    start = options.get("start_level", "TN")
    values["$start"] = list(START_LEVELS).index(start) + 1 if start in START_LEVELS else 0
    for name, value in values.items():
        text = text.replace(name, f"0x{value:08x}")
    return text


def install_pack(folder: Path, options: dict[str, Any], key: int, who: str, wua: str, seed: str) -> list[str]:
    """Write the pack for this seed, replacing the one from the previous seed. Returns spoiler lines."""
    files: dict[str, bytes] = {}
    spoiler: list[str] = []
    wanted = [c for o, c in SHUFFLES.items() if options.get(o)]
    if wanted:
        from .shuffle import build
        files, spoiler = build(wua, seed, wanted)
    pack = folder / "graphicPacks" / PACK
    if pack.exists():
        shutil.rmtree(pack)
    for name, data in files.items():
        target = pack / "content" / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    pack.mkdir(parents=True, exist_ok=True)
    (pack / "patch_ColorSplash.asm").write_text(make_patch(options, key), "utf-8", newline="\n")
    (pack / "rules.txt").write_text(RULES.format(who=re.sub(r"[^\w .-]", "_", who)), "utf-8", newline="\n")
    return spoiler


def enable_pack(folder: Path) -> list[str]:
    """Turn our pack on and older Color Splash randomizer packs off, since they patch the same code.
    Cemu must be closed, because it rewrites settings.xml on exit. Returns the packs turned off."""
    path = folder / "settings.xml"
    if not path.exists():
        return []  # first start: the pack is on by default
    tree = ET.parse(path)
    root = tree.getroot()
    section = root.find("GraphicPack")
    if section is None:
        section = ET.SubElement(root, "GraphicPack")
    changed, off, found = False, [], False
    for entry in section.findall("Entry"):
        name = entry.get("filename", "")
        if name.replace("\\", "/") == f"graphicPacks/{PACK}/rules.txt":
            found = True
            if entry.attrib.pop("disabled", None) is not None:
                changed = True
        elif OTHER_PACKS.search(name) and entry.get("disabled") != "true":
            entry.set("disabled", "true")
            off.append(OTHER_PACKS.search(name)[1])
            changed = True
    if not found:
        ET.SubElement(section, "Entry", filename=f"graphicPacks/{PACK}/rules.txt")
        changed = True
    # Cemu only writes where the game crashed into log.txt when crash dumps are on (Debug > Crash dump: Lite = 1)
    debug = root.find("Debug")
    if debug is None:
        debug = ET.SubElement(root, "Debug")
    dump = debug.find("CrashDumpWindows")
    if dump is None:
        dump = ET.SubElement(debug, "CrashDumpWindows")
    if (dump.text or "0").strip() == "0":
        dump.text = "1"
        changed = True
    if changed:
        backup = path.with_name("settings.xml.before_archipelago")
        if not backup.exists():  # keep the original, not a copy we already changed
            shutil.copyfile(path, backup)
        temp = path.with_name("settings.xml.new")
        tree.write(temp, encoding="UTF-8", xml_declaration=True)
        os.replace(temp, path)
    return off


TITLE = "1f600b00"  # low half of the title ID of the EU (PAL) version, the one this randomizer is made for


def game_title(wua: str) -> str | None:
    """The low half of the title ID of the game in the .wua (from its code/app.xml), or None when it can't be read."""
    from .shuffle import ZArchive
    try:
        z = ZArchive(wua)
        try:
            app = next((p for p in z.files if p.endswith("code/app.xml")), None)
            m = re.search(rb"<title_id[^>]*>([0-9A-Fa-f]{16})<", z.read(app)) if app else None
        finally:
            z.close()
    except (OSError, ValueError, KeyError):
        return None
    return m[1].decode().lower()[8:] if m else None


def save_folder(folder: Path) -> Path:
    """Where Cemu keeps this game's one and only save."""
    mlc = folder / "mlc01"
    try:
        custom = (ET.parse(folder / "settings.xml").getroot().findtext("mlc_path") or "").strip()
        if custom:
            mlc = Path(custom)
    except (OSError, ET.ParseError):
        pass
    return mlc / "usr" / "save" / "00050000" / TITLE / "user"


def _has_files(path: Path) -> bool:
    return path.is_dir() and any(p.is_file() for p in path.rglob("*"))


def switch_save(folder: Path, want: str) -> tuple[bool, Path | None]:
    """The game has a single save, so keep one per seed and swap them. Nothing is ever deleted or overwritten.
    Cemu must be closed. Returns whether `want` has a save now, and where another save was put away."""
    live, store = save_folder(folder), folder / SAVES
    note = store / "current.txt"
    owner = note.read_text("utf-8").strip() if note.exists() else NORMAL_SAVE
    put_away = None
    if owner != want and _has_files(live):
        put_away, n = store / owner, 2
        while put_away.exists():
            put_away, n = store / f"{owner}_{n}", n + 1
        store.mkdir(parents=True, exist_ok=True)
        shutil.move(live, put_away)
    if owner != want or not note.exists():
        store.mkdir(parents=True, exist_ok=True)
        note.write_text(want, "utf-8")
    kept = store / want
    if not _has_files(live) and _has_files(kept):
        if live.exists():
            shutil.rmtree(live)  # only empty folders
        live.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(kept, live)
    return _has_files(live), put_away


def start_game(exe: str, game: str) -> None:
    flags = 0x00000008 | 0x00000200 if sys.platform == "win32" else 0  # detached, own process group
    subprocess.Popen([exe, "-g", game], cwd=os.path.dirname(exe), creationflags=flags,
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
