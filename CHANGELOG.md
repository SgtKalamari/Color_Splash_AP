# Changelog

Seeds are made for one version. After an update that changes generation, make a new seed.

## 0.9.34
- Logic: everything past Sunglow Ridge's giant gate needs the Big Red Paint Star, not only the level's Paint Star. Its
  colorless spots and coins could hold something needed on the way to that star, such as the Plunger (reported on
  GitHub). The first visit, the Violet Rescue Squad Toad and the Giant Gate map stay as they were.

## 0.9.33
- `starting_abilities`: with the ability lock, start with any of Jump, Hammer, Paint and Cutout.
- `first_visit_checks` (on by default): with the ability lock, the first visits to levels and parts of Port Prisma are
  checks. Off: no visit checks, and you start with as many abilities as it takes to have a few checks open. The logic
  does not know yet which check needs which ability, so for now that is usually all four.
  
## 0.9.32
- Fleeing was too easy: each recent A press now adds 2 points to the escape chance instead of 6. Up to 47 recent
  presses count (was 20), so the cap of about 95 % can still be reached, but it takes far more mashing.

## 0.9.31
- The Teapot squeeze could still be sped up: the game squeezes a Thing before adding its card, so the pickup came too
  late to stop it. Plum Park's theater and the Bottle Opener's room in the Golden Coliseum now run at normal speed
  until you have that Thing (its check done, or the Thing itself), and the rest of that scene stays slow too.

## 0.9.30
- Mashing A while fleeing raises the chance to get away, by 6 points per recent press, up to about 95 %. Fights whose
  escape rate is 0 (those that can't be fled) are not changed.
- `/flee` shows the last attempt: the fight's escape rate, the A presses counted and the final chance.

## 0.9.29
- Speed-up stops only for squeezing the Teapot and the Bottle Opener, not after every Thing: Indigo Underground's
  Plunger scene is fast again.
- Logic: Port Prisma's Paint Star to Indigo Underground needs The Crimson Tower, where the bridge Toad waits.
- Logic from a player's reports: Chateau Chanterelle's Paint Stars and Piggy Bank need neither Mondo Woods nor
  Marmalade Valley.
- Logic reports say "all (no ability lock)" instead of "none" when the seed has no ability lock.

## 0.9.28
- Beating the Shy Guy hiding in a corner of Port Prisma's red district is now a game over on purpose. A player ran into
  it by accident, and it stays as a feature.

## 0.9.27
- Indigo Underground's lemon room: the speed-up stop now ends when the Rescue Squad Toad the Shy Guys run around is
  saved. That is the fight that steals cards; the lemon fight is at the end of the room.

## 0.9.26
- Indigo Underground's lemon room: no speed-up until its Shy Guys are beaten, and full speed after that. 0.9.25 waited
  for the lemon to roll, but the fight comes well before that.

## 0.9.25
- Indigo Underground's lemon room runs at full speed again. Speed-up stops only from when the lemon starts rolling
  until its Shy Guys are beaten.

## 0.9.24
- Speed-up now stops only for squeezing a Thing: from the pickup to the end of that scene, for every Thing. The rooms
  around the Teapot and the Bottle Opener, and the entrance of Plum Park, run at full speed again, so their talks can
  be skipped.

## 0.9.23
- Logic reports (`logs/ColorSplash_logic_reports.txt`) also list the open roads, the start level, the key items and
  the number of Roshambo Medallions, and each check is written once instead of every few seconds.

## 0.9.22
- The Battle Spin is no longer turned on at the start: it unlocks at the Port Prisma Toad, as in the original game.
- No speed-up while squeezing the Teapot (Plum Park's theater, before Petea Piranha) or the Bottle Opener (Golden
  Coliseum). Fast, the first hung and the second crashed.
- With "start with Plunger", the Thing shop Toad never handed over the Plunger, so its check could not be done. It
  now counts as done by itself.
- Logic from a player's reports (checks done with fewer abilities or Things than the logic asked for):
  - Cherry Lake's Paint Star to The Crimson Tower and Bloo Bay Beach's to Sunglow Ridge don't need the Fan.
  - Sacred Forest's Paint Star to Mustard Cafe doesn't need the Magnifying Glass.
  - Many Rescue Squad Toads and some Paint Stars need fewer abilities or Things.
- Rescue Squad Toads whose level was unknown now sit in the level the Super Mario Wiki gives, instead of needing every
  level of their squad. They never hold anything required.
- The Magnifying Glass in Port Prisma now needs Sacred Forest, where Huey asks for it.

## 0.9.21
- Seeds generate reliably again with the stricter 0.9.18 logic. About 1 in 80 had failed before.
  - A Port Prisma start opens up to three more roads next to the start, until a few checks need nothing.
  - Without wizardsanity, and when the temples are not a goal, the Roshambo Medallions are no longer progression.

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

## 0.9.11
- `/card <name>` sends a battle card.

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
