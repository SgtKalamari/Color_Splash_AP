"""Re-assemble the finished .asm the way Cemu does and compare with the tested blob."""
import re,sys,struct
import cave,flags
def assemble(path,vars):
    org=0x01800000; pc=0; lab={}; code={}; cavemem=bytearray()
    for ln in open(path):
        ln=re.split('[;#]',ln)[0].strip()
        if not ln or ln[0]=='[' or ln.startswith(('moduleMatches','.origin')): continue
        if ln.endswith(':'): lab[ln[:-1]]=org+len(cavemem); continue
        m=re.fullmatch(r'\.int (\S+)',ln)
        if m: cavemem+=struct.pack('>I',vars[m[1]] if m[1][0]=='$' else int(m[1],0)); continue
        m=re.fullmatch(r'(0x[0-9A-F]+) = (bla|ba) (\w+)',ln); assert m,ln
        code[int(m[1],16)]=0x48000002|(m[2]=='bla')|(lab[m[3]]&0x3FFFFFC)
    return bytes(cavemem),code,lab
if __name__=='__main__':
    b,c,l=assemble(sys.argv[1],{"$seed":0,"$ablock":0,"$skipmode":0,'$newgame':0,'$apmode':0,'$hintprice':0,'$progprice':0,'$medals':0,'$leave':0,'$start':0,'$slots':0,'$keys':0,'$hp':0}); ref,ent=cave.build(flags.preset,flags.KIT)
    assert b==ref; assert {hex(k):hex(v) for k,v in c.items()}=={'0x22b38b0':hex(0x48000003|0x1800000+ent['FRAME']),'0x2221a3c':hex(0x48000003|0x1800000+ent['ONGF']),'0x22c7cb4':hex(0x48000002|0x1800000+ent['ROBJ']),'0x22124c8':hex(0x48000002|0x1800000+ent['KEYADD']),'0x24401fc':hex(0x48000003|0x1800000+ent['NEWGAME']),'0x244362c':hex(0x48000003|0x1800000+ent['OPENEND']),'0x211b6e8':hex(0x48000003|0x1800000+ent['SCRIPT']),'0x2438a00':hex(0x48000003|0x1800000+ent['HINTTEXT']),'0x25e519c':hex(0x48000003|0x1800000+ent['CHOICE']),'0x25ed070':hex(0x48000003|0x1800000+ent['LISTLEN']),'0x25ec5b4':hex(0x48000003|0x1800000+ent['SAYLINE']),'0x2662378':hex(0x48000003|0x1800000+ent['MAPNODE']),'0x264d4b0':hex(0x48000003|0x1800000+ent['STAREVENT']),'0x2443618':hex(0x48000003|0x1800000+ent['LINK']),'0x24435f8':hex(0x48000003|0x1800000+ent['BEGINMAP']),'0x22c7480':hex(0x48000003|0x1800000+ent['CASE']),'0x2662678':hex(0x48000003|0x1800000+ent['TEMPLE']),'0x2662688':hex(0x48000003|0x1800000+ent['TEMPLE']),'0x2443150':hex(0x48000003|0x1800000+ent['MOVIE']),'0x245727c':hex(0x48000003|0x1800000+ent['REVERT']),'0x229c4f0':hex(0x48000003|0x1800000+ent['LEAVE11']),'0x22a590c':hex(0x48000003|0x1800000+ent['LEAVE0']),'0x241d168':hex(0x48000003|0x1800000+ent['LEAVE0']),'0x2571bbc':hex(0x48000003|0x1800000+ent['LEAVE9']),'0x241d148':hex(0x48000003|0x1800000+ent['LEAVEWM'])}
    print('pack matches tested code:',len(b),'bytes',{k:hex(v) for k,v in l.items()})
