#!/usr/bin/env python3
"""Replay recorded normal controller input from cold boot; no game RAM edits."""
import argparse,json,subprocess,sys
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('rom');p.add_argument('prefix');a=p.parse_args();r=Path(__file__).resolve().parent
route=json.loads((r/'stage6-route.json').read_text());previous=None
for i,s in enumerate(route):
 name=f'{a.prefix}-{i:02d}'
 args=[sys.executable,str(r/'run.py'),a.rom,name,str(s['frames']),Path(s['input']).stem]
 if previous:args.append(previous)
 print(i,s['run'],flush=True);subprocess.run(args,check=True);previous=name
print('final state:',previous,flush=True)
