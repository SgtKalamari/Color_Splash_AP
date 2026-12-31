"""Builds the position-independent PowerPC blob used by the Cemu patch."""
import struct, json, os, sys
from keystone import Ks, KS_ARCH_PPC, KS_MODE_PPC32, KS_MODE_BIG_ENDIAN
import re
ks = Ks(KS_ARCH_PPC, KS_MODE_PPC32 | KS_MODE_BIG_ENDIAN)

# mailbox offsets
MB = dict(magic=0, selfp=0xC, beat=0x10, cmd=0x14, arg=0x18, newcount=0x1C, result=0x20, mgr=0x24,
          pouch=0x28, skipmode=0x2C, newgame=0x30, apmode=0x34, active=0x38, bypass=0x3C, name=0x40, seed=0x70, event=0x74, opening=0x78,
          manual=0x7C, lasthp=0x80, hurt=0x84, ablock=0x88, prevlock=0x8C,
          hintprice=0x90, hintstate=0x94, hintloc=0x98, hintplayer=0x9C, dialog=0xA0, answer=0xA4, textoff=0xA8, hintbuf=0xAC, noskip=0xB0,
          progstate=0xB4, progloc=0xB8, progplayer=0xBC, progbuf=0xC0, progprice=0xC4, medals=0xC8,
          hueystate=0xCC, hueybuf=0xD0, hueyused=0xD4, leave=0xD8, notify=0xDC, start=0xE0, slots=0xE4, ourbar=0xE8, keys=0xEC, keyready=0xF0, hp=0xF4, gooner=0xF8,
          mash=0xFC, mashtick=0x100, fleebase=0x104, fleepresses=0x108, fleechance=0x10C)
HEADER = 0x110
# The game's save file only keeps flags that have a name, so this uses six words of "message already seen" flags
# (4768-4959, GF_MSG_JK_* and similar). ONGF keeps the game from setting them. 'flags' carries a magic number, because
# saves made without this patch can have some of these bits set.
RES0, RESN = 4768, 192
SAVE = dict(count=0x754, flags=0x758, seed=0x75C, wm=0x760, thing=0x768)
MAGIC = 0x5AC5
WM0, WMN = 5622, 40          # GF_WM_T1_to_B1 .. GF_WM_V4_to_VB (T1_to_R1 stays vanilla)
TW0, TWN = 206, 30           # GF_TWIST_REAL_*

MOVIE, SETTLE = 0x7000, 120    # values of 'opening': movie running / frames left before items are delivered

# Know-It-All Toad. The client writes the question and the next hint (UTF-16) and sets hintstate to READY;
# the patch sets it to SOLD when Mario pays. The prog* fields are the same for the expensive progression hint.
# Huey: with hueystate = READY his hints (D-Pad up) say the text in buffer hueybuf, otherwise his line HUEYLINE. hueyused counts them.
# Text area: question, list of answers, two buffers per kind of hint that take turns, two for Huey, then the fixed lines below.
READY, SOLD, NONE = 1, 2, 3
# (WMTXT was called WM0 from 0.6.0 to 0.8.4, which replaced the road flag WM0 above: no road was caught in that time)
ASK, CHOICES, HINT0, PROG0, HUEY0, NOTE0, WMTXT, TEXTS = 0, 0x200, 0x400, 0xC00, 0x1400, 0x1C00, 0x1E00, 0x3600
# World map: the client writes the name of each level with its number of checks into slot i (0x80 bytes) in this order.
# An empty slot keeps the game's name. NOTIFY: a message in the achievement bar (the game's "A letter has arrived").
LEVELCODES = "TN R1 R2 R3 R4 RB Y1 Y2 Y3 Y4 YB B1 B2 B3 B4 BB O1 O2 O3 O4 OB G1 G2 G3 G4 GB V1 V2 V3 V4 VB KP J1 J2 J3 J4 J5 J6 J7 J8".split()
WMSLOT = 0x80
NOTIFYFRAMES = 240
# No fast-forward in these maps: their scenes lead into story fights that hang when the scene ran fast (0.9.2: the Bros
# at Mossrock Theater's curtain call waited forever for their attack).
# Squeezing the Teapot or the Bottle Opener has no map of its own here: the pickup hook (ROBJ) stops the speed-up for
# the rest of that scene instead (SLOW_THINGS; the Teapot hung before Petea Piranha, the Bottle Opener crashed).
NOSKIPMAPS = ["Fld_G4_CurtainCall"]
# Indigo Underground, the Shy Guys around the Toad by the lemon: a fast scene left Mario without cards in a fight that
# has no Battle Spin (0.9.9). That fight is the Rescue Squad one: Shy Guys running round a Green Toad (KNP_ROUNDABOUT2
# and HEI_ROUNDABOUT_* in the room's NPC table). Not the whole room for good, only until that Toad is rescued
# (GF_B1_RescueRoundabout_FLG). 0.9.25 and 0.9.26 used the lemon's flags, but the lemon fight is at the end of the room.
LEMONMAP, LEMON_DONE = "Fld_B1_RollingLemon", 5745
# The Shy Guy hiding in a corner of Port Prisma's red district: beating him is a game over, on purpose (0.9.28; a
# player found it happening and it stays a feature). When GF_TN_DefeatHideHei turns on during a scene, the field goes
# to state 12, the game's own "lost a fight" exit (0x22B41D8 does the same after a lost battle), which ends in the
# Game Over scene. MB 'gooner' remembers the flag of the last frame (starts at 1, so a loaded save never sets it off).
GOONER_FLAG, FIELD_GAMEOVER = 6357, 12
# Fleeing (0.9.30): the game's JudgeEscapeSuccess (0x213210C) succeeds when rand(99) < the battle's escape rate (plus
# a bonus at low HP). Mashing A raises it: PAD counts fresh A presses (the GamePad update, 0x243B724, A = 0x100), one
# taken away every MASH_DECAY calls so only recent mashing counts; JUDGE adds MASH_STEP per press, up to MASH_CAP
# (94 of 99, about 95 %). Only where the escape rate is above 0, so fights that can't be fled stay that way.
MASH_STEP, MASH_CAP, MASH_MAX, MASH_DECAY = 2, 94, 47, 30   # 0.9.32: 6 per press was too easy
SLOW_THINGS = (214, 213)   # GF_TWIST_REAL_TEAPOT, GF_TWIST_REAL_OPENER: squeezed fast, one hung and one crashed
# The squeeze comes before the card is added, so the pickup hook alone came too late for it (0.9.31: the Teapot still
# squeezed fast). In the room of each of these Things, no speed-up until its check is done (SAVE 'thing' bit) or the
# game has it (GF_REAL_*): map name prefix, bit in SAVE 'thing', GF_REAL_* flag.
SLOW_ROOMS = (("Fld_V1_Theater", 214 - 206, 182), ("Fld_YB_ElevatorHall", 213 - 206, 181))
# Key Item Shuffle: the story key items that are checks. Picking them up does not give them; they come from the multiworld.
KEYITEMS = ["KEY_R2_KINOPIO_SHOES", "KEY_R2_KINOPIO_PANTS", "KEY_R2_KINOPIO_TUNIC", "KEY_R2_KINOPIO_BOOK", "KEY_VB_MUC_LETTER", "KEY_OB_TRUNK_KEY",
            "KEY_Y3_TOGEZO_STING"]
# MB 'keys': bit i set = KEYITEMS[i] is shuffled (0.9.0 seeds: 0x3F, with the Sharp Spike from 0.9.1: 0x7F)   # how long the text of our achievement bar stays ours: 4 seconds at 60 frames
# Random start: first map and world-map entrance of each level, in the order of data.START_LEVELS. 'start' = position + 1.
STARTS = [("Fld_R1_Tutorial", "Bero_W01"), ("Fld_R2_LakeGate", "Bero_W01"), ("Fld_R3_MagmaEntrance", "Bero_W01"),
          ("Fld_R4_UpDownRock", "Bero_W01"), ("Fld_Y1_MountainGate", "Bero_W01"), ("Fld_Y2_GiantGate", "Bero_W01"),
          ("Fld_Y4_DesertCafe", "Bero_W01"), ("Fld_B1_CaveEntrance", "Bero_W01"), ("Fld_B2_BigWave", "Bero_SW01"),
          ("Fld_B3_OutSide", "Bero_S01"), ("Fld_B4_BaseGate", "Bero_W01"), ("Fld_O1_DigSite", "Bero_W01"),
          ("Fld_O2_TogeEntrance", "Bero_W01"), ("Fld_O3_OutSide", "Bero_S01"), ("Fld_O4_TheRestaurant", "Bero_S01"),
          ("Fld_G1_ForestEntrance", "Bero_E01"), ("Fld_G2_BigTurnip", "Bero_W01"), ("Fld_G3_LabOutside", "Bero_W01"),
          ("Fld_G4_ForestEntrance", "Bero_W01"), ("Fld_V1_GardenEntrance", "Bero_S01"), ("Fld_V2_VioletPort", "Bero_W01")]
STARTSLOT = 0x40   # map name at +0, entrance at +0x20
CF_NOESCAPE = 2
# Roshambo Temples J1..J8 (world-map nodes 0x20..0x27) and the flag of the road each one lies on (data.TEMPLE_ROADS)
TEMPLE_GF = [5626, 5651, 5646, 5657, 5628, 5629, 5649, 5650]    # cf_ext_disableescapemap: "You can't go back to the world map right now!"
HUEYLINE = b"Hint_V1_09"   # Plum Park, right after it was restored
LINES = {"WAITQ": "Oh, hello, Mario! People call me a\nknow-it-all, because I know where\neverything is hidden.",
         "WAITA": "Hmm... My senses are clouded.\nCome back when I am in touch with\nthe multiworld!",
         "NONE": "But I sense nothing that you still\nneed to be told about. Well done!",
         "POOR": "You don't have enough coins for\nthat. Knowledge has its price!",
         "BYE": "Understood. Come back anytime you\nneed to know something!"}
# Script files that are changed after loading, recognised by the size word at +8: (needed option, size, [(offset, original, new)])
SCRIPTS = (
    ("hintprice", 0x99AE0300, (                 # TN_PortArea.bin: he sits in the trash can from the start and always asks
        (0x23C43, 0x0C, 0x0B),                  # talk: JZ -> JMP, even when there is no Thing to talk about
        (0x23AC2, 0x13, 0x00),                  # Init_KNP_MonoSiri: shown without GF_EXT_R2_FunStop
        (0x275B6, 0x02, 0x00))),                # Init_MonoSiri: the trash can opens without GS_TN_TwistKNP_FLG >= 2
    ("apmode", 0x5EDE0000, (                     # V1_GardenEntrance.bin, FirstEvent_GardenEntrance: the manager shows the
        (0x94C5, 0x0C, 0x0B),                   # Teapot even when its card is already in the deck (CheckPouch: JZ -> JMP,
        (0x95D1, 0x7A, 0x00))),                 # JNZ +122 -> +0). With Thingsanity the card can come first (0.9.3).
    ("medals", 0x15BD0000, (                 # as_mobj_goalstar.bin: Paint Stars drop no Roshambo medallion,
        (0x7A20, 0x0F, 0x0B),)),          # because those are items now (JNS -> JMP over the drop)
)

