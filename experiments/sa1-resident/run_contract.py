#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
import os
from pathlib import Path
import sys,json,struct,binascii,subprocess
frames=int(sys.argv[1]) if len(sys.argv)>1 else 3
R=Path(os.environ.get("SFC_RESIDENT_WORK", Path(__file__).resolve().parent));P=R/'private'; state=(P/'bubble-cleared-120.state').read_bytes();rom=P/'gradius3-jp.sfc';movie=P/f'bubble-capture-{frames}.ymv'
movie.write_bytes(struct.pack('<4sHBBIIQQI',b'YMV1',2,0,0,binascii.crc32(rom.read_bytes()),frames,0,0,len(state))+state+struct.pack('<HH',32768,0)*frames)
for name,trace in [('wide-A1',True),('wide-off',False),('wide-A2',True),('oam-A1',True)]:
 if frames!=3:name=f'{frames}f-'+name
 binary=R/'yamabuki/.research-check/yamabuki-headless';window='oam' if 'oam' in name else 'update'
 cmd=[str(binary),str(rom),'--movie',str(movie),'--frames',str(frames),'--skip','0','--bottleneck-report','--json','--work-probe',str(R/'repo/checkpoints/oam-output-equivalence-2026-10-09/recipes/probe-initial-prefix.json'),'--experimental-anchored-cpu-speed','1','--experimental-anchor-state-sha256','6c7f7844db90268c5b2cc22804aa348460bd3d26232b0666fa77e0e35987383d','--experimental-candidate-window',str(R/f'repo/recipes/gradius3-jp-{window}-clock-window.json'),'--experimental-candidate-access']
 if trace:cmd+=['--experimental-live-contract']
 subprocess.run([sys.executable,str(R/'run_bounded.py'),'--record',str(R/'resources'/(name+'-'+os.environ.get('SFC_RUN_TAG','run')+'.json')),'--']+cmd,check=True)
 log=(R/'resources'/(name+'-'+os.environ.get('SFC_RUN_TAG','run')+'.log')).read_text(); lines=[x for x in log.splitlines() if x.startswith('{')]; assert len(lines)==1; (P/(name+'.json')).write_text(lines[0]+'\n'); print(name,'complete',flush=True)
