#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
import sys,json,struct
from pathlib import Path
R=Path(__file__).resolve().parent;P=R.parent;sys.path.insert(0,str(P))
from make_combined_fixture import make,Code

def generate():
 rom,_,meta,case=make(1,'consumers',context=True)
 oldstart=meta['interface_start_pc']-0x7f0000
 body=rom[0x90000+oldstart:0x90000+meta['SCPU_WRAM_code_bytes']]
 snap=(R/'contract/private/first-wide-entry-wram.bin').read_bytes()
 c=Code();c.emit(0x78,0x18,0xfb,0xc2,0x30).imm(0xa2,0x1df2,2).emit(0x9a,0xe2,0x20)
 for a,v in [(0x4200,0),(0x420b,0),(0x420c,0),(0x2100,0x80),(0x2229,255),(0x2226,0x80),(0x2203,4),(0x2204,0x80),(0x3200,0),(0x3201,0),(0x3202,0)]:c.store(a,v)
 for a in range(0x1fd,0x200):c.store(a,snap[a])
 c.store(0x2200,0);c.addr(0x5c,0x7f8000,3)
 w=Code();w.label('ready');w.addr(0xad,0x3202).imm(0xc9,1).branch(0xd0,'ready')
 w.label('rise');w.addr(0xad,0x4212).branch(0x10,'rise');w.label('fall');w.addr(0xad,0x4212).branch(0x30,'fall')
 phasepc=0x7f8000+len(w.b)
 w.store(0x4200,0x81)
 r=case['entry'];w.imm(0xa9,1).emit(0x48,0xab,0xc2,0x30).imm(0xa9,r['a'],2).imm(0xa2,r['x'],2).imm(0xa0,r['y'],2).imm(0xf4,r['p']*0x101,2).emit(0x28,0x28)
 pos=len(w.b);w.addr(0x22,0,3);end=0x7f8000+len(w.b);w.addr(0x5c,0x0082a6,3)
 start=0x7f8000+len(w.b);w.b[pos+1:pos+4]=start.to_bytes(3,'little');code=w.finish()+body
 sentinel=Code();sentinel.emit(0xe2,0x20).imm(0xa9,255).addr(0x8f,0x002fff,3).emit(0xdb)
 rom[0x80000:0x80100]=bytes([0xea])*256;rom[0x80000:0x80000+len(c.b)]=c.finish()
 rom[0x80300:0x80300+len(sentinel.b)]=sentinel.finish();rom[0x29e:0x2a2]=bytes([0x5c,0,0x83,0x10])
 rom[0x90000:0x90000+len(code)]=code
 rom[0xfff0c:0xfff1c]=struct.pack('<IIII',start,end,len(code),phasepc)
 meta.update(interface_start_pc=start,interface_end_pc=end,helper_start=0x7f8000,helper_size=len(code),phase_setup_pc=phasepc,source_stack=0x1df2,phase='first active frame after cold vblank; actual PPU NMI enabled')
 return rom,meta,case
if __name__=='__main__':
 rom,meta,case=generate();(R/'private/boundary.sfc').write_bytes(rom);(R/'private/layout.json').write_text(json.dumps(meta,indent=2))
