"""Flags the patch turns on for a new game, and the starting deck.

The numbers were looked up once in the game's own flag tables (gfSwitchTable and the level object flags):
the Port Prisma opening (hammer, broken bridge, guest house, stairs), the road to Ruddy Road, the Battle Spin flag
(GF_EXT_BattleSlot, 46), the Port Prisma Toads and colourless spots that the opening fills in, and Ruddy Road's
first Paint Star.
"""
preset = [6316, 1, 40, 3, 6322, 6358, 6345, 6323, 6335, 6331, 6310, 6332, 5621, 46, 28, 8029, 8053, 8102, 8103, 8104, 8105, 8106, 8048, 8049, 8056, 8057, 8109, 8043, 8054, 8024, 8000, 8002, 8003, 8004, 8005, 8018, 8019, 8001]
KIT = ['PNL_JUMP_100', 'PNL_JUMP_100', 'PNL_JUMP_100', 'PNL_JUMP_100', 'PNL_HAMMER_100', 'PNL_HAMMER_100', 'PNL_HAMMER_100', 'PNL_HAMMER_100', 'PNL_JUMPX2_100', 'PNL_HAMMERX2_100', 'PNL_KINOKO_100', 'PNL_KINOKO_100']
