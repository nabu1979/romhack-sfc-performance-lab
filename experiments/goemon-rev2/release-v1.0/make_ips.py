#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Make an IPS from the exact private Rev 2 source; never embeds the source ROM."""
import argparse, hashlib
from pathlib import Path
from build_patch import build
def make(source):
    target = build(source)
    patch = bytearray(b'PATCH')
    pos = 0
    while pos < len(source):
        if source[pos] == target[pos]:
            pos += 1
            continue
        end = pos + 1
        while end < len(source) and source[end] != target[end] and end-pos < 65535:
            end += 1
        patch += pos.to_bytes(3, 'big') + (end-pos).to_bytes(2, 'big') + target[pos:end]
        pos = end
    return bytes(patch+b'EOF')
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('source',type=Path);p.add_argument('output',type=Path);a=p.parse_args()
    patch=make(a.source.read_bytes())
    with a.output.open('xb') as f:f.write(patch)
    print(hashlib.sha256(patch).hexdigest())
if __name__=='__main__':main()

