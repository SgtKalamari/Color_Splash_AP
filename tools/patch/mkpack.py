import struct,os,sys,re
import cave,flags
blob,ent=cave.build(flags.preset,flags.KIT); W=[struct.unpack_from('>I',blob,i)[0] for i in range(0,len(blob),4)]
var={cave.MB['seed']:'$seed',cave.MB['skipmode']:'$skipmode',cave.MB['newgame']:'$newgame',cave.MB['apmode']:'$apmode',cave.MB['ablock']:'$ablock',cave.MB['hintprice']:'$hintprice',cave.MB['progprice']:'$progprice',cave.MB['medals']:'$medals',cave.MB['leave']:'$leave',cave.MB['start']:'$start',cave.MB['slots']:'$slots',cave.MB['keys']:'$keys',cave.MB['hp']:'$hp'}
lab={v:'_CSR_'+k.title() for k,v in ent.items()}; lab[0]='_CSR_Mailbox'
out=['; Color Splash QoL + Archipelago support. EU (PAL) version, update-free (v0).','; Generated file: the words below are PowerPC code and data. See README.txt for what each hook does.','','[ColorSplashRandomizerEUv0]','moduleMatches = 0xca6b9a52','','.origin = codecave','']
for i,w in enumerate(W):
    if 4*i in lab: out.append(lab[4*i]+':')
    out.append('.int '+var.get(4*i,'0x%08x'%w))
out+=['','; every frame while a level or town runs: cutscene skip, item delivery','0x022B393C = bla _CSR_Frame','; a world map path is about to open','0x02221AC8 = bla _CSR_Ongf','; a Thing was picked up','0x022C7D40 = ba _CSR_Robj','; a key item is added to the pouch','0x02212554 = ba _CSR_Keyadd','; the title screen starts a new game','0x024402D8 = bla _CSR_Newgame','; the opening movie is over','0x02443708 = bla _CSR_Openend','; the world map asks whether a road is open','0x02662454 = bla _CSR_Mapnode','; can Mario walk to or from a Roshambo Temple','0x02662754 = bla _CSR_Temple','0x02662764 = bla _CSR_Temple','0x0264D58C = bla _CSR_Starevent','; Know-It-All Toad: his script, his lines, the answer to his question','0x0211B6E8 = bla _CSR_Script','0x02438ADC = bla _CSR_Hinttext','0x025E5278 = bla _CSR_Choice','0x025EC690 = bla _CSR_Sayline','0x025ED14C = bla _CSR_Listlen','; the map and entrance a new game starts at','0x024436D4 = bla _CSR_Beginmap','; a card slot upgrade (IC_PANEL_CASE) raises the cards per turn','0x022C750C = bla _CSR_Case','0x024436F4 = bla _CSR_Link','; IsCourseCleared, where it decides whether - leaves the level','0x0229C57C = bla _CSR_Leave11','0x022A5998 = bla _CSR_Leave0','0x0241D244 = bla _CSR_Leave0','0x02571C98 = bla _CSR_Leave9','0x0241D224 = bla _CSR_Leavewm','; while the opening movie plays','0x0244322C = bla _CSR_Movie','; "back to the last save" after a game over','0x02457358 = bla _CSR_Revert','; the GamePad update stores the held buttons: count A presses for fleeing','0x0243B958 = bla _CSR_Pad','; JudgeEscapeSuccess compares its roll with the chance: mashing A raises the chance','0x0213224C = bla _CSR_Judge','']
rules='''[Definition]
titleIds = 000500001F600B00
name = QoL and Archipelago
path = "Paper Mario: Color Splash/Mods/QoL and Archipelago"
description = Cutscene skipping, a new game that starts after the Port Prisma opening, and Archipelago support.||Set Archipelago to On only when playing with the Color Splash Client.|EU (PAL) version without updates. Choose options before starting the game.
version = 7

[Default]
$skipmode:int = 1
$newgame:int = 1
$apmode:int = 0

[Preset]
category = Cutscenes
name = Hold ZL to skip
default = 1
$skipmode:int = 1

[Preset]
category = Cutscenes
name = Skip automatically (hold ZL to watch)
$skipmode:int = 2

[Preset]
category = Cutscenes
name = Never skip
$skipmode:int = 0

[Preset]
category = New game
name = Skip the opening
default = 1
$newgame:int = 1

[Preset]
category = New game
name = Play the opening
$newgame:int = 0

[Preset]
category = Archipelago
name = Off
default = 1
$apmode:int = 0

[Preset]
category = Archipelago
name = On
$apmode:int = 1
'''
def write(d):
    os.makedirs(d,exist_ok=True); open(d+'/rules.txt','w',newline='\n').write(rules); open(d+'/patch_ColorSplash.asm','w',newline='\n').write('\n'.join(out))
if __name__=='__main__':
    if sys.argv[1]=='--template': open(sys.argv[2],'w',newline='\n').write('\n'.join(out))
    else:
        out[:]=[l.replace('$seed','0x00000000').replace('$ablock','0x00000000').replace('$hintprice','0x00000000').replace('$progprice','0x00000000').replace('$medals','0x00000000').replace('$leave','0x00000000').replace('$start','0x00000000').replace('$slots','0x00000000') for l in out]; write(sys.argv[1])
