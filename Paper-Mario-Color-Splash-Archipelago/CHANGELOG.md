# Changelog

Seeds are made for one version. After an update that changes generation, make a new seed.

## 0.9.21
- Seeds generate reliably again with the stricter 0.9.18 logic. About 1 in 80 had failed before.
  - A Port Prisma start opens up to three more roads next to the start, until a few checks need nothing.
  - Without wizardsanity, and when the temples are not a goal, the Roshambo Medallions are no longer progression.

## 0.9.20
- `/slots <1-5>` test command: play with fewer card slots until the client restarts (`/slots 0` brings yours back).

## 0.9.19
- `/setflag <number> on|off` test command for story flags (outside fights).

## 0.9.18 – logic checked against the original game
- Rescue Squad formations need every level that holds a member:
  - Violet: Ruddy Road's Paint Star to Indigo Underground and the Fire Extinguisher.
  - Yellow: Sacred Forest's Paint Stars to Cobalt Base and Green Energy Plant, and the Turnip.
  - Blue: Kiwano Temple's Paint Star to Toad Trainworks, and the Sunset Express.
  - Red: the Big Green Paint Star.
- The Crimson Tower needs the three chosen Toads and the Fan. Cherry Lake's Paint Stars need the Fan.
- Big Paint Stars that color things in:
  - Red for Sunglow Ridge's gate.
  - Violet for Mustard Cafe's sinkhole.
  - Orange for Redpepper Volcano's Draggadon.
- Chateau Chanterelle's road to Marmalade Valley and the Piggy Bank need Mondo Woods first.
- Vortex Island needs the Washing Machine, and Tangerino Grill needs Toad Trainworks.
- A random start no longer counts checks that wait for a Big Paint Star.

## 0.9.17
- `/spin` command shows what the game knows about the Battle Spin button.

## 0.9.16
- The Battle Spin experiments of 0.9.12–0.9.15 were taken out again.

## 0.9.11
- `/card <name>` sends a battle card, and `/flag <number>` shows a story flag.

## 0.9.9
- No speed-up for the Shy Guys around the Toad by the lemon in Indigo Underground: they steal cards.

## 0.9.6
- `cutscene_skip: automatic_and_manual` skips automatically, and holding ZL skips dialogs too.

## 0.9.5
- Once a Thing's check is done, the game hands the Thing out again (the harbour Toad, the Thing shop).

## 0.9.4
- Mustard Cafe's Paint Star to Toad Trainworks waits for a Big Paint Star.

## 0.9.3
- Mossrock Theater's curtain call and the Violet Passage entrance run without speed-up.
- The Teapot appears even when you already have its card.

## 0.9.2
- Mondo Woods' Paint Star to Dark Bloo Inn waits for the Big Yellow Paint Star.
- New `starting_hp` option (hard 50, normal 100, easy 150, any number, random).

## 0.9.1
- The Sharp Spike is an item, and Kiwano Temple waits for it.

## 0.9.0
- `key_item_shuffle`: the story key items join the item pool.

## 0.8.15
- In-game messages are turned off. A message bar on screen froze fights that start with a scene.

## Up to 0.8.11
- First playable versions. They added:
  - World map roads, Things and Big Paint Stars as checks, and the card shuffle.
  - Cutscene skip, skipping the opening, and leaving a level with -.
  - Goals and the Roshambo medallions, plus the wizardsanity, coinsanity, paintsanity, rescuesanity and ability lock options.
  - The hint shop, Huey's hints and Universal Tracker support.
  - Filler and traps.
  - Random start, card slot shuffle, and check counts on the world map.
