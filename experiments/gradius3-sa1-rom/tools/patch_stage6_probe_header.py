#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Add a read-only MEMSEL observer to an already research-hooked bsnes header."""
import argparse
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('cpu_header');a=p.parse_args();path=Path(a.cpu_header);s=path.read_text()
line='auto researchFastROM() const -> unsigned { return io.fastROM; }'
if line not in s:
 anchor='auto researchMasterCycles() const -> uint { return counter.cpu; }'
 assert s.count(anchor)==1,'requires the pinned existing boundary research hooks'
 s=s.replace(anchor,line+'\n  '+anchor);path.write_text(s)
assert path.read_text().count(line)==1
print('read-only accessor present; no class layout or emulator execution change')
