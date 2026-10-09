#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Private local-ROM relocation probe. Does not publish game bytes or patches."""
from pathlib import Path
import os,json,sys,hashlib,struct
R=Path(os.environ.get('SFC_KERNEL_WORK',Path(__file__).resolve().parent));L=Path(os.environ.get('SFC_RESIDENT_WORK',R.parent/'sfc-live-contract-20261009'));B=Path(os.environ.get('SFC_BSNES_WORK',R.parent/'sfc-bsnes-20261009'));sys.path.insert(0,str(B/'research'));from make_fixture import Code
START,END=0xed71,0xedb4
LENGTH={0xb5:2,0x10:2,0xb9:3,0x85:2,0x18:1,0xa5:2,0x65:2,0x38:1,0xe5:2,0x49:3,0x1a:1,0xc5:2,0xb0:2,0x6b:1,0x80:2,0xa9:3,0x90:2,0x30:2}
def relocate(source,base):
 mapping={};instructions=[];pc=START;off=0
 while pc<=END:
  op=source[pc-0x8000];assert op in LENGTH;n=LENGTH[op];raw=source[pc-0x8000:pc-0x8000+n];mapping[pc]=base+off;instructions.append((pc,op,raw));off+=4 if op==0xb5 else n;pc+=n
 assert pc==END+1
 result=bytearray()
 for pc,op,raw in instructions:
  if op==0xb5:result+=bytes([0xbf,raw[1],0,0x40]) # D=0, validated indexed object -> BW-RAM long,X.
  elif op in [0x10,0xb0,0x80,0x90,0x30]:
   target=pc+2+int.from_bytes(raw[1:2],signed=True);assert target in mapping;delta=mapping[target]-(mapping[pc]+2);assert -128<=delta<=127;result+=bytes([op,delta&255])
  else:result+=raw
 return result,mapping
def validate_window(case, source):
 # This exact allowlist has no X/Y/D/DB/E/M/X-width mutators.
 r=case['entry'];assert not r['e'] and r['d']==0 and r['dbr']==1 and r['p']&0x30==0
 pc=START;bounds=set();branches=[]
 while pc<=END:
  bounds.add(pc);op=source[pc-0x8000];assert op in LENGTH;n=LENGTH[op]
  arg=source[pc-0x8000+1:pc-0x8000+n]
  if op==0xb5:assert arg[0]+r['x']+1<0x2000
  elif op==0xb9:assert int.from_bytes(arg,'little')+r['y']+1<0x2000
  elif op in (0x85,0xa5,0x65,0xe5,0xc5):assert arg[0]+1<0x2000
  elif op in (0x10,0xb0,0x80,0x90,0x30):branches.append(pc+2+int.from_bytes(arg,signed=True))
  pc+=n
 assert pc==END+1 and all(target in bounds for target in branches)

def bank_preserving_ap(c,bank):
 # Entry/exit require native M=0; P is restored after PLA updates NZ.
 c.emit(0x08,0x48,0xe2,0x20).imm(0xa9,bank).emit(0x48,0xab,0xc2,0x20,0x68,0x28)
