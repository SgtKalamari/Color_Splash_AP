from dataclasses import dataclass
from typing import Any

from Options import Choice, DefaultOnToggle, NamedRange, OptionGroup, OptionSet, PerGameCommonOptions, Range, Toggle

from . import data


class ExtraStartingPaths(Range):
    """How many random world map paths are open from the start.
    Ruddy Road is always open. More paths make the early game less linear."""
    display_name = "Extra Starting Paths"
    range_start = 0
    range_end = 10
    default = 2


class StartWithPlunger(DefaultOnToggle):
    """Start with the Plunger, which opens Indigo Underground early."""
    display_name = "Start With Plunger"


class CutsceneSkip(Choice):
    """How cutscenes are skipped.
    hold_zl: hold ZL during a cutscene to skip it.
    automatic: every cutscene is skipped. Hold ZL to watch one. Move the left stick in events you play yourself.
    automatic_and_manual: every cutscene is skipped, and holding ZL skips too: talks and scenes that run at normal
    speed after you moved, or while Mario is hurt in a scene. The hint Toad's questions always wait for you.
    off: cutscenes play normally."""
    display_name = "Cutscene Skip"
    option_off = 0
    option_hold_zl = 1
    option_automatic = 2
    option_automatic_and_manual = 3
    default = 1


class SkipOpening(DefaultOnToggle):
    """A new game skips the opening movie and starts after the Port Prisma opening, with the hammer and a small starter deck."""
    display_name = "Skip Opening"


class LeaveLevelAnytime(DefaultOnToggle):
    """Press - (the button the game uses once a level is cleared) to go back to the world map at any time, also in levels
    you have not cleared yet. The + menu shows it too. Not in Black Bowser's Castle."""
    display_name = "Leave Level Anytime"


class RandomStartLocation(Toggle):
    """A new game starts in a random level instead of Port Prisma, where the world map would put you. Press - to go to
    the world map from there. Turns on Skip Opening and Leave Level Anytime. At least two roads near the start are open.
    Levels with a scripted arrival (bosses, boats, Chateau Chanterelle) and the temples are never the start."""
    display_name = "Random Start Location"


class IngameMessages(DefaultOnToggle):
    """Show in the game what you find and receive, in the bar the game uses for news like a letter that arrived.
    Switched off for now (0.8.15): the bar froze fights that start with a scene. What you find and receive still shows
    in the client window."""
    display_name = "In-Game Messages"


class WorldMapCheckCount(DefaultOnToggle):
    """On the world map, the name of each level shows how many checks you can do there now with the items you have.
    "done" when none are left."""
    display_name = "World Map Check Count"


class ShufflePickups(Toggle):
    """Shuffle loose coins, hearts, paint and cards among each other. These are not checks."""
    display_name = "Shuffle Pickups"


class ShuffleBlockCards(DefaultOnToggle):
    """Shuffle the cards inside blocks, crates and lockers among each other. These are not checks."""
    display_name = "Shuffle Block Cards"


class ShufflePaintSpotCards(DefaultOnToggle):
    """Shuffle the cards you get for painting colorless spots. These are not checks."""
    display_name = "Shuffle Paint Spot Cards"


class ShuffleRewardCards(Toggle):
    """Shuffle the cards given by cutouts, bonus rooms and similar rewards. These are not checks."""
    display_name = "Shuffle Reward Cards"


class Coinsanity(Toggle):
    """Every coin that lies in a level is a check, and so are blocks that hold a coin. Adds about 770 checks.
    Coins from battles, enemies, shaken objects and Roshambo do not count. Blocks that reappear do not count either.
    Turns off Shuffle Pickups, so the coins stay where they are."""
    display_name = "Coinsanity"


class Paintsanity(Toggle):
    """Every colorless spot you paint is a check. Adds about 940 checks."""
    display_name = "Paintsanity"


class AbilityLock(Toggle):
    """Jump, Hammer, Paint and Cutout are locked in levels and towns until you find them as items. Battles are not affected.
    Adds a check for the first visit to each level and to four parts of Port Prisma, because those need no ability
    (see First Visit Checks). At least two extra starting paths are opened, connected to Ruddy Road or Port Prisma."""
    display_name = "Ability Lock"


class FirstVisitChecks(DefaultOnToggle):
    """With the Ability Lock: a check for the first visit to each level and to four parts of Port Prisma.
    Off: no visit checks. You start with the abilities from Starting Abilities, and more until a few checks are open
    at the start. The logic does not know yet which check needs which ability, so that is usually all four for now."""
    display_name = "First Visit Checks"


