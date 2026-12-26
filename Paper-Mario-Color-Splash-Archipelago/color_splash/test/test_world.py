import unittest
from . import ColorSplashTestBase
from .. import data


class TestDefault(ColorSplashTestBase):
    def test_uncertain_checks_hold_filler(self) -> None:
        for name in data.UNCERTAIN:
            self.assertEqual(self.world.get_location(name).progress_type.name, "EXCLUDED")

    def test_bowser_needs_the_washing_machine(self) -> None:
        self.collect_all_but(["Victory"])
        self.assertTrue(self.can_reach_location("Black Bowser"))
        self.remove(self.get_item_by_name("Washing Machine"))
        self.assertFalse(self.can_reach_location("Black Bowser"))

    def test_flags(self) -> None:
        self.assertEqual(len(data.PATHS), 40)
        self.assertEqual(data.WM_FLAG_BASE + data.PATHS.index(("V4", "VB")), 5661)
        self.assertEqual(data.WM_FLAG_BASE + data.PATHS.index(("O2", "R3")), 5653)


class TestLinear(ColorSplashTestBase):
    options = {"extra_starting_paths": 0, "start_with_plunger": False}


class TestOpen(ColorSplashTestBase):
    options = {"extra_starting_paths": 10}


class TestFillerAndTraps(ColorSplashTestBase):
    options = {"joke_filler_percentage": 50, "trap_percentage": 30, "coinsanity": True}

    def test_pool(self) -> None:
        names = [i.name for i in self.multiworld.itempool]
        traps, jokes = sum(n in data.TRAPS for n in names), sum(n in data.JOKES for n in names)
        filler = traps + jokes + sum(n in data.FILLER for n in names)
        self.assertGreater(filler, 500)
        self.assertAlmostEqual(traps / filler, 0.3, delta=0.06)
        self.assertAlmostEqual(jokes / filler, 0.5, delta=0.06)
        self.assertTrue(all(i.trap for i in self.multiworld.itempool if i.name in data.TRAPS))


class TestNoTraps(ColorSplashTestBase):
    options = {"joke_filler_percentage": 0, "trap_percentage": 0}

    def test_pool(self) -> None:
        self.assertFalse(any(i.name in data.TRAPS or i.name in data.JOKES for i in self.multiworld.itempool))


class TestRandomStart(ColorSplashTestBase):
    options = {"random_start_location": True, "extra_starting_paths": 0, "skip_opening": False,
               "leave_level_anytime": False}

    def test_start(self) -> None:
        level = self.world.start_level
        self.assertIn(level, data.START_LEVELS)
        self.assertEqual(self.multiworld.get_region(data.LEVELS[level], self.player),
                         self.multiworld.get_origin_region(self.player) if hasattr(self.multiworld, "get_origin_region")
                         else self.world.get_region(self.world.origin_region_name))
        self.assertEqual(self.world.origin_region_name, data.LEVELS[level])
        opts = self.world.game_options()
        self.assertEqual(opts["start_level"], level)
        self.assertEqual((opts["skip_opening"], opts["leave_level_anytime"]), (1, 1))  # forced on
        # two roads open from the start, and the level itself is reachable with nothing
        self.assertGreaterEqual(len(self.world.start_paths), 2)
        self.assertTrue(self.multiworld.state.can_reach_region(data.LEVELS[level], self.player))

    def test_patch_gets_the_level(self) -> None:
        from ..cemu import make_patch
        opts = self.world.game_options()
        text = make_patch(opts, 0x1234)
        index = list(data.START_LEVELS).index(opts["start_level"]) + 1
        self.assertIn(f"0x{index:08x}", text)
        self.assertNotIn("$start", text)
        self.assertNotIn("$start", make_patch({}, 1))  # old seeds: Port Prisma

    def test_tracker_rebuild_keeps_the_start(self) -> None:
        from ..logic import rebuild
        opts = self.world.game_options()
        mw = rebuild(opts)
        self.assertEqual(mw.worlds[1].start_level, opts["start_level"])
        self.assertEqual(mw.worlds[1].origin_region_name, data.LEVELS[opts["start_level"]])


