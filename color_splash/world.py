import os
from collections.abc import Collection
from typing import Any, ClassVar

from BaseClasses import CollectionState, Item, ItemClassification, Location, LocationProgressType, Region, Tutorial
from worlds.AutoWorld import WebWorld, World
from worlds.generic.Rules import add_rule as combine_rule

import settings

from . import data
from .options import ColorSplashOptions, option_groups
from .patch import SUFFIX, ColorSplashContainer


# What options that did not exist yet mean for a seed from an older version.
OLD_SEEDS = {"goal": 0, "roshambo_medallions": 0, "card_slot_shuffle": 0, "wizardsanity": 1, "key_item_shuffle": 0,
             "first_visit_checks": 1}


class ColorSplashItem(Item):
    game = "Paper Mario Color Splash"


class ColorSplashLocation(Location):
    game = "Paper Mario Color Splash"


class ColorSplashSettings(settings.Group):
    class CemuPath(settings.UserFilePath):
        """Location of Cemu.exe."""
        is_exe = True
        description = "Cemu.exe"

    class GameFile(settings.UserFilePath):
        """Your own EU (PAL) copy of Paper Mario: Color Splash as a .wua file. It is only read, never changed."""
        description = "Paper Mario: Color Splash (EU) .wua file"

    class AutoStart(settings.Bool):
        """Start the game in Cemu when a patch file is opened."""

    class SeparateSaves(settings.Bool):
        """The game has only one save. Keep one per seed and swap them when a patch file is opened."""

    cemu_path: CemuPath = CemuPath("Cemu.exe")
    game_file: GameFile = GameFile("PAPER MARIO Color Splash (EU).wua")
    auto_start: AutoStart | bool = True
    separate_saves: SeparateSaves | bool = True


class ColorSplashWeb(WebWorld):
    option_groups = option_groups
    theme = "partyTime"
    tutorials = [Tutorial("Setup Guide", "How to set up Paper Mario: Color Splash for Archipelago.",
                          "English", "setup_en.md", "setup/en", ["Color Splash Randomizer contributors"])]


