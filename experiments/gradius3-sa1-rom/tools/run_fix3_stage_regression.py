#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Reproduce the finite fresh-boot assisted stage1-to2 check; never modify the ROM.

Requires separately built production and assisted frontends. The assisted frontend
sets only D4/D5=0001 during active gameplay. This is not unassisted completion.
All evidence goes to a new directory. No download, upload, or publication.
"""
import argparse,hashlib,json,os,subprocess,sys
from pathlib import Path
R=Path(__file__).resolve().parents[1]
def main():
 p=argparse.ArgumentParser(description=__doc__)
 for k in ['rom','ipl','production-probe','assisted-probe','output']:p.add_argument('--'+k,type=Path,required=True)
 a=p.parse_args();a.output.mkdir(parents=True,exist_ok=False)
 fire={}
 for n in [1200,2400]:
  fire[n]=a.output/f'fire{n}.txt';fire[n].write_text(''.join(f'{i} 32768\n' for i in range(n)))
 i=R/'inputs'
 plan=[('boot',i/'fix3-boot-menu960.txt',960,False,True),('ready',i/'fix3-menu-confirm420.txt',420,False,True),('power',i/'coldboot-inputs-power600.txt',600,False,True),('fire',fire[1200],1200,False,True),('before-hit',fire[1200],1080,False,True),('assisted1',fire[2400],2400,True,True),('assisted2',fire[2400],2400,True,True),('boss',fire[1200],1200,True,False),('stage2',i/'coldboot-inputs-fire600.txt',600,True,False)]
 prefixes=[];previous=None
 for name,inp,frames,assisted,fast in plan:
  prefix=a.output/name;env={k:v for k,v in os.environ.items() if not k.startswith('SFC_')}
  if assisted:env['SFC_ASSIST_INVULN']='1'
  if fast:env['SFC_FAST_GUARDED']='1'
  command=[sys.executable,str(R/'tools/run_coldboot_trial.py'),'--probe',str(a.assisted_probe if assisted else a.production_probe),'--rom',str(a.rom),'--manifest',str(R/'source/coldboot-sa1.bml'),'--ipl',str(a.ipl),'--input',str(inp),'--frames',str(frames),'--output',str(prefix)]
  if previous:command+=['--state',str(previous)]
  with Path(str(prefix)+'.driver.log').open('w') as log:subprocess.run(command,env=env,stdout=log,stderr=subprocess.STDOUT,check=True)
  if not fast:
   with Path(str(prefix)+'.access.json').open('w') as out:subprocess.run([sys.executable,str(R/'tools/check_coldboot_accesses.py'),str(prefix)+'.audit.tsv'],stdout=out,check=True)
  prefixes.append(str(prefix));previous=Path(str(prefix)+'.state')
 sha=hashlib.sha256(a.rom.read_bytes()).hexdigest()
 subprocess.run([sys.executable,str(R/'tools/check_stage_transition.py'),*prefixes,'--rom-sha256',sha,'--output',str(a.output/'transition.json')],check=True)
if __name__=='__main__':main()
