"""Static game data. No Archipelago imports, so the client and tools can share it."""
import json
import pkgutil
import re
from collections.abc import Collection
from typing import Any

LEVELS = {
    "TN": "Port Prisma", "R1": "Ruddy Road", "R2": "Cherry Lake", "R3": "Redpepper Volcano", "R4": "Redpepper Crater",
    "RB": "The Crimson Tower", "Y1": "Daffodil Peak", "Y2": "Sunglow Ridge", "Y3": "Chateau Chanterelle",
    "Y4": "Mustard Cafe", "YB": "The Golden Coliseum", "B1": "Indigo Underground", "B2": "Bloo Bay Beach",
    "B3": "Dark Bloo Inn", "B4": "Cobalt Base", "BB": "Fort Cobalt", "G1": "Mondo Woods", "G2": "Sacred Forest",
    "G3": "Green Energy Plant", "G4": "Mossrock Theater", "GB": "The Emerald Circus", "O1": "Marmalade Valley",
    "O2": "Kiwano Temple", "O3": "Toad Trainworks", "O4": "Tangerino Grill", "OB": "Sunset Express",
    "V1": "Plum Park", "V2": "Violet Passage", "V3": "Vortex Island", "V4": "Lighthouse Island", "VB": "Fortune Island",
    "KP": "Black Bowser's Castle",
}

# Random start: the first map of a level and the entrance the world map uses for it (data_wld_base.elf, c_nodeData).
# The patch has the same list in the same order; the pack gets the position + 1 (0 = Port Prisma).
START_LEVELS = {
    "R1": ("Fld_R1_Tutorial", "Bero_W01"), "R2": ("Fld_R2_LakeGate", "Bero_W01"),
    "R3": ("Fld_R3_MagmaEntrance", "Bero_W01"), "R4": ("Fld_R4_UpDownRock", "Bero_W01"),
    "Y1": ("Fld_Y1_MountainGate", "Bero_W01"), "Y2": ("Fld_Y2_GiantGate", "Bero_W01"),
    "Y4": ("Fld_Y4_DesertCafe", "Bero_W01"), "B1": ("Fld_B1_CaveEntrance", "Bero_W01"),
    "B2": ("Fld_B2_BigWave", "Bero_SW01"), "B3": ("Fld_B3_OutSide", "Bero_S01"), "B4": ("Fld_B4_BaseGate", "Bero_W01"),
    "O1": ("Fld_O1_DigSite", "Bero_W01"), "O2": ("Fld_O2_TogeEntrance", "Bero_W01"), "O3": ("Fld_O3_OutSide", "Bero_S01"),
    "O4": ("Fld_O4_TheRestaurant", "Bero_S01"), "G1": ("Fld_G1_ForestEntrance", "Bero_E01"),
    "G2": ("Fld_G2_BigTurnip", "Bero_W01"), "G3": ("Fld_G3_LabOutside", "Bero_W01"),
    "G4": ("Fld_G4_ForestEntrance", "Bero_W01"), "V1": ("Fld_V1_GardenEntrance", "Bero_S01"),
    "V2": ("Fld_V2_VioletPort", "Bero_W01"),
}

# World-map paths in the game's own flag order (GF_WM_T1_to_B1 = flag 5622 ... GF_WM_V4_to_VB = 5661).
WM_FLAG_BASE = 5622
PATHS = [
    ("TN", "B1"), ("R1", "R2"), ("R1", "B1"), ("R2", "RB"), ("R2", "B2"), ("R3", "R4"), ("R3", "V2"), ("R4", "V3"),
    ("R4", "O3"), ("Y1", "Y2"), ("Y1", "R1"), ("Y2", "Y3"), ("Y3", "O1"), ("Y3", "G1"), ("Y4", "O3"), ("B1", "Y1"),
    ("B1", "B2"), ("B2", "Y2"), ("B3", "V1"), ("B4", "BB"), ("G1", "G2"), ("G1", "B3"), ("G2", "G3"), ("G2", "B4"),
    ("G2", "Y4"), ("G3", "G4"), ("G4", "GB"), ("G4", "O4"), ("G4", "V4"), ("O1", "O2"), ("O2", "O3"), ("O2", "R3"),
    ("O2", "YB"), ("O3", "O4"), ("O4", "OB"), ("V1", "V2"), ("V1", "B2"), ("V2", "V3"), ("V3", "V4"), ("V4", "VB"),
]

# Flag that is set when the star of each path has been collected, in the order of PATHS.
PATH_STARS = [
    8023, 10200, 10209, 10410, 10405, 10601, 10600, 10800, 10801, 11203,
    11204, 11405, 11601, 11602, 11800, 8202, 8203, 8404, 8600, 8802,
    12200, 12201, 12416, 12401, 12400, 12600, 12803, 12807, 12806, 9204,
    9400, 9401, 9402, 9601, 9800, 13202, 13201, 13400, 13600, 13800,
]

# GF_TWIST_REAL_* flags start at 206. Index = position in the "Thing picked up" bit field.
TWIST_FLAG_BASE = 206
# internal name: (bit, display name, level it is found in)
THINGS = {
    "EXTINGUISHER": (0, "Fire Extinguisher", "R1"), "LEMON": (1, "Lemon", "B1"), "BONE": (2, "Bone", "O1"),
    "FAN": (3, "Fan", "R2"), "LOUPE": (4, "Magnifying Glass", "TN"), "INSTANT_CAMERA": (5, "Instant Camera", "B4"),
    "TUB": (6, "Basin", "BB"), "OPENER": (7, "Bottle Opener", "YB"), "TEAPOT": (8, "Teapot", "V1"),
    "BATTERY": (9, "Battery", "V2"), "COMPASS": (10, "Compass", "V2"), "CORK": (11, "Cork", "V3"),
    "WASHER": (12, "Washing Machine", "V3"), "BULB": (14, "Lightbulb", "V4"),
    "SALT_AND_PEPPER": (15, "Salt and Pepper", "VB"), "BRAZIER": (16, "Charcoal Grill", "VB"),
    "TURNIP": (17, "Turnip", "G2"), "PLUNGER": (18, "Plunger", "TN"), "DRYER": (19, "Hair Dryer", "R4"),
    "ICE_PICK": (20, "Ice Pick", "YB"), "LUCKYCAT": (21, "Cat-o-Luck", "RB"), "MIRROR_BALL": (22, "Disco Ball", "GB"),
    "PIGGY_BANK": (24, "Piggy Bank", "Y3"), "BALLOON": (25, "Balloons", "V1"),
    "KANADUCHI": (27, "Claw Hammer", "G3"), "RECORDER": (28, "Recorder", "G3"), "MEGAPHONE": (29, "Megaphone", "O3"),
}
WASHER_EU_BIT = 13  # regional variant of the washing machine, counts as the same check