class ColorSplashWorld(World):
    """Paper Mario: Color Splash is a Wii U adventure where Mario repaints Prism Island,
    recovers its Paint Stars and squeezes real-world Things into cards."""

    game = "Paper Mario Color Splash"
    web = ColorSplashWeb()
    options_dataclass = ColorSplashOptions
    options: ColorSplashOptions
    settings_key = "color_splash_options"
    settings: ClassVar[ColorSplashSettings]
    origin_region_name = "Port Prisma"
    item_name_to_id: ClassVar[dict[str, int]] = data.ITEM_IDS
    location_name_to_id: ClassVar[dict[str, int]] = data.LOCATION_IDS
    item_name_groups = {
        "Paths": {data.path_item(a, b) for a, b in data.PATHS},
        "Things": {v[1] for v in data.THINGS.values()},
        "Key Items": set(data.KEY_ITEMS),
        "Abilities": set(data.ABILITIES),
    }
    location_name_groups = {
        **{name: {loc for loc, lvl in data.LOCATION_LEVEL.items() if lvl == key} for key, name in data.LEVELS.items()
           if key in data.LOCATION_LEVEL.values()},
        "Coins": set(data.COINS), "Colorless Spots": set(data.SPOTS), "Rescue Squads": set(data.TOADS),
        "First Visits": set(data.VISITS), "Rock Paper Wizards": set(data.WIZARDS),
    }

    # Universal Tracker: the slot data holds every option that matters for logic, so it needs no YAML.
    ut_can_gen_without_yaml = True
    # Which check needs which ability is not known, so logic asks for all of them. The tracker shows the checks that
    # only miss abilities in its "glitched" colour: worth a try, but not guaranteed.
    glitches_item_name = "Maybe Without Abilities"

    @staticmethod
    def interpret_slot_data(slot_data: dict[str, Any]) -> dict[str, Any]:
        return slot_data

    def generate_early(self) -> None:
        self.start_paths: list[str] = []
        self.start_level = "TN"
        self.spike_item = True  # from 0.9.1 the Sharp Spike is an item, so that Kiwano Temple waits for it
        real = getattr(self.multiworld, "re_gen_passthrough", {}).get(self.game)
        if real:
            self.spike_item = bool(real["options"].get("sharp_spike", 0))
            for name, value in {**OLD_SEEDS, **real["options"]}.items():
                if name == "goal":
                    value = data.goals(value)
                if hasattr(self.options, name):
                    getattr(self.options, name).value = value
            self.set_start(real["options"].get("start_level", "TN"))
            return  # the server tells the tracker about starting items
        if self.options.random_start_location:
            self.options.skip_opening.value = 1  # the patch starts the game somewhere else only after a skipped opening
            self.options.leave_level_anytime.value = 1  # the way out of the first level
            self.set_start(self.random.choice(sorted(data.START_LEVELS)))
        if "roshambo_temples" in self.options.goal:
            self.options.roshambo_medallions.value = 1
        if self.options.roshambo_medallions:
            self.options.wizard_always_present.value = 1
        names = sorted(self.item_name_groups["Paths"])
        already = {i.name for i in self.multiworld.precollected_items[self.player]}
        names = [n for n in names if n not in already]
        count = self.options.extra_starting_paths.value
        lock, visits = bool(self.options.ability_lock), bool(self.options.first_visit_checks)
        self.start_abilities = [a for a in data.ABILITIES if lock and (a in self.options.starting_abilities or a in already)]
        # With the ability lock, visits are all you can do at first. Away from Port Prisma, one level alone is too little.
        # Either way, open two roads to levels you can really get to.
        if self.options.ability_lock or self.start_level != "TN":
            reached = {"TN", "R1"} if self.start_level in ("TN", "R1") else {self.start_level}
            count = max(count, 2)
            # away from Port Prisma: more roads until the levels in reach hold a few checks that need nothing (without
            # visit checks: nothing but abilities, which are added below)
            enough = (lambda: True) if self.start_level == "TN" else (
                lambda: data.free_checks(reached, lock, bool(self.options.key_item_shuffle), visits, data.ABILITIES) >= 6
                or len(self.start_paths) >= 5)
            while len(self.start_paths) < 2 or not enough():
                a, b = self.random.choice([p for p in data.PATHS if (p[0] in reached) != (p[1] in reached)])
                reached |= {a, b}
                if data.path_item(a, b) in names:
                    self.start_paths.append(data.path_item(a, b))
                    names.remove(data.path_item(a, b))
                elif data.path_item(a, b) not in already:
                    break
        self.start_paths += self.random.sample(names, max(0, min(count - len(self.start_paths), len(names))))
        if self.start_level == "TN" and not (lock and visits) and not real:
            # From 0.9.18 two of Ruddy Road's checks wait for the Violet Rescue Squad, which left very few places for the
            # first items: about one seed in 80 failed. Open up to three more roads next to the start until enough is free.
            for _ in range(3):
                reached = self.reached_from({"TN", "R1"})
                if data.free_checks(reached, lock, bool(self.options.key_item_shuffle), visits, data.ABILITIES) >= 6:
                    break
                roads = [p for p in data.PATHS if (p[0] in reached) != (p[1] in reached) and data.path_item(*p) in names]
                if not roads:
                    break
                road = data.path_item(*self.random.choice(roads))
                self.start_paths.append(road)
                names.remove(road)
        if lock and not visits:
            # No visit checks: the first checks need abilities, so start with more of them until a few checks are open
            reached = self.reached_from({"TN", "R1"} if self.start_level in ("TN", "R1") else {self.start_level})
            free = lambda extra=(): data.free_checks(reached, True, bool(self.options.key_item_shuffle), False,
                                                     [*self.start_abilities, *extra])
            missing = [a for a in data.ABILITIES if a not in self.start_abilities]
            self.random.shuffle(missing)
            while missing and free() < 6:  # the one that opens the most checks, or else any
                best = max(missing, key=lambda a: max(free([a]), max((free([a, b]) for b in missing if b != a), default=0)))
                self.start_abilities.append(best)
                missing.remove(best)
        for name in self.start_paths + [a for a in self.start_abilities if a not in already]:
            self.push_precollected(self.create_item(name))
        if self.options.start_with_plunger and "Plunger" not in already:
            self.push_precollected(self.create_item("Plunger"))
        if not self.start_paths:  # Ruddy Road alone is tight, so guarantee a way onwards
            self.multiworld.local_early_items[self.player][data.path_item("R1", "R2")] = 1

    def reached_from(self, reached: set[str]) -> set[str]:
        """Levels the starting roads lead to."""
        reached = set(reached)
        grew = True
        while grew:
            grew = False
            for a, b in data.PATHS:
                if data.path_item(a, b) in self.start_paths and (a in reached) != (b in reached):
                    reached |= {a, b}
                    grew = True
        return reached

    def card_slot_items(self) -> int:
        return max(0, self.options.max_card_slots.value - self.options.starting_card_slots.value)

    def set_start(self, level: str) -> None:
        self.start_level = level
        self.origin_region_name = data.LEVELS[level]

    def create_item(self, name: str) -> ColorSplashItem:
        if name == self.glitches_item_name:
            return ColorSplashItem(name, ItemClassification.progression, None, self.player)
        cls = (ItemClassification.filler if name in data.FILLER or name in data.JOKES
               else ItemClassification.trap if name in data.TRAPS
               else ItemClassification.useful if name == data.CARD_SLOT or name == data.MEDALLION and self.medallions_unused()
               else ItemClassification.progression)
        return ColorSplashItem(name, cls, self.item_name_to_id[name], self.player)

    def medallions_unused(self) -> bool:
        """No wizard is a check and the temples are no goal: the medallions only show the temples, so the logic needs
        none of them. As progression they crowded the few early places of seeds with few checks (0.9.20)."""
        return not self.options.wizardsanity and "roshambo_temples" not in self.options.goal

    def get_filler_item_name(self) -> str:
        return self.random.choice(list(data.FILLER))

    def add_location(self, name: str, region: Region, sure: bool = True) -> None:
        loc = ColorSplashLocation(self.player, name, self.location_name_to_id[name], region)
        if not sure:
            loc.progress_type = LocationProgressType.EXCLUDED
        region.locations.append(loc)

    def create_regions(self) -> None:
        regions = {k: Region(n, self.player, self.multiworld) for k, n in data.LEVELS.items()}
        self.multiworld.regions += regions.values()
        for name, level in data.LOCATION_LEVEL.items():
            self.add_location(name, regions[level], name not in data.UNCERTAIN)
        self.extra_locations: list[str] = []
        opts = self.options
        for name, (_, level, _, _, _, sure, preset) in [*(data.COINS.items() if opts.coinsanity else ()),
                                                        *(data.SPOTS.items() if opts.paintsanity else ())]:
            if not (preset and opts.skip_opening):
                self.add_location(name, regions[level], bool(sure))
                self.extra_locations.append(name)
        if opts.rescuesanity:
            for name, (_, _, levels, sure) in data.TOADS.items():
                self.add_location(name, regions[levels[0]], sure)
        if opts.key_item_shuffle:  # when the Toad's room hands out the Sharp Spike is not known exactly: nothing required
            self.get_location(data.SPIKE_PLACE).progress_type = LocationProgressType.EXCLUDED
        if opts.card_slot_shuffle:  # story moments whose exact conditions are not known: never anything required there
            for name, level in data.CARD_CASES.items():
                self.add_location(name, regions[level], False)
        if opts.ability_lock and opts.first_visit_checks:
            for name, (level, _) in data.VISITS.items():
                self.add_location(name, regions[level], name not in data.UNCERTAIN_VISITS)
        regions["TN"].connect(regions["R1"])
        regions["R1"].connect(regions["TN"])
        for a, b in data.PATHS:
            item = data.path_item(a, b)
            rule = lambda state, i=item: state.has(i, self.player)
            regions[a].connect(regions[b], f"{item} (out)", rule)
            regions[b].connect(regions[a], f"{item} (back)", rule)
        regions["TN"].connect(regions["KP"], "Rainbow Road", self.can_enter_castle)
        goal = ColorSplashLocation(self.player, "Black Bowser", None, regions["KP"])
        goal.place_locked_item(ColorSplashItem("Victory", ItemClassification.progression, None, self.player))
        regions["KP"].locations.append(goal)
        for colour, (_, level) in data.BIG_STARS.items():
            self.add_event(f"Big {colour} Paint Star Recovered", "Big Paint Star", regions[level])
        if opts.roshambo_medallions:
            temples = Region("Roshambo Temples", self.player, self.multiworld)
            self.multiworld.regions.append(temples)
            regions[self.start_level].connect(temples)  # reached from the world map, see set_rules
            for name, i in data.WIZARDS.items():
                if opts.wizardsanity:
                    self.add_location(name, temples)
                self.add_event(f"Wizard {i + 1} Defeated", "Wizard Defeated", temples)

    def add_event(self, name: str, item: str, region: Region) -> None:
        event = ColorSplashLocation(self.player, name, None, region)
        event.place_locked_item(ColorSplashItem(item, ItemClassification.progression, None, self.player))
        region.locations.append(event)

    def can_enter_castle(self, state: CollectionState) -> bool:
        # The Washing Machine is needed against Roy. Nothing else in there asks for a Thing.
        return (state.has(data.THINGS["WASHER"][1], self.player)
                and state.has("Big Paint Star", self.player, self.options.big_paint_stars_needed.value)
                and (not self.options.ability_lock or state.has_all(data.ABILITIES, self.player)))

    def abilities_for(self, level: str, things: Collection[str], levels: Collection[str] = ()) -> list[str]:
        """What a level can ask of you. Which check needs which ability is not known, so assume all that are used there,
        and in the other levels the check needs (a Rescue Squad member there may take the Cutout)."""
        if not self.options.ability_lock:
            return []
        cutout = things or level in data.CUTOUT_LEVELS or set(levels) & data.CUTOUT_LEVELS
        return data.ABILITIES if cutout else data.ABILITIES[:3]

    def add_rule(self, name: str, items: Collection[str], levels: Collection[str]) -> None:
        if not items and not levels:
            return
        areas = [data.LEVELS[lv] for lv in sorted(levels)]
        things = tuple(sorted(i for i in items if i not in data.ABILITIES))
        abilities = tuple(sorted(i for i in items if i in data.ABILITIES))
        if abilities and name in data.PROVEN_ABILITIES:
            abilities = data.PROVEN_ABILITIES[name]
        if name in data.PROVEN_REPORTS:  # done in play with only these: anything more is not needed
            had_abilities, had_things, *had_levels = data.PROVEN_REPORTS[name]
            if had_abilities is not None:
                abilities = tuple(a for a in abilities if a in had_abilities)
            things = tuple(t for t in things if t in had_things)
            if had_levels:
                areas = [data.LEVELS[lv] for lv in sorted(levels) if lv in had_levels[0]]
        maybe = self.glitches_item_name
        if name in data.SPOTS and getattr(self.multiworld, "generation_is_fake", False):
            # Painting a spot takes Paint. A few spots are also out of reach without another ability or a Thing. Which
            # ones is not known, so generating a seed stays careful, but a tracker is more useful when it shows them:
            # with Paint and the level's Things as reachable, without them as "maybe".
            abilities = ("Paint",) if abilities else ()
            if data.SPOTS[name][1] == "TN":  # the town asks for every Thing to be safe
                things = ()
            self.get_location(name).access_rule = lambda state: (
                state.has_all(things + abilities, self.player) or state.has(maybe, self.player))
            return
        self.get_location(name).access_rule = lambda state: (
            state.has_all(things, self.player)
            and (state.has_all(abilities, self.player) or state.has(maybe, self.player))
            and all(state.can_reach_region(r, self.player) for r in areas))

    def set_rules(self) -> None:
        for name, level in data.LOCATION_LEVEL.items():
            things, levels = data.REQUIRES.get(name, ((), ()))
            self.add_rule(name, [data.THINGS[t][1] for t in things] + self.abilities_for(level, things, levels), levels)
        needs = {}
        for level in data.LEVELS:
            things, levels = data.level_needs(level)
            needs[level] = [data.THINGS[t][1] for t in things] + self.abilities_for(level, things), levels
        for name in self.extra_locations:
            self.add_rule(name, *needs[(data.COINS.get(name) or data.SPOTS[name])[1]])
        if self.options.card_slot_shuffle:
            for name, level in data.CARD_CASES.items():
                self.add_rule(name, *needs[level])
        if self.options.rescuesanity:
            for name, (_, _, levels, _) in data.TOADS.items():
                self.add_rule(name, {i for lv in levels for i in needs[lv][0]},
                              {a for lv in levels for a in [lv, *needs[lv][1]]})
        self.add_key_item_rules()
        for colour in data.BIG_STARS:
            star = self.get_location(data.star_location(colour))
            self.get_location(f"Big {colour} Paint Star Recovered").access_rule = star.access_rule
        for name, colours in data.STAR_NEEDS.items():
            stars = [self.get_location(data.star_location(c)) for c in colours]
            combine_rule(self.get_location(name), lambda state, s=tuple(stars): all(x.can_reach(state) for x in s))
        for level, (colours, before) in data.STAR_GATES.items():
            stars = tuple(self.get_location(data.star_location(c)) for c in colours)
            for loc in self.get_region(data.LEVELS[level]).locations:
                sanity = data.COINS.get(loc.name) or data.SPOTS.get(loc.name)
                if loc.address is None or loc.name in data.VISITS or loc.name in data.TOADS or sanity and sanity[2] in before:
                    continue
                combine_rule(loc, lambda state, s=stars: all(x.can_reach(state) for x in s))
        if self.options.roshambo_medallions:
            for name, i in data.WIZARDS.items():
                a, b = data.TEMPLE_ROADS[i]
                n = 0 if self.medallions_unused() else i + 1  # not progression then, so the state never holds them
                rule = lambda state, n=n, road=data.path_item(a, b), area=data.LEVELS[a]: (
                    state.has(data.MEDALLION, self.player, n) and state.has(road, self.player)
                    and state.can_reach_region(area, self.player))
                if self.options.wizardsanity:
                    self.get_location(name).access_rule = rule
                self.get_location(f"Wizard {i + 1} Defeated").access_rule = rule
        goal, stars = self.options.goal, self.options.big_paint_stars_needed.value
        parts = []
        if "black_bowser" in goal:
            parts.append(("Victory", 1))
        if "big_paint_stars" in goal:
            parts.append(("Big Paint Star", stars))
        if "roshambo_temples" in goal:
            parts.append(("Wizard Defeated", 8))
        self.multiworld.completion_condition[self.player] = lambda state: (
            all(state.has(name, self.player, count) for name, count in parts))

    def add_key_item_rules(self) -> None:
        """Every check in Cherry Lake, Fortune Island and the Sunset Express, and every check elsewhere that needs one of
        them, also needs their shuffled key items, except its first visit. Careful, because which check needs which key
        item is not known; a pickup needs the others of its level, so a key item is never behind itself."""
        pickups = {place: name for name, (_, _, place) in data.KEY_ITEMS.items()}
        active = list(data.KEY_ITEMS) if self.options.key_item_shuffle else [data.SPIKE]
        for region in self.multiworld.get_regions(self.player):
            level = next((k for k, n in data.LEVELS.items() if n == region.name), None)
            for loc in region.locations:
                if loc.address is None or loc.name.endswith(" - First Visit"):
                    continue
                levels = {level}
                if loc.name in data.LOCATION_LEVEL:  # known checks: what they are known to need
                    levels |= set(data.REQUIRES.get(loc.name, ((), ()))[1])
                elif level:  # the optional checks: anything their level can need
                    levels |= set(data.level_needs(level)[1])
                if loc.name in data.TOADS:
                    levels |= set(data.TOADS[loc.name][2])
                need = data.key_items_for(levels, loc.name if loc.name in pickups else "", active)
                if need:
                    combine_rule(loc, lambda state, n=tuple(need): state.has_all(n, self.player))

    def create_items(self) -> None:
        have = [i.name for i in self.multiworld.precollected_items[self.player]]
        names = [data.path_item(a, b) for a, b in data.PATHS] + [v[1] for v in data.THINGS.values()]
        if self.options.ability_lock:
            names += data.ABILITIES
        if self.options.key_item_shuffle:
            names += [n for n in data.KEY_ITEMS if n != data.SPIKE or self.spike_item]
        if self.options.roshambo_medallions:
            names += [data.MEDALLION] * len(data.WIZARDS)
        pool = []
        for name in names:
            if name in have:
                have.remove(name)
            else:
                pool.append(self.create_item(name))
        if self.spike_item and not self.options.key_item_shuffle:  # the game's own place, as an item of the world
            self.get_location(data.SPIKE_PLACE).place_locked_item(self.create_item(data.SPIKE))
        if not self.options.thingsanity:
            for key, (_, name, _) in data.THINGS.items():
                place = data.thing_location(key)
                item = next((i for i in pool if i.name == name), None)
                if item and place not in data.UNCERTAIN:
                    pool.remove(item)
                    self.get_location(place).place_locked_item(item)
        if self.options.card_slot_shuffle:
            slots = [self.create_item(data.CARD_SLOT) for _ in range(self.card_slot_items())]
            room = len(self.multiworld.get_unfilled_locations(self.player)) - len(pool)
            for item in slots[max(room, 0):]:  # no room left: start with them
                self.push_precollected(item)
            pool += slots[:max(room, 0)]
        # Few checks (no wizards, few sanity options): the places that can only take filler need filler items, so start
        # with as many medallions, then Card Slots, as that takes.
        unfilled = self.multiworld.get_unfilled_locations(self.player)
        short = sum(l.progress_type == LocationProgressType.EXCLUDED for l in unfilled) - (len(unfilled) - len(pool))
        for name in (data.MEDALLION, data.CARD_SLOT):
            if short <= 0:
                break
            spare = [i for i in pool if i.name == name][-short:]
            for item in spare:
                pool.remove(item)
                self.push_precollected(item)
            short -= len(spare)
        cards = 0
        traps, jokes = self.options.trap_percentage.value, self.options.joke_filler_percentage.value
        while len(pool) < len(self.multiworld.get_unfilled_locations(self.player)):
            roll = self.random.randrange(100)
            if roll < traps:
                pool.append(self.create_item(self.random.choice(list(data.TRAPS))))
                continue
            if roll < traps + jokes:
                pool.append(self.create_item(self.random.choice(list(data.JOKES))))
                continue
            name = self.get_filler_item_name()
            if name in data.CARD_FILLER:
                cards += 1
                if cards > data.MAX_CARD_FILLER:
                    name = self.random.choice(data.COIN_FILLER)
            pool.append(self.create_item(name))
        self.multiworld.itempool += pool

    def fill_hook(self, progitempool: list[Item], usefulitempool: list[Item], filleritempool: list[Item],
                  fill_locations: list[Location]) -> None:
        # The last item in the list is placed first. Medallions go first, while nearly every location is still free for
        # them. Placed later, they can use up the few early locations that are left and generating the seed fails.
        progitempool.sort(key=lambda i: i.player == self.player and i.name == data.MEDALLION)

    def game_options(self) -> dict[str, Any]:
        opts = self.options.as_dict("cutscene_skip", "skip_opening", "shuffle_pickups", "shuffle_block_cards",
                                    "shuffle_paint_spot_cards", "shuffle_reward_cards", "ability_lock", "coinsanity",
                                    "paintsanity", "thingsanity", "rescuesanity", "hint_price", "progression_hint_price", "goal",
                                    "big_paint_stars_needed", "roshambo_medallions", "wizard_always_present", "wizardsanity",
                                    "trap_damage", "leave_level_anytime", "random_start_location",
                                    "card_slot_shuffle", "starting_card_slots", "max_card_slots", "key_item_shuffle", "starting_hp",
                                    "ingame_messages", "world_map_check_count", "first_visit_checks")
        if self.options.coinsanity:
            opts["shuffle_pickups"] = 0
        opts["start_level"] = self.start_level
        opts["sharp_spike"] = int(self.spike_item)
        return opts

    def generate_output(self, output_directory: str) -> None:
        name = self.multiworld.get_out_file_name_base(self.player)
        info = {"seed_name": self.multiworld.seed_name, "slot": self.player, "options": self.game_options()}
        ColorSplashContainer(os.path.join(output_directory, name + SUFFIX), self.player, self.player_name, info=info).write()

    def fill_slot_data(self) -> dict[str, Any]:
        # Where this player's progression items are in other worlds, for the Know-It-All Toad's hints.
        # The client can look up everything in its own world by itself.
        elsewhere = sorted([loc.player, loc.address, loc.item.code] for loc in self.multiworld.get_filled_locations()
                           if loc.player != self.player and loc.item.player == self.player and loc.item.advancement
                           and loc.address is not None and loc.item.code is not None)
        return {"world_version": 3, "options": self.game_options(), "elsewhere": elsewhere}
