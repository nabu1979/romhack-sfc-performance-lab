#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Owner-source-only normal-order SA-1 builder. See the dated report for validation scope."""
import argparse,json,hashlib,struct
from pathlib import Path
from build_rom import build as oam,Code
from build_stage6_resident import build as resident

def build(source,inventory,expanded,low_long_sites,plant_start=False):
 inv={k:sorted(set(v)|set(expanded.get(k,[]))) for k,v in inventory.items()}
 old,_=oam(source);res,_=resident(source,inv)
 rom=bytearray([255])*0x400000;rom[:0x100000]=old;rom[0x100000:0x200000]=res[:0x100000];rom[0x200000:0x300000]=res[0x100000:]
 def off(pc):return (pc>>16)*0x8000+(pc&0x7fff)
 def put(pc,b,base=0):p=base+off(pc);rom[p:p+len(b)]=bytes(b)
 def both(pc,b):
  for base in [0x100000,0x200000]:put(pc,b,base)
 # Original startup completes in its original memory model; migration masks NMI.
 # Both CPU ROM windows switch only from IRAM, avoiding an instruction-stream tear.
 c=Code().emit(0x78,0xc2,0x30,0x08,0x48,0xda,0x5a,0x8b,0x0b,0xe2,0x20)
 for a,v in [(0x4200,0),(0x420b,0),(0x420c,0),(0x2200,0x20)]:c.store(a,v)
 for src,dst in [(0x7e,0x40),(0x7f,0x41)]:
  c.emit(0xc2,0x30).imm(0xa9,0xffff,2).imm(0xa2,0,2).imm(0xa0,0,2).emit(0x54,dst,src)
 # DBR=0 for all following MMIO/IRAM operations.
 c.emit(0xe2,0x20).imm(0xa9,0).emit(0x48,0xab)
 for src,dst,n in [(0x8000,0x3400,0x100),(0x8200,0x3300,0x100),(0x8600,0x3600,0x80)]:
  c.emit(0xc2,0x30).imm(0xa9,n-1,2).imm(0xa2,src,2).imm(0xa0,dst,2).emit(0x54,0,0x11)
 c.emit(0xe2,0x20).imm(0xa9,0).emit(0x48,0xab)
 for a in range(0x3200,0x3240):c.addr(0x9c,a)
 # Only fields whose source type is a RAM bank are migrated.
 for a in [0x1a05,0x1a45,0x1f05,0x1a62]:
  c.addr(0xaf,0x400000+a,3).imm(0xc9,0x7e).branch(0x90,f'skip{a}').imm(0xc9,0x80).branch(0xb0,f'skip{a}').emit(0x38).imm(0xe9,0x3e).addr(0x8f,0x400000+a,3).label(f'skip{a}')
 # At this quiescent boot boundary queue end is $2800 and no DMA is active.
 # No fixture data or runtime frontend writes are needed.
 c.emit(0xc2,0x30,0x2b,0x7b,0x18).imm(0x69,0x6000,2).emit(0x5b,0xab,0x7a,0xfa,0x68,0x28).addr(0x5c,0x003600,3)
 put(0x108800,c.finish());put(0x81c2,[0x5c,0,0x88,0x10])
 # Source IRAM images remain accessible before changing ROM-bank registers.
 put(0x118000,res[0x88000:0x88100]);put(0x118200,res[0x88200:0x88300])
 s=Code().emit(0x08,0x48,0xe2,0x20)
 for a,v in [(0x2220,0x81),(0x2221,0x82),(0x2203,0),(0x2204,4),(0x2200,0),(0x4200,0x81)]:s.imm(0xa9,v).addr(0x8f,a,3)
 s.emit(0xc2,0x20,0x68,0x28).addr(0x5c,0x0081c2,3);put(0x118600,s.finish())
 # Keep menus, loading and lifecycle transitions on SCPU; run live gameplay on SA-1 in every original stage.
 # Mailbox command0 runs OAM only; command1 runs gameplay dispatch then OAM, including attract gameplay.
 w=Code().emit(0x08,0xc2,0x30,0x48).addr(0xaf,0x400032,3).imm(0xc9,4,2).branch(0xf0,'game').imm(0xc9,2,2).branch(0xd0,'cpu').addr(0xaf,0x400034,3).imm(0xc9,1,2).branch(0xd0,'cpu').label('game').addr(0xaf,0x400070,3).imm(0xc9,6,2).branch(0xd0,'cpu')
 w.emit(0x68,0x28,0x08,0xe2,0x20,0x48).imm(0xa9,1).addr(0x8f,0x00320b,3).emit(0x68,0x28).addr(0x5c,0x003300,3)
 w.label('cpu').emit(0x68,0x28).addr(0x22,0x00878e,3).emit(0x08,0xe2,0x20,0x48).imm(0xa9,0).addr(0x8f,0x00320b,3).emit(0x68,0x28).addr(0x5c,0x003300,3)
 put(0x118800,w.finish(),0x100000);put(0x829e,[0x22,0,0x88,0x11],0x100000)
 # Worker establishes native MX16; dispatch/OAM entry routines establish their own widths.
 s=Code().emit(0x78,0x18,0xfb,0xd8,0xc2,0x30).imm(0xa2,0x1ef,2).emit(0x9a).imm(0xa9,0x6000,2).emit(0x5b,0xe2,0x20).imm(0xa9,1).emit(0x48,0xab)
 for a,v in [(0x222a,255),(0x2227,0x80),(0x2225,0)]:s.store(a,v)
 s.label('wait').addr(0xad,0x200).addr(0xcd,0x201).branch(0xf0,'wait').addr(0x8d,0x203).addr(0xad,0x20b).branch(0xf0,'oam')
 s.emit(0xc2,0x30).addr(0xae,0x206).addr(0xac,0x208).addr(0xad,0x204).addr(0x22,0x20878e,3).branch(0x80,'run_oam')
 s.label('oam').emit(0xc2,0x30).addr(0xae,0x206).addr(0xac,0x208).addr(0xad,0x204)
 s.label('run_oam').addr(0x22,0x208ef1,3).emit(0x08,0xc2,0x30).addr(0x8d,0x204).addr(0x8e,0x206).addr(0x8c,0x208).emit(0xe2,0x20,0x68).addr(0x8d,0x20a).addr(0xad,0x203).addr(0x8d,0x201).addr(0x4c,0x400+s.labels['wait'])
 put(0x118000,s.finish())
 for pc in low_long_sites:
  a=int.from_bytes(source[off(pc)+1:off(pc)+4],'little');both(pc+1,(a+0x6000).to_bytes(3,'little'))
 # Structural RAM clear helpers used by title/game transitions. Move in linear BW.
 for pc in [0x8b44,0x8b5d,0x8b77,0x8b8f,0x8ba7,0x8bbf]:
  a=int.from_bytes(source[off(pc)+1:off(pc)+4],'little');both(pc+1,(0x400000+a).to_bytes(3,'little'))
 for pc in [0x8b50,0x8b69,0x8b83,0x8b9b,0x8bb3,0x8bcb]:both(pc+1,[0x40,0x40])
 for pc in [0x8bd7]:a=int.from_bytes(source[off(pc)+1:off(pc)+4],'little');both(pc+1,(a-0x3e0000).to_bytes(3,'little'))
 both(0x8be4,[0x41,0x41])
 # Additional structural zero-fill routines; original indices remain logical.
 for pc in [0x8bfb,0x8c14,0x8c45,0x8c5e,0x8c77,0x8c90,0xc24f,0xc9ae,0xcac3]:
  assert source[off(pc)]==0x54 and source[off(pc)+1:off(pc)+3]==b'\0\0'
  both(pc+1,[0x40,0x40])
  # These exact fill patterns place STA long twelve bytes before MVN.
  q=pc-12
  assert source[off(q)]==0x8f,(hex(pc),hex(q))
  a=int.from_bytes(source[off(q)+1:off(q)+4],'little');assert a<0x2000
  both(q+1,(0x400000+a).to_bytes(3,'little'))
 for pc in [0x8c2d,0x8ca9,0x8cc2,0x8cda]:
  assert source[off(pc)]==0x54
  both(pc+1,[0x40,0x40]);q=pc-12
  assert source[off(q)]==0x8f
  a=int.from_bytes(source[off(q)+1:off(q)+4],'little');both(q+1,(a-0x3e0000).to_bytes(3,'little'))
 # Type1D copies a ROM motion/graphics table to migrated WRAM, preserving DBR.
 assert source[off(0x029222):off(0x029222)+5]==bytes([0x8b,0x54,0x7e,0x01,0xab])
 both(0x029224,[0x40])
 # The type92 queued DMA item stores its source bank as a 16-bit word.
 # Its DBR constructor B6C4 is handled below; queue field offsets stay logical.
 # C8FD is the normal-start fixed-source VRAM fill queue, scratch2C00..2C43.
 for pc,old in [(0x02b6e1,0x7f),(0x933b,0x7e),(0xc8fd,0x7e),(0x02970d,0x7f),(0xa05c,0x7f)]:
  assert source[off(pc):off(pc)+3]==bytes([0xa9,old,0])
  both(pc+1,[old-0x3e,0])
 both(0x8172,[0,0x60])
 # HDMA MMIO stores must be absolute indexed, unaffected by relocated DP.
 h=Code()
 for n in range(5):h.addr(0xb9,n+2).addr(0x9d,n)
 h.emit(0x6b)
 put(0x118a00,h.finish(),0x100000);put(0x82ea,[0x22,0,0x8a,0x11]+[0xea]*21,0x100000)
 for pc in [0x8392,0x840b,0x8473,0x84e9,0x853c]:
  assert source[off(pc)+1]==0x7e;both(pc+1,[0x40])
 # Typed graphics-destination bank read. Carry/N/Z after LDA are preserved as needed.
 h=Code().emit(0x08).addr(0xbf,0x010000,3).imm(0xc9,0x7e).branch(0x90,'done').imm(0xc9,0x80).branch(0xb0,'done').emit(0x38).imm(0xe9,0x3e).label('done').emit(0x28).imm(0x09,0).emit(0x6b)
 bank_adapter=h.finish();assert len(bank_adapter)==0x14  # Exact shared observer range118B00..118B13.
 put(0x118b00,bank_adapter,0x100000)
 # Both producers share BW1A60..1A62; an SA1-created pointer can resume on SCPU.
 for pc in [0x98c4,0x98ee]:
  assert source[off(pc):off(pc)+4]==bytes([0xbf,0,0,1]),hex(pc)
  both(pc,[0x22,0,0x8b,0x11])
 # Structurally verified RAM DBR constructors; exact opcode/stack pattern required.
 for pc,old in [(0xeed5,0x7f),(0xef59,0x7f)]+[(a,0x7e) for a in [0x0296f0,0x0297ff,0x029888,0x02a079,0x02b6c4,0x02c5a0,0x02c5f3,0x02cc42,0x02dfdc,0x02f061,0x02f088,0x02fc24,0x02fc89]]:
  assert source[off(pc):off(pc)+4]==bytes([0xa9,old,0x48,0xab]),hex(pc)
  both(pc+1,[old-0x3e])
 # This worker restores M16 between pushing its M8 bank and PLB.
 assert source[off(0x92c3):off(0x92c3)+6]==bytes([0xa9,0x7e,0x48,0xc2,0x20,0xab])
 both(0x92c4,[0x40])
 # Ranking text descriptors are constructed at relocated DP10, then passed as X.
 # Other callers pass ROM descriptors, so mixed text-reader operands stay zero.
 for pc in [0xd031,0xd048]:
  assert source[off(pc):off(pc)+3]==bytes([0xa2,0x10,0]),hex(pc)
  both(pc+1,[0x10,0x60])
 # Optional owner trial starts a new normal game at the plant stage. This is
 # a ROM-side practice selector, not a saved-state dependency or invincibility.
 if plant_start:
  h=Code().emit(0xc2,0x20).addr(0xa5,0x86,1).branch(0xd0,'ready').imm(0xa9,6,2).addr(0x85,0x86,1).label('ready').imm(0xa9,0x8000,2).addr(0x85,0x7c,1).emit(0x6b)
  put(0x118c00,h.finish(),0x100000);put(0xb9e5,[0x22,0,0x8c,0x11,0xea],0x100000)
 from coldboot_mixed_pointer import install as install_mixed
 install_mixed(source,rom,put,off)
 from animation_bank_adapter import install as install_animation_bank
 install_animation_bank(source,rom,put,off)
 for base in [0,0x100000]:rom[base+0x7fd7]=12
 rom[0x7fdc:0x7fe0]=bytes([255,255,0,0]);check=sum(rom)&65535;rom[0x7fdc:0x7fe0]=struct.pack('<HH',check^65535,check)
 return bytes(rom),{'sha256':hashlib.sha256(rom).hexdigest(),'startup_bytes':len(c.b),'worker_bytes':len(s.b),'plant_start':plant_start,'scope':'normal stage order; full dispatch every stage in main state 4/substate 6 and attract state 2/phase 1/substate 6; finite validation, not whole-game certification'}

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--source',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--report',type=Path,required=True);p.add_argument('--plant-start',action='store_true');a=p.parse_args()
 root=Path(__file__).resolve().parents[1]/'source'
 load=lambda name:json.loads((root/name).read_text())
 rom,report=build(a.source.read_bytes(),load('stage6-resident-sites.json'),load('coldboot-expanded-sites.json'),load('coldboot-low-long-sites.json'),a.plant_start)
 a.output.parent.mkdir(parents=True,exist_ok=True);a.report.parent.mkdir(parents=True,exist_ok=True)
 a.output.write_bytes(rom);a.report.write_text(json.dumps(report,indent=2)+'\n')
if __name__=='__main__':main()

