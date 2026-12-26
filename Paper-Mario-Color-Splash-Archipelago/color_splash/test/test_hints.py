import unittest
from collections import namedtuple
from types import SimpleNamespace

from BaseClasses import CollectionState

from .. import cemu, data, hints
from . import ColorSplashTestBase

Info = namedtuple("Info", "item location player flags")


def decode(text: bytes) -> str:
    return text.replace(hints.PAGE, "\n\n".encode("utf-16-be")).replace(hints.YES_NO, "<?>".encode("utf-16-be")).decode("utf-16-be")


class Names:
    def lookup_in_slot(self, code: int, slot: int) -> str:
        return f"thing {code} of {slot}"


def context(**kwargs):
    values = dict(team=0, slot=1, stored_data={}, items_received=[], missing_locations={10, 11, 12, 13},
                  player_names={1: "Me", 2: "Zoë ★"}, item_names=Names(), location_names=Names(),
                  locations_info={10: Info(100, 10, 1, 1), 11: Info(101, 11, 2, 1), 12: Info(102, 12, 1, 0),
                                  14: Info(104, 14, 1, 1)})
    return SimpleNamespace(**{**values, **kwargs})


class TestHints(unittest.TestCase):
    def test_candidates(self) -> None:
        c = context()
        self.assertEqual(hints.candidates(c, [[2, 50, 105]], ()), {(1, 10): (100, 1), (2, 50): (105, 1)})
        self.assertEqual(hints.candidates(c, [[2, 50, 105]], {(1, 10)}), {(2, 50): (105, 1)})
        c.items_received = [Info(105, 50, 2, 1)]
        c.stored_data = {"_read_hints_0_1": [{"finding_player": 1, "location": 10}]}
        self.assertEqual(hints.candidates(c, [[2, 50, 105]], ()), {(1, 11): (101, 2)})
        self.assertEqual(hints.candidates(c, [[2, 50, 105]], {(1, 11)}), {})

    def test_remembered(self) -> None:
        """What Huey can repeat: hints for this player, then hints about this world, never something already found."""
        def hint(finder: int, loc: int, owner: int, found: bool = False) -> dict:
            return {"finding_player": finder, "receiving_player": owner, "location": loc, "item": 100 + loc, "found": found}
        c = context(checked_locations={13})
        self.assertEqual(hints.remembered(c), {})
        c.stored_data = {"_read_hints_0_1": [hint(1, 11, 2), hint(1, 10, 1, True), hint(1, 13, 1)]}
        self.assertEqual(hints.remembered(c), {(1, 11): (111, 2)})
        c.stored_data["_read_hints_0_1"] += [hint(2, 50, 1), hint(1, 10, 1)]
        self.assertEqual(hints.remembered(c), {(2, 50): (150, 1), (1, 10): (110, 1)})
        c.items_received = [Info(150, 50, 2, 1)]
        self.assertEqual(hints.remembered(c), {(1, 10): (110, 1)})

    def test_note(self) -> None:
        text = hints.note([("Zoe", False), (" sent you ", False), ("Path: Mossrock Theater - Lighthouse Island", True), ("!", False)])
        tag = lambda c: bytes.fromhex("000e000000030004") + c
        shown = decode(text.replace(tag(hints.ORANGE), b"").replace(tag(hints.GRAY), b""))
        self.assertLessEqual(len(shown.split("\n")), 2)
        self.assertTrue(all(len(line) <= 34 for line in shown.split("\n")))
        self.assertEqual(text.count(hints.ORANGE), 2)  # one colored run per line
        self.assertLess(len(text), 0x200)
        long = hints.note([("W" * 16, False), (" sent you ", False), ("X" * 80, True), ("!", False)])
        self.assertLess(len(decode(long.replace(tag(hints.ORANGE), b"").replace(tag(hints.GRAY), b""))), 70)

    def test_text(self) -> None:
        c = context()
        self.assertIn("Your thing 105 of 1 is hidden in\nZoë ?'s world, at this place:", decode(hints.describe(c, (2, 50), (105, 1))))
        self.assertIn("Zoë ?'s thing 101 of 2", decode(hints.describe(c, (1, 11), (101, 2))))
        self.assertLess(len(hints.question_of_two()), 0x200)
        self.assertLess(len(hints.answers(99950, 9999)), 0x200)
        self.assertEqual(hints.answers(50, 5000).count("\n".encode("utf-16-be")), 2)
        for price in (1, 50, 99950):
            text = hints.question(price)
            self.assertLess(len(text), 0x200)
            self.assertTrue(decode(text).endswith("Deal?<?>"))

    def test_longest(self) -> None:
        """Every name of this game fits into the buffer and into the lines of the window."""
        longest = max(data.LOCATION_IDS, key=len)
        c = context(item_names=SimpleNamespace(lookup_in_slot=lambda *_: max(data.ITEM_IDS, key=len)),
                    location_names=SimpleNamespace(lookup_in_slot=lambda *_: longest), player_names={2: "W" * 16})
        text = hints.describe(c, (2, 50), (105, 1))
        self.assertLess(len(text), 0x400)
        for page in decode(text).split("\n\n"):
            self.assertLessEqual(len(page.split("\n")), 3)
            self.assertLessEqual(max(map(len, page.split("\n"))), 34)

    def test_patch(self) -> None:
        def words(**options) -> list[int]:
            text = cemu.make_patch(options, 1)
            self.assertNotIn("$", text.split("[ColorSplash", 1)[1])
            found = [int(line.split()[1], 16) for line in text.splitlines() if line.startswith(".int")]
            return [found[0x90 // 4], found[0xC4 // 4], found[0xC8 // 4]]
        self.assertEqual(words(), [50, 5000, 0])  # a seed from an older version
        self.assertEqual(words(hint_price=7, progression_hint_price=0, roshambo_medallions=1), [7, 0, 1])
        self.assertEqual(words(hint_price=0, progression_hint_price=5000), [0, 0, 0])
        leave = lambda **o: int(next(l for l in cemu.make_patch(o, 1).splitlines() if l.startswith(".int"))[0] and
                                [l for l in cemu.make_patch(o, 1).splitlines() if l.startswith(".int")][0xD8 // 4].split()[1], 16)
        self.assertEqual((leave(), leave(leave_level_anytime=0), leave(leave_level_anytime=1)), (1, 0, 1))


class TestTracker(ColorSplashTestBase):
    options = {"ability_lock": True, "coinsanity": True, "rescuesanity": True}

    def test_slot_data(self) -> None:
        self.assertEqual(self.world.fill_slot_data()["elsewhere"], [])
        options = self.world.fill_slot_data()["options"]
        for name in ("ability_lock", "coinsanity", "paintsanity", "thingsanity", "rescuesanity", "skip_opening"):
            self.assertIn(name, options)

    def test_maybe(self) -> None:
        """The tracker's extra colour: with everything but abilities, checks are reachable only with its own item."""
        state = CollectionState(self.multiworld)
        for item in self.multiworld.itempool:
            if item.name not in data.ABILITIES:
                state.collect(item, True)
        spot = data.path_location("R1", "R2")
        self.assertFalse(state.can_reach_location(spot, self.player))
        state.collect(self.world.create_item(self.world.glitches_item_name), True)
        self.assertTrue(state.can_reach_location(spot, self.player))


class TestTrackerSpots(ColorSplashTestBase):
    options = {"ability_lock": True, "paintsanity": True}

    def test_paint(self) -> None:
        """Paint alone puts colorless spots in logic in the tracker, but not when a seed is generated."""
        spot = next(n for n, row in data.SPOTS.items() if row[1] == "R1")
        coins_need = data.path_location("R1", "R2")
        state = CollectionState(self.multiworld)
        state.collect(self.world.create_item("Paint"), True)
        self.assertFalse(state.can_reach_location(spot, self.player))
        self.multiworld.generation_is_fake = True
        self.world.set_rules()
        self.assertTrue(state.can_reach_location(spot, self.player))
        self.assertFalse(state.can_reach_location(coins_need, self.player))
        self.assertFalse(CollectionState(self.multiworld).can_reach_location(spot, self.player))


class TestPatchMatchesClient(unittest.TestCase):
    def test_magic(self) -> None:
        """The game patch and the client must be from the same version, or the client never finds the patch."""
        from ..memory import MAGIC
        words = [int(line.split()[1], 16) for line in cemu.make_patch({}, 1).splitlines() if line.startswith(".int")][:3]
        self.assertEqual(b"".join(w.to_bytes(4, "big") for w in words), MAGIC)

    def test_mailbox_fields(self) -> None:
        """The client's mailbox offsets and commands match the patch: the new fields sit after the old ones."""
        from ..memory import CMD
        self.assertEqual(CMD["slots"], 8)


class TestCardSlotsWanted(unittest.TestCase):
    def test_wanted(self) -> None:
        from ..client import ColorSplashContext
        slot = data.ITEM_IDS[data.CARD_SLOT]
        other = data.ITEM_IDS["Fan"]
        items = [Info(slot, 0, 1, 0), Info(other, 0, 1, 0), Info(slot, 0, 1, 0), Info(slot, 0, 1, 0)]
        ctx = SimpleNamespace(items_received=items, slot_options={"starting_card_slots": 2, "max_card_slots": 4})
        wanted = lambda n: ColorSplashContext.card_slots_wanted(ctx, n)
        self.assertEqual([wanted(n) for n in range(5)], [2, 3, 3, 4, 4])  # capped at the maximum
        ctx.slot_options = {"starting_card_slots": 3, "max_card_slots": 5}
        self.assertEqual(wanted(4), 5)  # never above the game's 5
        ctx.items_received = []
        self.assertEqual(wanted(0), 3)


class TestCardCaseChecks(unittest.TestCase):
    def test_bits(self) -> None:
        from ..client import found_locations
        from ..memory import CF_OFFSET, CF_WORDS
        words = {"flags": 0x5AC50000 | 1 | 4, "things": 1 << 30}
        game = SimpleNamespace(block=lambda: bytes(CF_OFFSET + 4 * CF_WORDS), path_bits=lambda: 0,
                               saved=lambda k: words[k])
        found = found_locations(game)
        self.assertEqual({n for n in data.CARD_CASES if data.LOCATION_IDS[n] in found},
                         {"Cherry Lake - Card Slot from a Shy Guy", "Dark Bloo Inn - Card Slot at Tea Time"})


class TestRoadsToClose(unittest.TestCase):
    def test_only_roads_without_their_item(self) -> None:
        from ..client import PATH_FLAGS, roads_to_close
        from ..memory import CF_OFFSET, CF_WORDS, GF_OFFSET
        block = bytearray(CF_OFFSET + 4 * CF_WORDS)
        def setflag(n):
            o = GF_OFFSET + 4 * (n >> 5)
            block[o:o + 4] = (int.from_bytes(block[o:o + 4], "big") | 1 << (n & 31)).to_bytes(4, "big")
        have, extra = "Path: Mossrock Theater - Tangerino Grill", "Path: Mossrock Theater - Lighthouse Island"
        setflag(PATH_FLAGS[have]); setflag(PATH_FLAGS[extra])
        received = [Info(data.ITEM_IDS[have], 0, 1, 0)]
        self.assertEqual(roads_to_close(bytes(block), received), [PATH_FLAGS[extra]])
        received.append(Info(data.ITEM_IDS[extra], 0, 1, 0))
        self.assertEqual(roads_to_close(bytes(block), received), [])


class TestNoMessageBars(unittest.TestCase):
    def test_no_notes_are_queued(self) -> None:
        """0.8.15: the in-game bar is off, so the client queues no messages for it."""
        from .. import client
        self.assertFalse(client.INGAME_BARS)
        ctx = type("C", (), {"notes": [], "notes_dropped": 0})()
        client.ColorSplashContext.add_note(ctx, [("You found ", False), ("Fan", True)])
        self.assertEqual(ctx.notes, [])


class TestCardCommand(unittest.TestCase):
    def test_fire_flower(self) -> None:
        from types import SimpleNamespace
        from ..client import ColorSplashCommands
        ctx = SimpleNamespace(extra=[])
        out = []
        cmd = SimpleNamespace(ctx=ctx, output=out.append)
        ColorSplashCommands._cmd_card(cmd, "Fire", "Flower")
        self.assertEqual(ctx.extra, [("give", "PNL_FIRE_FLOWER_100")])
        ColorSplashCommands._cmd_card(cmd, "nothing")
        self.assertIn("Fire Flower", out[-1])
