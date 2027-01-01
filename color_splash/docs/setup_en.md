# Paper Mario: Color Splash setup

## You need
- Windows, Cemu 2.x and your own EU (PAL) copy of the game as a `.wua` file (no update needed)
- Archipelago 0.6.4 or newer and `color_splash.apworld`

## Install once
1. Double-click `color_splash.apworld`, then restart the Archipelago Launcher.
2. The first time a patch is opened, the client asks for `Cemu.exe` and your `.wua` file.
   Both are remembered in `host.yaml` under `color_splash_options`.

## Settings
Create a YAML with the Launcher's **Options Creator**, or run **Generate Template Options** and edit the file.
Save it in Archipelago's `Players` folder.

## Play solo
Click **Color Splash Quick Start** in the Launcher. It generates a new seed from your YAML, hosts it on this PC,
sets up Cemu, starts the game and connects. Use **Color Splash Continue** to go on with that seed later.

## Play with others
1. Everyone sends their YAML to the host. The host uses **Generate** and then **Host**, or uploads the seed to a website.
2. Take your `.apcsplash` file from the generated zip.
3. Launcher > **Open Patch** and choose the file. Cemu is set up and the game starts.
4. Enter the server address in the client and connect.

## In the game
The game has only one save, so the client keeps one per seed and swaps them when you open a patch file. A new seed
starts without a save: just start a new game. Your earlier save is put away in `ColorSplashSaves` in Cemu's folder.
Archipelago progress is stored in the save, so save as you normally would.

With automatic cutscene skipping, some events are partly played by you. Moving the left stick returns to normal speed,
and so does losing HP during an event.

Paint Star checks are sent when you collect the star. A road on the world map opens when you receive its path item,
and shows the levels on both ends. You can only walk to levels that are connected to where you are.

## Hints
The Know-It-All Toad in the trash can at the Port Prisma harbor sells hints about random progression items. He is there
from the start. The first hint costs 50 coins, the next 100, then 150 and so on. The option `hint_price` changes the
first price, and 0 turns this off.

He also sells progress hints for 5000 coins each (`progression_hint_price`). They name an item that you can reach right
now and that opens the most new places.

Every hint also appears in the client and in the Hints tab. The client has to be
connected. Hints prefer your own items, wherever they are.

Press up on the D-Pad to ask Huey. He repeats a random hint you have that is not used up yet, from the Toad or from
`!hint`. While you have none, he says his line about the restored Plum Park. His own hints about the level are replaced.

## Leaving a level
With `leave_level_anytime` (on by default) you can press - at any time to go back to the world map, as the game normally
only allows in cleared levels. The + menu shows the button. Not in Black Bowser's Castle.

## Filler and traps
`joke_filler_percentage` (default 20) turns that share of the filler into joke items like Paint Thinner or Beige Paint.
They do nothing; the client tells you what you got. `trap_percentage` (default 10) turns that share into traps: Spike,
Magma Splash and Falling Rock Trap hurt Mario by `trap_damage` HP (default 5) with a knockback, like a stage hazard. A
trap never takes his last HP and waits until Mario is in a level and no scene plays.

## Goals
The option `goal` sets what you have to do to win. Choose one or more, then you need all of them. `/goal` in the client
shows how far you are.
- `black_bowser`: defeat Black Bowser
- `big_paint_stars`: recover as many Big Paint Stars as `big_paint_stars_needed` says, from 1 to 6
- `roshambo_temples`: defeat the Rock Paper Wizard in all eight Roshambo Temples

In a YAML, give every goal you want 50 and the others 0, or write a list: `goal: [big_paint_stars, black_bowser]`.

`big_paint_stars_needed` also decides when Black Bowser's Castle opens. For a short game with a real ending, choose
`big_paint_stars` and `black_bowser` with 3 stars. The way to the castle is the rainbow at the fountain on Port Prisma's
town square. It appears once you have the stars and have left the town square, for example to the harbor or to any level.
You need the Washing Machine for the fight against Roy in the castle.

## Roshambo Temples
With `roshambo_medallions`, the eight medallions are items and each Rock Paper Wizard is a check. Every medallion
reveals the next temple on the world map, in the game's order. A temple is on a road, so you need that path as well:
1. Cherry Lake - Bloo Bay Beach
2. Marmalade Valley - Kiwano Temple
3. Sacred Forest - Mustard Cafe
4. Plum Park - Violet Passage
5. Redpepper Volcano - Violet Passage
6. Redpepper Crater - Vortex Island
7. Mossrock Theater - Tangerino Grill
8. Mossrock Theater - Lighthouse Island

The wizard is there, and shown on the map, until you beat him. After losing in a temple, it opens again when you collect
another Paint Star, or when you pay the Toad in front of it.

## Tracker
With [Universal Tracker](https://github.com/FarisTheAncient/Archipelago/releases) installed, this client has a Tracker
page. The separate Universal Tracker client works too, without a YAML. With Ability Lock, checks that only lack an ability
are listed as "glitched": they may be possible already, but that is not certain.
Colorless spots count as reachable once you have Paint. A few of them need another ability as well.

## Client commands
- `/start` sets up Cemu again and restarts the game
- `/goal` shows your progress towards the goal
- `/cemu` shows the connection to the game
- `/normalsave` puts the save you had before Archipelago back
- `/thing Fan` gives another copy of a Thing card you have already received

## If something is wrong
- *Cemu is open*: close it. The client continues by itself.
- *Could not open Cemu*: run Cemu and the client with the same rights (both normal, or both as administrator).
- *The game would not accept an item*: the card deck is full. Use or sell a card and it arrives by itself.
- *Stuck in a scene that needs a locked ability*: restart the game and continue. You are back on the world map.
- Before its first change, the client saves Cemu's settings as `settings.xml.before_archipelago`.
