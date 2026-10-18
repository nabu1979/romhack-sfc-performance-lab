#!/usr/bin/env python3
"""Recover exact controller and guarded fixture text from the ROM-free index."""
import argparse,hashlib,json
from pathlib import Path
def decode(entry):
 rows=entry.get('rows')
 if rows is None:rows=[[frame,mask] for start,end,mask in entry['runs'] for frame in range(start,end)]
 raw=''.join(' '.join(map(str,row))+'\n' for row in rows).encode()
 if hashlib.sha256(raw).hexdigest()!=entry['sha256']:raise ValueError('Input index digest mismatch')
 return raw
def load(path):
 if path.exists():return path.read_bytes()
 index=json.loads((path.parent/'index.json').read_text());return decode(index['files'][path.name])
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('directory',type=Path);a=p.parse_args();idx=json.loads((a.directory/'index.json').read_text())
 for name,e in idx['files'].items():
  f=a.directory/name;raw=decode(e)
  if f.exists() and f.read_bytes()!=raw:raise SystemExit('Refusing mismatched existing input '+name)
  if not f.exists():f.write_bytes(raw)
 print('Verified/materialized',len(idx['files']),'input files')