def addr(reg, a): return "lis {0}, {1}; ori {0}, {0}, {2}".format(reg, a >> 16, a & 0xFFFF)
def glob(reg, a):            # load *(a)
    hi, lo = (a + 0x8000) >> 16, a & 0xFFFF
    return "lis {0}, {1}; lwz {0}, {2}({0})".format(reg, hi, lo - 0x10000 if lo & 0x8000 else lo)
def call(a): return addr("r12", a) + "; mtctr r12; bctrl"
def valid(reg, src):         # cr0 'gt' when the save at src is not ours; low flags end up in reg
    return "lwz {0}, {2}({1}); xoris {0}, {0}, {3}; cmplwi {0}, 0xFF".format(reg, src, SAVE['flags'], MAGIC)
def base(reg): return "bl 1f; 1: "     # unused

def program(flags, kit):
    """returns list of (label or None, text) lines. 'BASE rX' expands to code loading the blob address."""
    L = []
    a = L.append
    a("FRAME:")
    a("mflr r0; stw r0, 4(r1); stwu r1, -0x40(r1); stw r31, 0x3C(r1); stw r30, 0x38(r1); stw r29, 0x34(r1); stw r28, 0x30(r1)")
    a("mr r31, r3"); a("BASE r30")
    a("stw r30, %d(r30); lwz r4, %d(r30); addi r4, r4, 1; stw r4, %d(r30)" % (MB['selfp'], MB['beat'], MB['beat']))
    # the bar asks for its text again while it is shown, so ours stays for a few seconds (counted down here)
    a("lwz r4, %d(r30); cmpwi r4, 0; beq NTDONE; addi r4, r4, -1; stw r4, %d(r30)" % (MB['notify'], MB['notify'])); a("NTDONE:")
    a(glob("r29", 0x100B5F58)); a("stw r29, %d(r30)" % MB['mgr'])
    a(glob("r4", 0x100B5F54)); a("stw r4, %d(r30)" % MB['pouch'])
    # Nothing at all during a battle: no field queries, no flags, no items (several freezes in battles, cause unknown)
    a("bl ISBTL"); a("cmpwi r3, 0"); a("beq NOTINBTL")
    a("lwz r7, %d(r30)" % MB['active']); a("cmpwi r7, 0"); a("beq OUT")   # fast-forward still on from the scene before
    a("li r4, 0; stw r4, %d(r30); mr r3, r31" % MB['active']); a(call(0x22B5AB4)); a("b OUT")
    a("NOTINBTL:")
    # is an event running?  (same two tests the game's own IsEnableEventSkip uses)
    a("li r28, 0; stw r28, 0x2C(r1)"); a(glob("r3", 0x100B5EF0)); a("cmpwi r3, 0"); a("beq EVDONE"); a(call(0x2323920)); a("cmpwi r3, 0"); a("beq EVDONE")
    a("stw r3, 0x2C(r1)"); a(call(0x231C8E4)); a("cmpwi r3, 0"); a("bne EVYES")
    a("lwz r3, 0x2C(r1)"); a(call(0x231D110)); a("cmpwi r3, 0"); a("beq EVDONE")
    a("EVYES:"); a("li r28, 1"); a("EVDONE:"); a("stw r28, %d(r30)" % MB['event'])
    # Key Item Shuffle: look up the pouch numbers of our key items once, in a level (the item table needs the field).
    a("lwz r5, %d(r30)" % MB['keys']); a("cmpwi r5, 0"); a("beq KLDONE"); a("lwz r5, %d(r30)" % MB['keyready']); a("cmpwi r5, 0"); a("bne KLDONE")
    a(glob("r3", 0x100B5EEC)); a("cmpwi r3, 0"); a("beq KLDONE"); a("li r5, 1; stw r5, %d(r30)" % MB['keyready'])
    for i in range(len(KEYITEMS)):
        a("ADDR r3, KEYNAMES"); a("addi r3, r3, %d" % (0x20 * i)); a(call(0x2203398)); a("li r5, -1"); a("cmpwi r3, 0"); a("beq KL%d" % i); a("lwz r5, 0x50(r3)")
        a("KL%d:" % i); a("ADDR r6, KEYIDX"); a("stw r5, %d(r6)" % (4 * i))
    a("KLDONE:")
    # OUR BAR: the game shows achievement bars (type 7) on the world map only. In a level, a scene that starts while ours
    # is still up and goes on into a fight froze the game (the Shy Guy stack at Cherry Lake, 0.8.13). So ours is closed
    # as soon as a scene starts (0x2609B94: the bar manager's close-all, as the scripts use it). While it shows, its text
    # stays ours (it was the game's letter text once our countdown ran out). The flag ends with the bar or the scene.
    a("lwz r5, %d(r30)" % MB['ourbar']); a("cmpwi r5, 0"); a("beq OBDONE")
    a(glob("r3", 0x100B5F78)); a("cmpwi r3, 0"); a("beq OBGONE"); a("lbz r5, 0x5C4(r3)"); a("cmpwi r5, 0"); a("beq OBGONE")
    a("addi r3, r3, 0x340"); a("cmpwi r28, 0"); a("beq OBBUSY"); a(call(0x2609B94)); a("li r5, 30; stw r5, %d(r30)" % MB['notify']); a("b OBGONE")
    a("OBBUSY:"); a(call(0x2609AF0)); a("cmpwi r3, 0"); a("beq OBGONE")
    a("lwz r5, %d(r30)" % MB['notify']); a("cmpwi r5, 2"); a("bge OBDONE"); a("li r5, 2; stw r5, %d(r30)" % MB['notify']); a("b OBDONE")
    a("OBGONE:"); a("li r5, 0; stw r5, %d(r30)" % MB['ourbar']); a("OBDONE:")
    a("lwz r5, %d(r30)" % MB['opening']); a("cmpwi r5, 0"); a("beq READY"); a("cmpwi r5, %d" % SETTLE); a("bgt OUT")
    a("addi r5, r5, -1; stw r5, %d(r30)" % MB['opening']); a("b OUT"); a("READY:")
    # ability lock: the game's own DisableJump / DisableHammer / DisablePaintHammer / DisablePaperyze switches.
    # Bits 0-3 of ablock are jump, hammer, paint, cutout; the save remembers the unlocked ones in bits 4-7 of its flags.
    # not in battles, which the lock does not affect: Mario's field object is left alone there
    a("bl ISBTL"); a("cmpwi r3, 0"); a("bne ABDONE")
    a("lwz r8, %d(r30)" % MB['ablock']); a("cmpwi r8, 0"); a("beq ABDONE"); a("lwz r7, 0x2C(r1)"); a("cmpwi r7, 0"); a("beq ABDONE")
    a(valid("r5", "r29")); a("bgt ABDONE"); a("lbz r6, 1116(r29)"); a("cmplwi r6, 17"); a("blt ABDONE")
    a("srwi r5, r5, 4; andc r8, r8, r5; lwz r9, %d(r30); stw r8, %d(r30); li r10, 1; li r11, 0" % (MB['prevlock'], MB['prevlock']))
    for bit, name, off in ((1, "J", (0xC90,)), (2, "H", (0xC93,)), (4, "P", (0xC94, 0xC95))):
        a("andi. r6, r8, %d" % bit); a("beq AB%sFREE" % name); a("; ".join("stb r10, %d(r7)" % o for o in off)); a("b AB%sNEXT" % name)
        a("AB%sFREE:" % name); a("andi. r6, r9, %d" % bit); a("beq AB%sNEXT" % name); a("; ".join("stb r11, %d(r7)" % o for o in off)); a("AB%sNEXT:" % name)
    a("lwz r12, 0xD38(r7); andi. r6, r8, 8"); a("beq ABCFREE"); a("ori r12, r12, 0x20"); a("b ABCSET")
    a("ABCFREE:"); a("andi. r6, r9, 8"); a("beq ABDONE"); a("li r6, 0x20; andc r12, r12, r6"); a("ABCSET:"); a("stw r12, 0xD38(r7)")
    a("ABDONE:")
    # Cutout: the game keeps its own lock (GF_EXT_Paperyze_Unable, 28) until the sign at Cherry Lake, which also sets
    # GF_EXT_R2_Paperyze_OK (30). In our saves the Cutout item opens it, and without the ability lock it is open from the
    # start (a random start can skip Cherry Lake, and the logic takes Cutout as given).
    a("cmpwi r29, 0"); a("beq CUTDONE"); a(valid("r8", "r29")); a("bgt CUTDONE"); a("lwz r5, %d(r29)" % SAVE['seed']); a("cmpwi r5, 0"); a("beq CUTDONE")
    a("lwz r6, %d(r30)" % MB['ablock']); a("cmpwi r6, 0"); a("beq CUTOPEN"); a("andi. r6, r8, 0x80"); a("beq CUTDONE")
    a("CUTOPEN:"); a("lwz r7, 0x500(r29); lis r6, 0x1000; andc r8, r7, r6; oris r8, r8, 0x4000"); a("cmpw r7, r8"); a("beq CUTDONE"); a("stw r8, 0x500(r29)")
    a("CUTDONE:")
    # Battle Spin from the start in our saves (GF_EXT_BattleSlot, 46): the game opens it at a Toad in Port Prisma's blue
    # area, which a randomized game may reach late. Without it a fight that steals the cards (the Shy Guys at the rescued
    # Toad in Indigo Underground) can leave Mario with nothing to do (0.9.7).
    a("cmpwi r29, 0"); a("beq BSDONE"); a(valid("r8", "r29")); a("bgt BSDONE"); a("lwz r5, %d(r29)" % SAVE['seed']); a("cmpwi r5, 0"); a("beq BSDONE")
    a("lwz r7, %d(r29); ori r8, r7, %d" % (0x500 + 4 * (46 >> 5), 1 << (46 & 31))); a("cmpw r7, r8"); a("beq BSDONE"); a("stw r8, %d(r29)" % (0x500 + 4 * (46 >> 5)))
    a("BSDONE:")
    # Leave Level Anytime: maps that forbid - set CF_EXT_DisableEscapeMap (Port Prisma, the Post Office, a room in Ruddy
    # Road). Cleared every frame in our saves, except in Black Bowser's Castle.
    a("lwz r5, %d(r30)" % MB['leave']); a("cmpwi r5, 0"); a("beq CFDONE"); a("cmpwi r29, 0"); a("beq CFDONE"); a(valid("r5", "r29")); a("bgt CFDONE"); a("lwz r5, %d(r29)" % SAVE['seed']); a("cmpwi r5, 0"); a("beq CFDONE")
    a(glob("r6", 0x100B5F54)); a("cmpwi r6, 0"); a("beq CFDONE"); a("lhz r5, 4(r6)"); a("cmplwi r5, 0x4B50"); a("beq CFDONE")
    a("lwz r5, %d(r29); li r6, %d; andc r5, r5, r6; stw r5, %d(r29)" % (0xF18 + 4 * (CF_NOESCAPE >> 5), 1 << (CF_NOESCAPE & 31), 0xF18 + 4 * (CF_NOESCAPE >> 5)))
    a("CFDONE:")
    # the player moves the stick: normal speed for a moment. Mario loses HP in an event: normal speed until it ends
    a(glob("r6", 0x100B5EE0)); a("lis r8, 0x3E80; lwz r7, 0xC(r6); clrlwi r7, r7, 1"); a("cmplw r7, r8"); a("bgt STICK")
    a("lwz r7, 0x10(r6); clrlwi r7, r7, 1"); a("cmplw r7, r8"); a("bgt STICK")
    a("lwz r7, %d(r30)" % MB['manual']); a("cmpwi r7, 0"); a("beq STICKDONE"); a("addi r7, r7, -1; stw r7, %d(r30)" % MB['manual']); a("b STICKDONE")
    a("STICK:"); a("li r7, 150; stw r7, %d(r30)" % MB['manual']); a("STICKDONE:")
    a(glob("r6", 0x100B5F54)); a("lwz r7, 0xF4(r6); lwz r8, %d(r30); stw r7, %d(r30)" % (MB['lasthp'], MB['lasthp']))
    a("cmpwi r28, 0"); a("bne INEVENT"); a("li r7, 0; stw r7, %d(r30); stw r7, %d(r30)" % (MB['hurt'], MB['noskip'])); a("b HPDONE")
    a("INEVENT:"); a("cmpw r7, r8"); a("bge HPDONE"); a("li r7, 1; stw r7, %d(r30)" % MB['hurt']); a("HPDONE:")
    # the corner Shy Guy in Port Prisma's red district: beating him is a game over (see GOONER_FLAG)
    a(glob("r6", 0x100B5F58)); a("cmpwi r6, 0"); a("beq GGDONE"); a("lwz r9, %d(r6)" % SAVE['seed']); a("cmpwi r9, 0"); a("beq GGDONE")
    a("lwz r7, %d(r6); srwi r7, r7, %d; andi. r7, r7, 1" % (0x500 + 4 * (GOONER_FLAG >> 5), GOONER_FLAG & 31))
    a("lwz r8, %d(r30); stw r7, %d(r30)" % (MB['gooner'], MB['gooner']))
    a("cmpwi r7, 0"); a("beq GGDONE"); a("cmpwi r8, 0"); a("bne GGDONE"); a("cmpwi r28, 0"); a("beq GGDONE")
    a("li r7, %d; stw r7, 0x38(r31)" % FIELD_GAMEOVER); a("lwz r3, 0x64(r31); li r4, 6"); a(call(0x22C0314))
    a("GGDONE:")
    # cutscene skip
    a("lwz r5, %d(r30)" % MB['skipmode']); a("li r4, 0"); a("cmpwi r5, 0"); a("beq WANT"); a("cmpwi r28, 0"); a("beq WANT"); a("lwz r6, %d(r30)" % MB['noskip']); a("cmpwi r6, 0"); a("bne WANT")
    # never in a battle: an event that starts a fight (Kamek at Daffodil Peak, bosses) still counts as running during it,
    # and the battle's own events (Kamek's magic) crash the game at skip speed. The map is then Btl_..., read like GetMapId()
    a("bl ISBTL"); a("cmpwi r3, 0"); a("bne WANT")
    a(glob("r6", 0x100B5EE0)); a("lwz r6, 4(r6); rlwinm r6, r6, 8, 31, 31")   # GamePad object: held buttons at +4, ZL = 0x01000000
    # mode 3, automatic and manual: skipped like automatic, and holding ZL skips too, also where automatic backs off
    # (talks after moving, Mario hurt in a scene)
    a("cmpwi r5, 3"); a("bne SKM2"); a("mr r8, r6"); a("li r6, 1")
    a("lwz r7, %d(r30)" % MB['hurt']); a("cmpwi r7, 0"); a("beq SKM3H"); a("li r6, 0"); a("SKM3H:")
    a("lwz r7, %d(r30)" % MB['manual']); a("cmpwi r7, 0"); a("beq SKM3M"); a("li r6, 0"); a("SKM3M:")
    a("or r6, r6, r8"); a("b HOLD"); a("SKM2:")
    a("cmpwi r5, 2"); a("bne HOLD"); a("xori r6, r6, 1")
    a("lwz r7, %d(r30)" % MB['hurt']); a("cmpwi r7, 0"); a("beq NOTHURT"); a("li r6, 0"); a("NOTHURT:")
    a("lwz r7, %d(r30)" % MB['manual']); a("cmpwi r7, 0"); a("beq HOLD"); a("li r6, 0"); a("HOLD:"); a("mr r4, r6")
    a("WANT:"); a("cmpwi r4, 0"); a("beq NOSKIP")
    # maps whose scenes must run at normal speed (NOSKIPMAPS), by the current map's name like the client reads it
    a(glob("r3", 0x100B5EEC)); a("cmpwi r3, 0"); a("beq NSDONE"); a("lwz r3, 0xB0(r3)"); a("cmpwi r3, 0"); a("beq NSDONE"); a("addi r3, r3, 0x7995")
    a("ADDR r6, NOSKIPMAPS")
    a("NSMAP:"); a("lbz r5, 0(r6)"); a("cmpwi r5, 0"); a("beq NSDONE"); a("addi r7, r3, -1; addi r8, r6, -1")
    a("NSCMP:"); a("lbzu r5, 1(r7); lbzu r9, 1(r8)"); a("cmpw r5, r9"); a("bne NSNEXT"); a("cmpwi r5, 0"); a("bne NSCMP"); a("b NOSKIP")
    a("NSNEXT:"); a("addi r6, r6, 0x20"); a("b NSMAP"); a("NSDONE:")
    # the Rescue Squad Shy Guys in Indigo Underground's lemon room: normal speed there until their Toad is rescued
    a("cmplwi r3, 0x7995"); a("ble LMDONE"); a("ADDR r6, LEMONMAP"); a("addi r7, r3, -1; addi r8, r6, -1")
    a("LMCMP:"); a("lbzu r5, 1(r7); lbzu r9, 1(r8)"); a("cmpw r5, r9"); a("bne LMDONE"); a("cmpwi r5, 0"); a("bne LMCMP")
    a(glob("r6", 0x100B5F58)); a("cmpwi r6, 0"); a("beq LMDONE")
    a("lwz r7, %d(r6); srwi r8, r7, %d; andi. r8, r8, 1" % (0x500 + 4 * (LEMON_DONE >> 5), LEMON_DONE & 31)); a("beq NOSKIP")
    a("LMDONE:")
    # SLOW_ROOMS: the Teapot's and the Bottle Opener's rooms until that Thing is had
    a("cmplwi r3, 0x7995"); a("ble SRDONE"); a(glob("r9", 0x100B5F58)); a("cmpwi r9, 0"); a("beq SRDONE")
    a("ADDR r6, SLOWROOMS"); a("addi r6, r6, -0x24")
    a("SRNEXT:"); a("addi r6, r6, 0x24"); a("lbz r5, 0(r6)"); a("cmpwi r5, 0"); a("beq SRDONE")
    a("addi r7, r3, -1; addi r8, r6, -1")
    a("SRCMP:"); a("lbzu r5, 1(r8)"); a("cmpwi r5, 0"); a("beq SRMATCH"); a("lbzu r10, 1(r7)"); a("cmpw r5, r10"); a("bne SRNEXT"); a("b SRCMP")
    a("SRMATCH:"); a("lhz r5, 0x20(r6); lwz r10, %d(r9); srw r10, r10, r5; andi. r10, r10, 1" % SAVE['thing']); a("bne SRDONE")
    a("lhz r5, 0x22(r6); srwi r10, r5, 5; slwi r10, r10, 2; addi r10, r10, 0x500; lwzx r10, r9, r10; clrlwi r5, r5, 27; srw r10, r10, r5; andi. r10, r10, 1"); a("beq NOSKIP")
    a("SRDONE:")
    # Never while a message bar is on screen: a bar still showing when a scene at skip speed starts a fight froze the game
    # (the Shy Guy stack at Cherry Lake, 0.8.12). Normal speed until it is gone: our countdown, then the game's own
    # "is any bar still busy" (0x2609AF0 on the bar manager, only while the manager is set up).
    a("lwz r5, %d(r30)" % MB['notify']); a("cmpwi r5, 0"); a("bne NOSKIP")
    a(glob("r3", 0x100B5F78)); a("cmpwi r3, 0"); a("beq BARFREE"); a("lbz r5, 0x5C4(r3)"); a("cmpwi r5, 0"); a("beq BARFREE")
    a("addi r3, r3, 0x340"); a(call(0x2609AF0)); a("cmpwi r3, 0"); a("bne NOSKIP"); a("BARFREE:")
    a("lbz r7, 0x63(r31)"); a("cmpwi r7, 0"); a("bne SKIPDONE")
    a("li r4, 1; stw r4, %d(r30); mr r3, r31" % MB['active']); a(call(0x22B5AB4)); a("b SKIPDONE")
    a("NOSKIP:"); a("lwz r7, %d(r30)" % MB['active']); a("cmpwi r7, 0"); a("beq SKIPDONE")
    a("li r4, 0; stw r4, %d(r30); mr r3, r31" % MB['active']); a(call(0x22B5AB4))
    # During an event only path items (set a flag): a road from the last Paint Star of a level is there on the world map
    a("SKIPDONE:"); a("cmpwi r28, 0"); a("beq NOEVENT"); a("lwz r4, %d(r30)" % MB['cmd']); a("cmpwi r4, 2"); a("bne OUT"); a("b MAIL"); a("NOEVENT:")
    # starter cards once, after a skipped opening
    a(valid("r4", "r29")); a("bgt MAIL"); a("andi. r5, r4, 3"); a("cmpwi r5, 1"); a("bne MAIL")
    a("ori r4, r4, 2; oris r4, r4, %d; stw r4, %d(r29)" % (MAGIC, SAVE['flags']))
    # starting HP (option starting_hp): the pouch's max HP (+0xF8) and HP (+0xF4), once, like the starter cards
    a("lwz r5, %d(r30)" % MB['hp']); a("cmpwi r5, 0"); a("beq HPSET"); a(glob("r6", 0x100B5F54)); a("cmpwi r6, 0"); a("beq HPSET")
    a("stw r5, 0xF8(r6); stw r5, 0xF4(r6)"); a("HPSET:")
    a("ADDR r28, KIT"); a("KITLOOP:"); a("lbz r4, 0(r28)"); a("cmpwi r4, 0"); a("beq MAIL")
    a("mr r3, r28"); a(call(0x2203398)); a("cmpwi r3, 0"); a("beq KITNEXT"); a(call(0x22C81A0))
    a("KITNEXT:"); a("addi r28, r28, 24"); a("b KITLOOP")
    # mailbox
    # Not during a battle, which does not always count as an event: no cards added to the deck, no card slots changed
    # and no message bar while a fight runs. Everything waits until it is over.
    a("MAIL:"); a("bl ISBTL"); a("cmpwi r3, 0"); a("bne OUT"); a("lwz r4, %d(r30)" % MB['cmd']); a("cmpwi r4, 0"); a("beq OUT")
    a("li r28, 2"); a("cmpwi r4, 1"); a("beq GIVE"); a("cmpwi r4, 2"); a("beq SETGF"); a("cmpwi r4, 3"); a("beq COIN"); a("cmpwi r4, 4"); a("beq ABILITY"); a("cmpwi r4, 5"); a("beq MEDAL"); a("cmpwi r4, 6"); a("beq TRAP"); a("cmpwi r4, 7"); a("beq NOTIFY"); a("cmpwi r4, 8"); a("beq SLOTS"); a("b ACK")
    # TRAP: Mario is hurt as by a stage hazard: the game's DamageKnockBack(arg, type 0, 60 frames, 0.0, 1.0, false, hpLimit1).
    # Never below 1 HP. No player right now: result 2, the client tries again.
    # Not while a map loads: DamageKnockBack then finds no object in 0x211CF98(*(0x100B5F3C)) and crashes (Cemu log, 0.7.0).
    # Not in a battle either. (GetMapId() has a name only in battles, so it cannot tell a loading map.)
    # TRAP: the part of DamageKnockBack (0x257DC24) that does the damage: 0x2321DB8(player, damage, type 0, 60 frames,
    # &4 zero words, "player_damage_knockback", 0, direct 0; f1 1.0, f2 -1.0, f3 0.0; on the stack: hpLimit 1 at 8,
    # &3 zero floats at 0xC). DamageKnockBack itself goes on to mark the running script, which a call from here does not
    # have (0.7.0 and 0.8.6 crashed there). A trap never takes the last HP: at 1 HP it does nothing.
    a("TRAP:"); a("bl ISBTL"); a("cmpwi r3, 0"); a("bne ACK")
    a(glob("r3", 0x100B5EF0)); a("cmpwi r3, 0"); a("beq ACK"); a(call(0x2323920)); a("cmpwi r3, 0"); a("beq ACK"); a("stw r3, 0x10(r1)")
    a("lwz r5, %d(r30)" % MB['pouch']); a("cmpwi r5, 0"); a("beq ACK"); a("lwz r6, 0xF4(r5); addi r6, r6, -1; lwz r4, %d(r30)" % MB['arg'])
    a("cmpw r4, r6"); a("ble TRDMG"); a("mr r4, r6"); a("TRDMG:"); a("cmpwi r4, 0"); a("ble OK")
    a("li r0, 1; stw r0, 8(r1)"); a("ADDR r7, DUMMY"); a("addi r12, r7, 0x20; stw r12, 0xC(r1)")
    a("ADDR r6, FLOATS"); a("lfs 3, 0(r6); lfs 1, 4(r6)"); a("lis r6, 0x1008; lfs 2, -0x418(r6)")
    a("lwz r3, 0x10(r1); li r5, 0; li r6, 60; lis r8, 0x1008; addi r8, r8, -0x414; li r9, 0; li r10, 0"); a(call(0x2321DB8))
    a("b OK")
    # NOTIFY: the achievement bar of type 0 (letter), whose text APTEXT replaces while 'notify' is set.
    # Only while the bar manager is set up (byte 0x5C4, which 0x26020C0 sets and 0x2602140 clears when a scene ends). Between
    # leaving the field for a fight and the fight's own setup it is not, and a bar made then has no layout: the game freezes
    # and Cemu closes (the Cherry Lake fights, 0.8.x). Result 2 there: the client shows it again a moment later.
    # Switched off in 0.8.15: our bar in a level froze fights that start with a scene (the Shy Guy stack at Cherry Lake),
    # and no way to close it in time worked. The command is still accepted, so an older client does not wait for it.
    a("NOTIFY:"); a("b OK"); a(glob("r3", 0x100B5F78)); a("cmpwi r3, 0"); a("beq ACK"); a("lbz r5, 0x5C4(r3)"); a("cmpwi r5, 0"); a("beq ACK")
    a("li r5, %d; stw r5, %d(r30); li r5, 1; stw r5, %d(r30)" % (NOTIFYFRAMES, MB['notify'], MB['ourbar']))
    a("addi r3, r3, 0x340; li r4, 7; li r5, 0"); a("lis r6, 0x1008; lfs 1, 0x2E94(r6)"); a(call(0x2608F30))
    a("b OK")
    # SLOTS: cards per turn = arg, with the game's own SetPanelMax (keeps it in 1..5).
    a("SLOTS:"); a("lwz r3, %d(r30)" % MB['pouch']); a("cmpwi r3, 0"); a("beq ACK"); a("lwz r4, %d(r30)" % MB['arg']); a(call(0x221258C)); a("b OK")
    a("MEDAL:"); a("lwz r3, %d(r30); lwz r4, 0x570(r3); addi r4, r4, 1" % MB['pouch']); a(call(0x22125B8)); a("b OK")
    a("ABILITY:"); a(valid("r4", "r29")); a("bgt ACK"); a("lwz r4, %d(r29); lwz r5, %d(r30); or r4, r4, r5; stw r4, %d(r29)" % (SAVE['flags'], MB['arg'], SAVE['flags'])); a("b OK")
    a("GIVE:"); a("addi r3, r30, %d" % MB['name']); a(call(0x2203398)); a("cmpwi r3, 0"); a("beq ACK")
    a("li r5, 1; stw r5, %d(r30)" % MB['bypass']); a(call(0x22C81A0)); a("li r5, 0; stw r5, %d(r30)" % MB['bypass'])
    a("cmpwi r3, 0"); a("beq ACK"); a("b OK")
    # SETGF: flag number arg. With the top bit set the flag is cleared instead (roads opened without their path item).
    a("SETGF:"); a("lwz r4, %d(r30); clrlwi r9, r4, 1; srwi r5, r9, 5; slwi r5, r5, 2; addi r5, r5, 0x500; clrlwi r6, r9, 27; li r7, 1; slw r7, r7, r6; lwzx r8, r29, r5" % MB['arg'])
    a("cmpwi r4, 0"); a("blt SGCLR"); a("or r8, r8, r7"); a("b SGPUT"); a("SGCLR:"); a("andc r8, r8, r7"); a("SGPUT:"); a("stwx r8, r29, r5"); a("b OK")
    a("COIN:"); a("lwz r3, %d(r30); lwz r4, %d(r30)" % (MB['pouch'], MB['arg'])); a(call(0x2212294))
    a("OK:"); a("li r28, 1"); a("lwz r4, %d(r30)" % MB['newcount']); a("cmpwi r4, -1"); a("beq ACK"); a("stw r4, %d(r29)" % SAVE['count'])
    a("ACK:"); a("stw r28, %d(r30); li r4, 0; sync; stw r4, %d(r30)" % (MB['result'], MB['cmd']))
    a("OUT:"); a("mr r3, r31"); a(call(0x22B28C4))
    a("lwz r31, 0x3C(r1); lwz r30, 0x38(r1); lwz r29, 0x34(r1); lwz r28, 0x30(r1); addi r1, r1, 0x40; lwz r0, 4(r1); mtlr r0; blr")
    # MOVIE: asked every frame while the opening movie plays. State 3 = the game's own "stop the movie once the map is loaded".
    a("MOVIE:"); a("mflr r11"); a("BASE r12"); a("mtlr r11")
    a("lwz r4, %d(r12)" % MB['newgame']); a("cmpwi r4, 0"); a("bne MVSKIP")
    a("lwz r4, %d(r12)" % MB['skipmode']); a("cmpwi r4, 0"); a("beq MVOUT")
    a(glob("r5", 0x100B5EE0)); a("lwz r5, 4(r5); rlwinm r5, r5, 8, 31, 31"); a("cmpwi r4, 2"); a("bne MVHOLD"); a("xori r5, r5, 1")
    a("MVHOLD:"); a("cmpwi r5, 0"); a("beq MVOUT"); a("MVSKIP:"); a("li r4, 3; stw r4, 0x40(r3)")
    a("MVOUT:"); a("li r3, 0"); a("blr")
    # LINK: the entrance a new game starts at. PortArea_Entry always plays the arrival scene, whose characters are
    # not loaded when the opening is skipped, so use the ordinary entrance then.
    # With a random start (opening skipped too) the entrance of that level's first map instead.
    a("LINK:"); a("mflr r11"); a(glob("r6", 0x100B5F58)); a(valid("r7", "r6")); a("bgt LINKGO"); a("andi. r7, r7, 1"); a("beq LINKGO")
    a("ADDR r5, ENTRANCE"); a("mtlr r11"); a("li r8, 0x20"); a("bl STARTNAME"); a("mtlr r11")
    a("LINKGO:"); a(addr("r12", 0x2452B48)); a("mtctr r12; bctr")
    # BEGINMAP: the map a new game starts in (Fld_TN_PortArea). The first map of the random start level instead.
    a("BEGINMAP:"); a("mflr r11"); a(glob("r6", 0x100B5F58)); a(valid("r7", "r6")); a("bgt BMGO"); a("andi. r7, r7, 1"); a("beq BMGO")
    a("li r8, 0"); a("bl STARTNAME"); a("mtlr r11")
    a("BMGO:"); a(addr("r12", 0x2452B48)); a("mtctr r12; bctr")
    # STARTNAME: r5 = the name at +r8 of the start level's slot, or r5 unchanged without a random start. Uses r6-r9, r12.
    a("STARTNAME:"); a("mflr r9"); a("BASE r12"); a("mtlr r9"); a("lwz r7, %d(r12)" % MB['start']); a("cmpwi r7, 0"); a("beqlr")
    a("cmplwi r7, %d" % len(STARTS)); a("bgtlr"); a("ADDR r5, STARTS"); a("mtlr r9"); a("addi r7, r7, -1; slwi r7, r7, 6; add r5, r5, r7; add r5, r5, r8; blr")
    # onGF(name): r3 = flag index, r31 = flag manager. Map paths become checks.
    a("ONGF:"); a("mflr r11"); a("BASE r12"); a("mtlr r11")
    a(valid("r4", "r31")); a("bgt ONGFOUT")
    a("addi r5, r3, -%d" % RES0); a("cmplwi r5, %d" % (RESN - 1)); a("bgt NOTRES"); a("li r3, -1"); a("b ONGFOUT"); a("NOTRES:")
    a("lwz r4, %d(r12)" % MB['apmode']); a("cmpwi r4, 0"); a("beq ONGFOUT")
    a("lwz r4, %d(r31)" % SAVE['seed']); a("cmpwi r4, 0"); a("beq ONGFOUT")      # not an Archipelago save
    a("addi r5, r3, -%d" % WM0); a("cmplwi r5, %d" % (WMN - 1)); a("bgt ONGFOUT")
    a("srwi r6, r5, 5; slwi r6, r6, 2; addi r6, r6, %d; clrlwi r7, r5, 27; li r8, 1; slw r8, r8, r7; lwzx r9, r31, r6; or r9, r9, r8; stwx r9, r31, r6; li r3, -1" % SAVE['wm'])
    a("ONGFOUT:"); a("cmpwi r3, 0"); a("blr")
    # The world map normally opens a road when its star is collected. In our saves the path item (GF_WM_*) opens it.
    # MAPNODE: r3 = road (0x14 bytes: name, from, star, to, GF_WM name), r27 = map nodes. Shows the levels on both ends.
    a("MAPNODE:"); a("mflr r0; stw r0, 4(r1); stwu r1, -0x18(r1); stw r3, 8(r1)")
    a(glob("r6", 0x100B5F58)); a(valid("r7", "r6")); a("bgt MNORIG"); a("lwz r7, %d(r6)" % SAVE['seed']); a("cmpwi r7, 0"); a("beq MNORIG")
    a("lwz r4, 0x10(r3)"); a(glob("r3", 0x100B4730)); a(call(0x2220F64)); a("cmpwi r3, 0"); a("blt MNNO")
    a(glob("r6", 0x100B5F58)); a("srwi r7, r3, 5; slwi r7, r7, 2; addi r7, r7, 0x500; lwzx r7, r6, r7; clrlwi r8, r3, 27; srw r7, r7, r8; andi. r7, r7, 1"); a("beq MNNO")
    a("lwz r3, 8(r1); lwz r4, 4(r3); mr r3, r27"); a(call(0x26620D4)); a("cmpwi r3, 0"); a("beq MNYES"); a("li r4, 1; stb r4, 0x10(r3)")
    a("MNYES:"); a("li r3, 1"); a("b MNOUT"); a("MNORIG:"); a(call(0x26421E4)); a("b MNOUT"); a("MNNO:"); a("li r3, 0")
    a("MNOUT:"); a("addi r1, r1, 0x18; lwz r0, 4(r1); mtlr r0; blr")
    # STAREVENT: back on the map with a collected star whose road is not open yet: isGF(r3 = flags, r4 = GF_WM name).
    # Report the check and answer yes, so that the map does not play the opening of a road that stays closed.
    a("STAREVENT:"); a("mflr r0; stw r0, 4(r1); stwu r1, -0x18(r1); stw r3, 8(r1); stw r4, 0xC(r1)")
    a(valid("r7", "r3")); a("bgt SEORIG"); a("lwz r7, %d(r3)" % SAVE['seed']); a("cmpwi r7, 0"); a("beq SEORIG")
    a(glob("r3", 0x100B4730)); a(call(0x2220F64)); a("addi r5, r3, -%d" % WM0); a("cmplwi r5, %d" % (WMN - 1)); a("bgt SEORIG")
    a("lwz r3, 8(r1); srwi r6, r5, 5; slwi r6, r6, 2; addi r6, r6, %d; clrlwi r7, r5, 27; li r8, 1; slw r8, r8, r7; lwzx r9, r3, r6; or r9, r9, r8; stwx r9, r3, r6; li r3, 1" % SAVE['wm']); a("b SEOUT")
    a("SEORIG:"); a("lwz r3, 8(r1); lwz r4, 0xC(r1)"); a(call(0x2221A28))
    a("SEOUT:"); a("addi r1, r1, 0x18; lwz r0, 4(r1); mtlr r0; blr")
    # SCRIPT: r29 = a script file that was just loaded. Changes the Toad's script in our saves, and only there.
    a("SCRIPT:"); a("mflr r11"); a("BASE r12"); a("mtlr r11")
    a("lwz r5, 0(r29)"); a(addr("r6", 0x41534607)); a("cmplw r5, r6"); a("bne SCOUT")
    for f, (option, size, edits) in enumerate(SCRIPTS):
        a("lwz r5, 8(r29)"); a(addr("r6", size)); a("cmplw r5, r6"); a("bne SCN%d" % f)
        a("li r7, 0; lwz r5, %d(r12)" % MB[option]); a("cmpwi r5, 0"); a("beq SCSET%d" % f); a("lwz r5, %d(r12)" % MB['apmode']); a("cmpwi r5, 0"); a("beq SCSET%d" % f)
        a(glob("r6", 0x100B5F58)); a(valid("r5", "r6")); a("bgt SCSET%d" % f); a("lwz r5, %d(r6)" % SAVE['seed']); a("cmpwi r5, 0"); a("beq SCSET%d" % f); a("li r7, 1")
        a("SCSET%d:" % f)
        for i, (off, old, new) in enumerate(edits):
            k = "%d_%d" % (f, i)
            a(addr("r8", off)); a("add r8, r8, r29; lbz r5, 0(r8)"); a("cmpwi r5, %d" % old); a("beq SCA" + k); a("cmpwi r5, %d" % new); a("bne SCB" + k)
            a("SCA%s:" % k); a("li r5, %d" % old); a("cmpwi r7, 0"); a("beq SCC" + k); a("li r5, %d" % new); a("SCC%s:" % k); a("stb r5, 0(r8)"); a("SCB%s:" % k)
        a("b SCOUT"); a("SCN%d:" % f)
    a("SCOUT:"); a("lbz r0, 0(r29); blr")
    # ISTOAD: r4 = label of a line -> r5 = its number when the Toad with the hints says it, otherwise 0. r9 = our data.
    a("ISTOAD:"); a("mflr r11"); a("BASE r9"); a("mtlr r11"); a("lwz r5, %d(r9)" % MB['hintprice']); a("cmpwi r5, 0"); a("beq ITNO"); a("lwz r5, %d(r9)" % MB['apmode']); a("cmpwi r5, 0"); a("beq ITNO")
    a(glob("r6", 0x100B5F58)); a(valid("r5", "r6")); a("bgt ITNO"); a("lwz r5, %d(r6)" % SAVE['seed']); a("cmpwi r5, 0"); a("beq ITNO")
    a("ADDR r7, LABEL"); a("mtlr r11"); a("addi r7, r7, -1; addi r8, r4, -1; li r10, 20"); a("ITCMP:"); a("lbzu r5, 1(r7); lbzu r6, 1(r8)"); a("cmpw r5, r6"); a("bne ITNO"); a("addi r10, r10, -1"); a("cmpwi r10, 0"); a("bne ITCMP")
    a("lbz r5, 1(r8); lbz r6, 2(r8); addi r5, r5, -48; addi r6, r6, -48; mulli r5, r5, 10; add r5, r5, r6; blr")
    a("ITNO:"); a("li r5, 0; blr")
    # LEAVE<n>: replaces "lbz r<n>, 0x60(r12)" with r12 = *(0x100B5EEC), the game's IsCourseCleared. The four places that
    # read it decide whether - leaves the level (field buttons, + menu, two hints on the screen). In our saves with the
    # option on it is always yes, except in Black Bowser's Castle. Called with bla, so no BASE: the cave is at 0x01800000.
    # Only r<n> and r12 are changed, and cr0 (each place compares right after).
    for n in (0, 9, 11):
        a("LEAVE%d:" % n); a("lis r12, 0x180; lwz r12, %d(r12)" % MB['leave']); a("cmpwi r12, 0"); a("beq LVORIG%d" % n)
        a(glob("r12", 0x100B5F58)); a("lwz r%d, %d(r12); srwi r%d, r%d, 16; cmplwi r%d, %d" % (n, SAVE['flags'], n, n, n, MAGIC)); a("bne LVORIG%d" % n)
        a("lwz r%d, %d(r12)" % (n, SAVE['seed'])); a("cmpwi r%d, 0" % n); a("beq LVORIG%d" % n)
        a(glob("r12", 0x100B5F54)); a("cmpwi r12, 0"); a("beq LVORIG%d" % n); a("lhz r%d, 4(r12)" % n); a("cmplwi r%d, 0x4B50" % n); a("beq LVORIG%d" % n)
        a("li r%d, 1; cmpwi r%d, 0; blr" % (n, n))
        a("LVORIG%d:" % n); a(glob("r12", 0x100B5EEC)); a("lbz r%d, 0x60(r12); cmpwi r%d, 0; blr" % (n, n))
    # LEAVEWM: replaces "bl 0x2658D58" at 0x241D224. In levels where the world map stays loaded (Chateau Chanterelle and
    # a few more), the + menu asks the world map whether this level was cleared instead of IsCourseCleared.
    a("LEAVEWM:"); a("lis r12, 0x180; lwz r12, %d(r12)" % MB['leave']); a("cmpwi r12, 0"); a("beq LWORIG")
    a(glob("r12", 0x100B5F58)); a("lwz r11, %d(r12); srwi r11, r11, 16; cmplwi r11, %d" % (SAVE['flags'], MAGIC)); a("bne LWORIG")
    a("lwz r11, %d(r12)" % SAVE['seed']); a("cmpwi r11, 0"); a("beq LWORIG")
    a(glob("r12", 0x100B5F54)); a("cmpwi r12, 0"); a("beq LWORIG"); a("lhz r11, 4(r12)"); a("cmplwi r11, 0x4B50"); a("beq LWORIG")
    a("li r3, 1; blr")
    a("LWORIG:"); a(addr("r12", 0x2658D58)); a("mtctr r12; bctr")
    # ISBTL: r3 = 1 while a battle is loaded: the map is Btl_..., read like the game's GetMapId(). Uses r3, r6-r8 only.
    a("ISBTL:"); a("li r3, 0"); a(glob("r6", 0x100B5F40)); a("lis r8, 0x4000")
    for off in (0x90, 0x33C):
        a("addis r7, r6, -0x1000; cmplw r7, r8; bgelr"); a("lwz r6, %d(r6)" % off)
    a("addis r7, r6, -0x1000; cmplw r7, r8; bgelr"); a("lwz r7, 0(r6); lis r8, 0x4274; ori r8, r8, 0x6C5F; cmpw r7, r8"); a("bnelr"); a("li r3, 1; blr")
    # CASE: replaces "bl SetPanelMax" (0x221258C) where the game gives a card slot upgrade (IC_PANEL_CASE, r3 = pouch,
    # r4 = slots + 1). With card slot shuffle, in our saves: no extra slot, but the check is marked by level
    # (Cherry Lake: flags bit 2, Sacred Forest: flags bit 3, Dark Bloo Inn: things bit 30). Called with bla.
    a("CASE:"); a("lis r12, 0x180; lwz r5, %d(r12)" % MB['slots']); a("cmpwi r5, 0"); a("beq CASEGO")
    a(glob("r6", 0x100B5F58)); a("cmpwi r6, 0"); a("beq CASEGO"); a(valid("r7", "r6")); a("bgt CASEGO"); a("lwz r7, %d(r6)" % SAVE['seed']); a("cmpwi r7, 0"); a("beq CASEGO")
    a("lhz r5, 4(r3)"); a("li r8, %d" % SAVE['flags'])
    a("li r9, 4; cmplwi r5, 0x5232; beq CASESET")            # R2
    a("li r9, 8; cmplwi r5, 0x4732; beq CASESET")            # G2
    a("li r8, %d; lis r9, 0x4000; cmplwi r5, 0x4233; beq CASESET" % SAVE['thing'])   # B3
    a("blr")                                                 # anywhere else: nothing, as with shuffle there is no other
    a("CASESET:"); a("lwzx r7, r6, r8; or r7, r7, r9; stwx r7, r6, r8; blr")
    a("CASEGO:"); a(addr("r12", 0x221258C)); a("mtctr r12; bctr")
    # TEMPLE: replaces "bl IsTemple(node r3)" twice in the world map's can-walk-from-a-to-b (0x266272C), which lets Mario
    # walk to and from any temple it shows. In our saves with Roshambo Medallions the temples show up by medallions, not
    # by roads, so a temple only counts as one while its road is open; otherwise the normal road check decides (no road).
    a("TEMPLE:"); a("addi r5, r3, -0x20"); a("cmplwi r5, 8"); a("li r3, 0"); a("bgelr"); a("li r3, 1")
    a("lis r12, 0x180; lwz r7, %d(r12)" % MB['medals']); a("cmpwi r7, 0"); a("beqlr")
    a(glob("r6", 0x100B5F58)); a("cmpwi r6, 0"); a("beqlr"); a(valid("r7", "r6")); a("li r3, 1"); a("bgtlr"); a("lwz r7, %d(r6)" % SAVE['seed']); a("cmpwi r7, 0"); a("beqlr")
    a("mflr r11"); a("ADDR r8, TEMPLEGF"); a("mtlr r11"); a("slwi r5, r5, 1; lhzx r5, r8, r5")
    a("srwi r7, r5, 5; slwi r7, r7, 2; addi r7, r7, 0x500; lwzx r7, r6, r7; clrlwi r8, r5, 27; srw r7, r7, r8; clrlwi r3, r7, 31; blr")
    # APTEXT: r4 = label -> r3 = our text for it, or 0. In our saves: the message of the achievement bar while one is being
    # made, and the names of levels on the world map. Keeps r4; uses r3, r5-r11.
    a("APTEXT:"); a("mflr r11"); a("BASE r9"); a("mtlr r11"); a("li r3, 0"); a("lwz r5, %d(r9)" % MB['apmode']); a("cmpwi r5, 0"); a("beqlr")
    a(glob("r6", 0x100B5F58)); a("cmpwi r6, 0"); a("beqlr"); a(valid("r5", "r6")); a("bgtlr"); a("lwz r5, %d(r6)" % SAVE['seed']); a("cmpwi r5, 0"); a("beqlr")
    a("lwz r5, %d(r9)" % MB['notify']); a("cmpwi r5, 0"); a("beq APWM")
    a("ADDR r7, LETTER"); a("mtlr r11"); a("addi r7, r7, -1; addi r8, r4, -1"); a("APLT:"); a("lbzu r5, 1(r7); lbzu r6, 1(r8)"); a("cmpw r5, r6"); a("bne APWM"); a("cmpwi r5, 0"); a("bne APLT")
    a("ADDR r3, NOTETEXT"); a("mtlr r11"); a("blr")
    a("APWM:"); a("li r3, 0")
    for i, c in enumerate(b"Wld_Fld_"): a("lbz r5, %d(r4)" % i); a("cmpwi r5, %d" % c); a("bnelr")
    a("lbz r5, 10(r4)"); a("cmpwi r5, 0"); a("bnelr"); a("lhz r6, 8(r4)"); a("ADDR r7, CODES"); a("mtlr r11"); a("li r10, 0")
    a("APCODE:"); a("lhz r5, 0(r7)"); a("cmpwi r5, 0"); a("beqlr"); a("cmpw r5, r6"); a("beq APSLOT"); a("addi r7, r7, 2; addi r10, r10, 1"); a("b APCODE")
    a("APSLOT:"); a("ADDR r3, WMTEXT"); a("mtlr r11"); a("mulli r10, r10, %d; add r3, r3, r10; lhz r5, 0(r3)" % WMSLOT); a("cmpwi r5, 0"); a("bnelr"); a("li r3, 0; blr")
    # ISHUEY: r4 = label of a line -> r5 = 1 when it is one of Huey's hints in our save. All of them are called Hint_*. Not
    # his greeting before the very first hint (TN_38) and not the lines of the conveyor belt (KP_05_*), used by its own event.
    a("ISHUEY:"); a("mflr r11"); a("BASE r9"); a("mtlr r11"); a("lwz r5, %d(r9)" % MB['apmode']); a("cmpwi r5, 0"); a("beq IHNO")
    a(glob("r6", 0x100B5F58)); a(valid("r5", "r6")); a("bgt IHNO"); a("lwz r5, %d(r6)" % SAVE['seed']); a("cmpwi r5, 0"); a("beq IHNO")
    for i, c in enumerate(b"Hint_"): a("lbz r5, %d(r4)" % i); a("cmpwi r5, %d" % c); a("bne IHNO")
    for n, t in enumerate((b"TN_38", b"KP_05")):
        for i, c in enumerate(t): a("lbz r5, %d(r4)" % (5 + i)); a("cmpwi r5, %d" % c); a("bne IHOK%d" % n)
        a("b IHNO"); a("IHOK%d:" % n)
    a("li r5, 1; blr"); a("IHNO:"); a("li r5, 0; blr")
    # SAYLINE: a talk window gets the label r4. While events are skipped the game answers every question with yes by
    # itself, so the Toad is never skipped: normal speed until this talk is over.
    a("SAYLINE:"); a("mflr r0; stw r0, 4(r1); stwu r1, -0x18(r1); stw r3, 8(r1); stw r4, 0xC(r1)"); a("bl ISTOAD"); a("cmpwi r5, 0"); a("bne SLSLOW"); a("bl ISHUEY"); a("cmpwi r5, 0"); a("beq SLOUT"); a("SLSLOW:")
    a("li r5, 1; stw r5, %d(r9); li r5, 0; stw r5, %d(r9)" % (MB['noskip'], MB['active'])); a(glob("r3", 0x100B5EEC)); a("li r4, 0"); a(call(0x22B5AB4))
    a("SLOUT:"); a("lwz r3, 8(r1); lwz r4, 0xC(r1); addi r1, r1, 0x18; lwz r0, 4(r1); mtlr r0; mr r29, r3; blr")
    # HINTTEXT: r3 = messages, r4 = label. Gives the Toad's lines our own text.
    a("HINTTEXT:"); a("mflr r0; stw r0, 4(r1); stwu r1, -0x18(r1); stw r4, 8(r1); stw r3, 0x10(r1)"); a(call(0x243886C)); a("stw r3, 0xC(r1); lwz r4, 8(r1)")
    a("bl APTEXT"); a("cmpwi r3, 0"); a("bne HTOUT")
    a("bl ISHUEY"); a("cmpwi r5, 0"); a("beq HTTOAD")
    a("lwz r5, %d(r9); addi r5, r5, 1; stw r5, %d(r9)" % (MB['hueyused'], MB['hueyused'])); a("li r5, 1; stw r5, %d(r9); li r5, 0; stw r5, %d(r9)" % (MB['noskip'], MB['active'])); a(glob("r3", 0x100B5EEC)); a("cmpwi r3, 0"); a("beq HTHUEY"); a("li r4, 0"); a(call(0x22B5AB4))
    a("HTHUEY:"); a("BASE r9"); a("lwz r5, %d(r9)" % MB['hueystate']); a("cmpwi r5, %d" % READY); a("bne HTPARK"); a("ADDR r3, HUEYS"); a("lwz r5, %d(r9); clrlwi r5, r5, 31; slwi r5, r5, 10; add r3, r3, r5" % MB['hueybuf']); a("b HTOUT")
    a("HTPARK:"); a("ADDR r4, PARK"); a("lwz r3, 0x10(r1)"); a(call(0x243886C)); a("cmpwi r3, 0"); a("bne HTOUT"); a("b HTORIG")
    a("HTTOAD:"); a("bl ISTOAD"); a("cmpwi r5, 0"); a("beq HTORIG")
    a("cmpwi r5, 4"); a("bne HTQUEST"); a("lwz r3, %d(r9)" % MB['answer']); a("cmpwi r3, 0"); a("beq HTORIG"); a("b HTOUT"); a("HTQUEST:"); a("cmpwi r5, 30"); a("bne HTNOLIST"); a("ADDR r3, CHOICETEXT"); a("b HTOUT"); a("HTNOLIST:")
    for n in (1, 2, 9, 17, 18): a("cmpwi r5, %d" % n); a("beq HTASK")
    a("b HTORIG"); a("HTASK:"); a("li r5, 1; stw r5, %d(r9)" % MB['dialog']); a("ADDR r5, WAITA"); a("stw r5, %d(r9)" % MB['answer'])
    a("ADDR r3, WAITQ"); a("lwz r5, %d(r9)" % MB['hintstate']); a("cmpwi r5, %d" % READY); a("beq HTREADY"); a("lwz r5, %d(r9)" % MB['progstate']); a("cmpwi r5, %d" % READY); a("bne HTOUT")
    a("HTREADY:"); a("ADDR r3, ASKTEXT"); a("b HTOUT")
    a("HTORIG:"); a("lwz r3, 0xC(r1)"); a("HTOUT:"); a("addi r1, r1, 0x18; lwz r0, 4(r1); mtlr r0; blr")
    # CHOICE: inside 0x25E5244, which all of the game's Wait() versions ask when a talk window is done, r3 = its result.
    # Anything but 0 becomes the answer; for 0 they go on to ask which line was chosen (0x25E51BC, 0 = yes).
    # After our question the answer is always 1, so that the script goes on to line 04.
    a("CHOICE:"); a("mflr r0; stw r0, 4(r1); stwu r1, -0x18(r1); stw r30, 0x10(r1); stw r31, 0xC(r1)"); a("BASE r30"); a("mr r31, r3")
    a("lwz r5, %d(r30)" % MB['dialog']); a("cmpwi r5, 0"); a("beq CHOUT"); a("li r5, 0; stw r5, %d(r30)" % MB['dialog'])
    a("cmpwi r31, 0"); a("bne CHKNOWN"); a(glob("r3", 0x100B5F7C)); a(call(0x25E51BC)); a("mr r31, r3"); a("CHKNOWN:")
    # r9 = our fields of the chosen kind of hint: +0 state, +4 location, +8 player, +12 buffer. r8 = price, r10 = buffers
    a("addi r9, r30, %d; lwz r8, %d(r30)" % (MB['hintstate'], MB['hintprice'])); a(glob("r7", 0x100B5F58)); a("lwz r5, %d(r7); srwi r5, r5, 16; addi r5, r5, 1; mullw r8, r8, r5; lwz r11, %d(r30)" % (SAVE['wm'] + 4, MB['hintbuf'])); a("ADDR r10, HINTS")
    a("lwz r5, %d(r30); lwz r6, %d(r30)" % (MB['hintstate'], MB['progstate'])); a("cmpwi r5, %d" % READY); a("beq CHASKED"); a("cmpwi r6, %d" % READY); a("beq CHASKED")
    a("li r31, 0")                             # there was no question: say why
    a("CHASKED:"); a("ADDR r6, BYE"); a("cmpwi r31, 1"); a("bgt CHSAY"); a("blt CHKIND"); a("lwz r8, %d(r30)" % MB['progprice']); a("cmpwi r8, 0"); a("beq CHSAY")
    a("addi r9, r30, %d; lwz r11, %d(r30)" % (MB['progstate'], MB['progbuf'])); a("ADDR r10, PROGS"); a("CHKIND:")
    a("ADDR r6, WAITA"); a("lwz r5, 0(r9)"); a("cmpwi r5, %d" % READY); a("beq CHPAY"); a("cmpwi r5, %d" % NONE); a("bne CHSAY"); a("ADDR r6, NONE"); a("b CHSAY"); a("CHPAY:")
    a(glob("r3", 0x100B5F54)); a("lwz r5, 0xFC(r3)"); a("ADDR r6, POOR"); a("cmpw r5, r8"); a("blt CHSAY")
    a("li r5, %d; stw r5, 0(r9); slwi r11, r11, 10; add r10, r10, r11; stw r10, 8(r1); neg r4, r8" % SOLD)
    a("cmpwi r31, 0"); a("bne CHNOCOUNT"); a("lwz r5, %d(r7); addis r5, r5, 1; stw r5, %d(r7)" % (SAVE['wm'] + 4, SAVE['wm'] + 4)); a("CHNOCOUNT:")
    a(call(0x2212294)); a("lwz r6, 8(r1)")
    a("CHSAY:"); a("stw r6, %d(r30); li r3, 1" % MB['answer']); a("CHOUT:"); a("lwz r30, 0x10(r1); lwz r31, 0xC(r1); addi r1, r1, 0x18; lwz r0, 4(r1); mtlr r0; lwz r0, 0x1C(r1); blr")
    # LISTLEN: length of the text for a list of answers (r28 + 0xAC). The game takes it from its own message file.
    a("LISTLEN:"); a("mflr r0; stw r0, 4(r1); stwu r1, -0x10(r1)"); a("lwz r5, 0xAC(r28)"); a("ADDR r6, CHOICETEXT"); a("cmplw r5, r6"); a("beq LLOURS")
    a(call(0x2438B00)); a("b LLOUT"); a("LLOURS:"); a("mr r3, r5"); a(call(0x267C6B8)); a("srwi r3, r3, 1")
    a("LLOUT:"); a("addi r1, r1, 0x10; lwz r0, 4(r1); mtlr r0; blr")
    # KEYADD: replaces the first instruction of the pouch's AddKeyItem (0x2212554: r3 = pouch, r4 = key number), which both
    # picking a key item up and the scripts' AddKeyItem use. With Key Item Shuffle in our saves our key items are not
    # added; the client gives them with 'bypass' set when they arrive from the multiworld.
    a("KEYADD:"); a("mflr r0"); a("BASE r12"); a("mtlr r0")
    a("lwz r5, %d(r12)" % MB['keys']); a("cmpwi r5, 0"); a("beq KAORIG"); a("lwz r5, %d(r12)" % MB['apmode']); a("cmpwi r5, 0"); a("beq KAORIG")
    a("lwz r5, %d(r12)" % MB['bypass']); a("cmpwi r5, 0"); a("bne KAORIG")
    a(glob("r5", 0x100B5F58)); a("cmpwi r5, 0"); a("beq KAORIG"); a(valid("r6", "r5")); a("bgt KAORIG"); a("lwz r6, %d(r5)" % SAVE['seed']); a("cmpwi r6, 0"); a("beq KAORIG")
    a("ADDR r6, KEYIDX"); a("mtlr r0"); a("lwz r8, %d(r12)" % MB['keys']); a("addi r6, r6, -4")
    a("KALOOP:"); a("lwzu r7, 4(r6)"); a("andi. r9, r8, 1"); a("beq KANEXT"); a("cmpw r7, r4"); a("beqlr")
    a("KANEXT:"); a("srwi r8, r8, 1"); a("cmpwi r8, 0"); a("bne KALOOP")
    a("KAORIG:"); a("addi r3, r3, 0x1E4"); a(addr("r12", 0x2210BF0)); a("mtctr r12; bctr")
    # real-Thing pickup: r3 = category manager, r4 = item data
    a("ROBJ:"); a("mflr r0"); a("BASE r12"); a("mtlr r0")
    a("lwz r5, %d(r12)" % MB['apmode']); a("cmpwi r5, 0"); a("beq RORIG"); a("lwz r5, %d(r12)" % MB['bypass']); a("cmpwi r5, 0"); a("bne RORIG")
    a(glob("r5", 0x100B5F58)); a(valid("r6", "r5")); a("bgt RORIG"); a("lwz r5, %d(r5)" % SAVE['seed']); a("cmpwi r5, 0"); a("beq RORIG")
    a("stw r0, 4(r1); stwu r1, -0x70(r1); stw r31, 0x6C(r1); stw r30, 0x68(r1); mr r31, r4; mr r30, r3")
    a("lwz r6, 0(r4); addi r3, r1, 0x10; li r4, 0x40"); a(addr("r5", 0x1003132C)); a("crclr 6"); a(call(0x2747AF8))
    a(glob("r3", 0x100B4730)); a("addi r4, r1, 0x10"); a(call(0x2220F64))
    # the Teapot and the Bottle Opener: their squeeze scene follows, at normal speed until it is over (FRAME clears
    # noskip). Only these two: other Things' scenes, like the Plunger pulling the Toad out of Indigo Underground's pipe,
    # stay fast (0.9.29; 0.9.24 to 0.9.28 slowed every Thing)
    a("cmpwi r3, %d" % SLOW_THINGS[0]); a("beq RBSLOW"); a("cmpwi r3, %d" % SLOW_THINGS[1]); a("bne RBFAST")
    a("RBSLOW:"); a("BASE r6"); a("li r7, 1; stw r7, %d(r6)" % MB['noskip']); a("RBFAST:")
    a("addi r5, r3, -%d" % TW0); a("cmplwi r5, %d" % (TWN - 1)); a("bgt RBACK")
    # A Thing whose check is already done is a real one: the harbour Toad's second Magnifying Glass, the shop (0.9.5)
    a(glob("r6", 0x100B5F58)); a("li r7, 1; slw r7, r7, r5; lwz r8, %d(r6); and. r9, r8, r7; bne RBACK" % SAVE['thing'])
    a("or r8, r8, r7; stw r8, %d(r6); li r3, 1" % SAVE['thing'])
    a("lwz r31, 0x6C(r1); lwz r30, 0x68(r1); addi r1, r1, 0x70; lwz r0, 4(r1); mtlr r0; blr")
    a("RBACK:"); a("mr r4, r31; mr r3, r30; lwz r31, 0x6C(r1); lwz r30, 0x68(r1); addi r1, r1, 0x70; lwz r0, 4(r1); mtlr r0")
    a("RORIG:"); a(addr("r12", 0x22C7D44)); a("mtctr r12; mflr r0; bctr")
    # NEWGAME: the title screen has just reset the save data and picks the Opening scene.
    # OPENEND: the opening movie is over. REVERT: back to the last save, which may not exist yet.
    a("NEWGAME:"); a("mflr r0; stw r0, 4(r1); stwu r1, -0x20(r1); stw r3, 0x18(r1); stw r4, 0x14(r1); li r5, %d" % MOVIE); a("b NGIN")
    a("OPENEND:"); a("mflr r0; stw r0, 4(r1); stwu r1, -0x20(r1); stw r3, 0x18(r1); stw r4, 0x14(r1); li r5, %d" % SETTLE)
    a("NGIN:"); a("bl SETUP"); a("lwz r3, 0x18(r1); lwz r4, 0x14(r1)"); a(call(0x2452128))
    a("addi r1, r1, 0x20; lwz r0, 4(r1); mtlr r0; blr")
    a("REVERT:"); a("mflr r0; stw r0, 4(r1); stwu r1, -0x20(r1)"); a(glob("r6", 0x100B5F58)); a("li r5, 1"); a(valid("r7", "r6")); a("ble RVOURS"); a("li r5, 0"); a("RVOURS:"); a("stw r5, 0x10(r1)")
    a(call(0x21EE6B8)); a("stw r3, 0x18(r1); lwz r5, 0x10(r1)"); a("cmpwi r5, 0"); a("beq RVOUT"); a("li r5, 0"); a("bl SETUP")
    a("RVOUT:"); a("lwz r3, 0x18(r1); addi r1, r1, 0x20; lwz r0, 4(r1); mtlr r0; blr")
    # marks the save and presets the story flags, unless that was already done. r5 = opening movie running
    a("SETUP:"); a("mflr r0"); a("BASE r12"); a("mtlr r0"); a("stw r5, %d(r12)" % MB['opening']); a(glob("r5", 0x100B5F58))
    a(valid("r6", "r5")); a("ble NGOUT")
    a("li r6, 0; stw r6, %d(r5); stw r6, %d(r5); stw r6, %d(r5); stw r6, %d(r5)" % (SAVE['count'], SAVE['wm'], SAVE['wm'] + 4, SAVE['thing']))
    a("lwz r6, %d(r12); stw r6, %d(r5); lis r6, %d; stw r6, %d(r5)" % (MB['seed'], SAVE['seed'], MAGIC, SAVE['flags']))
    a("lwz r6, %d(r12)" % MB['newgame']); a("cmpwi r6, 0"); a("beq NGOUT")
    a("mflr r0"); a("ADDR r7, FLAGS"); a("mtlr r0"); a("addi r7, r7, -2"); a("NGLOOP:"); a("lhzu r8, 2(r7)"); a("cmpwi r8, 0"); a("beq NGDONE")
    a("srwi r9, r8, 5; slwi r9, r9, 2; addi r9, r9, 0x500; clrlwi r10, r8, 27; li r11, 1; slw r11, r11, r10; lwzx r10, r5, r9; or r10, r10, r11; stwx r10, r5, r9"); a("b NGLOOP")
    a("NGDONE:"); a("li r8, 17; stb r8, 1116(r5); lis r8, %d; ori r8, r8, 1; stw r8, %d(r5)" % (MAGIC, SAVE['flags']))
    a("NGOUT:"); a("blr")
    # PAD: replaces the GamePad update's "stw r10, 4(r30)" (new held buttons). Counts fresh A presses for fleeing.
    a("PAD:"); a("mflr r11"); a("BASE r12"); a("mtlr r11")
    a("lwz r9, 4(r30); stw r10, 4(r30)")
    a("andi. r8, r10, 0x100"); a("beq PDECAY"); a("andi. r8, r9, 0x100"); a("bne PDECAY")
    a("lwz r8, %d(r12); addi r8, r8, 1; cmpwi r8, %d" % (MB['mash'], MASH_MAX)); a("ble PSET"); a("li r8, %d" % MASH_MAX)
    a("PSET:"); a("stw r8, %d(r12)" % MB['mash'])
    a("PDECAY:"); a("lwz r7, %d(r12); addi r7, r7, 1; cmpwi r7, %d" % (MB['mashtick'], MASH_DECAY)); a("blt PTICK")
    a("li r7, 0; lwz r8, %d(r12); cmpwi r8, 0" % MB['mash']); a("beq PTICK"); a("addi r8, r8, -1; stw r8, %d(r12)" % MB['mash'])
    a("PTICK:"); a("stw r7, %d(r12)" % MB['mashtick']); a("blr")
    # JUDGE: replaces "cmpw r3, r28" in JudgeEscapeSuccess (r3 = rand(99), r28 = the chance). Raises the chance.
    a("JUDGE:"); a("mflr r11"); a("BASE r12"); a("mtlr r11")
    a("lwz r9, %d(r12); stw r9, %d(r12)" % (MB['mash'], MB['fleepresses'])); a(glob("r7", 0x100B5F40)); a("cmpwi r7, 0"); a("beq JKEEP")
    a("lwz r7, 0x90(r7); cmpwi r7, 0"); a("beq JKEEP"); a("lwz r8, 0x93C(r7); stw r8, %d(r12)" % MB['fleebase']); a("cmpwi r8, 0"); a("ble JKEEP")
    a("mulli r9, r9, %d; add r9, r28, r9; cmpwi r9, %d" % (MASH_STEP, MASH_CAP)); a("ble JCAP"); a("li r9, %d" % MASH_CAP)
    a("JCAP:"); a("cmpw r9, r28"); a("ble JKEEP"); a("mr r28, r9")
    a("JKEEP:"); a("li r9, 0; stw r9, %d(r12); stw r28, %d(r12)" % (MB['mash'], MB['fleechance'])); a("cmpw r3, r28"); a("blr")
    return L

