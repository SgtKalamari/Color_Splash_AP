import unittest

from BaseClasses import CollectionState

from .. import data
from ..client import command_for, goal_progress
from ..logic import Planner
from ..options import Goal
from . import ColorSplashTestBase


class TestMedallions(ColorSplashTestBase):
    options = {"goal": ["roshambo_temples"], "roshambo_medallions": False, "wizard_always_present": False,
               "extra_starting_paths": 0}

    def test_forced(self) -> None:
        """The goal turns on what it needs."""
        self.assertEqual(sum(i.name == data.MEDALLION for i in self.multiworld.itempool), 8)
        self.assertEqual(self.world.game_options()["roshambo_medallions"], 1)
        self.assertEqual(self.world.game_options()["wizard_always_present"], 1)

    def test_temples(self) -> None:
        self.assertBeatable(False)
        for i, (a, b) in enumerate(data.TEMPLE_ROADS):
            name = data.wizard_location(i + 1)
            state = CollectionState(self.multiworld)
            for item in self.multiworld.itempool:
                if item.name not in (data.MEDALLION, data.path_item(a, b)):
                    state.collect(item, True)
            medal, road = self.world.create_item(data.MEDALLION), self.world.create_item(data.path_item(a, b))
            state.collect(road, True)
            for _ in range(i):
                state.collect(medal, True)
            self.assertFalse(state.can_reach_location(name, self.player))
            state.collect(medal, True)
            self.assertTrue(state.can_reach_location(name, self.player))
            state.remove(road)
            self.assertFalse(state.can_reach_location(name, self.player))


class TestStars(ColorSplashTestBase):
    options = {"goal": ["big_paint_stars"], "big_paint_stars_needed": 2, "roshambo_medallions": False}

    def test_stars(self) -> None:
        self.assertFalse(any(loc.name in data.WIZARDS for loc in self.multiworld.get_locations()))
        state = CollectionState(self.multiworld)
        done = self.multiworld.completion_condition[self.player]
        self.assertFalse(done(state))
        for item in self.multiworld.itempool:
            state.collect(item, True)
        state.sweep_for_advancements()
        self.assertEqual(state.count("Big Paint Star", self.player), 6)
        self.assertTrue(done(state))


class TestShortGame(ColorSplashTestBase):
    """Three Big Paint Stars open the castle, and Black Bowser ends the game."""
    options = {"goal": ["big_paint_stars", "black_bowser"], "big_paint_stars_needed": 3, "roshambo_medallions": False}

    def test_castle(self) -> None:
        self.assertBeatable(False)
        washer = self.world.create_item(data.THINGS["WASHER"][1])
        state = CollectionState(self.multiworld)
        events = [loc.item for loc in self.multiworld.get_locations() if loc.item and loc.item.name == "Big Paint Star"]
        state.collect(washer, True)
        for event in events[:2]:
            state.collect(event, True)
        self.assertFalse(state.can_reach_region("Black Bowser's Castle", self.player))
        state.collect(events[2], True)
        self.assertTrue(state.can_reach_region("Black Bowser's Castle", self.player))
        state.sweep_for_advancements()
        self.assertTrue(self.multiworld.completion_condition[self.player](state))
        state.remove(washer)
        self.assertFalse(state.can_reach_region("Black Bowser's Castle", self.player))


class TestGoalOption(unittest.TestCase):
    def test_spellings(self) -> None:
        for given, wanted in ((["black_bowser", "big_paint_stars"], {"black_bowser", "big_paint_stars"}),
                              ({"black_bowser": 50, "big_paint_stars": 50, "roshambo_temples": 0}, {"black_bowser", "big_paint_stars"}),
                              ({"black_bowser": 50, "stars_and_temples": 0}, {"black_bowser"}),
                              ({"stars_and_temples": 50}, {"big_paint_stars", "roshambo_temples"}),
                              ("roshambo_temples", {"roshambo_temples"}), ([], {"black_bowser"}), ({"black_bowser": 0}, {"black_bowser"})):
            self.assertEqual(Goal.from_any(given).value, wanted)

    def test_castle_place(self) -> None:
        for map_id, fine in (("Fld_R1_RollGround", True), ("Fld_TN_PortArea", True), ("Fld_TN_RedArea", False), ("", False), ("Fld_TN_", False),
                             ("Fld_TN_RedAreaMR_R", False), ("Fld_TN_BlueAreaMR_Y", False), ("Fld_GB_CircusTent", False),
                             ("Fld_KP_RainbowRoad", False), ("Wld_WorldMap", False), ("Fld_G3_LabRoom", True)):
            self.assertEqual(data.castle_can_open(map_id), fine, map_id)


class TestBothGoals(ColorSplashTestBase):
    options = {"goal": ["big_paint_stars", "roshambo_temples", "black_bowser"], "big_paint_stars_needed": 1, "ability_lock": True, "coinsanity": True,
               "paintsanity": True, "rescuesanity": True}


