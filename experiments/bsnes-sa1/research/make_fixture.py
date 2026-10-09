#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Self-authored machine-code fixtures, not game ROMs or port implementations."""
import argparse,json
from pathlib import Path
class Code:
 def __init__(self):self.b=bytearray();self.labels={};self.fix=[]
 def emit(self,*b):self.b.extend(b);return self
 def imm(self,op,v,width=1):return self.emit(op,*v.to_bytes(width,'little'))
 def addr(self,op,v,width=2):return self.imm(op,v,width)
 def label(self,n):self.labels[n]=len(self.b)
 def branch(self,op,n):self.fix.append((len(self.b)+1,n));self.emit(op,0)
 def finish(self):
  for p,n in self.fix:
   off=self.labels[n]-(p+1);assert -128<=off<=127;self.b[p]=off&255
  return self.b
 def store(self,a,v):self.imm(0xa9,v).addr(0x8d,a)
 def mark(self,v):self.store(0x2fff,v)
def generate(kind,n,code_place='rom',activity='wram',deny=False):
 assert (0 if kind=='sa1' else 1)<=n<=1024
 nret=544 if kind=='dma' and n==576 else n
 r=bytearray([0xea])*32768;c=Code()
 c.emit(0x78,0x18,0xfb,0xc2,0x30).imm(0xa2,0x1fff,2).emit(0x9a,0xe2,0x20)
 for a in [0x4200,0x420b,0x420c]:c.store(a,0)
 c.store(0x2100,0x80);c.store(0x2229,0 if deny else 255);c.store(0x2226,0x80)
 wait=bytearray();sa=bytearray()
 if kind=='mvn':
  for mark,src,dst,x,y in [(1,0x7e,0,0x1000,0x3000),(2,0,0x7e,0x3000,0x2000)]:
   c.mark(mark);c.emit(0xc2,0x20).imm(0xa9,n-1,2).imm(0xa2,x,2).imm(0xa0,y,2).emit(0x54,dst,src,0xe2,0x20,0x4b,0xab)
  c.mark(3)
 elif kind=='dma':
  for mark,direction,waddr in [(1,0x80,0x1000),(2,0,0x2000)]:
   c.mark(mark)
   for a,v in [(0x2181,waddr&255),(0x2182,waddr>>8),(0x2183,0),(0x4300,direction),(0x4301,0x80),(0x4302,0),(0x4303,0),(0x4304,0x40),(0x4305,(n if mark==1 else nret)&255),(0x4306,(n if mark==1 else nret)>>8),(0x420b,1)]:c.store(a,v)
  c.mark(3)
 elif kind in ['sa1','sa1dma']:
  sa=Code();sa.emit(0x78,0x18,0xfb,0xc2,0x30).imm(0xa2,0x07ef,2).emit(0x9a,0xe2,0x20)
  sa.store(0x222a,255);sa.store(0x2227,0x80);sa.store(0x2209,1)
  if kind=='sa1' and n:
   sa.imm(0xa2,n-1,2);sa.label('loop');sa.addr(0xbf,0x400000,3).addr(0x9f,0x400800,3).emit(0xca);sa.branch(0x10,'loop')
  elif kind=='sa1dma':
   for control,source,dest in [(0x81,0,0x300),(0x86,0x300,0x800)]:
    for a,v in [(0x2230,control),(0x2232,source&255),(0x2233,(source>>8)&255),(0x2234,0),(0x2238,n&255),(0x2239,n>>8),(0x2235,dest&255),(0x2236,dest>>8)]:sa.store(a,v)
    if control&4:sa.store(0x2237,0)
  sa.store(0x2209,0x80);sa.emit(0xdb);sa=sa.finish()
  entry=0x9000 if code_place=='rom' else 0
  c.store(0x2203,entry&255);c.store(0x2204,entry>>8)
  c.mark(1);c.store(0x2200,0)
  w=Code();w.label('poll')
  if activity in ['bwram','iram']:
   for _ in range(8):w.addr(0xaf,0x40f000 if activity=='bwram' else 0x003500,3)
  w.addr(0xad,0x2300);w.branch(0x10,'poll');w.mark(2);w.mark(255);w.emit(0xdb);wait=w.finish()
  c.addr(0x5c,0x008400 if activity=='rom' else 0x7e8000,3)
  r[0x1000:0x1000+len(sa)]=sa;r[0x400:0x400+len(wait)]=wait
 else:raise ValueError(kind)
 if kind not in ['sa1','sa1dma']:c.mark(255);c.emit(0xdb)
 b=c.finish();r[:len(b)]=b;r[0x7ffc:0x7ffe]=(0x8000).to_bytes(2,'little')
 meta={'kind':kind,'n':n,'n_return':nret,'sa1_code':code_place,'cpu_activity':activity,'deny_iram_write':deny,'cpu_program_bytes':len(b),'sa1_program_bytes':len(sa),'wait_program_bytes':len(wait),'generated_only':True}
 return r,meta
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('kind',choices=['mvn','dma','sa1','sa1dma']);p.add_argument('n',type=int);p.add_argument('output');p.add_argument('--code',default='rom',choices=['rom','iram']);p.add_argument('--activity',default='wram',choices=['wram','rom','iram','bwram']);p.add_argument('--deny',action='store_true');a=p.parse_args()
 rom,meta=generate(a.kind,a.n,a.code,a.activity,a.deny);Path(a.output).write_bytes(rom);Path(a.output+'.json').write_text(json.dumps(meta,indent=2)+'\n')
