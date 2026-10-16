#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Independent finite-fixture resident dispatch experiment, not a release patch.
The owner source supplies all game bytes. No third-party SA1 port is embedded.
"""
import argparse,hashlib,json,struct
from pathlib import Path
from build_rom import build as build_oam,Code,ROM_SHA

def build(source,inventory):
 assert hashlib.sha256(source).hexdigest()==ROM_SHA and len(source)==0x80000
 base,_=build_oam(source)
 rom=bytearray(base)+bytearray([255])*0x100000
 rom[0x100000:0x180000]=source
 def off(pc):return (pc>>16)*0x8000+(pc&0x7fff)
 changes={}
 def put(pc,b,why):
  p=off(pc);b=bytes(b)
  for i,v in enumerate(b):
   assert p+i not in changes or changes[p+i][0]==v,(hex(pc),why,changes.get(p+i))
   changes[p+i]=(v,why)
  rom[p:p+len(b)]=b
 def operand(pc,arg,width,why):put(pc+1,arg.to_bytes(width,'little'),why)
 def original(pc):return pc&0xffff if pc>>16==0x90 else pc
 for key in ['low_absolute','long_wram','indirect_jump','long_control']:
  for pc in inventory[key]:
   p=off(pc);op=source[p]
   if key=='low_absolute':
    arg=int.from_bytes(source[p+1:p+3],'little');assert arg<0x2000
    for bank in [0,0x200000]:operand(pc+bank,arg+0x6000,2,'low absolute RAM')
   elif key=='long_wram':
    assert op in [0x0f,0x1f,0x2f,0x3f,0x4f,0x5f,0x6f,0x7f,0x8f,0x9f,0xaf,0xbf,0xcf,0xdf,0xef,0xff]
    arg=int.from_bytes(source[p+1:p+4],'little');assert 0x7d0000<=arg<0x800000
    for bank in [0,0x200000]:operand(pc+bank,arg-0x3e0000,3,'long WRAM to BWRAM')
   elif key=='indirect_jump':
    assert op==0x6c;arg=int.from_bytes(source[p+1:p+3],'little');assert arg<0x2000
    for bank in [0,0x200000]:operand(pc+bank,arg+0x6000,2,'indirect jump scratch')
   else:
    assert op in [0x22,0x5c];target=int.from_bytes(source[p+1:p+4],'little');assert target<0x100000
    operand(pc+0x200000,target+0x200000,3,'SA1 long code call')
 # Full OAM block audited in the prior independent transform; keep near addresses.
 for rel in [0x22,0x28,0x30,0x36,0x157,0x163,0x16f,0x183]:
  pc=0x8ef1+rel;target=int.from_bytes(source[off(pc)+1:off(pc)+4],'little');operand(pc+0x200000,target+0x200000,3,'OAM cloned call')
 for rel in [0xa8,0x137,0x140]:
  pc=0x8ef1+rel;target=int.from_bytes(source[off(pc)+1:off(pc)+4],'little');operand(pc+0x200000,target+0x6000,3,'OAM low long mirror')
 put(0x208f02,[0x40],'OAM DBR')
 # Explicit data/context constructors, verified against owner's bytes.
 constructors={0x9946:(0x1f00,0x7f00,2),0x924e:(0x1a80,0x7a80,2),0x9771:(0x1a00,0x7a00,2),0xa0a7:(0x7f,0x41,2),0x822e:(0x0000,0x6000,2),0x926b:(0x1a80,0x7a80,2),0x97ae:(0x1a00,0x7a00,2),0x97e2:(0x1a00,0x7a00,2),0x9875:(0x1a40,0x7a40,2),0x98a0:(0x1a40,0x7a40,2),0x9995:(0x1f00,0x7f00,2),0x9863:(0x7e,0x40,1),0x9bee:(0x7e,0x40,1),0xe955:(0x7e,0x40,1),0x8ebb:(0x7e,0x40,2),0x856a:(0x7e,0x40,2),0x8581:(0x7e,0x40,2)}
 for pc,(old,new,n) in constructors.items():
  assert int.from_bytes(source[off(pc)+1:off(pc)+1+n],'little')==old,(hex(pc),source[off(pc):off(pc)+5].hex())
  for bank in [0,0x200000]:operand(pc+bank,new,n,'RAM context/bank constructor')
 for bank in [0,0x200000]:put(0x9de0+bank,[0x40],'MVN RAM destination')
 # Known finite graphics destination script bank, not a blanket ROM byte replace.
 for bank in [0,0x200000]:put(0x0186d2+bank,[0x41],'stage6 destination bank')
 # SA1 multiplication adapter at $11:8400. Original A16 supplies two unsigned
 # 8-bit factors; zero-extend each into SA1 signed16 hardware operands.
 c=Code().emit(0x08,0xc2,0x30,0x48).imm(0xa9,0,2).addr(0x8d,0x2250).emit(0x68,0x48).imm(0x29,255,2).addr(0x8d,0x2251).emit(0x68,0x48,0xeb).imm(0x29,255,2).addr(0x8d,0x2253).emit(0x68,0x28,0x6b)
 adapter=c.finish();put(0x118400,adapter,'SA1 unsigned multiplication')
 put(0x22815f,[0x22,0,0x84,0x11,0xea,0xea,0xea],'SA1 math call');operand(0x228166,0x2306,2,'SA1 math result')
 # Resident worker. The old fixture's idle SA1 enters here once via its adapter.
 c=Code().emit(0x78,0x18,0xfb,0xd8,0xc2,0x30).imm(0xa2,0x1ef,2).emit(0x9a).imm(0xa9,0x6000,2).emit(0x5b,0xe2,0x20).imm(0xa9,1).emit(0x48,0xab)
 for a,v in [(0x222a,255),(0x2227,0x80),(0x2225,0)]:c.store(a,v)
 c.label('wait').addr(0xad,0x0200).addr(0xcd,0x0201).branch(0xf0,'wait').addr(0x8d,0x0203)
 c.emit(0xc2,0x30).addr(0xae,0x0206).addr(0xac,0x0208).addr(0xad,0x0204).addr(0x22,0x20878e,3).addr(0x22,0x208ef1,3)
 c.emit(0x08,0xc2,0x30).addr(0x8d,0x0204).addr(0x8e,0x0206).addr(0x8c,0x0208).emit(0xe2,0x20,0x68).addr(0x8d,0x020a).addr(0xad,0x0203).addr(0x8d,0x0201).addr(0x4c,0x0400+c.labels['wait'])
 worker=c.finish();put(0x118000,worker,'resident dispatch worker')
 # CPU request/return bridge: no per-update RAM copies. All shared game storage
 # remains in BW-RAM; original NMI/DMA routines consume it through rewritten refs.
 c=Code().emit(0x08,0xc2,0x30).addr(0x8d,0x3204).addr(0x8e,0x3206).addr(0x8c,0x3208).emit(0xe2,0x20,0x68).addr(0x8d,0x320a).addr(0xee,0x3200)
 c.label('wait').addr(0xad,0x3200).addr(0xcd,0x3201).branch(0xd0,'wait')
 c.addr(0xad,0x320a).emit(0x48,0xc2,0x30).addr(0xae,0x3206).addr(0xac,0x3208).addr(0xad,0x3204).emit(0x28,0x6b)
 bridge=c.finish();put(0x118200,bridge,'CPU bridge')
 put(0x829e,[0x22,0,0x33,0x00],'dispatch hook');put(0x82a2,[0xea]*4,'OAM already executed by worker')
 # Header identifies this as a finite migrated-fixture experiment, not release.
 rom[0x7fd7]=11;rom[0x7fdc:0x7fe0]=bytes([255,255,0,0]);check=sum(rom)&65535;rom[0x7fdc:0x7fe0]=struct.pack('<HH',check^65535,check)
 meta={'source_sha256':ROM_SHA,'output_sha256':hashlib.sha256(rom).hexdigest(),'bytes':len(rom),'worker_bytes':len(worker),'bridge_bytes':len(bridge),'adapter_bytes':len(adapter),'changed_byte_sites':len(changes),'status':'finite state-migration prototype; no cold boot claim'}
 return rom,meta

if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('source');p.add_argument('output');p.add_argument('--inventory',default=str(Path(__file__).resolve().parents[1]/'source/stage6-resident-sites.json'));a=p.parse_args()
 rom,meta=build(Path(a.source).read_bytes(),json.loads(Path(a.inventory).read_text()))
 Path(a.output).write_bytes(rom);Path(a.output+'.json').write_text(json.dumps(meta,indent=2)+'\n');print(json.dumps(meta))