BIG_STARS = {  # colour: (flag, level)
    "Red": (7, "RB"), "Yellow": (8, "YB"), "Blue": (9, "BB"), "Green": (10, "GB"), "Violet": (11, "VB"), "Orange": (12, "OB"),
}
GOAL_FLAG = 154  # GF_EXT_GameClear
CASTLE_FLAGS = [6308, 6353]  # GF_TN_RainbowAppear, GF_TN_ShowFountainCenter: the way to Black Bowser's Castle

GOALS = ("black_bowser", "big_paint_stars", "roshambo_temples")
OLD_GOALS = [GOALS[:1], GOALS[1:2], GOALS[2:], GOALS[1:]]  # 0.5.0 had one number for them


def goals(value: Any) -> set[str]:
    """The goals of a seed or a YAML file, whatever version it is from."""
    if isinstance(value, int):
        return set(OLD_GOALS[value])
    names = [value] if isinstance(value, str) else value
    found = {n for name in names for n in (GOALS[1:] if name == "stars_and_temples" else [name]) if n}
    return found or {GOALS[0]}


def castle_can_open(map_id: str) -> bool:
    """Whether the way to the castle may appear now: not on the town square and not where a Big Paint Star is won,
    because the story scenes that follow a star play there."""
    level = map_id[4:6]
    return (map_id.startswith("Fld_") and level in LEVELS and level != "KP" and level not in [v[1] for v in BIG_STARS.values()]
            and map_id != "Fld_TN_" and not map_id.startswith("Fld_TN_RedArea") and not (level == "TN" and "MR" in map_id))

# Permanent one-off pickups. The player keeps the original item too, because its level needs it.
KEEPSAKES = {
    "Cherry Lake - Shoes": (10412, "R2"), "Cherry Lake - Pants": (10414, "R2"), "Cherry Lake - Tunic": (10415, "R2"),
    "Cherry Lake - Book": (10416, "R2"), "Fortune Island - Snifit Letter": (14047, "VB"),
    "Sunset Express - Trunk Key": (10006, "OB"),
    "Chateau Chanterelle - Sharp Spike": (6563, "Y3"),  # GF_Y3_TogezoKey_FLG, from 0.9.1
}
SPIKE = "Sharp Spike"  # opens Kiwano Temple; the game hands it out in the Toad's room at Chateau Chanterelle
SPIKE_PLACE = "Chateau Chanterelle - Sharp Spike"
SPIKE_FLAG = 6563
# Key Item Shuffle: those key items as items of the pool. Picking one up then gives the check only (the patch stops the
# game from adding it), and the item itself comes from the multiworld. name: (game's key name, level, its pickup)
KEY_ITEMS = {
    "Toad's Shoes": ("KEY_R2_KINOPIO_SHOES", "R2", "Cherry Lake - Shoes"),
    "Toad's Pants": ("KEY_R2_KINOPIO_PANTS", "R2", "Cherry Lake - Pants"),
    "Toad's Tunic": ("KEY_R2_KINOPIO_TUNIC", "R2", "Cherry Lake - Tunic"),
    "Toad's Book": ("KEY_R2_KINOPIO_BOOK", "R2", "Cherry Lake - Book"),
    "Snifit Letter": ("KEY_VB_MUC_LETTER", "VB", "Fortune Island - Snifit Letter"),
    "Trunk Key": ("KEY_OB_TRUNK_KEY", "OB", "Sunset Express - Trunk Key"),
    SPIKE: ("KEY_Y3_TOGEZO_STING", "O2", SPIKE_PLACE),  # needed in Kiwano Temple, found at Chateau Chanterelle
}


def key_items_for(levels: Collection[str], pickup: str = "", active: Collection[str] | None = None) -> list[str]:
    """The key items (of `active`, all by default) a check in these levels may need. Which check needs which is not
    known, so a check asks for all of its levels' key items, except a pickup itself, which asks only for the others."""
    return [n for n, (_, lv, place) in KEY_ITEMS.items()
            if lv in levels and place != pickup and (active is None or n in active)]

# Filler: display name -> (command, value)
FILLER = {
    "50 Coins": ("coin", 50), "100 Coins": ("coin", 100),
    "Mushroom Card": ("give", "PNL_KINOKO_100"), "Big Mushroom Card": ("give", "PNL_BIG_KINOKO_100"),
    "1-Up Mushroom Card": ("give", "PNL_1UP_KINOKO_100"), "Fire Flower Card": ("give", "PNL_FIRE_FLOWER_100"),
    "Ice Flower Card": ("give", "PNL_ICE_FLOWER_100"), "POW Block Card": ("give", "PNL_POW_BLOCK_100"),
    "Hammer x3 Card": ("give", "PNL_HAMMERX3_100"), "Line Jump Card": ("give", "PNL_LINE_JUMP_100"),
    "5 Coins": ("coin", 5), "10 Coins": ("coin", 10), "20 Coins": ("coin", 20),
}
# Filler that does nothing, only to be laughed at, and traps that hurt Mario like a stage hazard.
JOKES = {
    "Paint Thinner": "It thins your paint. Your paint was already thin enough.",
    "Paint Remover": "Huey refuses to look at it.",
    "Dried-Up Paint Can": "Rattles a little when shaken. That is the whole feature.",
    "Colorless Crayon": "Draws exactly as well as it sounds.",
    "Beige Paint": "Prism Island has never been this neutral.",
    "Wet Paint Sign": "You touched it anyway, didn't you?",
    "Slurp Guy Straw": "Still sticky. Do not ask what with.",
    "Leaky Bucket": "Holds paint for up to half a second.",
    "Single Bristle Brush": "For very, very detailed work.",
    "Huey's Spare Lid": "He says it does not fit anymore.",
}
TRAPS = {"Spike Trap": "Ouch! Spikes!", "Magma Splash Trap": "Hot hot hot!", "Falling Rock Trap": "Watch your head!"}
CARD_FILLER = [n for n, v in FILLER.items() if v[0] == "give"]
COIN_FILLER = [n for n, v in FILLER.items() if v[0] == "coin"]
MAX_CARD_FILLER = 40  # the deck only holds 99 cards

