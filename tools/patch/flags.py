import json,os
H=os.environ['HOME']+'/x/'
sw=json.load(open(H+'switch.json'))['gfSwitchTable']; f=json.load(open(H+'flags.json'))
of={(a,b):v for a,b,v in f['of']}; wh={(a,b):v for a,b,v in f['white']}
N="GF_TN_FirstBlueArea_FLG GF_EXT_TN_GetHammer GF_EXT_TN_CheckBreakBridge GF_EXT_HammerEXP_Get GF_TN_KUR_SneakAttack_Over GF_TN_DefeatedGuestHouseHeiho GF_TN_FirstGuestHouse_FLG GF_TN_KUR_WoodenBox_Over GF_TN_STHEI_Waterfall_Drift GF_TN_RepairPostmanKNP_FLG GF_TN_ClerkKNP_FLG GF_TN_RepairStairs_FLG GF_WM_T1_to_R1 GF_EXT_Paperyze_Unable".split()
preset=[sw[n.lower()] for n in N]+[8029]
T='Fld_TN_'
preset+=[wh[(T+a,b)] for a,b in [('BlueArea','WhiteKNP08'),('RedArea','WhiteKNP01'),('RedArea','WhiteKNP02'),('RedArea','WhiteKNP03'),('RedArea','WhiteKNP04'),('RedArea','WhiteKNP05'),('BlueArea','WhiteKNP01'),('BlueArea','WhiteKNP02'),('YellowArea','WhiteKNP01'),('YellowArea','WhiteKNP02'),('Shop','WhiteKNP01'),('BlueArea','White51'),('YellowArea','White51')]]
preset+=[of[(T+a,b)] for a,b in [('BlueArea','Stairs_Gate'),('PortArea','BLWB01'),('RedArea','Switch_01'),('RedArea','Switch_02'),('RedArea','Switch_03'),('RedArea','Hatch_PKY'),('YellowArea','Block_W01'),('YellowArea','Block_W02'),('RedArea','GoalStar_R1')]]
KIT=['PNL_JUMP_100']*4+['PNL_HAMMER_100']*4+['PNL_JUMPX2_100','PNL_HAMMERX2_100','PNL_KINOKO_100','PNL_KINOKO_100']
