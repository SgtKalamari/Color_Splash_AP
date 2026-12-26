import struct
import unittest

from . import ColorSplashTestBase
from .. import data
from ..client import found_locations
from ..memory import CF_OFFSET, CF_WORDS, GF_OFFSET, Game, NotReady

ALL = {"coinsanity": True, "paintsanity": True, "rescuesanity": True, "ability_lock": True}


class TestEverything(ColorSplashTestBase):
    options = ALL

    def test_start_is_possible_without_abilities(self) -> None:
        state = self.multiworld.get_all_state(False)
        for name in data.ABILITIES:
            state.remove(self.get_item_by_name(name))
        free = [loc.name for loc in self.multiworld.get_reachable_locations(state, self.player)]
        self.assertTrue(free)
        self.assertFalse([n for n in free if n not in data.VISITS and "Wizard" not in n])
        from BaseClasses import CollectionState
        start = self.multiworld.get_reachable_locations(CollectionState(self.multiworld), self.player)
        self.assertGreaterEqual(len([loc for loc in start if loc.progress_type.name != "EXCLUDED"]), 5)

    def test_castle_needs_abilities(self) -> None:
        self.collect_all_but(["Victory"])
        self.assertTrue(self.can_reach_location("Black Bowser"))
        self.remove(self.get_item_by_name("Cutout"))
        self.assertFalse(self.can_reach_location("Black Bowser"))

    def test_counts(self) -> None:
        self.assertEqual((len(data.COINS), len(data.SPOTS), len(data.TOADS), len(data.VISITS)), (774, 947, 63, 34))
        self.assertEqual(len(set(data.LOCATION_IDS.values())), len(data.LOCATION_IDS))
        self.assertEqual(len(set(data.ITEM_IDS.values())), len(data.ITEM_IDS))


class TestVanillaThings(ColorSplashTestBase):
    options = {"thingsanity": False}

    def test_things_stay(self) -> None:
        self.assertEqual(self.world.get_location("Cherry Lake - Fan").item.name, "Fan")


class TestVanillaThingsEverything(ColorSplashTestBase):
    options = {**ALL, "thingsanity": False, "extra_starting_paths": 0, "start_with_plunger": False}


class TestLockOnly(ColorSplashTestBase):
    options = {"ability_lock": True, "extra_starting_paths": 0, "start_with_plunger": False}


class FakeGame:
    def __init__(self) -> None:
        self.ram = bytearray(CF_OFFSET + 4 * CF_WORDS)

    def set(self, n: int) -> None:
        base = GF_OFFSET
        if n >= 20000:
            n, base = n - 20000, CF_OFFSET
        o = base + 4 * (n >> 5)
        struct.pack_into(">I", self.ram, o, struct.unpack_from(">I", self.ram, o)[0] | 1 << (n & 31))

    def block(self) -> bytes:
        return bytes(self.ram)

    def path_bits(self) -> int:
        return 0

    def saved(self, _: str) -> int:
        return 0


class TestDetection(ColorSplashTestBase):
    def names(self, game: FakeGame, *args: str) -> set[str]:
        back = {v: k for k, v in data.LOCATION_IDS.items()}
        return {back[i] for i in found_locations(game, *args)}

    def test_each_flag_reports_its_own_check(self) -> None:
        self.assertEqual(self.names(FakeGame()), set())
        for name, row in [*data.COINS.items(), *data.SPOTS.items()]:
            g = FakeGame()
            g.set(row[4])
            self.assertIn(name, self.names(g, row[1]))
            self.assertLessEqual(len(self.names(g, row[1]) - {name}), 0, name)

    def test_coins_need_the_right_level(self) -> None:
        name, row = next((n, r) for n, r in data.COINS.items() if r[1] == "R1")
        g = FakeGame()
        g.set(row[4])
        self.assertEqual(self.names(g, ""), set())
        self.assertNotIn(name, self.names(g, "G3"))

    def test_toads(self) -> None:
        for name, (squad, entry, _, _) in data.TOADS.items():
            for state in (1, 2):
                g = FakeGame()
                struct.pack_into(">I", g.ram, data.RESCUE_BASE + 16 * squad + 4 * (entry // 16), state << 2 * (entry % 16))
                self.assertEqual(self.names(g), {name})

    def test_stars(self) -> None:
        self.assertEqual(len(set(data.PATH_STARS)), len(data.PATHS))
        for (a, b), flag in zip(data.PATHS, data.PATH_STARS):
            g = FakeGame()
            g.set(flag)
            self.assertEqual(self.names(g), {data.path_location(a, b)})

    def test_visits(self) -> None:
        g = FakeGame()
        g.set(data.VISIT_FLAGS["G3"])
        self.assertEqual(self.names(g, "", "Fld_TN_RedArea"),
                         {"Green Energy Plant - First Visit", "Port Prisma - Town Square Visit"})


class FakeMemory:
    """Guest memory at host address 0x100000000 with only the parts that were set."""

    def __init__(self, parts: dict[int, bytes]) -> None:
        self.parts = parts

    def read(self, a: int, n: int) -> bytes:
        a -= 0x100000000
        for start, content in self.parts.items():
            if start <= a and a + n <= start + len(content):
                return content[a - start:a - start + n]
        raise NotReady("not mapped")


class TestMapName(unittest.TestCase):
    @staticmethod
    def game(parts: dict[int, bytes]) -> Game:
        g = Game.__new__(Game)
        g.mem, g.base = FakeMemory(parts), 0x100000000
        return g

    def test_sources(self) -> None:
        def ptr(v: int) -> bytes:
            return struct.pack(">I", v)

        def text(s: str) -> bytes:
            return s.encode().ljust(64, b"\0")

        chain = {0x100B5F40: ptr(0x20000000), 0x20000090: ptr(0x20001000), 0x2000133C: ptr(0xF4000000)}
        self.assertEqual(self.game({**chain, 0xF4000000: text("Fld_R1_RollGround")}).map_id(), "Fld_R1_RollGround")
        self.assertEqual(self.game({**chain, 0xF4000000: text("TN_RedArea")}).map_id(), "Fld_TN_RedArea")
        loader = {0x100B5EEC: ptr(0x21000000), 0x210000B0: ptr(0x22000000), 0x22007995: text("Fld_G3_LabRoom")}
        self.assertEqual(self.game({**chain, **loader}).map_id(), "Fld_G3_LabRoom")
        course = {0x100B5F54: ptr(0x23000000), 0x23000000: text("Fld_V2")}
        self.assertEqual(self.game(course).map_id(), "Fld_V2_")
        self.assertEqual(self.game({}).map_id(), "")
        self.assertEqual(self.game({}).map_names(), [""] * 4)