# Field abilities for the ability lock, in the bit order the patch uses.
ABILITIES = ["Jump", "Hammer", "Paint", "Cutout"]

# Roshambo Temples. Each lies on the road between two levels and shows up once you have that many medallions.
MEDALLION = "Roshambo Medallion"
TEMPLE_ROADS = [("R2", "B2"), ("O1", "O2"), ("G2", "Y4"), ("V1", "V2"), ("R3", "V2"), ("R4", "V3"), ("G4", "O4"), ("G4", "V4")]
WIZARD_BEATEN = [5973 + 6 * i for i in range(8)]  # GF_J1_JankenClear_FLG ...
WIZARD_HERE = [5975 + 6 * i for i in range(8)]  # GF_J1_JankenMajinAppear_FLG ...

BASE_ID = 0x50C5000


def path_item(a: str, b: str) -> str:
    return f"Path: {LEVELS[a]} - {LEVELS[b]}"


def path_location(a: str, b: str) -> str:
    return f"{LEVELS[a]} - Paint Star to {LEVELS[b]}"


def thing_location(key: str) -> str:
    _, name, level = THINGS[key]
    return f"{LEVELS[level]} - {name}"


def star_location(colour: str) -> str:
    return f"{LEVELS[BIG_STARS[colour][1]]} - Big {colour} Paint Star"


def wizard_location(number: int) -> str:
    return f"Roshambo Temple {number} - Rock Paper Wizard"


# ---- ids: stable, never reorder ----
ITEM_IDS = {path_item(a, b): BASE_ID + i for i, (a, b) in enumerate(PATHS)}
ITEM_IDS.update({v[1]: BASE_ID + 100 + v[0] for v in THINGS.values()})
ITEM_IDS.update({n: BASE_ID + 200 + i for i, n in enumerate(FILLER)})
LOCATION_IDS = {path_location(a, b): BASE_ID + i for i, (a, b) in enumerate(PATHS)}
LOCATION_IDS.update({thing_location(k): BASE_ID + 100 + v[0] for k, v in THINGS.items()})
LOCATION_IDS.update({star_location(c): BASE_ID + 200 + i for i, c in enumerate(BIG_STARS)})
LOCATION_IDS.update({n: BASE_ID + 300 + i for i, n in enumerate(KEEPSAKES)})

LOCATION_LEVEL = {path_location(a, b): a for a, b in PATHS}
LOCATION_LEVEL.update({thing_location(k): v[2] for k, v in THINGS.items()})
LOCATION_LEVEL.update({star_location(c): v[1] for c, v in BIG_STARS.items()})
LOCATION_LEVEL.update({n: v[1] for n, v in KEEPSAKES.items()})

# ---- logic: location -> (Things needed, other levels that must be reachable) ----
_P = path_location
_T = thing_location
_S = star_location
REQUIRES = {
    _P("B1", "Y1"): (["PLUNGER"], []), _P("B1", "B2"): (["PLUNGER"], []), _T("LEMON"): (["PLUNGER"], []),
    _P("B2", "Y2"): (["FAN"], []), _P("B3", "V1"): (["TEAPOT"], []),
    _P("B4", "BB"): ([], ["VB"]), _T("INSTANT_CAMERA"): ([], ["VB"]),
    _P("Y2", "Y3"): ([], ["R1", "Y1"]), _P("Y3", "G1"): (["BONE"], ["O1"]), _T("PIGGY_BANK"): (["BONE"], ["O1"]),
    _P("O1", "O2"): ([], ["Y3"]), _T("BONE"): ([], ["Y3"]), SPIKE_PLACE: (["BONE"], ["O1"]),
    _P("O2", "O3"): ([], ["Y3"]), _P("O2", "R3"): ([], ["Y3"]), _P("O2", "YB"): ([], ["Y3"]),
    _P("R3", "V2"): (["TUB"], ["BB"]), _P("R3", "R4"): (["TUB", "OPENER"], ["BB"]),
    _P("G2", "G3"): (["LOUPE"], []), _P("G2", "B4"): (["LOUPE"], []), _P("G2", "Y4"): (["LOUPE"], []),
    _T("TURNIP"): (["LOUPE"], []), _P("G3", "G4"): (["BATTERY"], []),
    _T("KANADUCHI"): (["BATTERY"], []), _T("RECORDER"): (["BATTERY"], []),
    _P("O4", "OB"): (["DRYER", "ICE_PICK", "LEMON", "SALT_AND_PEPPER", "BRAZIER"], []),
    _P("V1", "V2"): (["TEAPOT"], []), _P("V1", "B2"): (["TEAPOT"], []),
    _P("V2", "V3"): (["FAN", "COMPASS"], []), _T("COMPASS"): (["FAN"], []), _T("BATTERY"): (["FAN"], []),
    _P("V3", "V4"): (["CORK"], []), _T("WASHER"): (["CORK"], []), _P("V4", "VB"): (["BULB"], []),
    _S("Red"): (["EXTINGUISHER"], []), _T("LUCKYCAT"): (["EXTINGUISHER"], []),
    _S("Yellow"): (["BONE"], ["G2", "V2"]), _S("Orange"): (["MEGAPHONE", "CORK"], ["R4"]),
    _S("Blue"): (["BALLOON"], []), _S("Green"): (["ICE_PICK", "MIRROR_BALL"], []),
    _S("Violet"): (["INSTANT_CAMERA"], []), _T("SALT_AND_PEPPER"): (["INSTANT_CAMERA"], []),
    _T("BRAZIER"): (["INSTANT_CAMERA"], []),
}
# 0.9.18: what the walkthroughs say the vanilla game needs across levels. Only ever added to what is above, so the logic
# gets stricter and never looser. Rescue Squads: a formation needs every member, so every level that holds one of them.
SQUAD_NEED = {
    "Violet": ["R1", "Y1", "Y2", "B2"],  # Ruddy Road staircase: the Paint Star to Indigo Underground, Fire Extinguisher
    "Yellow": ["G2", "V1", "YB", "Y4", "V2", "R3"],  # Sacred Forest: pulls the Turnip, opens the rest of the forest
    "Blue": ["O2", "V2", "BB", "V4", "O4", "O3"],  # Kiwano Temple track for the train; the last one waits for the train
    "Red": ["GB", "OB", "R3", "R4", "G3", "G4", "G2"],  # the audience at The Emerald Circus
}
MORE_REQUIRES = {
    _P("R1", "B1"): ([], SQUAD_NEED["Violet"]), _T("EXTINGUISHER"): ([], SQUAD_NEED["Violet"]),
    # The Crimson Tower opens for the three chosen Toads (Cherry Lake, Daffodil Peak, Bloo Bay Beach; that one needs the Fan)
    _S("Red"): (["FAN"], ["R2", "Y1", "B2"]), _T("LUCKYCAT"): (["FAN"], ["R2", "Y1", "B2"]),
    # Cherry Lake: the Fan stops the wind for the first Paint Star, and the Justice Toad's star comes after that one
    _P("R2", "RB"): (["FAN"], []), _P("R2", "B2"): (["FAN"], []),
    # Chateau Chanterelle: the professor has to be found in Mondo Woods before the pipe behind the barn
    _P("Y3", "O1"): ([], ["G1"]), _T("PIGGY_BANK"): ([], ["G1"]),
    # Kiwano Temple's third Paint Star: the Blue Rescue Squad track, after Mustard Cafe
    _P("O2", "O3"): ([], SQUAD_NEED["Blue"] + ["Y4"]),
    _S("Orange"): ([], SQUAD_NEED["Blue"]), "Sunset Express - Trunk Key": ([], SQUAD_NEED["Blue"]),
    _P("O4", "OB"): ([], ["O3"]),
    _P("G2", "B4"): ([], SQUAD_NEED["Yellow"]), _P("G2", "G3"): ([], SQUAD_NEED["Yellow"]),
    _T("TURNIP"): ([], SQUAD_NEED["Yellow"]),
    _S("Green"): ([], SQUAD_NEED["Red"] + ["B3"]),  # and something from Dark Bloo Inn for the caged Yoshis
    _P("V3", "V4"): (["WASHER"], []),  # the Washing Machine stops the vortex
    # 0.9.22: the harbour Toad's Magnifying Glass in Port Prisma comes with Huey's hint about the tiny pipe in Sacred
    # Forest (TN_PortArea's loupe scripts, as_navigator_hint_G), not from the start as the tracker showed
    _T("LOUPE"): ([], ["G2"]),
    # 0.9.29, from a player: Port Prisma's Paint Star to Indigo Underground needs the bridge Toad, who waits at the gate
    # of The Crimson Tower (RB_TowerGate_BridgeKinopio, GF_EXT_RB_BridgeKinopio_MoveTown)
    _P("TN", "B1"): ([], ["RB"]),
}
for _name, (_things, _levels) in MORE_REQUIRES.items():
    _old = REQUIRES.get(_name, ([], []))
    REQUIRES[_name] = (sorted({*_old[0], *_things}), sorted({*_old[1], *_levels} - {LOCATION_LEVEL[_name]}))
