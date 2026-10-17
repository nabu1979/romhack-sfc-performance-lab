#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Owner's exact Japanese Contra Spirits: scoped object/OAM FastROM candidate."""
import argparse,hashlib
from pathlib import Path
SOURCE_SHA256='61f42097ef04b8c0605fad8f994e8ed14a7a6408abf33a02b9a71b5049efca21'
CALLS={0x3f99:0xe91b,0x3fa7:0xe91b,0x3fab:0xe939,0x4161:0xe939,0x3f9d:0xe944,0x3fa3:0xe944,0x415d:0xe944}
def build(source,slow_control=False):
 if len(source)!=0x100000 or hashlib.sha256(source).hexdigest()!=SOURCE_SHA256:raise ValueError('Exact headerless Japanese original required')
 r=bytearray(source)
 def edit(offset,old,new):
  if r[offset:offset+len(old)]!=old or len(old)!=len(new):raise ValueError(f'Patch precondition at {offset:06X}')
  r[offset:offset+len(old)]=new
 # Both original reset paths read RDNMI then immediately load A=0. The trampoline
 # preserves read value and original N/Z; subsequent LDA #0 sets original flags.
 # PHA/PLA do not change C/V/D/I/X/M. DBR remains original $05.
 for off,free in [(0x15,0x7f80),(0xb6,0x7f90)]:
  edit(off,bytes.fromhex('ad1042'),bytes([0x4c,(free+0x8000)&255,(free+0x8000)>>8]))
  code=bytes.fromhex('ad104248a9')+bytes([0 if slow_control else 1])+bytes.fromhex('8d0d42684c')+(off+0x8003).to_bytes(2,'little')
  edit(free,b'\xff'*len(code),code)
 for off,target in CALLS.items():
  edit(off,bytes([0x22,target&255,target>>8,0]),bytes([0x22,target&255,target>>8,0x80]))
 r[0x7fd5]=0x30
 r[0x7fdc:0x7fe0]=bytes.fromhex('ffff0000');s=sum(r)&65535
 r[0x7fdc:0x7fe0]=(s^65535).to_bytes(2,'little')+s.to_bytes(2,'little')
 return bytes(r)
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('source',type=Path);p.add_argument('output',type=Path);p.add_argument('--slow-control',action='store_true');a=p.parse_args()
 r=build(a.source.read_bytes(),a.slow_control)
 with a.output.open('xb') as f:f.write(r)
 print(hashlib.sha256(r).hexdigest())