class TestCardSlots(ColorSplashTestBase):
    options = {"card_slot_shuffle": True, "starting_card_slots": 2, "max_card_slots": 5}

    def test_pool_and_checks(self) -> None:
        pool = [i for i in self.multiworld.itempool if i.player == self.player and i.name == data.CARD_SLOT]
        start = [i for i in self.multiworld.precollected_items[self.player] if i.name == data.CARD_SLOT]
        self.assertEqual(len(pool) + len(start), 3)
        self.assertTrue(all(i.useful and not i.advancement for i in pool))
        for name, level in data.CARD_CASES.items():
            loc = self.world.get_location(name)
            self.assertEqual(loc.parent_region.name, data.LEVELS[level])
            self.assertEqual(loc.progress_type.name, "EXCLUDED")
        opts = self.world.game_options()
        self.assertEqual((opts["card_slot_shuffle"], opts["starting_card_slots"], opts["max_card_slots"]), (1, 2, 5))
        from ..cemu import make_patch
        self.assertNotIn("$slots", make_patch(opts, 1))


class TestCardSlotsAtMax(ColorSplashTestBase):
    options = {"card_slot_shuffle": True, "starting_card_slots": 5, "max_card_slots": 3}

    def test_no_items(self) -> None:
        self.assertFalse([i for i in self.multiworld.itempool if i.name == data.CARD_SLOT])
        self.assertIn(data.CARD_CASES and next(iter(data.CARD_CASES)), [l.name for l in self.multiworld.get_locations(self.player)])


class TestNoCardSlots(ColorSplashTestBase):
    options = {"card_slot_shuffle": False}

    def test_vanilla(self) -> None:
        names = {l.name for l in self.multiworld.get_locations(self.player)}
        self.assertFalse(names & set(data.CARD_CASES))
        self.assertFalse([i for i in self.multiworld.itempool if i.name == data.CARD_SLOT])


class TestProvenAbilities(ColorSplashTestBase):
    options = {"ability_lock": True}

    def test_names_exist_and_rules_use_them(self) -> None:
        for name, abilities in data.PROVEN_ABILITIES.items():
            self.assertIn(name, data.LOCATION_IDS, name)
            self.assertTrue(set(abilities) <= set(data.ABILITIES))
        name = "Mossrock Theater - Paint Star to The Emerald Circus"
        loc = self.world.get_location(name)
        state = self.multiworld.get_all_state(False)
        for a in ("Hammer", "Paint", "Cutout"):
            state.remove(self.world.create_item(a))
        self.assertTrue(loc.can_reach(state))  # Jump is enough
        state.remove(self.world.create_item("Jump"))
        self.assertFalse(loc.can_reach(state))


class TestNoWizardsanity(ColorSplashTestBase):
    options = {"roshambo_medallions": True, "wizardsanity": False, "goal": ["roshambo_temples"]}

    def test_no_wizard_checks(self) -> None:
        names = {l.name for l in self.multiworld.get_locations(self.player)}
        self.assertFalse(names & set(data.WIZARDS))
        self.assertTrue({f"Wizard {i + 1} Defeated" for i in range(8)} <= names)  # the goal still counts them
        medals = [i for i in self.multiworld.itempool if i.name == data.MEDALLION and i.player == self.player]
        medals += [i for i in self.multiworld.precollected_items[self.player] if i.name == data.MEDALLION]
        self.assertEqual(len(medals), 8)
        self.assertEqual(self.world.game_options()["wizardsanity"], 0)


class TestNoWizardsanityFewChecks(ColorSplashTestBase):
    """Every optional check off: the medallions that do not fit are starting items."""
    options = {"roshambo_medallions": True, "wizardsanity": False, "thingsanity": False, "coinsanity": False,
               "paintsanity": False, "rescuesanity": False, "card_slot_shuffle": False, "ability_lock": False}

    def test_fits(self) -> None:
        mine = [i for i in self.multiworld.itempool if i.player == self.player]
        self.assertLessEqual(len(mine), len(self.multiworld.get_locations(self.player)))