class StartingAbilities(OptionSet):
    """With the Ability Lock: start with these abilities. They are taken out of the item pool.
    Choose from Jump, Hammer, Paint and Cutout."""
    display_name = "Starting Abilities"
    valid_keys = frozenset(["Jump", "Hammer", "Paint", "Cutout"])


class Thingsanity(DefaultOnToggle):
    """Every Thing is a check, and Things come from the multiworld.
    Off: Things stay where they are in the original game. Six Things whose exact moment is not confirmed stay shuffled."""
    display_name = "Thingsanity"


class Rescuesanity(Toggle):
    """Every Toad of the five Rescue Squads is a check when you rescue them. Adds 63 checks.
    Toads that the game only counts as a group (Blue 11 to 16, Red 3 to 32) are one check."""
    display_name = "Rescuesanity"


class Goal(OptionSet):
    """What you have to do to win. Choose one or more, then all of them are needed.
    black_bowser: defeat Black Bowser. His castle opens once you have Big Paint Stars Needed.
    big_paint_stars: recover as many Big Paint Stars as Big Paint Stars Needed says.
    roshambo_temples: defeat the Rock Paper Wizard in all eight Roshambo Temples. Turns on Roshambo Medallions."""
    display_name = "Goal"
    valid_keys = data.GOALS
    default = frozenset({"black_bowser"})

    @classmethod
    def from_any(cls, value: Any) -> "Goal":
        if isinstance(value, dict):  # written with weights: every goal above 0 is needed
            value = [name for name, weight in value.items() if weight]
        return cls(data.goals(value))

    @classmethod
    def from_text(cls, text: str) -> "Goal":
        return cls.from_any([name.strip() for name in text.split(",")])


class BigPaintStarsNeeded(Range):
    """How many Big Paint Stars open Black Bowser's Castle, and how many you need if they are part of the goal.
    Any of the six count. For a short game with a real ending, choose the goals big_paint_stars and black_bowser
    with a low number here."""
    display_name = "Big Paint Stars Needed"
    range_start = 1
    range_end = 6
    default = 6


class RoshamboMedallions(DefaultOnToggle):
    """The eight Roshambo Medallions are items, and defeating the Rock Paper Wizard is a check in each temple.
    Paint Stars no longer drop medallions. Each one you find reveals the next temple on the world map. A temple lies on
    the road between two levels, so you also need that path. The wizard is always there until you beat him."""
    display_name = "Roshambo Medallions"


class WizardAlwaysPresent(DefaultOnToggle):
    """The Rock Paper Wizard waits in every temple you have revealed, and the world map shows it, until you beat him.
    Off: he only appears after bosses, as in the original game. Always on together with Roshambo Medallions."""
    display_name = "Wizard Always Present"


class Wizardsanity(DefaultOnToggle):
    """With Roshambo Medallions: beating the Rock Paper Wizard in each temple is a check. Off: no checks at the wizards.
    The medallions still reveal the temples, and beating the wizards still counts for the Roshambo Temples goal."""
    display_name = "Wizardsanity"


class ProgressionHintPrice(Range):
    """The Know-It-All Toad also sells a better hint: an item that you can reach now and that gets you further.
    The price stays the same every time. 0 turns this kind off. You can carry 9999 coins."""
    display_name = "Progression Hint Price"
    range_start = 0
    range_end = 9999
    default = 5000


class HintPrice(Range):
    """The Know-It-All Toad in the Port Prisma harbor sells hints about random progression items.
    The first costs this many coins, the second twice as many, the third three times as many, and so on.
    0 turns the Toad's hints off, including progression hints."""
    display_name = "Hint Price"
    range_start = 0
    range_end = 500
    default = 50


class JokeFillerPercentage(Range):
    """How many of the filler items are joke items like Paint Thinner, in percent. They do nothing at all.
    The rest of the filler is coins and battle cards."""
    display_name = "Joke Filler Percentage"
    range_start = 0
    range_end = 100
    default = 20


class TrapPercentage(Range):
    """How many of the filler items are traps, in percent. A trap hurts Mario like a stage hazard, with a knockback,
    but never takes his last HP. It waits until Mario is in a level and no scene is playing."""
    display_name = "Trap Percentage"
    range_start = 0
    range_end = 100
    default = 10


class TrapDamage(Range):
    """How much HP a trap takes. Mario starts with 20 HP and gets more with every Big Paint Star.
    A trap never takes the last HP: it leaves at least 1, and at 1 HP it does nothing."""
    display_name = "Trap Damage"
    range_start = 1
    range_end = 50
    default = 5