def generate(case,place):
 source=(L/'private/gradius3-jp.sfc').read_bytes();assert hashlib.sha256(source).hexdigest()=='47ddf3204dc99421f6029eaaed4eaa1a6660b5ddf2f07a5c2cd5879c70ca9043'
 validate_window(case,source)
 if place=='scpu':return generate_scpu(case,source)
 rom=bytearray([0xea])*32768;c=Code();w=Code();s=Code();base=0x400 if place.startswith('iram') else 0xa000;leaf,mapping=relocate(source,base);
 if 'bwdp' in place:leaf=source[START-0x8000:END-0x8000+1];mapping={pc:base+pc-START for pc in mapping}
 rom[0x2000:0x2000+len(leaf)]=leaf
 for old,off in [(0xed71,0x60),(0xed7e,0x80)]:
  wrapper=Code();bank_preserving_ap(wrapper,0x40);wrapper.addr(0x22,mapping[old],3);bank_preserving_ap(wrapper,1);wrapper.emit(0x6b);code=wrapper.finish();wrapper_bytes=len(code);assert len(code)<=32;rom[0x2000+off:0x2000+off+len(code)]=code
 c.emit(0x78,0x18,0xfb,0xc2,0x30).imm(0xa2,0x1fff,2).emit(0x9a,0xe2,0x20)
 for a in [0x4200,0x420b,0x420c]:c.store(a,0)
 for a,v in [(0x2100,0x80),(0x2229,255),(0x2226,0x80),(0x2203,0),(0x2204,0x90)]:c.store(a,v)
 c.mark(1);c.store(0x2200,0);c.addr(0x5c,0x7e8000,3)
 w.label('poll');w.addr(0xad,0x2300);w.branch(0x10,'poll');w.mark(2);w.mark(255);w.emit(0xdb)
 r=case['entry'];assert not r['e'] and r['d']==0 and r['dbr']==1 and r['p']&0x30==0
 s.emit(0x78,0x18,0xfb,0xc2,0x30).imm(0xa2,0x1ef,2).emit(0x9a,0xe2,0x20);s.store(0x222a,255);s.store(0x2227,0x80);s.store(0x2225,0);s.imm(0xa9,0x40 if ('body' in place or 'bwdp' in place) else 1).emit(0x48,0xab,0xc2,0x30).imm(0xa9,0x6000 if 'bwdp' in place else 0,2).emit(0x5b).imm(0xa9,r['a'],2).imm(0xa2,r['x'],2).imm(0xa0,r['y'],2).imm(0xf4,r['p']*0x101,2).emit(0x28,0x28)
 target=mapping[r['pc']] if ('body' in place or 'bwdp' in place) else base+(0x60 if r['pc']==0xed71 else 0x80);s.addr(0x22,target,3);returnpc=0x9000+len(s.b);s.emit(0xe2,0x20);s.imm(0xa9,0x80).addr(0x8f,0x002209,3);s.emit(0xdb)
 for offset,code in [(0,c.finish()),(0x400,w.finish()),(0x1000,s.finish())]:assert len(code)<=256;rom[offset:offset+len(code)]=code
 rom[0x7ffc:0x7ffe]=b'\0\x80';rom[0x7f00:0x7f0c]=struct.pack('<III',target,returnpc,base)
 private=struct.pack('<4sH',b'KRN1',len(case['input_bytes']))+b''.join(struct.pack('<HB',addr,value) for addr,value in case['input_bytes'])
 return rom,private,{'mapping':mapping,'wrapper_entry':target,'return_pc':returnpc,'code_base':base,'original_entry':r['pc'],'relocated_leaf_bytes':len(leaf),'wrapper_bytes_each':0 if ('body' in place or 'bwdp' in place) else wrapper_bytes}

def generate_scpu(case,source):
 rom=bytearray([0xea])*32768;c=Code();r=case['entry'];base=0xa000
 c.emit(0x78,0x18,0xfb,0xc2,0x30).imm(0xa2,0x1fff,2).emit(0x9a,0xe2,0x20)
 for a in [0x4200,0x420b,0x420c]:c.store(a,0)
 c.store(0x2100,0x80);c.mark(1)
 c.imm(0xa9,1).emit(0x48,0xab,0xc2,0x30).imm(0xa9,0,2).emit(0x5b).imm(0xa9,r['a'],2).imm(0xa2,r['x'],2).imm(0xa0,r['y'],2).imm(0xf4,r['p']*0x101,2).emit(0x28,0x28)
 entry=base+r['pc']-START;c.addr(0x22,entry,3);returnpc=0x8000+len(c.b);c.emit(0xe2,0x20)
 # DB=1; marker must explicitly use bank0 for the passive host observer.
 c.imm(0xa9,2).addr(0x8f,0x002fff,3);c.imm(0xa9,255).addr(0x8f,0x002fff,3);c.emit(0xdb)
 code=c.finish();rom[:len(code)]=code;rom[0x2000:0x2000+END-START+1]=source[START-0x8000:END-0x8000+1];rom[0x7ffc:0x7ffe]=b'\0\x80';rom[0x7f00:0x7f0c]=struct.pack('<III',entry,returnpc,base)
 _,originalmapping=relocate(source,0)
 mapping={pc:base+pc-START for pc in originalmapping}
 private=struct.pack('<4sH',b'KRN1',len(case['input_bytes']))+b''.join(struct.pack('<HB',addr,value) for addr,value in case['input_bytes'])
 return rom,private,{'mapping':mapping,'wrapper_entry':entry,'return_pc':returnpc,'code_base':base,'original_entry':r['pc'],'relocated_leaf_bytes':68,'wrapper_bytes_each':0}
