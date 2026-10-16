from pathlib import Path
import re,sys
root=Path(__file__).resolve().parent
source=(root.parent/'sfc-bsnes-20261009/upstream/bsnes/processor/wdc65816/disassembler.cpp').read_text()
ops={int(a,16):(b,c) for a,b,c in re.findall(r'op\(0x([0-9a-f]+), "([a-z]+)", (\w+)\)',source)}
rom=(root/'private/source.sfc').read_bytes()
def decode(pc,m=1,x=1):
 p=((pc>>16)&31)*32768+(pc&32767);op=rom[p];name,mode=ops[op];n=1
 if mode not in ('implied',):n=2
 if mode.startswith('absolute') or mode in ('indirectPC','indexedIndirectPC','indirectLongPC','relativeWord','move','immediateWord','indirectX','indirectLongJump','indirectJump'):n=3
 if mode.startswith('absoluteLong'):n=4
 if mode=='immediateA':n=2 if m else 3
 if mode=='immediateX':n=2 if x else 3
 arg=int.from_bytes(rom[p+1:p+n],'little');s=f'{pc:06x} {name:4s} {arg:0{(n-1)*2}x} {mode}'
 if op==0xc2:m=0 if arg&32 else m;x=0 if arg&16 else x
 if op==0xe2:m=1 if arg&32 else m;x=1 if arg&16 else x
 return pc+n,m,x,s
if __name__=='__main__':
 pc=int(sys.argv[1],16);end=int(sys.argv[2],16);m=int(sys.argv[3]) if len(sys.argv)>3 else 1;x=int(sys.argv[4]) if len(sys.argv)>4 else 1
 while pc<end:pc,m,x,s=decode(pc,m,x);print(s)
