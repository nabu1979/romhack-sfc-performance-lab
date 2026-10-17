#!/usr/bin/env python3
"""Replay from original cold boot, with normal inputs only. Requires existing private probe/ROM/IPL inputs. No network."""
import argparse,csv,hashlib,json,os,subprocess,sys
from pathlib import Path
ap=argparse.ArgumentParser();ap.add_argument('recovery',type=Path);ap.add_argument('output',type=Path);a=ap.parse_args();R=a.recovery.resolve();O=a.output.resolve()
if O.exists():raise SystemExit('Output directory must not already exist')
for n,h in [('source','9fc2d2da1d1153a7d54db066f81ee43347228458792bd1f042cab065a35c02d8'),('fast','5c43f5fd5a11d3610a6a2b251de1537f989f52e379f8a1f2e372b6c35831f069'),('control','2be578e825811e301a07c7e6f4819484d741fb01a05553e5df5978308a280c9d')]:
 if hashlib.sha256((R/'private'/f'{n}.sfc').read_bytes()).hexdigest()!=h:raise SystemExit(f'Unexpected {n} ROM hash')
O.mkdir(parents=True);inputs=json.loads((Path(__file__).resolve().parent/'controller-inputs.json').read_text())
for n,v in inputs.items():(O/n).write_text(v)
def run(name,rom,frames,inp,state,extra={}):
 stem=O/name;cmd=[str(R/'private/goemon-probe'),str(R/'private'/f'{rom}.sfc'),str(R/'source/manifest.bml'),str(R/'private/ipl.rom'),str(frames),str(stem),str(O/f'{inp}.txt'),str(state)]
 env={k:v for k,v in os.environ.items() if not k.startswith('SFC_')};env.update(extra)
 stem.with_suffix('.inputs.json').write_text(json.dumps({'argv':cmd,'environment':extra,'sha256':{p:hashlib.sha256(Path(p).read_bytes()).hexdigest() for p in cmd if Path(p).is_file()}},indent=2)+'\n')
 subprocess.run([sys.executable,str(R/'run_bounded.py'),'--record',str(stem.with_suffix('.run.json')),'--',*cmd],env=env,check=True)
 return stem.with_suffix('.state'),list(csv.DictReader(stem.with_suffix('.av.csv').open()))
state,_=run('boot','source',1200,'none','-')
route=[('enter',1200,'startskip'),('east',1800,'east'),('gate',600,'gate'),('door',600,'door'),('cross',600,'cross'),('west',1200,'west'),('temple',1200,'temple'),('lowwest',1200,'lowwest'),('highwest',1200,'highwest'),('approach',300,'approach')]
for name,frames,inp in route:
 state,rows=run(name,'source',frames,inp,state)
 if rows[-1]['state']=='13':raise SystemExit('Unexpected early game over: inspect before continuing')
for rom,mem in [('source','0'),('control','0'),('fast','1')]:run('night-'+rom,rom,600,'templedoor',state,{'SFC_TEST_MEMSEL':mem,'SFC_BLOCK_HASHES':'1','SFC_PPU_TRACE':'1'})
for target in [6,196]:
 for rom,mem in [('source','0'),('fast','1')]:run(f'frame{target}-{rom}',rom,target+1,'templedoor',state,{'SFC_TEST_MEMSEL':mem,'SFC_PPU_TRACE':'1'})
print('Completed normal-input route, matched 600-frame windows, and representative captures. Raw outputs are private.')
