#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Add a checksum-valid SA-1 header to our own prior generated fixture only."""
from pathlib import Path
import json,hashlib,sys
source=Path(sys.argv[1]); out=Path(sys.argv[2]); b=bytearray(source.read_bytes())
assert hashlib.sha256(b).hexdigest()=='bb6daa8d5d1749bd93162429e3e68d958b16b776ad389cc6308302774c1bfc31'
b[0x7fbf]=0
b[0x7fc0:0x7fd5]=b'SELF SA1 CONTEXT TEST'.ljust(21,b' ')
b[0x7fd5:0x7fdc]=bytes([0x23,0x35,5,7,0,0,0])
b[0x7fdc:0x7fe0]=b'\xff\xff\x00\x00'
checksum=sum(b)&0xffff
b[0x7fdc:0x7fe0]=(checksum^0xffff).to_bytes(2,'little')+checksum.to_bytes(2,'little')
assert sum(b)&0xffff==checksum
assert len(b)==32768
out.write_bytes(b)
print(json.dumps({'source_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),'output_sha256':hashlib.sha256(b).hexdigest(),'bytes':len(b),'checksum':checksum,'mapmode':0x23,'chipset':0x35,'commercial_bytes':False}))
