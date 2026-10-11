#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Build a live OAM-offloaded Gradius III JP SA-1 ROM from the owner's source.

No source ROM, precomputed input state or prior game port is embedded.
The complete 678-byte OAM routine is copied from the verified local ROM and
relocated into SA-1 I-RAM by this independently authored transformation.
"""
import argparse,hashlib,json,struct
from pathlib import Path
ROM_SHA='47ddf3204dc99421f6029eaaed4eaa1a6660b5ddf2f07a5c2cd5879c70ca9043'
class Code:
 def __init__(self):self.b=bytearray();self.labels={};self.fix=[]
 def emit(self,*b):self.b.extend(b);return self
 def imm(self,op,v,w=1):return self.emit(op,*v.to_bytes(w,'little'))
 def addr(self,op,v,w=2):return self.imm(op,v,w)
 def label(self,n):self.labels[n]=len(self.b);return self
 def branch(self,op,n):self.fix.append((len(self.b)+1,n));return self.emit(op,0)
 def store(self,a,v):return self.imm(0xa9,v).addr(0x8d,a)
 def finish(self):
  for p,n in self.fix:
   d=self.labels[n]-p-1;assert -128<=d<=127;self.b[p]=d&255
  return self.b
def dma(c,direction,addr,n):
 for a,v in [(0x2181,addr&255),(0x2182,addr>>8),(0x2183,0),(0x4300,direction),(0x4301,0x80),(0x4302,addr&255),(0x4303,addr>>8),(0x4304,0x40),(0x4305,n&255),(0x4306,n>>8),(0x420b,1)]:c.store(a,v)
def copy_small_back(c,addr,n):
 c.emit(0xc2,0x20)
 for off in range(0,n,2):c.addr(0xaf,0x400000+addr+off,3).addr(0x8f,0x7e0000+addr+off,3)
 c.emit(0xe2,0x20)
def build(source,baseline=False):
 assert hashlib.sha256(source).hexdigest()==ROM_SHA and len(source)==0x80000
 rom=bytearray(source)+bytearray([0xff])*0x80000
 oam=bytearray(source[0xef1:0x1197]);assert len(oam)==678
 calls={0x22:0x537,0x28:0x52f,0x30:0x52f,0x36:0x537,0x157:0x58f,0x163:0x58f,0x16f:0x58f,0x183:0x58f}
 jumps={0x210:0x697,0x218:0x697,0x29f:0x5c7,0x2a3:0x5ae}
 for p,target in calls.items():assert oam[p]==0x22;oam[p+1:p+4]=target.to_bytes(3,'little')
 for p,target in jumps.items():assert oam[p]==0x4c;oam[p+1:p+3]=target.to_bytes(2,'little')
 assert oam[0x11]==0x7e;oam[0x11]=0x40
 for p in [0xa8,0x137,0x140]:
  assert oam[p] in (0x0f,0xaf);v=int.from_bytes(oam[p+1:p+4],'little');oam[p+1:p+4]=(v+0x6000).to_bytes(3,'little')
 # Worker in I-RAM $0700, stack $0000-$01EF, mailboxes $0200-$0226.
 s=Code().emit(0x78,0x18,0xfb,0xd8,0xc2,0x30).imm(0xa2,0x1ef,2).emit(0x9a,0xe2,0x20)
 for a,v in [(0x222a,255),(0x2227,0x80),(0x2225,0),(0x0202,1)]:s.store(a,v)
 s.label('request').addr(0xad,0x0200).addr(0xcd,0x0201).branch(0xf0,'request')
 s.addr(0x8d,0x0203).imm(0xa9,1).emit(0x48,0xab,0xc2,0x30).imm(0xa9,0x6000,2).emit(0x5b,0xe2,0x20).addr(0xad,0x020a).emit(0x48,0x28).addr(0x22,0x000400,3)
 s.addr(0x8d,0x020c).addr(0x8e,0x020e).addr(0x8c,0x0210).emit(0x08,0xe2,0x20,0x68).addr(0x8d,0x0212)
 s.addr(0xad,0x0203).addr(0x8d,0x0201).imm(0xa9,0x80).addr(0x8f,0x002209,3).addr(0x4c,0x0700+s.labels['request'])
 worker=s.finish();assert len(worker)<=0x100
 image=bytearray([0xea])*0x400;image[:len(oam)]=oam;image[0x300:0x300+len(worker)]=worker
 rom[0x81000:0x81400]=image
 # Normal reset remains native game reset after installing the independent worker.
 c=Code().emit(0x18,0xfb,0x78,0xd8,0xc2,0x30).imm(0xa2,0x1dff,2).emit(0x9a).imm(0xa9,0,2).emit(0x5b,0xe2,0x20,0x48,0xab)
 for a,v in [(0x4200,0),(0x420b,0),(0x420c,0),(0x2200,0x20),(0x2201,0),(0x2229,255),(0x2226,0x80),(0x2224,0),(0x3200,0),(0x3201,0),(0x3202,0)]:c.store(a,v)
 c.emit(0xc2,0x30).imm(0xa9,len(image)-1,2).imm(0xa2,0x9000,2).imm(0xa0,0x3400,2).emit(0x54,0,0x10,0xe2,0x20)
 for a,v in [(0x2203,0),(0x2204,7),(0x2200,0)]:c.store(a,v)
 c.label('ready').addr(0xad,0x3202).imm(0xc9,1).branch(0xd0,'ready').addr(0x5c,0x008004,3)
 boot=c.finish();assert len(boot)<0x200;rom[0x80000:0x80000+len(boot)]=boot
 rom[0:4]=bytes([0x5c,0,0x80,0x10])
 # Real call from original NMI dispatch, with full finite OAM input/output contract.
 c=Code().emit(0x08,0xe2,0x20,0x68).addr(0x8d,0x320a).emit(0xc2,0x30,0xe2,0x20)
 for i in range(7):c.addr(0xad,0x4300+i).addr(0x8d,0x3220+i)
 dma(c,0x80,0,0x1400);dma(c,0x80,0x3c00,0x220)
 c.store(0x2202,0x80).addr(0xee,0x3200)
 c.label('done').addr(0xad,0x2300).branch(0x10,'done')
 copy_small_back(c,0,32);copy_small_back(c,0xfc,2);dma(c,0,0x3c00,0x220)
 for i in range(7):c.addr(0xad,0x3220+i).addr(0x8d,0x4300+i)
 c.emit(0xc2,0x30).addr(0xae,0x320e).addr(0xac,0x3210).emit(0xe2,0x20).addr(0xad,0x3212).emit(0x48,0xc2,0x20).addr(0xad,0x320c).emit(0x28,0x6b)
 interface=c.finish();assert len(interface)<0xe00;rom[0x80200:0x80200+len(interface)]=interface
 assert source[0x2a2:0x2a6]==bytes([0x22,0xf1,0x8e,0])
 if not baseline:rom[0x2a2:0x2a6]=bytes([0x22,0,0x82,0x10])
 rom[0x7fc0:0x7fd5]=b'GRADIUS3 SA1 OAM v0.1'
 rom[0x7fd5:0x7fd9]=bytes([0x23,0x34,0x0a,0x07])
 rom[0x7fdc:0x7fe0]=bytes([0xff,0xff,0,0]);checksum=sum(rom)&0xffff;rom[0x7fdc:0x7fe0]=struct.pack('<HH',checksum^0xffff,checksum)
 assert len(rom)==0x100000 and sum(rom)&0xffff==checksum
 return rom,{'source_sha256':ROM_SHA,'output_sha256':hashlib.sha256(rom).hexdigest(),'output_bytes':len(rom),'baseline_scpu_oam':baseline,'sa1_iram_oam':[0x400,0x6a6],'oam_code_bytes':len(oam),'sa1_worker_bytes':len(worker),'boot_bytes':len(boot),'interface_bytes':len(interface),'input_bytes':0x1400+0x220,'output_bytes_per_call':578,'checksum':checksum,'runtime_inputs':'live S-CPU WRAM each call; no prerecorded state','research_scope':'complete static OAM control flow; broad game processing stays on S-CPU'}
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('source');p.add_argument('output');p.add_argument('--baseline',action='store_true');a=p.parse_args();r,m=build(Path(a.source).read_bytes(),a.baseline);Path(a.output).write_bytes(r);Path(a.output+'.json').write_text(json.dumps(m,indent=2)+'\n');print(json.dumps(m))
