#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Self-authored CPU-context fixture; contains no commercial game bytes."""
import hashlib, json
from pathlib import Path
ROOT=Path(__file__).resolve().parent
class Emit:
    def __init__(self,base): self.base=base; self.b=bytearray(); self.labels={}; self.fix=[]
    def put(self,*v): self.b.extend(v)
    def imm(self,op,v,n=1): self.put(op,*v.to_bytes(n,'little'))
    def store(self,addr,v): self.imm(0xa9,v); self.imm(0x8d,addr,2)
    def label(self,name): self.labels[name]=self.base+len(self.b)
    def target16(self,op,name): self.fix.append((len(self.b)+1,name)); self.put(op,0,0)
    def finish(self):
        for pos,name in self.fix:self.b[pos:pos+2]=self.labels[name].to_bytes(2,'little')
        return self.b
def capture(c,addr):
    c.put(0x08,0x68,0x29,0x83) # PHP; PLA (A8); AND #CZN
    c.imm(0x8f,addr,3) # long store, independent of DBR/DP
def suite(c,out):
    c.put(0xc2,0x10); c.imm(0xa0,0x1000,2)
    c.label('cpy16_operand_site');c.imm(0xc0,0,2);capture(c,out)
    c.put(0xe2,0x10);c.imm(0xa0,0);c.imm(0xcc,0x3050,2);capture(c,out+1)
    c.put(0x08,0xc2,0x10,0x28);c.imm(0xa0,0x7f);c.imm(0xc0,0x7f);capture(c,out+2)
    c.put(0xc2,0x10,0x08,0xe2,0x10,0x28)
    c.imm(0xa0,0x180,2);c.imm(0xc0,0x180,2);capture(c,out+3)
    c.put(0xe2,0x10,0x4b);c.target16(0xf4,'after_rti');c.put(0x08,0xc2,0x10,0x40)
    c.label('after_rti');c.imm(0xa0,0x45);c.imm(0xc0,0x45);capture(c,out+4)
    c.put(0xc2,0x20);c.imm(0xa9,0x300,2);c.put(0x5b,0xe2,0x20)
    c.imm(0xa9,0x55);c.imm(0x85,0x10);c.imm(0xa0,0x55);c.imm(0xc4,0x10);capture(c,out+5)
    c.put(0xc2,0x20);c.imm(0xa9,0,2);c.put(0x5b,0xe2,0x20)
    c.put(0x8b);c.imm(0xa9,0x40);c.put(0x48,0xab)
    c.imm(0xa0,0x77);c.imm(0xcc,0x0100,2);capture(c,out+6);c.put(0xab)
def init(c,stack):
    c.put(0x78,0x18,0xfb,0xc2,0x30);c.imm(0xa2,stack,2);c.put(0x9a,0xe2,0x20)
main=Emit(0x8000);init(main,0x1fff)
for addr,val in [(0x4200,0),(0x420b,0),(0x420c,0),(0x2100,0x80),(0x2229,0xff),(0x2226,0x80),(0x2228,0),(0x3050,0),(0x3051,0x10)]:main.store(addr,val)
main.imm(0xa9,0x77);main.imm(0x8f,0x400100,3)
suite(main,0x003000)
main.store(0x2203,0);main.store(0x2204,0x90);main.store(0x2fff,1);main.store(0x2200,0)
main.label('poll');main.imm(0xad,0x2300,2)
at=len(main.b);main.put(0x10,0);main.b[-1]=(main.labels['poll']-(main.base+at+2))&255
main.store(0x2fff,2);main.store(0x2fff,255);main.put(0xdb)
sa=Emit(0x9000);init(sa,0x7ef)
for addr,val in [(0x222a,0xff),(0x2227,0x80),(0x2209,1)]:sa.store(addr,val)
suite(sa,0x003020);sa.store(0x2209,0x80);sa.put(0xdb)
rom=bytearray([0xea])*32768;mb=main.finish();sb=sa.finish();rom[:len(mb)]=mb;rom[0x1000:0x1000+len(sb)]=sb
rom[0x7ffc:0x7ffe]=(0x8000).to_bytes(2,'little')
for name,data in [('context-fixture.sfc',rom)]: (ROOT/name).write_bytes(data)
negative=bytearray(rom);site=main.labels['cpy16_operand_site']-0x8000;negative[site+1:site+3]=(0x1000).to_bytes(2,'little')
(ROOT/'negative-control.sfc').write_bytes(negative)
cases=['cpy16_immediate','cpy8_absolute','plp_restore8','plp_restore16','rti_restore8','direct_page8','data_bank8']
manifest={'generated_only':True,'commercial_bytes':False,'expected_czn':[1,3,3,3,3,3,3],'cases':cases,'scpu_result_iram_offset':0,'sa1_result_iram_offset':32,'cpu_program_bytes':len(mb),'sa1_program_bytes':len(sb),'cpu_labels':main.labels,'sa1_labels':sa.labels,'negative_control':'S-CPU first CPY operand changed from 0000 to 1000; expected first CZN changes 01 to 03','sha256':{n:hashlib.sha256((ROOT/n).read_bytes()).hexdigest() for n in ['context-fixture.sfc','negative-control.sfc']}}
(ROOT/'fixture.json').write_text(json.dumps(manifest,indent=2)+'\n')
print(json.dumps(manifest))