# Checks that open only once a Big Paint Star is back (location -> colours). Seen in play: the Paint Star in Mondo Woods
# that leads to Dark Bloo Inn waits for the Big Yellow Paint Star (0.9.2). Mustard Cafe -> Toad Trainworks (0.9.4): the
# sinkhole is coloured by the Big Violet Paint Star. Sunglow Ridge's gate by the Red one. Redpepper Volcano: the
# Draggadon by the Orange one (0.9.18).
STAR_NEEDS = {_P("G1", "B3"): ["Yellow"], _P("Y4", "O3"): ["Yellow", "Violet"], _P("Y2", "Y3"): ["Red"],
              _P("R3", "R4"): ["Orange"], _P("R3", "V2"): ["Orange"]}
# Big Paint Stars that open most of a level: every check of the level needs them, except the first visit, the Rescue
# Squad Toads and the optional checks on the maps before the obstacle. Sunglow Ridge: everything past its giant gate
# (0.9.35, a player's report: the Log Factory's spots were in logic before the Big Red Paint Star).
STAR_GATES = {"Y2": (["Red"], {"GiantGate"})}
# When exactly these open up is not confirmed, so they never hold anything required.
UNCERTAIN = [_P("TN", "B1"), _T("PLUNGER"), _T("LOUPE"), _T("WASHER"), _T("BULB"), _T("SALT_AND_PEPPER"), _T("BRAZIER")]

# ---- optional checks ----
# kind, level, map, label, flag, may hold something required, already done when the opening is skipped
SANITY = [tuple(x) for x in json.loads(pkgutil.get_data(__package__, "sanity.json"))]
CF_BASE = 20000  # flags from here on only last until another level is entered


def _map_name(name: str) -> str:
    return re.sub(r"(?<=[a-z])(?=[A-Z0-9])", " ", name).replace("_", " ")


COINS, SPOTS = {}, {}  # location name -> row of SANITY
for _row in SANITY:
    (COINS if _row[0] == "coin" else SPOTS)[f"{LEVELS[_row[1]]} - {_map_name(_row[2])}: {_row[3]}"] = _row

