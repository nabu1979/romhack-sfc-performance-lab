#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Source-derived, stage-six-only FastROM collision experiment atop OAM v0.1.

Requires the owner's exact Japanese source ROM. No game code is embedded here.
This does not enable FastROM globally or change collision/gameplay calculations.
"""
import argparse,hashlib,json,struct
from pathlib import Path
from build_rom import build,Code
BASE_SHA='d3be649c1e26c62cab0f3091dfa80cb7107169646526df3c3bbfd55183b9e124'
CLONE_START,CLONE_END=0xea7a,0xeeb1
INTERNAL_CALLS={0xeb29:0xed71,0xeb6d:0xed71,0xebb9:0xed7e,0xebeb:0xed7e,0xeb4e:0xec3d,0xeb8f:0xec82,0xebc5:0xec91,0xec05:0xec91}
def patch(b):
 assert len(b)==0x100000 and hashlib.sha256(b).hexdigest()==BASE_SHA
 c=Code().emit(0x08,0xc2,0x20,0x48).addr(0xa5,0x86,1).imm(0xc9,6,2).branch(0xd0,'slow').emit(0x68,0x28)
 def speed(n):
  c.emit(0x08,0xe2,0x20,0x48).imm(0xa9,n).addr(0x8d,0x420d).emit(0x68,0x28)
 speed(1);c.addr(0x22,0x90ea7a,3);speed(0);c.emit(0x6b)
 c.label('slow');c.emit(0x68,0x28).addr(0x5c,0x00ea7a,3)
 wrapper=c.finish();clone=bytearray(b[CLONE_START-0x8000:CLONE_END-0x8000])
 assert len(clone)==1079
 for site,target in INTERNAL_CALLS.items():
  off=site-CLONE_START
  assert clone[off:off+4]==bytes([0x22])+target.to_bytes(3,'little')
  clone[off+3]=0x90
 assert b[0x3c89:0x3c8d]==bytes.fromhex('227aea00')
 out=bytearray(b)
 for dest,data in [(0x82200,wrapper),(0x86a7a,clone)]:
  assert b[dest:dest+len(data)]==b'\xff'*len(data)
  out[dest:dest+len(data)]=data
 out[0x3c8a:0x3c8d]=(0x10a200).to_bytes(3,'little')
 out[0x7fdc:0x7fe0]=bytes([255,255,0,0]);checksum=sum(out)&65535
 out[0x7fdc:0x7fe0]=struct.pack('<HH',checksum^65535,checksum)
 assert len(out)==0x100000 and sum(out)&65535==checksum
 return out,{'baseline_sha256':BASE_SHA,'output_sha256':hashlib.sha256(out).hexdigest(),'output_bytes':len(out),'wrapper_bytes':len(wrapper),'clone_bytes':len(clone),'internal_call_bank_changes':len(INTERNAL_CALLS),'stage_ram_value':6,'clone_cpu':'90:EA7A-90:EEB0','wrapper_cpu':'10:A200','assumptions':['exact 1MiB SA-1 mapping','MEMSEL zero on entry','native mode and original collision caller DBR/DP contract'],'status':'experimental; see validation report'}
def build_stage6(source):
 baseline,_=build(source)
 return patch(baseline)
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('source');p.add_argument('output');a=p.parse_args()
 rom,meta=build_stage6(Path(a.source).read_bytes());Path(a.output).write_bytes(rom);Path(a.output+'.json').write_text(json.dumps(meta,indent=2)+'\n');print(json.dumps(meta))

