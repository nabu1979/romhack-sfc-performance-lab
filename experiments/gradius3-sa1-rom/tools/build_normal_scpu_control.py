#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Make a private same-layout SCPU-dispatch timing control, never a release ROM."""
import argparse, hashlib, json, struct
from pathlib import Path

def build(source):
    rom=bytearray(source)
    assert len(rom)==0x400000
    start=0x188800
    window=rom[start:start+100]
    for value in (2,4):
        needle=bytes([0xc9,value,0])
        assert window.count(needle)==1
        at=start+window.index(needle)
        rom[at+1:at+3]=b'\xff\xff'
    rom[0x7fdc:0x7fe0]=bytes([255,255,0,0])
    checksum=sum(rom)&65535
    rom[0x7fdc:0x7fe0]=struct.pack('<HH',checksum^65535,checksum)
    return bytes(rom)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--source',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args(); result=build(a.source.read_bytes());a.output.write_bytes(result)
    print(json.dumps({'sha256':hashlib.sha256(result).hexdigest(),'full_sa1_dispatch':False,'purpose':'same-layout private timing control; SA1 OAM retained'}))