# Rescue Squads: (squad, number of its first two-bit state, [(name, levels where this Toad is found)]).
# None means the exact level is not confirmed. Then every level that is known to have one of the squad is required.
_BB, _OB = ["BB"], ["OB"]
SQUADS = {
    "Violet": [("Captain", ["R1"]), ("Toad 1", ["Y1"]), ("Toad 2", ["Y2"]), ("Toad 3", ["B2"])],
    "Green": [("Captain", ["B1"])] + [(f"Toad {i}", ["B1"]) for i in range(1, 7)],
    "Yellow": [("Captain", ["G2"]), ("Toad 1", ["V1"]), ("Toad 2", ["YB"]), ("Toad 3", ["YB"], False), ("Toad 4", ["YB"], False),
               ("Toad 5", ["Y4"])] + [(f"Toad {i}", ["V2"]) for i in range(6, 11)] + [("Toad 11", ["R3"])],
    "Blue": [("Captain", ["O2"]), ("Toad 1", ["V2"], False)] + [(f"Toad {i}", _BB) for i in range(2, 11)]
            + [("Toads 11 to 16", _BB)] + [(f"Toad {i}", _BB) for i in range(17, 22)]
            + [("Toad 22", ["V4"]), ("Toad 23", ["O4"])],
    "Red": [("Captain", ["GB"]), ("Toad 1", _OB), ("Toad 2", _OB), ("Toads 3 to 32", _OB)]
           + [(f"Toad {i}", _OB) for i in range(33, 37)] + [(f"Toad {i}", _OB, False) for i in range(37, 43)]
           + [("Toad 43", ["R3"], False), ("Toad 44", ["R4"]), ("Toad 45", ["R4"]), ("Toad 46", ["G3"], False),
              ("Toad 47", ["G4"], False), ("Toad 48", ["G4"], False), ("Toad 49", ["G2"], False)],
}
SQUAD_LEVELS = {
    "Yellow": ["G2", "V1", "YB", "Y4", "V2", "R3", "B4", "G4", "RB"], "Blue": ["O2", "BB", "V4", "O4", "V2"],
    "Red": ["GB", "OB", "G3", "G4", "R3", "R4", "O4", "R2", "G2"],
}
RESCUE_BASE = 792  # GS_RescueTeamParam_Start: 16 bytes per squad, two bits per entry
TOADS = {}  # location name -> (squad index, entry index, levels, confirmed)
for _i, (_squad, _members) in enumerate(SQUADS.items()):
    # (name, levels) as seen in the game data; (name, levels, False): where the Super Mario Wiki lists the member, not
    # checked in the game data, so such a Toad never holds anything required (0.9.22, before: every level of the squad)
    for _k, (_name, _levels, *_sure) in enumerate(_members):
        TOADS[f"{_squad} Rescue Squad - {_name}"] = (_i, _k, _levels or SQUAD_LEVELS[_squad],
                                                     _levels is not None and (_sure or [True])[0])

# First visits need no ability. They only exist with the ability lock.
VISIT_FLAGS = dict(zip("TN R1 R2 R3 R4 RB B1 B2 B3 B4 BB Y1 Y2 Y3 Y4 YB O1 O2 O3 O4 OB G1 G2 G3 G4 GB V1 V2 V3 V4 VB".split(),
                       range(75, 106)))
VISITS = {f"{LEVELS[k]} - First Visit": (k, None) for k in VISIT_FLAGS if k != "TN"}
VISITS["Port Prisma - Harbor Visit"] = ("TN", "Fld_TN_PortArea")
VISITS["Port Prisma - Town Square Visit"] = ("TN", "Fld_TN_RedArea")
VISITS["Port Prisma - West Side Visit"] = ("TN", "Fld_TN_BlueArea")
VISITS["Port Prisma - East Side Visit"] = ("TN", "Fld_TN_YellowArea")
UNCERTAIN_VISITS = ["Port Prisma - West Side Visit", "Port Prisma - East Side Visit"]

ITEM_IDS.update({n: BASE_ID + 400 + i for i, n in enumerate(ABILITIES)})
ITEM_IDS[MEDALLION] = BASE_ID + 410
ITEM_IDS.update({n: BASE_ID + 420 + i for i, n in enumerate(JOKES)})
ITEM_IDS.update({n: BASE_ID + 440 + i for i, n in enumerate(TRAPS)})
WIZARDS = {wizard_location(i + 1): i for i in range(8)}
LOCATION_IDS.update({n: BASE_ID + 400 + i for n, i in WIZARDS.items()})
for _start, _names in ((1000, COINS), (4000, SPOTS), (8000, TOADS), (9000, VISITS)):
    LOCATION_IDS.update({n: BASE_ID + _start + i for i, n in enumerate(_names)})

# Card slots: the game's three card slot upgrades (IC_PANEL_CASE) and where they are. With card slot shuffle the patch
# keeps them from raising the slots and sets a free bit of the save instead (the flags word only has bits 2 and 3 free,
# because its low byte with the magic number tells our saves apart). Slots: pouch + 0x41C.
CARD_SLOT = "Card Slot"
CARD_CASES = {"Cherry Lake - Card Slot from a Shy Guy": "R2", "Sacred Forest - Card Slot from Kamek": "G2",
              "Dark Bloo Inn - Card Slot at Tea Time": "B3"}
CARD_CASE_BITS = [("flags", 2), ("flags", 3), ("things", 30)]  # in the order of CARD_CASES
ITEM_IDS[CARD_SLOT] = BASE_ID + 450
ITEM_IDS.update({n: BASE_ID + 460 + i for i, n in enumerate(KEY_ITEMS)})
LOCATION_IDS.update({n: BASE_ID + 500 + i for i, n in enumerate(CARD_CASES)})

# Levels with cutout spots (data_paperyze). Anything that uses a Thing needs the cutout too.
CUTOUT_LEVELS = set("B1 B2 B3 BB G2 G3 GB O1 O3 O4 OB R2 R3 R4 RB TN V1 V2 V4 VB Y2 Y3 Y4 YB KP".split())


def level_needs(level: str) -> tuple[set[str], set[str]]:
    """Things and other levels that anything in this level can possibly need. Used for the optional checks."""
    things = set({"V3": ["WASHER"], "VB": ["BRAZIER", "SALT_AND_PEPPER"], "G3": ["KANADUCHI", "RECORDER"],
                  "BB": ["TUB"], "V4": ["BULB"], "B4": ["INSTANT_CAMERA"], "TN": list(THINGS), "KP": ["WASHER"]}.get(level, []))
    levels = set()
    for name, (need, areas) in REQUIRES.items():
        if LOCATION_LEVEL[name] == level:
            things.update(need)
            levels.update(areas)
    return things, levels


def needed_abilities(name: str, level: str, things: Collection[str], levels: Collection[str]) -> tuple[str, ...]:
    """With the ability lock: the abilities the logic asks of a check (as world.abilities_for, with the proven ones)."""
    if name in PROVEN_ABILITIES:
        return tuple(PROVEN_ABILITIES[name])
    cutout = things or level in CUTOUT_LEVELS or set(levels) & CUTOUT_LEVELS
    return tuple(ABILITIES if cutout else ABILITIES[:3])


