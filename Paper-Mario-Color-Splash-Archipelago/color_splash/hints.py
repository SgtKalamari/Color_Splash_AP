"""Hints that the Know-It-All Toad sells: which ones there are, and how he says them."""
import random
import struct
import textwrap
from collections.abc import Collection
from typing import Any

PAGE = bytes.fromhex("000e000000040000")  # wait for a button, then clear the window
YES_NO = bytes.fromhex("000e00030000001400000001" "0000012c000a" "007900650073006e006f")
LINE, LINES = 34, 3
ADVANCEMENT = 0b001


def encode(text: str) -> bytes:
    """The game's text format: UTF-16, wrapped by hand, a few lines per page. Its font has no unusual characters."""
    text = "".join(c if " " <= c <= "~" or "\u00a1" <= c <= "\u00ff" else "?" for c in text)
    lines = textwrap.wrap(text, LINE)
    pages = ["\n".join(lines[i:i + LINES]) for i in range(0, len(lines), LINES)]
    return PAGE.join(p.encode("utf-16-be") for p in pages)


def question(price: int) -> bytes:
    return encode(f"I sense something hidden! For {price} coins I will tell you what and where. Deal?") + YES_NO


def question_of_two() -> bytes:
    """Asks which kind of hint it shall be. The list of answers is a line of the Toad that only exists in our patch."""
    label = "TN_PortArea_MonoSiri30".encode("utf-16-be")
    body = struct.pack(">IIH", 2, 300, len(label)) + label  # 2 = the answer when the player presses B
    return (encode("I sense many hidden things! Do you want to hear about any of them, or about one that gets you further?")
            + struct.pack(">HHHH", 0xE, 3, 0, len(body)) + body)


def answers(random_price: int, progress_price: int) -> bytes:
    tab = struct.pack(">HHHH", 0xE, 3, 5, 0)
    lines = [("Random hint", random_price), ("Progress hint", progress_price)]
    return b"".join(name.encode("utf-16-be") + tab + f"{price} coins\n".encode("utf-16-be") for name, price in lines
                    ) + "No, thanks".encode("utf-16-be")


def hinted(ctx: Any) -> set[tuple[int, int]]:
    """(player, location) of all hints the server knows for this player."""
    return {(h["finding_player"], h["location"]) for h in ctx.stored_data.get(f"_read_hints_{ctx.team}_{ctx.slot}") or ()}


def own_items(ctx: Any, elsewhere: Collection[list[int]]) -> dict[tuple[int, int], tuple[int, int]]:
    """This player's progression items that were not found yet, wherever they are."""
    got = {(i.player, i.location) for i in ctx.items_received}
    items = {(ctx.slot, loc): (info.item, info.player) for loc, info in ctx.locations_info.items()
             if loc in ctx.missing_locations and info.flags & ADVANCEMENT and info.player == ctx.slot}
    return items | {(player, loc): (item, ctx.slot) for player, loc, item in elsewhere if (player, loc) not in got}


def candidates(ctx: Any, elsewhere: Collection[list[int]], sold: Collection[tuple[int, int]]) -> dict[tuple[int, int], tuple[int, int]]:
    """(player, location) -> (item, owner) of every progression item worth a hint: this player's own ones wherever they
    are, or when none are left, those of other players in this world."""
    known = hinted(ctx) | set(sold) | {(i.player, i.location) for i in ctx.items_received}
    mine = own_items(ctx, elsewhere)
    here = {(ctx.slot, loc): (info.item, info.player) for loc, info in ctx.locations_info.items()
            if loc in ctx.missing_locations and info.flags & ADVANCEMENT}
    for pool in (mine, here):
        pool = {k: v for k, v in pool.items() if k not in known}
        if pool:
            return pool
    return {}


ORANGE, GRAY = bytes.fromhex("ff5b0aff"), bytes.fromhex("3c3c3cff")  # the colors of the game's "You got ...!"


def colored(text: str, color: bytes = ORANGE) -> bytes:
    tag = lambda c: struct.pack(">HHHH", 0xE, 0, 3, 4) + c
    return tag(color) + plain(text) + tag(GRAY)


def plain(text: str) -> bytes:
    return "".join(c if " " <= c <= "~" or "\u00a1" <= c <= "\u00ff" else "?" for c in text).encode("utf-16-be")


def note(parts: list[tuple[str, bool]]) -> bytes:
    """A message for the achievement bar: two short lines at most. Parts marked True are shown in color."""
    length = sum(len(t) for t, _ in parts)
    if length > 64:  # shorten the longest part
        i = max(range(len(parts)), key=lambda k: len(parts[k][0]))
        t, c = parts[i]
        parts[i] = (t[:max(4, len(t) - (length - 62))] + "..", c)
    lines: list[list[tuple[str, bool]]] = [[]]
    width = 0
    for text, color in parts:
        for n, word in enumerate(text.split(" ")):
            piece = (" " if n and width else "") + word
            if width + len(piece) > 34 and width:
                lines.append([]); piece, width = word, 0
            lines[-1].append((piece, color))
            width += len(piece)
    out = []
    for segs in lines:
        runs: list[list] = []
        for text, color in segs:
            if runs and runs[-1][1] == color:
                runs[-1][0] += text
            else:
                runs.append([text, color])
        out.append(b"".join(colored(t) if c else plain(t) for t, c in runs))
    return "\n".encode("utf-16-be").join(out)


def remembered(ctx: Any) -> dict[tuple[int, int], tuple[int, int]]:
    """(player, location) -> (item, owner) of the hints this player has and still can use: for own items, or when there
    are none, for items of other players in this world."""
    known = [h for h in ctx.stored_data.get(f"_read_hints_{ctx.team}_{ctx.slot}") or () if not h["found"]]
    got = {(i.player, i.location) for i in ctx.items_received} | {(ctx.slot, loc) for loc in ctx.checked_locations}
    known = [h for h in known if (h["finding_player"], h["location"]) not in got]
    for mine in (True, False):
        pool = {(h["finding_player"], h["location"]): (h["item"], h["receiving_player"]) for h in known
                if (h["receiving_player"] == ctx.slot) == mine}
        if pool:
            return pool
    return {}


def describe(ctx: Any, place: tuple[int, int], what: tuple[int, int], intro: str = "I see it clearly now...") -> bytes:
    (finder, loc), (item, owner) = place, what
    whose = "Your" if owner == ctx.slot else f"{ctx.player_names[owner]}'s"
    name, spot = ctx.item_names.lookup_in_slot(item, owner), ctx.location_names.lookup_in_slot(loc, finder)
    where = "" if finder == ctx.slot else f"in {ctx.player_names[finder]}'s world, "
    return (encode(intro) + PAGE + encode(f"{whose} {name} is hidden {where}at this place:")
            + PAGE + encode(f"{spot}."))


rng = random.Random()  # own generator, because the tracker's world generation seeds the global one