class CardSlotShuffle(DefaultOnToggle):
    """How many cards Mario can play per turn in battle is set by Starting Card Slots, and "Card Slot" items in the pool
    raise it by one each, up to Max Card Slots. The game's own three card slot upgrades (a Shy Guy at Cherry Lake, Kamek
    at Sacred Forest, Dark Bloo Inn) become checks and no longer raise it themselves."""
    display_name = "Card Slot Shuffle"


class KeyItemShuffle(Toggle):
    """The story key items that are already checks join the item pool: the Toad's Shoes, Pants, Tunic and Book at Cherry
    Lake, the Snifit Letter at Fortune Island, the Trunk Key on the Sunset Express and the Sharp Spike for Kiwano Temple
    (from the Toad's room at Chateau Chanterelle). Picking one up then gives only
    its check; the key item itself comes from the multiworld, and the level waits for it."""
    display_name = "Key Item Shuffle"


class StartingHP(NamedRange):
    """Mario's max HP at the start of a new game. hard: 50, normal: 100, easy: 150, or any number from 50 to 150.
    random gives any number in that range, down to the single HP."""
    display_name = "Starting HP"
    range_start = 50
    range_end = 150
    default = 100
    special_range_names = {"hard": 50, "normal": 100, "easy": 150}


class StartingCardSlots(Range):
    """Cards per turn at the start. The original game starts with 1. Use random for a surprise."""
    display_name = "Starting Card Slots"
    range_start = 1
    range_end = 5
    default = 1


class MaxCardSlots(Range):
    """The most cards per turn the Card Slot items take you to. The original game ends at 4. The game itself never
    goes above 5."""
    display_name = "Max Card Slots"
    range_start = 1
    range_end = 5
    default = 4


@dataclass
class ColorSplashOptions(PerGameCommonOptions):
    goal: Goal
    big_paint_stars_needed: BigPaintStarsNeeded
    extra_starting_paths: ExtraStartingPaths
    start_with_plunger: StartWithPlunger
    cutscene_skip: CutsceneSkip
    skip_opening: SkipOpening
    leave_level_anytime: LeaveLevelAnytime
    random_start_location: RandomStartLocation
    card_slot_shuffle: CardSlotShuffle
    starting_card_slots: StartingCardSlots
    max_card_slots: MaxCardSlots
    ingame_messages: IngameMessages
    world_map_check_count: WorldMapCheckCount
    shuffle_pickups: ShufflePickups
    shuffle_block_cards: ShuffleBlockCards
    shuffle_paint_spot_cards: ShufflePaintSpotCards
    shuffle_reward_cards: ShuffleRewardCards
    thingsanity: Thingsanity
    key_item_shuffle: KeyItemShuffle
    starting_hp: StartingHP
    coinsanity: Coinsanity
    paintsanity: Paintsanity
    rescuesanity: Rescuesanity
    ability_lock: AbilityLock
    first_visit_checks: FirstVisitChecks
    starting_abilities: StartingAbilities
    roshambo_medallions: RoshamboMedallions
    wizard_always_present: WizardAlwaysPresent
    wizardsanity: Wizardsanity
    hint_price: HintPrice
    progression_hint_price: ProgressionHintPrice
    joke_filler_percentage: JokeFillerPercentage
    trap_percentage: TrapPercentage
    trap_damage: TrapDamage


option_groups = [
    OptionGroup("Goal", [Goal, BigPaintStarsNeeded]),
    OptionGroup("Quality of Life", [CutsceneSkip, SkipOpening, LeaveLevelAnytime, IngameMessages, WorldMapCheckCount]),
    OptionGroup("Start", [RandomStartLocation, StartingHP]),
    OptionGroup("Card Slots", [CardSlotShuffle, StartingCardSlots, MaxCardSlots]),
    OptionGroup("Checks", [Thingsanity, KeyItemShuffle, Coinsanity, Paintsanity, Rescuesanity, AbilityLock, FirstVisitChecks, StartingAbilities]),
    OptionGroup("Roshambo", [RoshamboMedallions, WizardAlwaysPresent, Wizardsanity]),
    OptionGroup("Hints", [HintPrice, ProgressionHintPrice]),
    OptionGroup("Filler and Traps", [JokeFillerPercentage, TrapPercentage, TrapDamage]),
    OptionGroup("Card and Pickup Shuffle", [ShufflePickups, ShuffleBlockCards, ShufflePaintSpotCards, ShuffleRewardCards]),
]