def build(flags, kit):
    data = bytearray(HEADER); data[0:12] = b"CSAPRANDMBX8"; struct.pack_into(">I", data, MB['gooner'], 1)
    fl = b"".join(struct.pack(">H", f) for f in flags) + b"\0\0"; fl += b"\0" * (-len(fl) % 4)
    kt = b"".join(k.encode().ljust(24, b"\0") for k in kit) + b"\0\0\0\0"
    ENT = b"Bero_N01".ljust(12, b"\0")
    lab = {"FLAGS": HEADER, "KIT": HEADER + len(fl), "ENTRANCE": HEADER + len(fl) + len(kt)}
    data += fl + kt + ENT
    lab["DUMMY"] = len(data); data += bytes(0x40)
    lab["NOSKIPMAPS"] = len(data); data += b"".join(m.encode().ljust(0x20, b"\0") for m in NOSKIPMAPS) + bytes(0x20)
    lab["LEMONMAP"] = len(data); data += LEMONMAP.encode().ljust(0x20, b"\0")
    lab["SLOWROOMS"] = len(data); data += b"".join(m.encode().ljust(0x20, b"\0") + struct.pack(">HH", bit, flag) for m, bit, flag in SLOW_ROOMS) + bytes(0x24)
    lab["KEYNAMES"] = len(data); data += b"".join(k.encode().ljust(0x20, b"\0") for k in KEYITEMS)
    lab["KEYIDX"] = len(data); data += b"\xff" * (4 * len(KEYITEMS))
    lab["TEMPLEGF"] = len(data); data += b"".join(struct.pack(">H", g) for g in TEMPLE_GF)
    lab["STARTS"] = len(data); data += b"".join(m.encode().ljust(0x20, b"\0") + l.encode().ljust(0x20, b"\0") for m, l in STARTS)
    lab["LABEL"] = len(data); data += b"TN_PortArea_MonoSiri"
    lab["ASKTEXT"] = len(data); lab["CHOICETEXT"] = len(data) + CHOICES; lab["HINTS"] = len(data) + HINT0; lab["PROGS"] = len(data) + PROG0; lab["HUEYS"] = len(data) + HUEY0; lab["NOTETEXT"] = len(data) + NOTE0; lab["WMTEXT"] = len(data) + WMTXT; struct.pack_into(">I", data, MB['textoff'], len(data)); data += bytes(TEXTS)
    lab["CODES"] = len(data); data += "".join(LEVELCODES).encode() + b"\0\0" + bytes(-(len(LEVELCODES) * 2 + 2) % 4)
    lab["LETTER"] = len(data); data += b"Notification_Achieve_Letter\0" + bytes(-28 % 4)
    lab["FLOATS"] = len(data); data += struct.pack(">ff", 0.0, 1.0)
    lab["PARK"] = len(data); data += HUEYLINE + b"\0" * (4 - len(HUEYLINE) % 4)
    for k, t in LINES.items():
        lab[k] = len(data); data += t.encode("utf-16-be") + b"\0\0"; data += bytes(-len(data) % 4)
    start = len(data)
    # expand to single instructions
    ins = []; labels = {}
    for ln in program(flags, kit):
        if ln.endswith(":") and ";" not in ln: labels[ln[:-1]] = len(ins); continue
        for one in [x.strip() for x in ln.split(";") if x.strip()]:
            m = re.match(r"BASE (r\d+)", one)
            if m:
                ins.append(("bl4", None)); ins.append(("mflr", m[1])); ins.append(("basefix", m[1])); continue
            m = re.match(r"ADDR (r\d+), (\w+)", one)
            if m: ins.append(("bl4", None)); ins.append(("mflr", m[1])); ins.append(("addrfix", (m[1], m[2]))); continue
            ins.append(("i", one))
    out = []
    asm = lambda t: struct.unpack(">I", bytes(ks.asm(re.sub(r"\br(\d+)\b", r"\1", t))[0]))[0]
    for n, (k, v) in enumerate(ins):
        pc = start + 4 * n
        if k == "bl4": w = 0x48000005
        elif k == "mflr": w = 0x7C0802A6 | int(v[1:]) << 21
        elif k == "basefix":   # address of the mflr instruction is pc-4
            r = int(v[1:]); w = 0x38000000 | r << 21 | r << 16 | (-(pc - 4) & 0xFFFF)
        elif k == "addrfix":
            r = int(v[0][1:]); w = 0x38000000 | r << 21 | r << 16 | ((lab[v[1]] - (pc - 4)) & 0xFFFF)
        else:
            m = re.match(r"(b|bl|beq|bne|bgt|blt|bge|ble) ([A-Z]\w+)$", v)
            if m:
                d = (labels[m[2]] - n) * 4
                w = 0x48000000 | d & 0x3FFFFFC if m[1] == "b" else 0x48000001 | d & 0x3FFFFFC if m[1] == "bl" else {"beq": 0x41820000, "bne": 0x40820000, "bgt": 0x41810000, "blt": 0x41800000, "bge": 0x40800000, "ble": 0x40810000}[m[1]] | d & 0xFFFC
            else:
                m = re.match(r"mflr r(\d+)$", v)
                w = 0x7C0802A6 | int(m[1]) << 21 if m else 0x4CC63182 if v == "crclr 6" else 0x7C0004AC if v == "sync" else asm(v)
        out.append(w)
    data += b"".join(struct.pack(">I", w) for w in out)
    ent = {k: start + 4 * labels[k] for k in ("FRAME", "ONGF", "ROBJ", "KEYADD", "NEWGAME", "OPENEND", "REVERT", "MOVIE", "LINK", "BEGINMAP", "CASE", "TEMPLE", "MAPNODE", "STAREVENT", "SCRIPT", "HINTTEXT", "CHOICE", "SAYLINE", "LISTLEN", "LEAVE0", "LEAVE9", "LEAVE11", "LEAVEWM", "PAD", "JUDGE")}
    return bytes(data), ent