class TestOutOfLogicReport(ColorSplashTestBase):
    options = {"ability_lock": True}

    def test_check_without_the_abilities_is_reported(self) -> None:
        from types import SimpleNamespace
        from ..client import ColorSplashContext
        opts = self.world.game_options()
        ctx = SimpleNamespace(slot_options=opts, planner=None, items_received=[])
        star = data.LOCATION_IDS["Mossrock Theater - Paint Star to The Emerald Circus"]
        out = ColorSplashContext.out_of_logic(ctx, {star}, 0)
        self.assertEqual(out, {star})  # nothing delivered: even Jump is missing
        jump = SimpleNamespace(item=data.ITEM_IDS["Jump"], location=0, player=1, flags=0)
        paths = [SimpleNamespace(item=data.ITEM_IDS[data.path_item(a, b)], location=0, player=1, flags=0) for a, b in data.PATHS]
        ctx.items_received = [jump, *paths]
        self.assertEqual(ColorSplashContext.out_of_logic(ctx, {star}, len(ctx.items_received)), set())


class TestKeyItemShuffle(ColorSplashTestBase):
    options = {"key_item_shuffle": True}

    def test_pool_rules_and_patch(self) -> None:
        pool = [i.name for i in self.multiworld.itempool if i.player == self.player]
        for name, (_, level, place) in data.KEY_ITEMS.items():
            self.assertEqual(pool.count(name), 1)
            self.assertTrue(self.world.create_item(name).advancement)
            self.assertEqual(self.world.get_location(place).parent_region.name,
                             data.LEVELS["Y3" if name == data.SPIKE else level])
        state = self.multiworld.get_all_state(False)
        for key in data.KEY_ITEMS:
            state.remove(self.world.create_item(key))
        # no key items: the pickups that need none are open, the rest of Cherry Lake waits
        self.assertFalse(self.world.get_location("Cherry Lake - Shoes").can_reach(state))
        self.assertFalse(self.world.get_location(data.star_location("Orange")).can_reach(state))
        others = [n for n, v in data.KEY_ITEMS.items() if v[1] == "R2" and n != "Toad's Shoes"]
        for key in others:
            state.collect(self.world.create_item(key), True)
        self.assertTrue(self.world.get_location("Cherry Lake - Shoes").can_reach(state))
        self.assertFalse(self.world.get_location("Cherry Lake - Pants").can_reach(state))
        opts = self.world.game_options()
        self.assertEqual(opts["key_item_shuffle"], 1)
        from ..cemu import make_patch
        self.assertIn("0x0000007f", make_patch(opts, 1).split("_CSR_Mailbox:")[1].split("\n")[1 + 0xEC // 4])
        old = dict(opts, sharp_spike=0)  # a 0.9.0 seed: six key items
        self.assertIn("0x0000003f", make_patch(old, 1).split("_CSR_Mailbox:")[1].split("\n")[1 + 0xEC // 4])
        from ..client import command_for
        self.assertEqual(command_for("Trunk Key"), ("give", "KEY_OB_TRUNK_KEY"))


class TestNoKeyItemShuffle(ColorSplashTestBase):
    def test_keys_stay(self) -> None:
        pool = {i.name for i in self.multiworld.itempool if i.player == self.player}
        self.assertFalse(pool & set(data.KEY_ITEMS))
        from ..cemu import make_patch
        self.assertIn("0x00000000", make_patch(self.world.game_options(), 1).split("_CSR_Mailbox:")[1].split("\n")[1 + 0xEC // 4])


class TestKeyItemShuffleWithLock(ColorSplashTestBase):
    options = {"key_item_shuffle": True, "ability_lock": True}

    def test_first_visit_needs_no_key_item(self) -> None:
        state = self.multiworld.get_all_state(False)
        for key in data.KEY_ITEMS:
            state.remove(self.world.create_item(key))
        self.assertTrue(self.world.get_location("Cherry Lake - First Visit").can_reach(state))


class TestSharpSpike(ColorSplashTestBase):
    def test_kiwano_waits_for_the_spike(self) -> None:
        spike = self.world.get_location(data.SPIKE_PLACE)
        self.assertEqual(spike.item.name, data.SPIKE)  # in its own place without Key Item Shuffle
        self.assertEqual(self.world.game_options()["sharp_spike"], 1)
        state = self.multiworld.get_all_state(False)
        state.remove(self.world.create_item(data.SPIKE))
        kiwano = [l for l in self.world.get_region(data.LEVELS["O2"]).locations
                  if l.address is not None and not l.name.endswith(" - First Visit")]
        self.assertTrue(kiwano)
        self.assertFalse(any(l.can_reach(state) for l in kiwano))
        state.collect(self.world.create_item(data.SPIKE), True)
        self.assertTrue(all(l.can_reach(state) for l in kiwano))
        self.assertTrue(self.world.create_item(data.SPIKE).advancement)


class TestOldSeedSpike(unittest.TestCase):
    def test_client_counts_the_games_spike(self) -> None:
        from types import SimpleNamespace
        from ..client import ColorSplashContext
        items = [SimpleNamespace(item=1)]
        ctx = SimpleNamespace(spike_in_game=True, slot_options={})
        self.assertIn(data.ITEM_IDS[data.SPIKE], ColorSplashContext.own_items(ctx, items))
        ctx.slot_options = {"sharp_spike": 1}
        self.assertEqual(ColorSplashContext.own_items(ctx, items), [1])


class TestStartingHP(ColorSplashTestBase):
    options = {"starting_hp": 51}

    def test_hp_in_patch(self) -> None:
        from ..cemu import make_patch
        opts = self.world.game_options()
        self.assertEqual(opts["starting_hp"], 51)
        mailbox = make_patch(opts, 1).split("_CSR_Mailbox:")[1].split("\n")
        self.assertEqual(mailbox[1 + 0xF4 // 4], ".int 0x00000033")
        old = {k: v for k, v in opts.items() if k != "starting_hp"}  # older seeds: the game's own HP
        self.assertEqual(make_patch(old, 1).split("_CSR_Mailbox:")[1].split("\n")[1 + 0xF4 // 4], ".int 0x00000000")

    def test_named_values(self) -> None:
        from ..options import StartingHP
        self.assertEqual([StartingHP.from_any(n).value for n in ("hard", "normal", "easy")], [50, 100, 150])
        self.assertEqual(StartingHP.default, 100)


class TestStarNeeds(ColorSplashTestBase):
    def test_mondo_woods_star_waits_for_yellow(self) -> None:
        for name, colours in data.STAR_NEEDS.items():
            state = self.multiworld.get_all_state(False)
            self.assertTrue(self.world.get_location(name).can_reach(state))
            for colour in colours:
                star = self.world.get_location(data.star_location(colour))
                rule, star.access_rule = star.access_rule, lambda s: False
                self.assertFalse(self.world.get_location(name).can_reach(self.multiworld.get_all_state(False)))
                star.access_rule = rule


class TestRescueSquads(ColorSplashTestBase):
    def test_formations_need_every_level_of_the_squad(self) -> None:
        """0.9.18: the Ruddy Road Paint Star to Indigo Underground waits for the three Violet Toads, and so on."""
        checks = {"Ruddy Road - Paint Star to Indigo Underground": "Violet", "Ruddy Road - Fire Extinguisher": "Violet",
                  "Sacred Forest - Paint Star to Cobalt Base": "Yellow", "Kiwano Temple - Paint Star to Toad Trainworks": "Blue",
                  "The Emerald Circus - Big Green Paint Star": "Red"}
        for name, squad in checks.items():
            loc = self.world.get_location(name)
            self.assertTrue(loc.can_reach(self.multiworld.get_all_state(False)), name)
            for level in data.SQUAD_NEED[squad]:
                if level == data.LOCATION_LEVEL[name]:
                    continue
                region = self.multiworld.get_region(data.LEVELS[level], self.player)
                saved = [(e, e.access_rule) for e in region.entrances]
                for e, _ in saved:
                    e.access_rule = lambda s: False
                state = self.multiworld.get_all_state(False)
                self.assertFalse(loc.can_reach(state), f"{name} without {level}")
                for e, r in saved:
                    e.access_rule = r
