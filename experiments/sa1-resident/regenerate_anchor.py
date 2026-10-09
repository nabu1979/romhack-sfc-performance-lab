#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
import os
import sys,json,hashlib,binascii,struct,subprocess
from pathlib import Path
R=Path(os.environ.get("SFC_RESIDENT_WORK", Path(__file__).resolve().parent));P=R/'private';recipe=json.loads((R/'repo/recipes/gradius3-jp-bubble-arrival-segments.json').read_text());rom=P/'gradius3-jp.sfc';crc=binascii.crc32(rom.read_bytes());rows=[]
initial=recipe['initial_menu_anchor'];steps=[{'id':initial['id'],'frames':initial['poweron_frames'],'holds_zero_based_end_exclusive':initial['holds_zero_based_end_exclusive'],'pokes_after_each_frame':[],'state_sha256':initial['state_sha256']}]+recipe['steps']
for step in steps:
 name=step['id'];frames=step['frames'];anchor=(P/(step['anchor_id']+'.state')).read_bytes() if 'anchor_id' in step else b'';masks=[[0,0] for _ in range(frames)]
 for start,end,p0,p1 in step['holds_zero_based_end_exclusive']:
  for i in range(start,end):masks[i][0]|=p0;masks[i][1]|=p1
 data=struct.pack('<4sHBBIIQQ',b'YMV1',2 if anchor else 1,0,0,crc,frames,0,0)
 if anchor:data+=struct.pack('<I',len(anchor))+anchor
 data+=b''.join(struct.pack('<HH',*m) for m in masks);movie=P/(name+'.ymv');movie.write_bytes(data);mh=hashlib.sha256(data).hexdigest()
 if 'movie_sha256' in step:assert mh==step['movie_sha256'],(name,'movie mismatch',mh,step['movie_sha256'])
 out=P/(name+'.state');cmd=[str(R/'yamabuki/.research-check/yamabuki-restored'),str(rom),'--movie',str(movie),'--frames',str(frames),'--save-state-at',str(frames)+'='+str(out)]
 for poke in step['pokes_after_each_frame']:cmd+=['--poke',poke['address']+'='+format(poke['value'],'02x')]
 rc=subprocess.call([sys.executable,str(R/'run_bounded.py'),'--record',str(R/'resources'/('anchor-'+name+'.json')),'--']+cmd)
 if rc:raise SystemExit(f'Bounded regeneration failed: {name} ({rc})')
 sh=hashlib.sha256(out.read_bytes()).hexdigest();assert sh==step['state_sha256'],(name,'state mismatch',sh,step['state_sha256'])
 rows.append({'id':name,'state_sha256':sh,'state_bytes':out.stat().st_size,'movie_sha256':mh,'canonical_state_matches':True});(R/'evidence/anchor-regeneration.json').write_text(json.dumps(rows,indent=2)+'\n');print(name,'verified',flush=True)
print('Canonical bubble anchor recovered exactly')
