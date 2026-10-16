"""Isolated combined-job experiment. No live integration or release claim."""
from pathlib import Path
import sys,hashlib,json
R=Path(__file__).resolve().parent
sys.path.insert(0,str(R/'repo/experiments/sa1-profile-runtime/tools'))
from core import Code,finalize_header
sys.path.insert(0,str(R));from disasm import decode,ops
src=(R/'private/source.sfc').read_bytes();assert hashlib.sha256(src).hexdigest()=='514cfb608ef9107739795623973f18ff3aea48eb6c7509e63f957edd10e52378'
# No variable-length rewrites: preserve every original relative edge.
cull=bytearray(src[0x84c3:0x8593]);oam=bytearray(src[0x85bb:0x87db]);changes=[]
pc=0x184c3;m=x=1
while pc<0x18593:
 nxt,m,x,txt=decode(pc,m,x);i=pc-0x184c3;op=cull[i];mode=ops[op][1]
 if mode in ['absolute','absoluteX','absoluteY']:
  a=int.from_bytes(cull[i+1:i+3],'little')
  if a<0x2000:cull[i+1:i+3]=(a+0x6000).to_bytes(2,'little');changes.append([hex(pc),'absolute RAM +6000',hex(a)])
 pc=nxt
assert cull[0x18513-0x184c3:0x18515-0x184c3]==bytes.fromhex('7d04');cull[0x18513-0x184c3:0x18515-0x184c3]=bytes.fromhex('7d64')
# Full-byte-covered OAM CFG has these internal JSR sites; preserve offsets.
cbase=0x310;obase=cbase+len(cull)
for pc in [0x185ce,0x185d9,0x185ec,0x185f7,0x18602,0x1860d,0x18618,0x1862b,0x18636,0x18641,0x1867f]:
 i=pc-0x185bb;assert oam[i]==0x20;t=int.from_bytes(oam[i+1:i+3],'little');assert t in [0x8673,0x868e];oam[i+1:i+3]=(obase+t-0x85bb).to_bytes(2,'little')
for pc,old,new in [(0x185bb,0x0b,0x8b),(0x185c0,0x03,0x63),(0x185c1,0x8b,0x0b),(0x185c3,0x7e,0x40),(0x185e7,4,0x64),(0x18626,4,0x64),(0x18712,0,0x60)]:
 i=pc-0x185bb;assert oam[i]==old,(hex(pc),oam[i]);oam[i]=new;changes.append([hex(pc),old,new])
wrap=Code().addr(0x22,cbase,3).addr(0x22,obase,3).emit(0x6b).finish();image=bytearray([0xea])*0x500
image[:len(wrap)]=wrap;image[0x10:0x10+len(cull)]=cull;image[obase-0x300:obase-0x300+len(oam)]=oam
regs=json.loads((R/'private/runs/cull-oam-capture30.case0.json').read_text())['entry'];a,x,y,_,_,p,_,_=regs
w=Code().emit(0x78,0x18,0xfb,0xd8,0xc2,0x30).imm(0xa2,0x1ef,2).emit(0x9a).imm(0xa9,0x6000,2).emit(0x5b,0xe2,0x20)
for addr,val in [(0x222a,255),(0x2227,0x80),(0x2225,0)]:w.store(addr,val)
w.imm(0xa9,0).emit(0x48,0xab).imm(0xa9,p).emit(0x48,0xc2,0x30).imm(0xa9,a,2).imm(0xa2,x,2).imm(0xa0,y,2).emit(0x28).addr(0x22,0x300,3).emit(0xdb)
worker=w.finish();assert len(worker)<0x100;image[0x400:0x400+len(worker)]=worker
c=Code().emit(0x78,0x18,0xfb,0xd8,0xc2,0x30).imm(0xa2,0x1fff,2).emit(0x9a).imm(0xa9,0,2).emit(0x5b,0xe2,0x20,0x48,0xab)
for addr,val in [(0x4200,0),(0x420b,0),(0x420c,0),(0x2200,0x20),(0x2201,0),(0x2229,255),(0x2226,0x80),(0x2224,0)]:c.store(addr,val)
c.emit(0xc2,0x30).imm(0xa9,len(image)-1,2).imm(0xa2,0x8200,2).imm(0xa0,0x3300,2).emit(0x54,0,0x20,0xe2,0x20)
for addr,val in [(0x2203,0),(0x2204,7),(0x2200,0)]:c.store(addr,val)
c.emit(0xcb,0x80,0xfd);boot=c.finish();assert len(boot)<0x200
rom=bytearray(src)+bytearray([255])*len(src);rom[0:4]=bytes.fromhex('5c008020');rom[0x7ffc:0x7ffe]=bytes.fromhex('0080');rom[0x100000:0x100000+len(boot)]=boot;rom[0x100200:0x100200+len(image)]=image
finalize_header(rom,'CHOU ISOLATED SA1    ')
(R/'private/sa1-combined-fixture.sfc').write_bytes(rom);(R/'private/sa1-combined-fixture.json').write_text(json.dumps({'scope':'isolated 64KiB host-seeded input; transfer costs excluded; not playable','sha256':hashlib.sha256(rom).hexdigest(),'changes':changes,'kernel_end':obase+len(oam),'worker_bytes':len(worker)},indent=2)+'\n')
print(hex(obase),hex(obase+len(oam)),hashlib.sha256(rom).hexdigest())