class FakeFlags:
    def __init__(self, *flags: int) -> None:
        self.flags = flags

    def flag(self, n: int) -> bool:
        return n in self.flags


class TestClient(unittest.TestCase):
    def test_goal_progress(self) -> None:
        self.assertFalse(goal_progress(FakeFlags(7, 8), {})[1])
        self.assertTrue(goal_progress(FakeFlags(data.GOAL_FLAG), {})[1])
        stars = {"goal": 1, "big_paint_stars_needed": 2}
        self.assertEqual(goal_progress(FakeFlags(7), stars), ("1 of 2 Big Paint Stars.", False))
        self.assertTrue(goal_progress(FakeFlags(7, 12), stars)[1])
        self.assertFalse(goal_progress(FakeFlags(data.GOAL_FLAG), stars)[1])
        self.assertFalse(goal_progress(FakeFlags(*data.WIZARD_BEATEN[:7]), {"goal": 2})[1])
        self.assertTrue(goal_progress(FakeFlags(*data.WIZARD_BEATEN), {"goal": 2})[1])
        self.assertFalse(goal_progress(FakeFlags(*data.WIZARD_BEATEN), {"goal": 3, "big_paint_stars_needed": 1})[1])
        self.assertTrue(goal_progress(FakeFlags(*data.WIZARD_BEATEN, 9), {"goal": 3, "big_paint_stars_needed": 1})[1])

        both = {"goal": ["big_paint_stars", "black_bowser"], "big_paint_stars_needed": 3}
        self.assertFalse(goal_progress(FakeFlags(7, 8, 9), both)[1])
        self.assertFalse(goal_progress(FakeFlags(7, 8, data.GOAL_FLAG), both)[1])
        self.assertTrue(goal_progress(FakeFlags(7, 8, 9, data.GOAL_FLAG), both)[1])

    def test_medallion_command(self) -> None:
        self.assertEqual(command_for(data.MEDALLION), ("medallion", 0))


class TestPlanner(unittest.TestCase):
    """Slot 1. Location 1 is in Ruddy Road and can be reached at once. The other two near ones wait for the Violet
    Rescue Squad (0.9.18), so the roads to Daffodil Peak, Sunglow Ridge and Bloo Bay Beach are always received."""

    SQUAD_ROADS = [data.path_item("Y1", "R1"), data.path_item("Y1", "Y2"), data.path_item("B2", "Y2")]

    @classmethod
    def setUpClass(cls) -> None:
        cls.planner = Planner({"thingsanity": 1, "goal": 0})

    def best(self, places: dict, received=(), hinted=()):
        locations = data.LOCATION_IDS
        items = {(1, locations[k]) if isinstance(k, str) else k: data.ITEM_IDS[v] for k, v in places.items()}
        missing = set(locations[n] for n in data.LOCATION_LEVEL)
        place = self.planner.best(1, [data.ITEM_IDS[n] for n in [*self.SQUAD_ROADS, *received]], missing, items,
                                  [(1, locations[k]) if isinstance(k, str) else k for k in hinted])
        return data.ITEM_IDS_BACK[items[place]] if place else None

    def setUp(self) -> None:
        data.ITEM_IDS_BACK = {v: k for k, v in data.ITEM_IDS.items()}
        self.near = data.path_location("R1", "R2"), data.path_location("R1", "B1"), data.thing_location("EXTINGUISHER")
        self.far = data.thing_location("BONE")

    def test_opens_something(self) -> None:
        cherry = data.path_item("R1", "R2")
        self.assertEqual(self.best({self.near[0]: "Bone", self.near[1]: cherry, self.near[2]: "Turnip"}), cherry)

    def test_reachable_first(self) -> None:
        """An item that would open more, but cannot be reached yet, is not a good hint."""
        cherry = data.path_item("R1", "R2")
        self.assertEqual(self.best({self.near[0]: cherry, self.far: data.path_item("TN", "B1")}), cherry)

    def test_needs_two(self) -> None:
        """Fire Extinguisher and the road to the tower only help together. The Turnip does not."""
        pair = "Fire Extinguisher", data.path_item("R2", "RB")
        got = self.best({self.near[0]: "Turnip", self.near[1]: pair[0], self.near[2]: pair[1]},
                        [data.path_item("R1", "R2"), "Fan"])
        self.assertIn(got, pair)

    def test_already_hinted(self) -> None:
        cherry, tower = data.path_item("R1", "R2"), data.path_item("R2", "RB")
        places = {self.near[0]: cherry, self.near[1]: tower}
        self.assertEqual(self.best(places), cherry)
        self.assertEqual(self.best(places, hinted=[self.near[0]]), tower)

    def test_other_worlds(self) -> None:
        cherry = data.path_item("R1", "R2")
        self.assertEqual(self.best({(2, 5): cherry, self.far: "Turnip"}), cherry)
        self.assertEqual(self.best({}), None)

    def test_nothing_helps(self) -> None:
        self.assertEqual(self.best({self.near[0]: "Turnip"}), "Turnip")
