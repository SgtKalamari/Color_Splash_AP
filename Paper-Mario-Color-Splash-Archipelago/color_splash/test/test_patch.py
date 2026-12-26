import os
import unittest
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

from . import ColorSplashTestBase
from .. import cemu
from ..patch import SUFFIX, ColorSplashContainer, save_key

XML = """<?xml version="1.0" encoding="UTF-8"?>
<content><fullscreen>false</fullscreen><GraphicPack>
<Entry filename="graphicPacks/ColorSplashRandomizer_first-test/rules.txt"/>
<Entry filename="graphicPacks/downloadedGraphicPacks/Zelda/rules.txt"><Preset><category>A</category><preset>B</preset></Preset></Entry>
</GraphicPack><Graphic><api>1</api></Graphic></content>"""


class TestPatch(ColorSplashTestBase):
    options = {"cutscene_skip": "automatic", "skip_opening": False}

    def test_container_round_trip(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            self.world.generate_output(d)
            (name,) = os.listdir(d)
            self.assertTrue(name.endswith(SUFFIX))
            c = ColorSplashContainer(os.path.join(d, name))
            c.read()
            self.assertEqual(c.player_name, self.multiworld.player_name[1])
            self.assertEqual(c.info["options"]["cutscene_skip"], 2)
            self.assertEqual(c.info["options"]["skip_opening"], 0)

    def test_asm_values(self) -> None:
        text = cemu.make_patch({"cutscene_skip": 2, "skip_opening": 0}, save_key("s", 1))
        self.assertNotIn("$", text)
        words = [ln for ln in text.splitlines() if ln.startswith(".int")]
        self.assertEqual(words[0x2C // 4:0x38 // 4], [".int 0x00000002", ".int 0x00000000", ".int 0x00000001"])
        self.assertEqual(words[0x70 // 4], f".int 0x{save_key('s', 1):08x}")

    def test_cemu_settings(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            folder = Path(d)
            (folder / "settings.xml").write_text(XML)
            self.assertEqual(cemu.enable_pack(folder), ["ColorSplashRandomizer_first-test"])
            self.assertEqual(cemu.enable_pack(folder), [])
            root = ET.parse(folder / "settings.xml").getroot()
            e = {x.get("filename"): x for x in root.iter("Entry")}
            self.assertEqual(e["graphicPacks/ColorSplashRandomizer_first-test/rules.txt"].get("disabled"), "true")
            self.assertIsNone(e["graphicPacks/ColorSplashArchipelago/rules.txt"].get("disabled"))
            zelda = e["graphicPacks/downloadedGraphicPacks/Zelda/rules.txt"]
            self.assertEqual((zelda.get("disabled"), zelda.findtext("Preset/preset")), (None, "B"))
            self.assertEqual(root.findtext("Graphic/api"), "1")
            self.assertEqual((folder / "settings.xml.before_archipelago").read_text(), XML)

    def test_install_without_shuffle(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            old = Path(d) / "graphicPacks" / cemu.PACK / "content" / "old.lz"
            old.parent.mkdir(parents=True)
            old.write_text("x")
            cemu.install_pack(Path(d), {"cutscene_skip": 1}, 5, 'A "B"\n', "", "s")
            self.assertFalse(old.exists())
            self.assertIn("default = 1", (old.parents[1] / "rules.txt").read_text())

    def test_saves_are_swapped_and_never_lost(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            folder = Path(d)
            live = cemu.save_folder(folder)

            def play(text: str) -> None:
                (live / "80000001").mkdir(parents=True, exist_ok=True)
                (live / "80000001" / "data").write_text(text)

            def now() -> str | None:
                f = live / "80000001" / "data"
                return f.read_text() if f.exists() else None

            play("mine")
            self.assertEqual(cemu.switch_save(folder, "seed_a"), (False, folder / cemu.SAVES / "normal"))
            self.assertIsNone(now())
            play("a")
            self.assertEqual(cemu.switch_save(folder, "seed_a"), (True, None))
            self.assertFalse(cemu.switch_save(folder, "seed_b")[0])
            play("b")
            self.assertTrue(cemu.switch_save(folder, "seed_a")[0])
            self.assertEqual(now(), "a")
            self.assertTrue(cemu.switch_save(folder, cemu.NORMAL_SAVE)[0])
            self.assertEqual(now(), "mine")
            self.assertTrue(cemu.switch_save(folder, "seed_b")[0])
            self.assertEqual(now(), "b")
            # the player deletes the save by hand: the same seed starts over
            (live / "80000001" / "data").unlink()
            self.assertEqual(cemu.switch_save(folder, "seed_b"), (False, None))
            # a put-away save is never overwritten
            (folder / cemu.SAVES / "current.txt").write_text("normal")
            play("second")
            self.assertEqual(cemu.switch_save(folder, "seed_b")[1], folder / cemu.SAVES / "normal_2")
            self.assertEqual((folder / cemu.SAVES / "normal" / "80000001" / "data").read_text(), "mine")

    def test_custom_mlc_path(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            folder = Path(d)
            (folder / "settings.xml").write_text("<content><mlc_path></mlc_path></content>")
            self.assertTrue(cemu.save_folder(folder).is_relative_to(folder / "mlc01" / "usr"))
            (folder / "settings.xml").write_text(f"<content><mlc_path>{d}/other</mlc_path></content>")
            self.assertTrue(cemu.save_folder(folder).is_relative_to(folder / "other" / "usr"))


class TestStartTable(unittest.TestCase):
    def test_patch_has_the_start_levels_in_order(self) -> None:
        """The patch's table of start maps holds the same maps and entrances, in the order of data.START_LEVELS."""
        import pkgutil, re, struct
        from .. import data
        text = pkgutil.get_data(__package__.rsplit(".", 1)[0], "patch_template.asm").decode()
        words = [int(w, 16) for w in re.findall(r"^\.int (0x[0-9a-f]{8})$", text, re.M)]
        blob = b"".join(struct.pack(">I", w) for w in words)
        first = data.START_LEVELS["R1"][0].encode().ljust(0x20, b"\0")
        at = blob.index(first)
        for i, (level, (map_name, link)) in enumerate(data.START_LEVELS.items()):
            slot = blob[at + 0x40 * i:at + 0x40 * (i + 1)]
            self.assertEqual(slot, map_name.encode().ljust(0x20, b"\0") + link.encode().ljust(0x20, b"\0"), level)


class TestTempleRoads(unittest.TestCase):
    def test_patch_knows_the_road_of_each_temple(self) -> None:
        """The patch lets Mario walk to a temple only while the road it lies on is open: same roads as the logic."""
        import pkgutil, re, struct
        from .. import data
        from ..client import PATH_FLAGS
        text = pkgutil.get_data(__package__.rsplit(".", 1)[0], "patch_template.asm").decode()
        words = [int(w, 16) for w in re.findall(r"^\.int (0x[0-9a-f]{8})$", text, re.M)]
        blob = b"".join(struct.pack(">I", w) for w in words)
        want = b"".join(struct.pack(">H", PATH_FLAGS[data.path_item(a, b)]) for a, b in data.TEMPLE_ROADS)
        self.assertIn(want, blob)


class TestRoadFlags(unittest.TestCase):
    def test_hooks_use_the_first_road_flag(self) -> None:
        """ONGF and STAREVENT turn road flags into checks by subtracting the first road flag. From 0.6.0 to 0.8.4 the
        number was replaced by a text offset (7680), and no road was caught: Paint Stars opened them as in the game."""
        import pkgutil, re
        from .. import data
        text = pkgutil.get_data(__package__.rsplit(".", 1)[0], "patch_template.asm").decode()
        words = [int(w, 16) for w in re.findall(r"^\.int (0x[0-9a-f]{8})$", text, re.M)]
        first = data.WM_FLAG_BASE
        addi = 0x38A30000 | (-first & 0xFFFF)   # addi r5, r3, -first
        self.assertGreaterEqual(words.count(addi), 2)
        self.assertNotIn(0x38A30000 | (-7680 & 0xFFFF), words)


class TestNotifyWaitsForScene(unittest.TestCase):
    def test_bar_only_while_its_manager_is_set_up(self) -> None:
        """A message bar made between leaving the field and the fight's setup froze the game (0.8.x, Cherry Lake). NOTIFY
        reads the bar manager's set-up byte first (lbz r5, 0x5C4(r3)) and answers 2 while it is 0."""
        import pkgutil, re
        text = pkgutil.get_data(__package__.rsplit(".", 1)[0], "patch_template.asm").decode()
        words = [int(w, 16) for w in re.findall(r"^\.int (0x[0-9a-f]{8})$", text, re.M)]
        self.assertIn(0x88A305C4, words)

    def test_no_fast_forward_while_a_bar_shows(self) -> None:
        """Skip speed with a bar on screen froze the game when the scene started a fight (0.8.12, Shy Guy stack). The
        fast-forward asks the game's own 'any bar busy' (0x2609A14) first."""
        import pkgutil, re
        text = pkgutil.get_data(__package__.rsplit(".", 1)[0], "patch_template.asm").decode()
        words = [int(w, 16) for w in re.findall(r"^\.int (0x[0-9a-f]{8})$", text, re.M)]
        self.assertIn(0x618C9A14, words)   # ori r12, r12, 0x9A14 (the address of 0x2609A14)

    def test_our_bar_closes_when_a_scene_starts(self) -> None:
        """A scene that started with our bar up and went on into a fight froze the game (0.8.13, Shy Guy stack). The frame
        hook closes the bar with the manager's close-all (0x2609AB8) when a scene starts."""
        import pkgutil, re
        text = pkgutil.get_data(__package__.rsplit(".", 1)[0], "patch_template.asm").decode()
        words = [int(w, 16) for w in re.findall(r"^\.int (0x[0-9a-f]{8})$", text, re.M)]
        self.assertIn(0x618C9AB8, words)   # ori r12, r12, 0x9AB8


class TestNoSkipMaps(unittest.TestCase):
    def test_names_in_patch(self) -> None:
        """Scenes that must run at normal speed: Mossrock Theater's curtain call (the Bros fight hung after a fast
        scene) and the Teapot's first scene in Violet Passage. The names are in the patch's data."""
        import pkgutil, re, struct
        text = pkgutil.get_data(__package__.rsplit(".", 1)[0], "patch_template.asm").decode()
        blob = b"".join(struct.pack(">I", int(w, 16)) for w in re.findall(r"^\.int (0x[0-9a-f]{8})$", text, re.M))
        for name in (b"Fld_G4_CurtainCall\0", b"Fld_V1_GardenEntrance\0", b"Fld_B1_RollingLemon\0"):
            self.assertIn(name, blob)


class TestSkipModes(unittest.TestCase):
    def test_automatic_and_manual_reaches_the_patch(self) -> None:
        from ..cemu import make_patch
        from ..options import CutsceneSkip
        self.assertEqual(CutsceneSkip.from_any("automatic_and_manual").value, 3)
        box = make_patch({"cutscene_skip": 3}, 1).split("_CSR_Mailbox:")[1].split("\n")
        self.assertEqual(box[1 + 0x2C // 4], ".int 0x00000003")  # MB skipmode
