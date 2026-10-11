#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Create noncopyrighted controller input files from the documented scene recipe."""
import argparse,json
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('recipe');p.add_argument('output_dir');a=p.parse_args();out=Path(a.output_dir);out.mkdir(parents=True,exist_ok=True)
for item in json.loads(Path(a.recipe).read_text())['inputs']:
 masks=[0]*item['frames']
 for start,end,mask in item['nonzero_holds_end_exclusive']:
  assert 0<=start<=end<=len(masks)
  for i in range(start,end):masks[i]=mask
 # Include explicit zero frames for stable new reproduction format.
 (out/item['name']).write_text(''.join(f'{i} {m}\n' for i,m in enumerate(masks)))
