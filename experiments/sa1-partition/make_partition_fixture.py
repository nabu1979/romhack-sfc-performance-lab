#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Private, sampled-path partition relocation; never emits game bytes to repo."""
import json,hashlib,struct,sys
from pathlib import Path
R=Path(__file__).resolve().parent;L=R.parent/'sfc-live-contract-20261009';K=R.parent/'sfc-sa1-kernel-20261009';B=R.parent/'sfc-bsnes-20261009';sys.path.insert(0,str(B/'research'));from make_fixture import Code
ROM_SHA='47ddf3204dc99421f6029eaaed4eaa1a6660b5ddf2f07a5c2cd5879c70ca9043'
def offset(pc):
 assert pc&0x8000 and (pc>>16)<0x40
 return ((pc>>16)*0x8000)+(pc&0x7fff)
def generate(case,mode='sa1'):
 source=(L/'private/gradius3-jp.sfc').read_bytes();assert hashlib.sha256(source).hexdigest()==ROM_SHA
 rom=bytearray(source)+bytearray([0xea])*(1048576-len(source));plan=json.loads((K/'address-audit/address-mode-census.json').read_text())['generator_site_metadata'];changed=set()
 if mode=='sa1':
  for p in plan['sites']:
   off=p['operand_ROM_file_offset'];n=p['operand_width_bytes'];old=int.from_bytes(rom[off:off+n],'little');new=(old+p['operand_delta'])% (1<<p['arithmetic_modulus_bits']);raw=new.to_bytes(n,'little')
   actual=[off+i for i in range(n) if rom[off+i]!=raw[i]];assert actual==p['changed_ROM_file_offsets'];changed.update(actual);rom[off:off+n]=raw
  assert len(changed)==83
  assert rom[offset(0x2815f)]==0x8d and rom[offset(0x28166)]==0xad
  rom[offset(0x2815f):offset(0x2815f)+3]=bytes([0x20,0,4]) # JSR $0400 in current bank; private IRAM shim.
  rom[offset(0x28166)+1:offset(0x28166)+3]=bytes([6,0x23]) # Original LDA flags/width, SA1 result low word.
 # Self-authored adapter for packed unsigned A.low * A.high. Preserve full A/P.
 # 3 NOPs are six SA1 cycles after MBH trigger, exceeding documented five-cycle wait.
 shim=Code();shim.emit(0x08,0xc2,0x20,0x48).imm(0x29,0xff,2).addr(0x8f,0x002251,3).emit(0x68,0x48,0xeb).imm(0x29,0xff,2).addr(0x8f,0x002253,3).emit(0xea,0xea,0xea,0x68,0x28,0x60);adapter=shim.finish();assert len(adapter)<=256;rom[0x81000:0x81000+len(adapter)]=adapter
 # Entry stubs occupy original boot-only bytes, never selected code/data.
 protected=set(range(8))|{0x7ffc,0x7ffd}
 assert all(offset(pc) not in protected for pc in case['original_path'])
 for event in case['cartridge_or_unmapped_data_events']:
  assert not event['write']
  pc=event['addr'];assert offset(pc)<len(source) and offset(pc) not in protected
 rom[:8]=bytes([0x5c,0,0x80,0x10,0x5c,0,0x82,0x10]);rom[0x7ffc:0x7ffe]=bytes([0,0x80])
 c=Code();c.emit(0x78,0x18,0xfb,0xc2,0x30).imm(0xa2,0x1fff,2).emit(0x9a,0xe2,0x20)
 for ad in [0x4200,0x420b,0x420c]:c.store(ad,0)
 c.store(0x2100,0x80);r=case['entry'];assert not r['e'] and r['d']==0 and r['dbr']==1
 entry=(r['pbr']<<16)|r['pc']
 if mode=='sa1':
  for ad,v in [(0x2229,255),(0x2226,0x80),(0x2203,4),(0x2204,0x80)]:c.store(ad,v)
  c.mark(1);c.store(0x2200,0);c.addr(0x5c,0x7e8000,3)
  s=Code();s.emit(0x78,0x18,0xfb,0xc2,0x30).imm(0xa2,0x1ef,2).emit(0x9a,0xe2,0x20)
  for ad,v in [(0x222a,255),(0x2227,0x80),(0x2225,0),(0x2250,0)]:s.store(ad,v)
  s.imm(0xa9,1).emit(0x48,0xab,0xc2,0x30).imm(0xa9,0x6000,2).emit(0x5b)
  s.imm(0xa9,r['a'],2).imm(0xa2,r['x'],2).imm(0xa0,r['y'],2).imm(0xf4,r['p']*0x101,2).emit(0x28,0x28).addr(0x22,entry,3)
  returnpc=0x108200+len(s.b);s.emit(0xe2,0x20).imm(0xa9,0x80).addr(0x8f,0x002209,3).emit(0xdb)
  code=s.finish();assert len(code)<256;rom[0x80200:0x80200+len(code)]=code
  w=Code();w.label('poll');w.addr(0xad,0x2300).branch(0x10,'poll');w.mark(2);w.mark(255);w.emit(0xdb);code=w.finish();rom[0x80100:0x80100+len(code)]=code
 else:
  c.mark(1);c.imm(0xa9,1).emit(0x48,0xab,0xc2,0x30).imm(0xa9,0,2).emit(0x5b).imm(0xa9,r['a'],2).imm(0xa2,r['x'],2).imm(0xa0,r['y'],2).imm(0xf4,r['p']*0x101,2).emit(0x28,0x28).addr(0x22,entry,3)
  returnpc=0x108000+len(c.b);c.emit(0xe2,0x20).imm(0xa9,2).addr(0x8f,0x002fff,3).imm(0xa9,255).addr(0x8f,0x002fff,3).emit(0xdb)
 code=c.finish();assert len(code)<256;rom[0x80000:0x80000+len(code)]=code
 rom[0xfff00:0xfff0c]=struct.pack('<III',entry,returnpc,0x400 if mode=='sa1' else 0)
 assert all(ad<0x10000 for ad,v in case['input_bytes'])
 private=struct.pack('<4sH',b'KRN1',len(case['input_bytes']))+b''.join(struct.pack('<HB',ad,v) for ad,v in case['input_bytes'])
 return rom,private,{'mode':mode,'entry_pc':entry,'return_pc':returnpc,'changed_operand_bytes':len(changed),'adapter_bytes':len(adapter),'adapter_wait_SA1_cycles':6,'private_stack_top':0x1ef if mode=='sa1' else 0x1fff}