def free_checks(reached: set[str], ability_lock: bool, key_items: bool = False, visits: bool = True,
                abilities: Collection[str] = ()) -> int:
    """Checks in these levels that need no item at all (sanity checks not counted). With the ability lock: the visits,
    or without visit checks, the checks that need only the abilities you start with.
    With Key Item Shuffle the levels whose checks wait for their key items do not count."""
    if ability_lock and visits:
        return sum(1 for n, (lv, _) in VISITS.items() if lv in reached and n not in UNCERTAIN_VISITS)
    count = 0
    for name, level in LOCATION_LEVEL.items():
        things, levels = REQUIRES.get(name, ((), ()))
        if key_items_for({level, *levels}, name, None if key_items else [SPIKE]):
            continue
        if ability_lock and not set(needed_abilities(name, level, things, levels)) <= set(abilities):
            continue
        count += (level in reached and not things and set(levels) <= reached and name not in UNCERTAIN
                  and name not in STAR_NEEDS)
    return count


# 0.9.22: checks done in play with these abilities and Things (logs/ColorSplash_logic_reports.txt from a player's
# two seeds with the ability lock). What a check asks for is cut down to what the player had then: anything the
# logic wanted beyond that is proven not needed. Only abilities and Things: which roads were open is not in the reports.
# Third part, from 0.9.23 reports on: the levels the open roads reached, so a level the logic asked for beyond those is
# proven not needed too. None in place of the abilities: the seed had no ability lock, so they prove nothing.
PROVEN_REPORTS = {
    'Bloo Bay Beach - Paint Star to Sunglow Ridge': (('Jump', 'Hammer', 'Paint', 'Cutout'), ('Bone', 'Charcoal Grill', 'Hair Dryer', 'Plunger')),  # 2026-12-27 18:24
    'Blue Rescue Squad - Toad 10': (('Jump', 'Hammer', 'Paint', 'Cutout'), ('Basin', 'Bone', 'Charcoal Grill', 'Claw Hammer', 'Cork', 'Fan', 'Hair Dryer', 'Ice Pick', 'Lemon', 'Megaphone', 'Piggy Bank', 'Plunger', 'Recorder', 'Turnip', 'Washing Machine')),  # 2026-12-27 22:05
    'Blue Rescue Squad - Toad 17': (('Jump', 'Hammer', 'Paint', 'Cutout'), ('Basin', 'Bone', 'Charcoal Grill', 'Claw Hammer', 'Cork', 'Fan', 'Hair Dryer', 'Ice Pick', 'Lemon', 'Megaphone', 'Piggy Bank', 'Plunger', 'Recorder', 'Salt and Pepper', 'Turnip', 'Washing Machine')),  # 2026-12-27 22:05
    'Blue Rescue Squad - Toad 18': (('Jump', 'Hammer', 'Paint', 'Cutout'), ('Basin', 'Bone', 'Charcoal Grill', 'Claw Hammer', 'Cork', 'Fan', 'Hair Dryer', 'Ice Pick', 'Lemon', 'Megaphone', 'Piggy Bank', 'Plunger', 'Recorder', 'Turnip', 'Washing Machine')),  # 2026-12-27 21:58
    'Blue Rescue Squad - Toad 19': (('Jump', 'Hammer', 'Paint', 'Cutout'), ('Basin', 'Bone', 'Charcoal Grill', 'Claw Hammer', 'Cork', 'Fan', 'Hair Dryer', 'Ice Pick', 'Lemon', 'Megaphone', 'Piggy Bank', 'Plunger', 'Turnip', 'Washing Machine')),  # 2026-12-27 21:57
    'Blue Rescue Squad - Toad 2': (('Jump', 'Hammer', 'Paint', 'Cutout'), ('Basin', 'Bone', 'Charcoal Grill', 'Claw Hammer', 'Cork', 'Fan', 'Hair Dryer', 'Ice Pick', 'Lemon', 'Megaphone', 'Piggy Bank', 'Plunger', 'Turnip', 'Washing Machine')),  # 2026-12-27 21:57
    'Blue Rescue Squad - Toad 20': (('Jump', 'Hammer', 'Paint', 'Cutout'), ('Basin', 'Bone', 'Charcoal Grill', 'Claw Hammer', 'Cork', 'Fan', 'Hair Dryer', 'Ice Pick', 'Lemon', 'Megaphone', 'Piggy Bank', 'Plunger', 'Recorder', 'Salt and Pepper', 'Turnip', 'Washing Machine')),  # 2026-12-27 22:06
    'Blue Rescue Squad - Toad 21': (('Jump', 'Hammer', 'Paint', 'Cutout'), ('Basin', 'Bone', 'Charcoal Grill', 'Claw Hammer', 'Cork', 'Fan', 'Hair Dryer', 'Ice Pick', 'Lemon', 'Megaphone', 'Piggy Bank', 'Plunger', 'Recorder', 'Salt and Pepper', 'Turnip', 'Washing Machine')),  # 2026-12-27 22:11
    'Blue Rescue Squad - Toad 22': (('Jump', 'Hammer', 'Paint', 'Cutout'), ('Bone', 'Charcoal Grill', 'Cork', 'Fan', 'Hair Dryer', 'Lemon', 'Megaphone', 'Piggy Bank', 'Plunger', 'Turnip', 'Washing Machine')),  # 2026-12-27 21:14
    'Blue Rescue Squad - Toad 23': (('Jump', 'Hammer', 'Paint', 'Cutout'), ('Basin', 'Bone', 'Charcoal Grill', 'Claw Hammer', 'Cork', 'Fan', 'Hair Dryer', 'Ice Pick', 'Lemon', 'Megaphone', 'Piggy Bank', 'Plunger', 'Turnip', 'Washing Machine')),  # 2026-12-27 21:53
    'Blue Rescue Squad - Toad 3': (('Jump', 'Hammer', 'Paint', 'Cutout'), ('Basin', 'Bone', 'Charcoal Grill', 'Claw Hammer', 'Cork', 'Fan', 'Hair Dryer', 'Ice Pick', 'Lemon', 'Megaphone', 'Piggy Bank', 'Plunger', 'Recorder', 'Turnip', 'Washing Machine')),  # 2026-12-27 22:02
    'Blue Rescue Squad - Toad 4': (('Jump', 'Hammer', 'Paint', 'Cutout'), ('Basin', 'Bone', 'Charcoal Grill', 'Claw Hammer', 'Cork', 'Fan', 'Hair Dryer', 'Ice Pick', 'Lemon', 'Megaphone', 'Piggy Bank', 'Plunger', 'Recorder', 'Turnip', 'Washing Machine')),  # 2026-12-27 22:03
    'Blue Rescue Squad - Toad 5': (('Jump', 'Hammer', 'Paint', 'Cutout'), ('Basin', 'Bone', 'Charcoal Grill', 'Claw Hammer', 'Cork', 'Fan', 'Hair Dryer', 'Ice Pick', 'Lemon', 'Megaphone', 'Piggy Bank', 'Plunger', 'Recorder', 'Salt and Pepper', 'Turnip', 'Washing Machine')),  # 2026-12-27 22:10
    'Blue Rescue Squad - Toad 6': (('Jump', 'Hammer', 'Paint', 'Cutout'), ('Basin', 'Bone', 'Charcoal Grill', 'Claw Hammer', 'Cork', 'Fan', 'Hair Dryer', 'Ice Pick', 'Lemon', 'Megaphone', 'Piggy Bank', 'Plunger', 'Recorder', 'Salt and Pepper', 'Turnip', 'Washing Machine')),  # 2026-12-27 22:10
    'Blue Rescue Squad - Toad 7': (('Jump', 'Hammer', 'Paint', 'Cutout'), ('Basin', 'Bone', 'Charcoal Grill', 'Claw Hammer', 'Cork', 'Fan', 'Hair Dryer', 'Ice Pick', 'Lemon', 'Megaphone', 'Piggy Bank', 'Plunger', 'Recorder', 'Salt and Pepper', 'Turnip', 'Washing Machine')),  # 2026-12-27 22:10
    'Blue Rescue Squad - Toad 8': (('Jump', 'Hammer', 'Paint', 'Cutout'), ('Basin', 'Bone', 'Charcoal Grill', 'Claw Hammer', 'Cork', 'Fan', 'Hair Dryer', 'Ice Pick', 'Lemon', 'Megaphone', 'Piggy Bank', 'Plunger', 'Recorder', 'Turnip', 'Washing Machine')),  # 2026-12-27 22:05
    'Blue Rescue Squad - Toad 9': (('Jump', 'Hammer', 'Paint', 'Cutout'), ('Basin', 'Bone', 'Charcoal Grill', 'Claw Hammer', 'Cork', 'Fan', 'Hair Dryer', 'Ice Pick', 'Lemon', 'Megaphone', 'Piggy Bank', 'Plunger', 'Recorder', 'Turnip', 'Washing Machine')),  # 2026-12-27 22:05
    'Blue Rescue Squad - Toads 11 to 16': (('Jump', 'Hammer', 'Paint', 'Cutout'), ('Basin', 'Bone', 'Charcoal Grill', 'Claw Hammer', 'Cork', 'Fan', 'Hair Dryer', 'Ice Pick', 'Lemon', 'Megaphone', 'Piggy Bank', 'Plunger', 'Recorder', 'Salt and Pepper', 'Turnip', 'Washing Machine')),  # 2026-12-27 22:05
    'Cherry Lake - Book': (('Jump', 'Hammer', 'Paint', 'Cutout'), ('Bone', 'Charcoal Grill', 'Hair Dryer', 'Plunger')),  # 2026-12-27 18:13
    'Cherry Lake - Card Slot from a Shy Guy': (('Jump', 'Hammer', 'Paint', 'Cutout'), ('Bone', 'Hair Dryer', 'Plunger')),  # 2026-12-27 18:07
    'Cherry Lake - Fan': (('Jump', 'Hammer', 'Paint', 'Cutout'), ('Bone', 'Charcoal Grill', 'Hair Dryer', 'Plunger')),  # 2026-12-27 18:11
    'Cherry Lake - Paint Star to The Crimson Tower': (('Jump', 'Hammer', 'Paint', 'Cutout'), ('Bone', 'Charcoal Grill', 'Hair Dryer', 'Plunger')),  # 2026-12-27 18:15
    'Cherry Lake - Pants': (('Jump', 'Hammer', 'Paint', 'Cutout'), ('Bone', 'Charcoal Grill', 'Hair Dryer', 'Plunger')),  # 2026-12-27 18:09
    'Cherry Lake - Shoes': (('Jump', 'Hammer', 'Paint', 'Cutout'), ('Bone', 'Hair Dryer', 'Plunger')),  # 2026-12-27 18:08
    'Cobalt Base - Instant Camera': (('Jump', 'Hammer', 'Paint'), ('Bottle Opener', 'Charcoal Grill', 'Plunger')),  # 2026-12-26 22:51
    'Cobalt Base - Paint Star to Fort Cobalt': (('Jump', 'Hammer', 'Paint'), ('Bottle Opener', 'Charcoal Grill', 'Plunger')),  # 2026-12-26 22:38
    'Mondo Woods - Paint Star to Dark Bloo Inn': (('Jump', 'Hammer', 'Paint', 'Cutout'), ('Bone', 'Charcoal Grill', 'Fan', 'Hair Dryer', 'Lemon', 'Plunger', 'Washing Machine')),  # 2026-12-27 19:34
    'Plum Park - Paint Star to Bloo Bay Beach': (('Jump', 'Hammer', 'Paint', 'Cutout'), ('Bone', 'Charcoal Grill', 'Fan', 'Hair Dryer', 'Lemon', 'Piggy Bank', 'Plunger', 'Washing Machine')),  # 2026-12-27 19:57
    'Plum Park - Paint Star to Violet Passage': (('Jump', 'Hammer', 'Paint', 'Cutout'), ('Bone', 'Charcoal Grill', 'Fan', 'Hair Dryer', 'Lemon', 'Piggy Bank', 'Plunger', 'Washing Machine')),  # 2026-12-27 19:56
    'Red Rescue Squad - Captain': (('Jump', 'Hammer'), ('Bottle Opener', 'Plunger')),  # 2026-12-26 21:59
    'Red Rescue Squad - Toad 41': (('Jump', 'Hammer', 'Paint', 'Cutout'), ('Basin', 'Bone', 'Charcoal Grill', 'Claw Hammer', 'Cork', 'Fan', 'Hair Dryer', 'Ice Pick', 'Lemon', 'Megaphone', 'Piggy Bank', 'Plunger', 'Recorder', 'Salt and Pepper', 'Teapot', 'Turnip', 'Washing Machine')),  # 2026-12-27 22:20
    'Red Rescue Squad - Toad 47': (('Jump', 'Hammer', 'Paint'), ('Hair Dryer', 'Plunger')),  # 2026-12-27 17:12
    'Red Rescue Squad - Toad 48': (('Jump',), ('Plunger',)),  # 2026-12-26 21:09
    'Roshambo Temple 4 - Rock Paper Wizard': (('Jump', 'Hammer', 'Paint', 'Cutout'), ('Bone', 'Charcoal Grill', 'Fan', 'Hair Dryer', 'Lemon', 'Piggy Bank', 'Plunger', 'Washing Machine')),  # 2026-12-27 20:03
    'Sacred Forest - Paint Star to Mustard Cafe': (('Jump',), ('Plunger',)),  # 2026-12-26 21:03
    'The Golden Coliseum - Big Yellow Paint Star': (('Jump', 'Hammer', 'Paint', 'Cutout'), ('Bone', 'Charcoal Grill', 'Fan', 'Hair Dryer', 'Lemon', 'Plunger', 'Washing Machine')),  # 2026-12-27 19:30
    'Violet Passage - Battery': (('Jump', 'Hammer', 'Paint'), ('Bottle Opener', 'Charcoal Grill', 'Plunger')),  # 2026-12-26 22:30
    'Violet Rescue Squad - Toad 2': (('Jump', 'Hammer'), ('Bottle Opener', 'Plunger')),  # 2026-12-26 22:03
    'Violet Rescue Squad - Toad 3': (('Jump', 'Hammer', 'Paint', 'Cutout'), ('Bone', 'Charcoal Grill', 'Hair Dryer', 'Plunger')),  # 2026-12-27 18:24
    'Yellow Rescue Squad - Captain': (('Jump',), ('Plunger',)),  # 2026-12-26 21:03
    'Yellow Rescue Squad - Toad 1': (('Jump', 'Hammer', 'Paint', 'Cutout'), ('Bone', 'Charcoal Grill', 'Fan', 'Hair Dryer', 'Lemon', 'Piggy Bank', 'Plunger', 'Washing Machine')),  # 2026-12-27 19:44
    'Yellow Rescue Squad - Toad 5': (('Jump',), ('Plunger',)),  # 2026-12-26 21:02
    # 0.9.29, a seed without the ability lock: roads Port Prisma - Indigo Underground - Bloo Bay Beach - Sunglow Ridge -
    # Chateau Chanterelle (and Cherry Lake, Daffodil Peak). No road to Mondo Woods or Marmalade Valley.
    'Chateau Chanterelle - Paint Star to Marmalade Valley': (None, ('Plunger',), ('TN', 'R1', 'B1', 'B2', 'Y2', 'R2', 'Y1', 'Y3')),  # 2026-12-30 05:29
    'Chateau Chanterelle - Piggy Bank': (None, ('Plunger',), ('TN', 'R1', 'B1', 'B2', 'Y2', 'R2', 'Y1', 'Y3')),  # 2026-12-30 05:31
    'Chateau Chanterelle - Paint Star to Mondo Woods': (None, ('Piggy Bank', 'Plunger'), ('TN', 'R1', 'B1', 'B2', 'Y2', 'R2', 'Y1', 'Y3')),  # 2026-12-30 05:32
}

