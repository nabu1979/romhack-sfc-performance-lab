#!/usr/bin/env python3
"""ROM-free bounded replay. Supply an existing private recovery tree and a NEW output dir."""
import argparse,hashlib,json,os,subprocess,sys
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('recovery',type=Path);p.add_argument('output',type=Path);a=p.parse_args();r=a.recovery.resolve();out=a.output.resolve()
if out.exists():raise SystemExit('Refusing to overwrite an existing evidence directory')
out.mkdir(parents=True);inp=out/'none.txt';inp.write_text('')
for name,mem in [('source','0'),('control','0'),('fast','1')]:
 cmd=[str(r/'private/goemon-probe'),str(r/'private'/f'{name}.sfc'),str(r/'source/manifest.bml'),str(r/'private/ipl.rom'),'300',str(out/f'pausehold-{name}'),str(inp),str(r/'private/runs/lake-pausemenu.state')]
 env={**os.environ,'SFC_TEST_MEMSEL':mem,'SFC_BLOCK_HASHES':'1','SFC_PPU_TRACE':'1'}
 for k in ['SFC_APU_ONLY','SFC_OBSERVER_OFF','SFC_P2_INPUT','SFC_AUDIO_RAW','SFC_CAPTURE_OAM']:env.pop(k,None)
 manifest={'argv':cmd,'environment':{k:v for k,v in env.items() if k.startswith('SFC_')},'sha256':{f:hashlib.sha256(Path(f).read_bytes()).hexdigest() for f in cmd if Path(f).is_file()}}
 (out/f'pausehold-{name}.inputs.json').write_text(json.dumps(manifest,indent=2)+'\n')
 subprocess.run([sys.executable,str(r/'run_bounded.py'),'--record',str(out/f'pausehold-{name}.run.json'),'--',*cmd],env=env,check=True)
for name,mem in [('source','0'),('fast','1')]:
 cmd=[str(r/'private/goemon-probe'),str(r/'private'/f'{name}.sfc'),str(r/'source/manifest.bml'),str(r/'private/ipl.rom'),'2',str(out/f'pause-frame1-{name}'),str(inp),str(r/'private/runs/lake-pausemenu.state')]
 env={**os.environ,'SFC_TEST_MEMSEL':mem}
 for k in ['SFC_APU_ONLY','SFC_OBSERVER_OFF','SFC_P2_INPUT','SFC_AUDIO_RAW','SFC_CAPTURE_OAM','SFC_PPU_TRACE','SFC_BLOCK_HASHES']:env.pop(k,None)
 subprocess.run([sys.executable,str(r/'run_bounded.py'),'--record',str(out/f'pause-frame1-{name}.run.json'),'--',*cmd],env=env,check=True)
