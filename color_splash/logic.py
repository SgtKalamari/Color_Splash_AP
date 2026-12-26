"""Works out which item gets the player further, for the progression hints. Uses the same rules as the generator."""
from argparse import Namespace
from collections.abc import Collection, Iterable
from typing import Any

from BaseClasses import CollectionState, MultiWorld
from worlds.AutoWorld import call_all

from . import data

Place = tuple[int, int]  # player, location


def rebuild(options: dict[str, Any]) -> MultiWorld:
    """This player's world without items, made from the options in the slot data."""
    from .world import ColorSplashWorld
    multiworld = MultiWorld(1)
    multiworld.game[1] = ColorSplashWorld.game
    multiworld.player_name = {1: "Player"}
    multiworld.set_seed(0)
    # the same switches Universal Tracker uses: take the options as they are, and count colorless spots as reachable with Paint
    multiworld.generation_is_fake = True
    multiworld.re_gen_passthrough = {ColorSplashWorld.game: {"options": options}}
    args = Namespace()
    for name, option in ColorSplashWorld.options_dataclass.type_hints.items():
        setattr(args, name, {1: option.from_any(option.default)})
    multiworld.set_options(args)
    multiworld.state = CollectionState(multiworld)
    for step in ("generate_early", "create_regions", "create_items", "set_rules"):
        call_all(multiworld, step)
    for location in multiworld.get_locations(1):  # Things that stay in place are not known to the player yet
        if location.address is not None:
            location.item, location.locked = None, False
    return multiworld


class Planner:
    def __init__(self, options: dict[str, Any]) -> None:
        self.multiworld = rebuild(options)
        self.world = self.multiworld.worlds[1]
        self.names = {code: name for name, code in data.ITEM_IDS.items()}
        self.locations = {loc.address: loc for loc in self.multiworld.get_locations(1) if loc.address is not None}

    def state(self, codes: Iterable[int], start: CollectionState | None = None) -> CollectionState:
        state = start.copy() if start else CollectionState(self.multiworld)
        for code in codes:
            if code in self.names:
                state.collect(self.world.create_item(self.names[code]), True)
        state.sweep_for_advancements([loc for loc in self.multiworld.get_locations(1) if loc.address is None])
        return state

    def open(self, state: CollectionState, missing: Collection[int]) -> set[int]:
        return {a for a in missing if a in self.locations and self.locations[a].can_reach(state)}

    def score(self, state: CollectionState, missing: Collection[int], before: set[int]) -> int:
        """How much a state is better: new checks, and most of all the goal."""
        return len(self.open(state, missing) - before) + 100000 * self.multiworld.completion_condition[1](state)

    def best(self, slot: int, received: Collection[int], missing: Collection[int], items: dict[Place, int],
             hinted: Collection[Place]) -> Place | None:
        """The place of the item that opens the most, out of `items` (place -> item of this player). Prefers items that can
        be reached now. Items the player already has a hint for count as found, as soon as they can be reached."""
        have, left = list(received), dict(items)
        while True:
            state = self.state(have)
            now = self.open(state, missing)
            soon = [p for p in left if p in hinted and (p[0] != slot or p[1] in now)]
            if not soon:
                break
            have += [left.pop(p) for p in soon]
        left = {p: code for p, code in left.items() if p not in hinted}
        here = [p for p in sorted(left) if p[0] == slot and p[1] in now]
        away = [p for p in sorted(left) if p[0] != slot]  # whether other players can reach them is not known
        for places in (here, away):
            found = self.single(state, now, missing, places, left) or self.group(state, now, missing, places, left)
            if found:
                return found
        return next(iter(here or away or sorted(left)), None)

    def single(self, state: CollectionState, now: set[int], missing: Collection[int], places: list[Place],
               items: dict[Place, int]) -> Place | None:
        gain, seen = {}, {}
        for place in places:
            code = items[place]
            if code not in seen:
                seen[code] = self.score(self.state([code], state), missing, now)
            gain[place] = seen[code]
        top = max(places, key=gain.get, default=None)
        return top if top is not None and gain[top] > 0 else None

    def group(self, state: CollectionState, now: set[int], missing: Collection[int], places: list[Place],
              items: dict[Place, int]) -> Place | None:
        """No single item helps, so find a few that do together."""
        needed = list(places)
        if not needed or not self.score(self.state([items[p] for p in needed], state), missing, now):
            return None
        for place in places:
            fewer = [p for p in needed if p != place]
            if self.score(self.state([items[p] for p in fewer], state), missing, now):
                needed = fewer
        return needed[0]