# Ability lock: checks that were done in play with fewer abilities than the logic would otherwise assume (all that a level
# uses). From the client logs of seeds with the ability lock, counting only what happened after the opening (the patch
# does not lock anything during it), and only the abilities the logic asked for. Each one is proven, nothing is guessed.
# The client notes new ones in logs/ColorSplash_logic_reports.txt.
PROVEN_ABILITIES = {
    "Cherry Lake - Card Slot from a Shy Guy": ("Jump", "Paint", "Cutout"),
    "Cherry Lake - Fan": ("Jump", "Paint", "Cutout"),
    "Cherry Lake - Pants": ("Jump", "Paint", "Cutout"),
    "Cherry Lake - Shoes": ("Jump", "Paint", "Cutout"),
    "Chateau Chanterelle - Paint Star to Marmalade Valley": ("Jump", "Paint", "Cutout"),
    "Cherry Lake - Lake Gate: Coin Block 1": ("Jump", "Hammer", "Paint"),
    "Cherry Lake - Lake Gate: Coin Block 2": ("Jump", "Hammer", "Paint"),
    "Indigo Underground - Cave Entrance: Colorless Spot 01": ("Jump", "Hammer", "Paint"),
    "Indigo Underground - Cave Entrance: Colorless Spot 02": ("Jump", "Hammer", "Paint"),
    "Indigo Underground - Cave Entrance: Colorless Spot 03": ("Jump", "Hammer", "Paint"),
    "Mossrock Theater - Paint Star to Lighthouse Island": ("Jump",),
    "Mossrock Theater - Paint Star to Tangerino Grill": ("Jump",),
    "Mossrock Theater - Paint Star to The Emerald Circus": ("Jump",),
    "Plum Park - Garden Entrance: Colorless Spot 01": ("Hammer", "Paint"),
    "Plum Park - Garden Entrance: Colorless Spot 02": ("Hammer", "Paint"),
    "Plum Park - Garden Entrance: Colorless Spot 04": ("Hammer", "Paint"),
    "Plum Park - Garden Entrance: Colorless Spot 05": ("Hammer", "Paint"),
    "Port Prisma - Port Area: Colorless Spot 51": ("Hammer", "Paint"),
    "Port Prisma - Red Area: Colorless Spot 03": ("Hammer", "Paint"),
    "Port Prisma - Red Area: Colorless Spot 08": ("Hammer", "Paint"),
    "Port Prisma - Red Area: Colorless Spot 10": ("Hammer", "Paint"),
    "Port Prisma - Red Area: Colorless Spot 11": ("Hammer", "Paint"),
    "Redpepper Crater - Paint Star to Vortex Island": ("Jump",),
    "Ruddy Road - Paint Star to Cherry Lake": ("Jump", "Paint"),
    "Sacred Forest - Paint Star to Mustard Cafe": ("Jump",),
    "Toad Trainworks - Paint Star to Tangerino Grill": ("Jump",),
    "Violet Passage - Violet Port: Colorless Spot 01": ("Hammer", "Paint"),
    "Violet Rescue Squad - Toad 2": ("Hammer",),
}
