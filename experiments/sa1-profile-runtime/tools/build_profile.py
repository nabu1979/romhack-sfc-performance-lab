#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
import argparse,json
from pathlib import Path
from core import build_live
p=argparse.ArgumentParser();p.add_argument('source');p.add_argument('profile');p.add_argument('output');a=p.parse_args();profile=json.loads(Path(a.profile).read_text());rom,info=build_live(Path(a.source).read_bytes(),profile);Path(a.output).write_bytes(rom);Path(a.output+'.json').write_text(json.dumps(info,indent=2)+'\n');print(json.dumps(info))
