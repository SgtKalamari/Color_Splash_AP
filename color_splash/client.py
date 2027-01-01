import asyncio
import logging
import os
import shutil
import struct
import time
from pathlib import Path
from collections.abc import Collection
from typing import Any

import Utils
from CommonClient import ClientCommandProcessor, CommonContext, get_base_parser, gui_enabled, logger, server_loop
from NetUtils import ClientStatus

from . import cemu, data, hints, quickstart
from .memory import (LEVEL_CODES, MB, HINT_EMPTY, HINT_NONE, HINT_READY, HINT_SOLD, PROGRESS, RANDOM, Game, NotReady, ProcessMemory, block_flag,
                     cemu_pid)
from .patch import SUFFIX, ColorSplashContainer, save_key

try:  # with Universal Tracker installed, this client gets its Tracker tab and commands
    from worlds.tracker.TrackerClient import TrackerGameContext as BaseContext
except Exception as e:
    if not isinstance(e, ModuleNotFoundError):
        logger.warning(f"Universal Tracker is installed but does not work with this client: {e!r}")
    BaseContext = CommonContext
HAS_TRACKER = BaseContext is not CommonContext
BaseCommands = BaseContext.command_processor if HAS_TRACKER else ClientCommandProcessor

ITEM_NAMES = {v: k for k, v in data.ITEM_IDS.items()}
LEVEL_OF = {name: code for code, name in data.LEVELS.items()} | {f"Roshambo Temple {i}": f"J{i}" for i in range(1, 9)}
GAME_NAMES = {"Y3": "Ch\u00e2teau Chanterelle", "Y4": "Mustard Caf\u00e9"} | {f"J{i}": f"Roshambo Temple #{i}" for i in range(1, 9)}
THING_KEYS = {v[1]: k for k, v in data.THINGS.items()}
# The in-game message bar is off for now: in a level it froze fights that start with a scene (Cherry Lake's Shy Guy
# stack, 0.8.11-0.8.14), and closing it in time did not work. The patch accepts the command but shows nothing.
INGAME_BARS = False
PATH_FLAGS = {data.path_item(a, b): data.WM_FLAG_BASE + i for i, (a, b) in enumerate(data.PATHS)}


PLACE_CHECKS = {map_id: name for name, (_, map_id) in data.VISITS.items() if map_id}


def roads_to_close(block: bytes, received: Collection) -> list[int]:
    """Road flags that are set although their path item was not received."""
    have = {ITEM_NAMES.get(i.item) for i in received}
    return [f for name, f in PATH_FLAGS.items() if name not in have and block_flag(block, f)]


