#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Build the Goemon Rev 2 OAM and terrain-lookup FastROM patch from a private ROM."""
import argparse
import hashlib
from pathlib import Path
SOURCE_SHA256 = '9fc2d2da1d1153a7d54db066f81ee43347228458792bd1f042cab065a35c02d8'
FAST_SHA256 = '5c43f5fd5a11d3610a6a2b251de1537f989f52e379f8a1f2e372b6c35831f069'
CONTROL_SHA256 = '2be578e825811e301a07c7e6f4819484d741fb01a05553e5df5978308a280c9d'
def checksum(rom):
    rom[0x7fdc:0x7fe0] = bytes.fromhex('ffff0000')
    value = sum(rom) & 65535
    rom[0x7fdc:0x7fe0] = (value ^ 65535).to_bytes(2,'little') + value.to_bytes(2,'little')
def build(source, slow_control=False):
    if len(source) != 0x100000 or hashlib.sha256(source).hexdigest() != SOURCE_SHA256:
        raise ValueError('Expected the exact headerless Japanese Rev 2 source SHA-256; input unchanged')
    r = bytearray(source)
    assert r[0x7e0:0x7e2] == bytes.fromhex('860d')
    assert r[0x15f:0x163] == bytes.fromhex('22449400')
    if not slow_control:
        r[0x7e0] = 0x84  # STY $0D with D=$4200, Y=$01, X=$00, 8-bit index width
    r[0x162] = 0x80      # Same OAM code through the bank-$80 mirror
    r[0x7fd5] = 0x30
    assert r[0x2f4fb:0x2f4ff] == bytes.fromhex("2200f505")
    r[0x2f4fe] = 0x85  # Pure F500-F549 lookup through its fast mirror
    checksum(r)
    expected = CONTROL_SHA256 if slow_control else FAST_SHA256
    assert hashlib.sha256(r).hexdigest() == expected
    return bytes(r)
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('source',type=Path);p.add_argument('output',type=Path)
    p.add_argument('--slow-control',action='store_true');a=p.parse_args()
    result=build(a.source.read_bytes(),a.slow_control)
    with a.output.open('xb') as f:f.write(result)
    print(hashlib.sha256(result).hexdigest())
if __name__ == '__main__':main()


