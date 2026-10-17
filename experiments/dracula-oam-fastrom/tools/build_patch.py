#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Japanese Akumajou Dracula: narrowly scoped OAM FastROM, no gameplay edits."""
import argparse,hashlib
from pathlib import Path
SOURCE_SHA256='3cb1bb56e18ccea0edf6fbe3b52868272ab47bae3665506a5c055808d282225b'
def build(source,slow_control=False):
 if len(source)!=0x100000 or hashlib.sha256(source).hexdigest()!=SOURCE_SHA256:raise ValueError('Exact headerless Japanese original required')
 r=bytearray(source)
 def edit(offset,old,new):
  assert r[offset:offset+len(old)]==old
  assert len(old)==len(new)
  r[offset:offset+len(old)]=new
 # Preserve boot A/status: read RDNMI, save A, set MEMSEL, restore A, resume.
 edit(0x15,bytes.fromhex('ad1042'),bytes.fromhex('4cb0ff'))
 edit(0x7fb0,b'\xff'*13,bytes.fromhex('ad104248a9'+('00' if slow_control else '01')+'8d0d42684c1880'))
 # HDMA configuration must not turn FastROM off. No flag changes.
 edit(0x28d,bytes.fromhex('9c0d42'),bytes.fromhex('8001ea'))
 # Existing sprite/OAM preparation routine, identical ROM mirror.
 edit(0x23d,bytes.fromhex('229f8d00'),bytes.fromhex('229f8d80'))
 r[0x7fd5]=0x30
 r[0x7fdc:0x7fe0]=bytes.fromhex('ffff0000');c=sum(r)&65535
 r[0x7fdc:0x7fe0]=(c^65535).to_bytes(2,'little')+c.to_bytes(2,'little')
 return bytes(r)
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('source',type=Path);p.add_argument('output',type=Path);p.add_argument('--slow-control',action='store_true');a=p.parse_args()
 r=build(a.source.read_bytes(),a.slow_control)
 with a.output.open('xb') as f:f.write(r)
 print(hashlib.sha256(r).hexdigest())