def found_locations(game: Game, course: str = "", map_id: str = "") -> set[int]:
    """Every check the current save has completed, whether or not this seed uses it.
    `course` is the level whose temporary flags are in memory, or empty when that is not certain."""
    names = []
    block, paths, things = game.block(), game.path_bits(), game.saved("things")
    names += [data.path_location(a, b) for i, (a, b) in enumerate(data.PATHS)
              if paths >> i & 1 or block_flag(block, data.PATH_STARS[i])]
    if things >> data.WASHER_EU_BIT & 1:
        things |= 1 << data.THINGS["WASHER"][0]
    names += [data.thing_location(k) for k, v in data.THINGS.items() if things >> v[0] & 1]
    names += [data.star_location(c) for c, v in data.BIG_STARS.items() if block_flag(block, v[0])]
    names += [n for n, i in data.WIZARDS.items() if block_flag(block, data.WIZARD_BEATEN[i])]
    names += [n for n, v in data.KEEPSAKES.items() if block_flag(block, v[0])]
    names += [n for n, v in data.SPOTS.items() if block_flag(block, v[4])]
    names += [n for n, v in data.COINS.items() if (v[4] < data.CF_BASE or v[1] == course) and block_flag(block, v[4])]
    for name, (squad, entry, _, _) in data.TOADS.items():
        word = struct.unpack_from(">I", block, data.RESCUE_BASE + 16 * squad + 4 * (entry // 16))[0]
        if word >> 2 * (entry % 16) & 3:
            names.append(name)
    names += [n for n, (level, place) in data.VISITS.items() if not place and block_flag(block, data.VISIT_FLAGS[level])]
    words = {"flags": game.saved("flags"), "things": things}
    names += [n for n, (word, bit) in zip(data.CARD_CASES, data.CARD_CASE_BITS) if words[word] >> bit & 1]
    if map_id in PLACE_CHECKS:
        names.append(PLACE_CHECKS[map_id])
    return {data.LOCATION_IDS[n] for n in names}


def big_stars(game: Game) -> int:
    return sum(game.flag(flag) for flag, _ in data.BIG_STARS.values())


def goal_progress(game: Game, options: dict[str, Any]) -> tuple[str, bool]:
    """What is done of the goal, in words, and whether that is all of it."""
    goals, needed = data.goals(options.get("goal", 0)), options.get("big_paint_stars_needed", 6)
    parts, left = [], 0
    if "big_paint_stars" in goals:
        have = big_stars(game)
        parts.append(f"{have} of {needed} Big Paint Stars")
        left += have < needed
    if "roshambo_temples" in goals:
        have = sum(game.flag(flag) for flag in data.WIZARD_BEATEN)
        parts.append(f"{have} of {len(data.WIZARD_BEATEN)} Rock Paper Wizards beaten")
        left += have < len(data.WIZARD_BEATEN)
    if "black_bowser" in goals:
        done = game.flag(data.GOAL_FLAG)
        parts.append("Black Bowser is defeated" if done else f"defeat Black Bowser (his castle opens with {needed} Big Paint "
                     f"Star{'s' * (needed > 1)}, you have {big_stars(game)})")
        left += not done
    return ", ".join(parts) + ".", not left


def command_for(name: str, again: bool = False) -> tuple[str, Any]:
    if name in PATH_FLAGS:
        return "flag", PATH_FLAGS[name]
    if name == data.MEDALLION:
        return "medallion", 0
    if name in data.ABILITIES:
        return "ability", 0x10 << data.ABILITIES.index(name)
    if name in data.KEY_ITEMS:
        return "give", data.KEY_ITEMS[name][0]
    if name in THING_KEYS:
        # REAL_x registers the Thing and adds its card. PNL_x only adds another card.
        return "give", ("PNL_" if again else "REAL_") + THING_KEYS[name]
    return data.FILLER[name]


class ColorSplashCommands(BaseCommands):
    ctx: "ColorSplashContext"

    def _cmd_cemu(self) -> None:
        """Show the connection to Cemu."""
        self.output(self.ctx.status)

    def _cmd_goal(self) -> None:
        """Show what you have to do to win and how far you are."""
        self.output(f"Goal: {self.ctx.goal_shown}" if self.ctx.goal_shown else "Connect to the server and the game first.")

    def _cmd_start(self) -> None:
        """Set up Cemu again for the opened patch file and start the game."""
        if self.ctx.patch is None:
            self.output("Open your " + SUFFIX + " file first: Launcher > Open Patch.")
        elif self.ctx.setup_task and not self.ctx.setup_task.done():
            self.output("Already working on it.")
        else:
            self.ctx.setup_task = asyncio.create_task(set_up_game(self.ctx, force=True), name="set up game")

    def _cmd_normalsave(self) -> None:
        """Put the save you had before Archipelago back. /start switches to the save of the seed again."""
        if cemu_pid():
            self.output("Save your game and close Cemu first.")
            return
        try:
            found, _ = cemu.switch_save(cemu.user_folder(cemu_exe_without_asking()), cemu.NORMAL_SAVE)
        except OSError as e:
            self.output(f"Could not switch the save: {e}")
            return
        self.output("Your normal save is back in place." if found else "There is no normal save. The next game starts fresh.")

    def _cmd_thing(self, *name: str) -> None:
        """Get another copy of a Thing card you have already received: /thing Fan"""
        wanted = " ".join(name).lower()
        have = {ITEM_NAMES.get(i.item) for i in self.ctx.items_received} & set(THING_KEYS)
        match = [n for n in have if n.lower() == wanted]
        if match:
            self.ctx.extra.append(command_for(match[0], again=True))
            self.output(f"Sending another {match[0]} card.")
        else:
            self.output("Things you have received: " + (", ".join(sorted(have)) or "none yet"))


    def _cmd_flag(self, number: str = "") -> None:
        """Show one of the game's story flags, for finding problems: /flag 46 (46 is the Battle Spin)"""
        g = getattr(self.ctx, "console", None)
        if not number.isdigit() or g is None:
            self.output("Use it while the game runs: /flag <number>")
            return
        try:
            self.output(f"Flag {number}: {'on' if g.flag(int(number)) else 'off'}")
        except Exception as e:
            self.output(f"Could not read flag {number}: {e}")

    def _cmd_flee(self) -> None:
        """The last attempt to flee: the fight's own escape rate, the A presses counted and the chance it ended with."""
        g = getattr(self.ctx, "console", None)
        if g is None:
            self.output("Use it while the game runs.")
            return
        try:
            base, presses, chance = (g._u32(g.box + MB[k]) for k in ("fleebase", "fleepresses", "fleechance"))
        except Exception as e:
            self.output(f"Could not read it: {e}")
            return
        if not base and not presses and not chance:
            self.output("No flee yet since the game started.")
            return
        self.output(f"Last flee: escape rate {base}, A presses {presses}, chance {min(chance, 99) * 100 // 99} %"
                    + (" (this fight can't be fled faster: its escape rate is 0)" if base <= 0 else ""))

    def _cmd_card(self, *name: str) -> None:
        """Get a battle card, for a fight the story wants a card for that the card shuffle moved: /card Fire Flower"""
        cards = {n[:-len(" Card")]: v for n, v in data.FILLER.items() if n.endswith(" Card") and v[0] == "give"}
        wanted = " ".join(name).lower().removesuffix(" card")
        match = [n for n in cards if n.lower() == wanted]
        if match:
            self.ctx.extra.append(cards[match[0]])
            self.output(f"Sending a {match[0]} card.")
        else:
            self.output("Cards you can get: " + ", ".join(sorted(cards)))


class ColorSplashContext(BaseContext):
    tags = {"AP"}
    game = "Paper Mario Color Splash"
    command_processor = ColorSplashCommands
    items_handling = 0b111

    def __init__(self, server_address: str | None, password: str | None) -> None:
        super().__init__(server_address, password)
        self.items_handling = 0b111
        self.elsewhere: list[list[int]] = []  # this player's progression items in other worlds
        self.scouted = False
        self.sold_hints: set[tuple[int, int]] = set()
        self.asked_prices = (0, 0)
        self.slot_options: dict[str, Any] = {}  # of this slot; older seeds lack the newer ones
        self.planner: tuple[dict, Any] | None = None
        self.planned_for: tuple | None = None
        self.plan: tuple[int, int] | None = None
        self.goal_shown = ""
        self.huey_place: tuple[int, int] | None = None  # the hint Huey tells next
        self.huey_used, self.huey_told, self.huey_time = 0, False, 0.0
        self.trap_told = -1
        self.notes: list[bytes] = []  # messages for the achievement bar in the game
        self.spike_in_game = False  # seeds before 0.9.1: the Sharp Spike is no item, so the logic learns it from the game
        self.last_note: bytes | None = None  # the message on its way to the bar, kept in case the game asks for it again
        self.notes_dropped, self.note_at = 0, 0.0
        self.counting, self.counted_for = False, None
        self.console: Game | None = None
        self.status = "Not connected to Cemu yet."
        self.extra: list[tuple[str, Any]] = []
        self.pending: tuple[str, int | None, bool] | None = None  # name, new count, is second try
        self.roads_told = False
        self.trap_wait: tuple[int | None, float] = (None, 0.0)  # count of the trap that waits, since when
        self.retry_at = 0.0
        self.warned_full = False
        self.unmarked_since = 0.0
        self.last_state = "nothing"
        self.course, self.last_map, self.map_beat, self.map_passes = "", "", -1, 0  # see watch_course
        self.own_save = False  # the save in place was made for the opened patch
        self.ready_slot = False
        self.patch: ColorSplashContainer | None = None
        self.setup_task: asyncio.Task | None = None

    async def server_auth(self, password_requested: bool = False) -> None:
        if password_requested and not self.password:
            await CommonContext.server_auth(self, password_requested)  # asks for it
        if not self.auth and self.patch:
            self.auth = self.patch.player_name
        await self.get_username()
        await self.send_connect()

    def on_package(self, cmd: str, args: dict) -> None:
        if cmd == "RoomInfo":
            self.seed_name = args.get("seed_name")
        elif cmd == "Connected":
            self.ready_slot = True
            self.scouted = False
            self.sold_hints.clear()
            self.planned_for, self.goal_shown = None, ""
            slot_data = args.get("slot_data") or {}
            self.elsewhere, self.slot_options = slot_data.get("elsewhere", []), slot_data.get("options", {})
        if HAS_TRACKER:
            try:
                super().on_package(cmd, args)
            except Exception as e:  # a problem in the tracker must not end the game's connection
                self.disconnected_intentionally = False
                logger.exception(e)
                logger.warning("The Tracker tab has a problem. Playing is not affected.")

    async def disconnect(self, allow_autoreconnect: bool = False) -> None:
        self.ready_slot = False
        self.pending = None
        await super().disconnect(allow_autoreconnect)

    def make_gui(self):
        ui = super().make_gui()
        ui.base_title = "Archipelago Color Splash Client"
        return ui

    def say(self, text: str) -> None:
        if text != self.status:
            self.status = text
            logger.info(text)

    def watch_course(self, g: Game, in_level: bool) -> str:
        """Coins are remembered by flags that are reused in every level and cleared when a level starts. So only trust
        them once frames have run on the same map for a few passes. They stay valid on the world map."""
        name, beat = g.map_id(), g.beat
        level = name.split("_")[1] if name.startswith("Fld_") and name.count("_") >= 2 else ""
        if name != self.last_map:
            self.map_passes = 0
            logging.getLogger("FileLog").info(f"Map: {g.map_names()}")
            if name and level != self.course:
                self.course = ""
        elif in_level and level and beat != self.map_beat:
            self.map_passes += 1
            if self.map_passes >= 2:
                self.course = level
        self.last_map, self.map_beat = name, beat
        return name

    async def tick_hints(self, g: Game) -> None:
        """Keep the Know-It-All Toad supplied: a hint of each kind is always ready in the game, so that he can answer at once."""
        price, better = g.hint_price(RANDOM), g.hint_price(PROGRESS)
        if not price or self.missing_locations and not await self.scout_everything():
            return
        kinds = (RANDOM, PROGRESS) if better else (RANDOM,)
        for kind in kinds:
            if g.hint_state(kind) == HINT_SOLD:
                player, loc = g.hint_offer(kind)
                self.sold_hints.add((player, loc))
                await self.send_msgs([{"cmd": "LocationScouts", "locations": [loc], "create_as_hint": 2}
                                      if player == self.slot else {"cmd": "CreateHints", "player": player, "locations": [loc]}])
                g.set_hint_state(kind, HINT_EMPTY)
        if g.in_dialog and any(g.hint_state(kind) == HINT_READY for kind in kinds):
            return
        prices = (price * (g.hints_bought + 1), better)
        if prices != self.asked_prices:
            for kind in kinds:
                g.set_hint_state(kind, HINT_EMPTY)
            g.set_question(hints.question_of_two() if better else hints.question(prices[0]), hints.answers(*prices))
            self.asked_prices = prices
        pool = hints.candidates(self, self.elsewhere, self.sold_hints)
        for kind in kinds:
            state = g.hint_state(kind)
            if not pool:
                if state != HINT_NONE:
                    g.set_hint_state(kind, HINT_NONE)
                continue
            if kind == PROGRESS:
                place = await self.best_place(pool)
                if place not in pool or state == HINT_READY and g.hint_offer(kind) == place:
                    continue
                text = hints.describe(self, place, pool[place], "This one will get you further...")
            else:
                if state == HINT_READY and g.hint_offer(kind) in pool:
                    continue
                place = hints.rng.choice(sorted(pool))
                text = hints.describe(self, place, pool[place])
            if g.in_dialog and state == HINT_READY:  # he started talking in the meantime
                return
            g.set_hint_state(kind, HINT_EMPTY)
            g.offer_hint(kind, *place, text)

    def tick_huey(self, g: Game) -> None:
        """Huey remembers a random hint when he is asked. After he has told one, he gets another for the next time."""
        used, pool = g.huey_used, hints.remembered(self)
        if used != self.huey_used:
            self.huey_used, self.huey_told, self.huey_time = used, True, time.monotonic()
        if g.in_event or time.monotonic() - self.huey_time < 5:  # he may be talking right now
            return
        if not pool:
            if g.huey_ready:
                g.set_huey(None)
            self.huey_place = None
            return
        if g.huey_ready and self.huey_place in pool and not self.huey_told:
            return
        places = sorted(p for p in pool if p != self.huey_place) or sorted(pool)
        self.huey_place, self.huey_told = hints.rng.choice(places), False
        g.set_huey(hints.describe(self, self.huey_place, pool[self.huey_place], "Remember that hint we got, Mario?"))

    def note_item(self, index: int) -> None:
        """Tell in the game what arrived: an item of this player, found here or by someone else."""
        if not self.slot_options.get("ingame_messages", 1) or index >= len(self.items_received):
            return
        item = self.items_received[index]
        name = self.item_names.lookup_in_slot(item.item, self.slot)
        if item.player == self.slot:
            self.add_note([("You found ", False), (name, True), ("!", False)])
        else:
            self.add_note([(self.player_names.get(item.player, "Someone"), False), (" sent you ", False), (name, True), ("!", False)])

    def note_sent(self, locations: Collection[int]) -> None:
        """Tell in the game which items for other players were just found."""
        if not self.slot_options.get("ingame_messages", 1):
            return
        for loc in sorted(locations):
            info = self.locations_info.get(loc)
            if info and info.player != self.slot:
                name = self.item_names.lookup_in_slot(info.item, info.player)
                self.add_note([("You found ", False), (name, True), (" for " + self.player_names.get(info.player, "someone") + "!", False)])

    def add_note(self, parts: list[tuple[str, bool]]) -> None:
        if not INGAME_BARS:
            return
        if len(self.notes) < 6:
            self.notes.append(hints.note(parts))
        else:
            self.notes_dropped += 1

    async def report_out_of_logic(self, new: set[int], delivered: int, story: int) -> None:
        """A check done with items that the logic says are not enough proves that the logic asks too much there. Such
        checks go to logs/ColorSplash_logic_reports.txt, with what the game had then, to make the logic better."""
        if story < 17 or not self.slot_options:
            return  # the ability lock does not work during the opening, so it proves nothing
        try:
            reported = self.__dict__.setdefault("reported", set())
            out = await asyncio.to_thread(self.out_of_logic, new - reported, delivered)
            if not out:
                return
            reported |= out  # once per check: it stays "new" until the server confirms it
            have = [ITEM_NAMES.get(i.item, "?") for i in self.items_received[:delivered]]
            # without the ability lock Mario has every ability, and "none" read as if the logic thought he had none
            abilities = [a for a in data.ABILITIES if a in have] if self.slot_options.get("ability_lock") \
                else ["all (no ability lock)"]
            things = sorted({n for n in have if n in {v[1] for v in data.THINGS.values()}})
            # 0.9.23: also the roads that were open, where the game started and the story items, so a report shows
            # whether a road or level requirement was the reason, not only abilities and Things
            paths = sorted(n.removeprefix("Path: ") for n in set(have) if n.startswith("Path: "))
            keys = sorted({n for n in have if n in data.KEY_ITEMS or n == data.SPIKE})
            medals = have.count(data.MEDALLION)
            start = data.LEVELS.get(self.slot_options.get("start_level", "TN"), "?")
            path = Path(Utils.user_path("logs", "ColorSplash_logic_reports.txt"))
            with path.open("a", encoding="utf-8") as f:
                for loc in sorted(out):
                    name = self.location_names.lookup_in_slot(loc, self.slot)
                    f.write(f"{time.strftime('%Y-%m-%d %H:%M')} | {self.seed_name} | {name} | abilities: "
                            f"{', '.join(abilities) or 'none'} | things: {', '.join(things) or 'none'} | start: {start}"
                            f" | paths: {'; '.join(paths) or 'none'} | key items: {', '.join(keys) or 'none'}"
                            f" | medallions: {medals}\n")
                    logger.info(f"Out of logic, but done: {name}. Noted in {path.name}, so the logic can learn it.")
        except Exception as e:
            logger.debug(f"Could not check the logic for new checks: {e}")

    def out_of_logic(self, new: set[int], delivered: int) -> set[int]:
        from .logic import Planner
        options = dict(self.slot_options)
        if self.planner is None or self.planner[0] != options:
            self.planner = options, Planner(options)
        planner = self.planner[1]
        state = planner.state(ColorSplashContext.own_items(self, self.items_received[:delivered]))
        return new - planner.open(state, new)

    def own_items(self, items: list) -> list[int]:
        """Item codes for the logic. Seeds from before 0.9.1 have no Sharp Spike item: there the game's own one counts."""
        codes = [i.item for i in items]
        if getattr(self, "spike_in_game", False) and not self.slot_options.get("sharp_spike"):
            codes.append(data.ITEM_IDS[data.SPIKE])
        return codes

    def level_counts(self) -> dict[str, tuple[int, int]]:
        """level code -> (checks that can be done now, checks left). Run in a thread: it uses the logic of the world."""
        from .logic import Planner
        options = dict(self.slot_options)
        if self.planner is None or self.planner[0] != options:
            self.planner = options, Planner(options)
        planner = self.planner[1]
        missing = set(self.missing_locations)
        open_ = planner.open(planner.state(ColorSplashContext.own_items(self, self.items_received)), missing)
        counts: dict[str, list[int]] = {}
        for loc in self.missing_locations | self.checked_locations:
            code = LEVEL_OF.get(self.location_names.lookup_in_slot(loc, self.slot).split(" - ")[0])
            if code:
                pair = counts.setdefault(code, [0, 0])
                pair[0] += loc in open_
                pair[1] += loc in missing
        return {k: (a, b) for k, (a, b) in counts.items()}

    async def tick_world_map(self, g: Game) -> None:
        """The names of the levels on the world map show how many checks can be done there."""
        if not self.slot_options.get("world_map_check_count", 1) or self.counting:
            return
        key = (len(self.items_received), len(self.checked_locations), self.slot, self.seed_name, g.box, self.spike_in_game)
        if key == self.counted_for:
            return
        self.counting = True
        try:
            counts = await asyncio.to_thread(self.level_counts)
        except Exception as e:  # never stop the game connection for this
            logger.debug(f"Could not count the checks of the levels: {e}")
            counts = {}
        finally:
            self.counting = False
        self.counted_for = key
        for code in LEVEL_CODES:
            if code not in counts:
                g.set_level_name(code, None)
                continue
            now, left = counts[code]
            what = "done" if not left else f"{now} check{'s' * (now != 1)}"
            g.set_level_name(code, hints.plain(GAME_NAMES.get(code, data.LEVELS.get(code, code)) + "  ") + hints.colored(f"({what})"))

    async def best_place(self, pool: dict[tuple[int, int], tuple[int, int]]) -> tuple[int, int] | None:
        """Where the item is that helps most right now. Thinking takes a moment, so it is only done when something changed."""
        known = hints.hinted(self) | self.sold_hints
        now = (len(self.items_received), len(self.missing_locations), frozenset(known), len(pool), self.slot, self.seed_name, self.spike_in_game)
        if now != self.planned_for:
            items = {p: item for p, (item, _) in hints.own_items(self, self.elsewhere).items()}
            received, missing, options, slot = ColorSplashContext.own_items(self, self.items_received), set(self.missing_locations), self.slot_options, self.slot

            def think() -> tuple[int, int] | None:
                from .logic import Planner
                if self.planner is None or self.planner[0] != options:
                    self.planner = options, Planner(options)
                return self.planner[1].best(slot, received, missing, items, known)

            try:
                self.plan = await asyncio.to_thread(think)
            except Exception as e:
                logger.exception(e)
                self.plan = None
            self.planned_for = now
        # without own items left, or if the thinking failed: any other hint is better than none
        return self.plan if self.plan in pool else min(pool)

    async def scout_everything(self) -> bool:
        """Ask once what lies in this world. True when the answer is here. Nothing of this is shown to the player."""
        unknown = self.missing_locations - self.locations_info.keys()
        if unknown and not self.scouted:
            self.scouted = True
            await self.send_msgs([{"cmd": "LocationScouts", "locations": sorted(unknown), "create_as_hint": 0}])
        return not unknown

    def plunger_given(self) -> set[int]:
        """With "start with Plunger" the Thing shop Toad sees the Plunger card in the deck, takes it as already handed over
        and never gives it, so its check could not be done (0.9.22). The check counts as done when the Plunger came as
        a starting item: the server sends those with location -2."""
        plunger = data.ITEM_IDS["Plunger"]
        if any(i.item == plunger and i.location == -2 for i in self.items_received):
            return {data.LOCATION_IDS[data.thing_location("PLUNGER")]}
        return set()

    def card_slots_wanted(self, delivered: int) -> int:
        start = self.slot_options.get("starting_card_slots", 1)
        got = sum(1 for i in self.items_received[:delivered] if ITEM_NAMES.get(i.item) == data.CARD_SLOT)
        return max(1, min(start + got, self.slot_options.get("max_card_slots", 4), 5))

    async def tick(self, now: float, in_level: bool = True) -> None:
        """One pass: check the save, report checks, deliver at most one item.
        Outside levels (world map, menus) the patch is not running, so then this only reports checks."""
        g = self.console
        assert g is not None
        if not (self.ready_slot and self.slot is not None and self.seed_name):
            self.say("Connected to Cemu. Waiting for the Archipelago server.")
            return
        key, stored = save_key(self.seed_name, self.slot), g.save_seed
        if g.patch_key not in (0, key):
            self.say("The game is running with the patch of a different seed or slot. Open the right " + SUFFIX + " file.")
            return
        if not in_level and stored != key:
            return
        if not stored:
            self.unmarked_since = self.unmarked_since or now
            if now - self.unmarked_since < 6:  # normal for a moment while the title screen starts the game
                return
            if g.patch_key and not self.own_save:  # a new game made with this patch is always marked
                self.say("The current save does not belong to a seed, so nothing is sent or received. "
                         "Start a new game, or load the save of this seed.")
                return
            g.mark_save(key)
            if self.own_save:
                logger.info("This save was made with an older version of the patch. It now belongs to this seed.")
        elif stored != key:
            self.say("This save belongs to a different Archipelago seed or slot. Load the right save or start a new game.")
            return
        self.unmarked_since = 0.0
        if in_level and g.opening:
            self.say("New game for this seed found. Items arrive once the opening movie is over.")
            return
        self.say("Connected to Cemu and ready.")

        self.spike_in_game = bool(g.flag(data.SPIKE_FLAG))
        map_id = self.watch_course(g, in_level)
        new = (found_locations(g, self.course, map_id if in_level else "") - self.checked_locations) & self.missing_locations
        new |= self.plunger_given() & self.missing_locations
        if new:
            await self.send_msgs([{"cmd": "LocationChecks", "locations": sorted(new)}])
            asyncio.create_task(self.report_out_of_logic(set(new), g.saved("count"), g.story))
            self.note_sent(new)
        progress, done = goal_progress(g, self.slot_options)
        if progress != self.goal_shown:
            self.goal_shown = progress
            logger.info(f"Goal: {progress}")
        if done and not self.finished_game:
            self.finished_game = True
            await self.send_msgs([{"cmd": "StatusUpdate", "status": ClientStatus.CLIENT_GOAL}])

        await self.tick_hints(g)
        self.tick_huey(g)
        asyncio.create_task(self.tick_world_map(g)) if not self.counting else None
        if not in_level or g.busy():
            return
        if self.pending:
            name, count, again = self.pending
            result = g.result()
            self.pending = None
            if name == "note":
                if result == 2 and self.last_note is not None:  # between two scenes (a fight is starting): show it again soon
                    self.notes.insert(0, self.last_note)
                    self.note_at = now + 1
                self.last_note = None
                return
            if result == 1 and count is not None:
                self.note_item(count - 1)
            if result == 2 and name in (*data.TRAPS, data.CARD_SLOT):  # no Mario or no save on the screen right now
                if name in data.TRAPS and count is not None:
                    # a trap must never hold up the items after it
                    if self.trap_wait[0] != count:
                        self.trap_wait = (count, now)
                    elif now - self.trap_wait[1] > 45:
                        logger.info(f"The {name} could not reach Mario, so it is skipped.")
                        g.set_saved("count", count)
                        return
                self.retry_at = now + 2
                return
            if result == 2 and count is not None:
                if name in data.KEY_ITEMS:  # the game's item table is not there (between two maps): again soon
                    self.retry_at = now + 2
                    return
                if name in THING_KEYS and not again and g.flag(data.TWIST_FLAG_BASE + data.THINGS[THING_KEYS[name]][0]):
                    self.pending = (name, count, True)  # already registered: just add the card
                    g.send(*command_for(name, again=True), new_count=count)
                    return
                if name in data.CARD_FILLER:  # no room for a bonus card: give coins, so that it does not hold up the rest
                    self.pending = ("20 Coins", count, True)
                    g.send("coin", 20, new_count=count)
                    return
                self.retry_at = now + 5
                if not self.warned_full:
                    self.warned_full = True
                    logger.info(f"The game would not accept {name}. Your card deck is probably full, so use or sell a card.")
                return
            self.warned_full = False
        # Roads open only with their path item. Patches from 0.6.0 to 0.8.4 let Paint Stars open roads as in the original
        # game; close any road whose path item has not been received (starting paths come as received items too).
        if self.items_received and g.saved("count") <= len(self.items_received):
            wrong = roads_to_close(g.block(), self.items_received)
            if wrong:
                if not self.roads_told:
                    self.roads_told = True
                    logger.info("Closing roads that a Paint Star opened without their path item (older patch).")
                self.pending = ("extra", None, False)
                g.send("flag", wrong[0] | 0x80000000)
                return
        # Card slots: the start value and one more for each Card Slot delivered so far. A new game starts again at 1.
        if self.slot_options.get("card_slot_shuffle") and 0 < g.card_slots < self.card_slots_wanted(g.saved("count")):
            self.pending = ("extra", None, False)
            g.send("slots", self.card_slots_wanted(g.saved("count")))
            return
        if self.slot_options.get("wizard_always_present", 1):
            for here, beaten in list(zip(data.WIZARD_HERE, data.WIZARD_BEATEN))[:g.medallions]:
                if not g.flag(here) and not g.flag(beaten):
                    self.pending = ("extra", None, False)
                    g.send("flag", here)
                    return
        # The game itself opens the castle after the last star of its story. Do it after as many as this seed asks for.
        if big_stars(g) >= self.slot_options.get("big_paint_stars_needed", 6) and self.course and data.castle_can_open(map_id):
            for flag in data.CASTLE_FLAGS:
                if not g.flag(flag):
                    self.pending = ("extra", None, False)
                    g.send("flag", flag)
                    if flag == data.CASTLE_FLAGS[-1]:
                        logger.info("The way to Black Bowser's Castle is open! Go to the fountain on the town square of Port "
                                    "Prisma and walk up the rainbow. Bring the Washing Machine for the fight against Roy.")
                    return
        if self.notes_dropped and len(self.notes) < 6:
            self.notes.append(hints.note([(f"...and {self.notes_dropped} more!", False)]))
            self.notes_dropped = 0
        if self.notes and now >= self.note_at:
            self.last_note = self.notes.pop(0)
            g.set_note(self.last_note)
            self.pending = ("note", None, False)
            g.send("notify", 0)
            self.note_at = now + 4.5  # one bar at a time: the game reads its text again while it is shown
            return
        if now < self.retry_at:
            return
        count = g.saved("count")
        if count < len(self.items_received):
            name = ITEM_NAMES.get(self.items_received[count].item)
            if name is None:
                logger.warning("Received an unknown item. Is the apworld up to date?")
                g.set_saved("count", count + 1)
                return
            if name == data.CARD_SLOT:
                self.pending = (name, count + 1, False)
                g.send("slots", self.card_slots_wanted(count + 1), new_count=count + 1)
                return
            if name in data.JOKES:
                logger.info(f"You got {name}. {data.JOKES[name]}")
                g.set_saved("count", count + 1)
                self.note_item(count)
                return
            self.pending = (name, count + 1, False)
            if name in data.TRAPS:
                if self.trap_told != count:
                    self.trap_told = count
                    logger.info(f"{name}! {data.TRAPS[name]}")
                g.send("trap", self.slot_options.get("trap_damage", 5), new_count=count + 1)
                self.retry_at = now + 3  # one at a time, so that the next one does not hit while Mario still blinks
                return
            g.send(*command_for(name), new_count=count + 1)
        elif self.extra:
            self.pending = ("extra", None, False)
            g.send(*self.extra.pop(0))


def settings():
    from .world import ColorSplashWorld
    return ColorSplashWorld.settings


def cemu_exe_without_asking() -> str:
    """The configured path, without the file dialog that normally opens when it is missing."""
    return Utils.user_path(str(object.__getattribute__(settings(), "cemu_path")))


def memory_hint() -> int | None:
    try:
        return cemu.memory_hint(cemu.user_folder(cemu_exe_without_asking()))
    except Exception:
        return None  # only an optimisation


def running_patch() -> int:
    """Seed key of the patch in a running game, or 0."""
    try:
        mem = ProcessMemory()
    except NotReady:
        return 0
    try:
        return Game(mem, memory_hint()).patch_key
    except NotReady:
        return 0
    finally:
        mem.close()


async def set_up_game(ctx: ColorSplashContext, force: bool = False) -> None:
    """Install the opened patch into Cemu and start the game."""
    assert ctx.patch is not None
    info = ctx.patch.info
    key = save_key(info["seed_name"], info["slot"])
    try:
        if not force and await asyncio.to_thread(running_patch) == key:
            logger.info("The game is already running with this patch.")
            return
        if await asyncio.to_thread(cemu_pid):
            logger.info("Cemu is open. Save your game and close Cemu. The client then sets it up and starts it again.")
            while await asyncio.to_thread(cemu_pid):
                if ctx.exit_event.is_set():
                    return
                await asyncio.sleep(1)
            await asyncio.sleep(1)  # let Cemu finish writing its settings
        config = settings()
        exe, game = str(config.cemu_path), str(config.game_file)  # asks for the file when it is missing
        folder = cemu.user_folder(exe)
        logger.info(f"Setting up Cemu for {ctx.patch.player_name} ...")
        has_save = None
        title = await asyncio.to_thread(cemu.game_title, game)
        if title != cemu.TITLE:
            logger.error(f"{game} is not the EU (PAL) version of Paper Mario: Color Splash, which this randomizer is "
                         "made for. Set game_file under color_splash_options in host.yaml to your EU .wua, then use /start.")
            return
        if config.separate_saves:
            has_save, put_away = await asyncio.to_thread(cemu.switch_save, folder, f"seed_{key:08x}")
            ctx.own_save = has_save
            if put_away:
                logger.info(f"Your other save was put away in {put_away}. Use /normalsave to get a normal save back.")
        spoiler = await asyncio.to_thread(cemu.install_pack, folder, info["options"], key, ctx.patch.player_name, game,
                                          f"{info['seed_name']}|{info['slot']}")
        for name in await asyncio.to_thread(cemu.enable_pack, folder):
            logger.info(f"Turned off the older pack {name} in Cemu, because both change the same things.")
        if spoiler and ctx.patch.path:
            log = Path(ctx.patch.path).with_suffix(".cards.txt")
            log.write_text("\n".join(["Card and pickup shuffle", *spoiler]), "utf-8")
            logger.info(f"Card shuffle list: {log}")
        if config.auto_start:
            logger.info("Starting the game with your save for this seed." if has_save
                        else "Starting the game. This seed has no save yet, so just start a new game.")
            cemu.start_game(exe, game)
        else:
            logger.info("Cemu is ready. Start the game when you like.")
    except FileNotFoundError as e:
        logger.error(f"File not found: {e}. Check color_splash_options in host.yaml, then use /start.")
    except PermissionError as e:
        logger.error(f"No permission to change {e.filename}. Close Cemu and use /start.")
    except Exception as e:
        logger.exception(e)
        logger.error("Setting up the game failed. Fix the problem above, then use /start.")


async def quick(ctx: ColorSplashContext, mode: str) -> None:
    try:
        patch, port = await asyncio.to_thread(quickstart.prepare, mode, logger.info)
        load_patch(ctx, str(patch))
        for _ in range(60):
            if await asyncio.to_thread(quickstart._listening, port):
                break
            await asyncio.sleep(1)
        else:
            logger.error("The local server did not start. Look at its window for the reason.")
            return
        await ctx.connect(f"localhost:{port}")
    except quickstart.QuickStartError as e:
        logger.error(str(e))
        return
    except Exception as e:
        logger.exception(e)
        return
    await set_up_game(ctx)


def load_patch(ctx: ColorSplashContext, path: str) -> None:
    patch = ColorSplashContainer(path)
    patch.read()
    ctx.patch = patch
    ctx.auth = patch.player_name


async def keep_cemu_log() -> None:
    """Cemu starts log.txt over on every start, which loses what it wrote about a crash. Keep a copy in logs/."""
    await asyncio.sleep(3)  # let a crashing Cemu finish writing
    try:
        source = cemu.user_folder(cemu_exe_without_asking()) / "log.txt"
        if source.exists() and time.time() - source.stat().st_mtime < 600:
            target = Path(Utils.user_path("logs", time.strftime("Cemu_%Y_%m_%d_%H_%M_%S.txt")))
            target.parent.mkdir(parents=True, exist_ok=True)
            await asyncio.to_thread(shutil.copyfile, source, target)
            text = source.read_text("utf-8", "replace")
            if "xception" in text or "rash" in text.split("------- Run title -------")[-1]:
                logger.info(f"Cemu wrote about a crash. Its log is kept in {target}")
    except Exception as e:
        logger.debug(f"Could not keep Cemu's log: {e}")


async def game_loop(ctx: ColorSplashContext, open_memory=ProcessMemory) -> None:
    last_beat, stale = -1, 0
    while not ctx.exit_event.is_set():
        try:
            if ctx.console is None:
                mem = open_memory()
                try:
                    ctx.console = await asyncio.to_thread(Game, mem, memory_hint())
                except Exception:
                    mem.close()
                    raise
                ctx.pending = None
            beat = ctx.console.beat
            stale = stale + 1 if beat == last_beat else 0
            last_beat = beat
            ctx.last_state = ctx.console.summary()
            # the counter only moves while a level or town is running
            await ctx.tick(asyncio.get_running_loop().time(), in_level=stale < 4)
        except NotReady as e:
            if ctx.console:
                ctx.console.mem.close()
                ctx.console = None
                logger.info(f"Cemu was closed or stopped. Last seen: {ctx.last_state}")
                asyncio.create_task(keep_cemu_log())
            ctx.say(str(e))
            await asyncio.sleep(2.5)
        except Exception as e:
            logger.exception(e)
            await asyncio.sleep(3)
        await asyncio.sleep(0.4)


def launch(*args: str) -> None:
    async def main() -> None:
        parser = get_base_parser()
        parser.add_argument("--name", default=None)
        parser.add_argument("--quick", choices=("new", "continue"), default=None)
        parser.add_argument("url", nargs="?", help=f"{SUFFIX} file or archipelago:// link")
        parsed = parser.parse_args(args)
        patch_file = None
        if parsed.url and parsed.url.lower().endswith(SUFFIX) and os.path.isfile(parsed.url):
            patch_file, parsed.url = parsed.url, None
        elif parsed.url:
            from CommonClient import handle_url_arg
            parsed = handle_url_arg(parsed, parser)
        ctx = ColorSplashContext(parsed.connect, parsed.password)
        ctx.auth = parsed.name
        problem = None
        if patch_file:
            try:
                load_patch(ctx, patch_file)
                ctx.server_address = ctx.server_address or ctx.patch.server or None
            except Exception as e:
                problem = f"Could not read {os.path.basename(patch_file)}: {e}"
        if not parsed.quick:
            ctx.server_task = asyncio.create_task(server_loop(ctx), name="server loop")
        if gui_enabled:
            ctx.run_gui()
        ctx.run_cli()
        if problem:
            logger.error(problem)
        elif parsed.quick:
            ctx.setup_task = asyncio.create_task(quick(ctx, parsed.quick), name="quick start")
        elif ctx.patch:
            ctx.setup_task = asyncio.create_task(set_up_game(ctx), name="set up game")
        task = asyncio.create_task(game_loop(ctx), name="game loop")
        await ctx.exit_event.wait()
        if ctx.setup_task:
            ctx.setup_task.cancel()
        await task
        await ctx.shutdown()

    Utils.init_logging("ColorSplashClient", exception_logger="Client")
    import colorama
    colorama.just_fix_windows_console()
    asyncio.run(main())
    colorama.deinit()
