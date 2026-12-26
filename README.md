# Paper Mario: Color Splash for Archipelago

An [Archipelago](https://archipelago.gg) multiworld randomizer for **Paper Mario: Color Splash** (Wii U), played in the
[Cemu](https://cemu.info) emulator.

World map roads, Things, Big Paint Stars and many optional checks are shuffled across your game and the games of the
other players. The randomizer is a Cemu graphic pack, made fresh for each seed, plus a client that talks to the
running game.

> **Status: prototype (0.9.21).** World map roads, items, Toad hints, card slots, random starts and many levels
> have been played in the real game. A full run has so far only been finished in a simulated game, and some options
> are only tested that way (see [Known issues](#known-issues)). Bug reports are welcome.

## What you need

- Windows with **Cemu 2.x**
- Your own **US** copy of the game as a `.wua` file (version 0, no update needed). Nothing from the game is included
  here: the patch is made from your own copy on your own PC, and your `.wua` is only read.
- **Archipelago 0.6.4 or newer** (tested with 0.6.8)
- `color_splash.apworld` from the [Releases](../../releases) page

## Install

1. Double-click `color_splash.apworld`, or copy it into Archipelago's `custom_worlds` folder. Then restart the
   Archipelago Launcher.
2. In the Launcher, open **Options Creator** (or **Generate Template Options**) to make a YAML. Put it in
   Archipelago's `Players` folder. Examples are in [`examples/`](Paper-Mario-Color-Splash-Archipelago/examples).
3. The first time you open a patch, the client asks for `Cemu.exe` and your `.wua` file. It remembers both in
   `host.yaml` under `color_splash_options`.

## Play

**Solo:** click **Color Splash Quick Start** in the Launcher. It makes a seed from your YAML, hosts it on your PC, sets
up Cemu, starts the game and connects. **Color Splash Continue** picks up the same seed later.

**With others:** generate and host as with any other game (for example on archipelago.gg). Then go to
Launcher > **Open Patch**, choose your `.apcsplash` file and connect to the server.

The game has only one save slot, so the client keeps one save per seed and swaps them when you open a patch. A new seed
starts without a save: just start a new game. Your own save is put away in `ColorSplashSaves` in Cemu's folder, and
`/normalsave` puts it back.

The full guide is [`color_splash/docs/setup_en.md`](Paper-Mario-Color-Splash-Archipelago/color_splash/docs/setup_en.md). The game page is
[`color_splash/docs/en_Paper Mario Color Splash.md`](Paper-Mario-Color-Splash-Archipelago/color_splash/docs/en_Paper%20Mario%20Color%20Splash.md).

## What is randomized

- **World map roads:** collecting a Paint Star sends a check, and the road opens when its *Path* item arrives.
- **Things** (Thingsanity, on by default): picking up a Thing is a check, and the Thing card comes from the multiworld.
  Once that check is done, the game hands the Thing out again as normal (the harbour Toad, the Thing shop).
- **Big Paint Stars** and the **one-off story pickups** (Toad outfit pieces, Snifit Letter, Trunk Key, Sharp Spike).
- **Battle cards** from blocks, colorless spots, rewards and loose pickups are shuffled among each other (not checks).

### Options

| Option | What it does |
|---|---|
| `goal` | `black_bowser`, `big_paint_stars`, `roshambo_temples`, one or more (you need all you choose) |
| `big_paint_stars_needed` | 1 to 6. Also decides when Black Bowser's Castle opens |
| `extra_starting_paths`, `start_with_plunger` | an easier start |
| `random_start_location` | start a new game in a random level |
| `skip_opening`, `cutscene_skip` | skip the opening; skip cutscenes by holding ZL, automatically, or both |
| `leave_level_anytime` | press - to go back to the world map at any time |
| `starting_hp` | hard 50, normal 100, easy 150, any number 50-150, or random |
| `card_slot_shuffle`, `starting_card_slots`, `max_card_slots` | cards per turn come as items |
| `key_item_shuffle` | the story key items join the item pool |
| `thingsanity`, `coinsanity` (~770), `paintsanity` (~940), `rescuesanity` (63) | optional checks |
| `ability_lock` | find Jump, Hammer, Paint and Cutout as items first |
| `roshambo_medallions`, `wizardsanity`, `wizard_always_present` | the eight Roshambo Temples |
| `hint_price`, `progression_hint_price` | the Know-It-All Toad at the harbour sells hints |
| `joke_filler_percentage`, `trap_percentage`, `trap_damage` | filler and traps |
| `ingame_messages`, `world_map_check_count` | messages in the game, check counts on the world map |
| `shuffle_block_cards`, `shuffle_paint_spot_cards`, `shuffle_reward_cards`, `shuffle_pickups` | card shuffle |

Extras: D-Pad up makes Huey repeat one of your hints, and [Universal Tracker](https://github.com/FarisTheAncient/Archipelago/releases)
adds a Tracker page to the client.

### Client commands

| Command | |
|---|---|
| `/start` | set up Cemu again and start the game |
| `/goal` | how far you are from the goal |
| `/cemu` | the connection to the game |
| `/normalsave` | put your own save back |
| `/thing <name>` | another copy of a Thing card you have received |
| `/card <name>` | get a battle card, for a story fight whose card the shuffle moved |
| `/flag`, `/setflag`, `/spin`, `/slots` | debugging tools (story flags, Battle Spin, card slots) |

## Known issues

- **Battle Spin:** the spin button does not appear in randomizer saves, even after the Port Prisma Toad's event. Turning
  on its flag, calling the game's own button code and using fewer card slots did not bring it back. Being looked into.
- **In-game "You found..." messages are off** for now. A message bar on screen when a fight with a scene started froze
  the game. What you find and receive still shows in the client.
- **Speed-up is turned off in a few places** where fast scenes broke fights: Mossrock Theater's curtain call, the
  entrance of Violet Passage, and the Shy Guys by the lemon in Indigo Underground.
- **The logic is new.** It follows the original game's requirements (Rescue Squads, Big Paint Stars that color things
  in, Things used in other levels), checked against walkthroughs. If a seed asks for something you cannot reach, please
  report it with the spoiler log. `/send` on the server gets you going again.
- With `key_item_shuffle`, about one seed in 120 fails to generate. Generate again with another seed.
- Only the US version of the game (without updates) is supported.

## How it works

- **`color_splash/`** is the Archipelago world. `world.py` builds the regions and rules from `data.py` (levels, roads,
  Things, requirements). `logic.py` holds the same rules for the client's hints, and `hints.py` the hint shop.
  `options.py` has the YAML options.
- **The patch:** `patch_template.asm` is a Cemu patch: a block of PowerPC code at `0x01800000`, called from about 25
  hooks in the game. `cemu.py` fills in the seed's settings (`$seed`, `$start`, `$slots`, ...) and writes a graphic
  pack. `shuffle.py` reads the card tables from *your* `.wua` (`zstd.py` unpacks it) and writes shuffled copies into
  the pack.
- **The client** (`client.py`, `memory.py`) reads and writes the running game's memory through a small mailbox in
  the patch. It sends checks, delivers items, sells hints and keeps one save per seed.
- **`tools/patch/`** rebuilds `patch_template.asm` from its source, `cave.py`. You only need this to change the
  game-side code. See [`Paper-Mario-Color-Splash-Archipelago/tools/patch/README.md`](Paper-Mario-Color-Splash-Archipelago/tools/patch/README.md).

## Development

```sh
# from an Archipelago source checkout (0.6.4+)
cp -r color_splash worlds/color_splash
python -m pytest worlds/color_splash test/general
python build_apworld.py          # writes color_splash.apworld
```

The tests cover generation with every option, the logic (the game can be finished in every seed), the hint shop, the
patch output and the client's save handling.

## AI disclaimer

The Color Splash Archipelago is not vibe-coded.

The Color Splash Archipelago does not contain AI-generated or -altered art.

No code in the Color Splash Archipelago or connected projects has been entirely or partially written by AI. This includes the apworld implementation, and the base patch for making the game randomizable in the first place.

No conversations with LLMs have been used in the making of the Color Splash Archipelago or connected projects. AI has not been used to analyze code, suggest improvements, or fix bugs.

## Credits and legal

Made by fans for the Archipelago community. Paper Mario: Color Splash is © Nintendo / Intelligent Systems. This project
contains no game code, models, text or other game files. It changes the game at run time on your own PC, from your own
legally made copy. It is not affiliated with Nintendo or with the Archipelago project.
