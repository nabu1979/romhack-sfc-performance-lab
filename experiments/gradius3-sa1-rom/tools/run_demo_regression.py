#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Fresh-boot unattended demo regression, bounded serial 1200-frame segments.
No assistance or host state edits. Full effective-address auditing throughout.
"""
import argparse,json,os,subprocess,sys
from pathlib import Path
R=Path(__file__).resolve().parents[1]
def main():
 p=argparse.ArgumentParser(description=__doc__)
 for key in ('rom','ipl','probe','output'):p.add_argument('--'+key,type=Path,required=True)
 a=p.parse_args();a.output.mkdir(parents=True,exist_ok=False);idle=a.output/'idle.txt';idle.write_text('')
 env={k:v for k,v in os.environ.items() if not k.startswith('SFC_')};prefixes=[];state=None
 for n in range(1200,45601,1200):
  out=a.output/f'demo-{n:05d}';cmd=[sys.executable,str(R/'tools/run_coldboot_trial.py'),'--probe',str(a.probe),'--rom',str(a.rom),'--manifest',str(R/'source/coldboot-sa1.bml'),'--ipl',str(a.ipl),'--input',str(idle),'--frames','1200','--output',str(out)]
  if state:cmd+=['--state',str(state)]
  with Path(str(out)+'.driver.log').open('w') as f:subprocess.run(cmd,env=env,stdout=f,stderr=subprocess.STDOUT,check=True)
  with Path(str(out)+'.access.json').open('w') as f:subprocess.run([sys.executable,str(R/'tools/check_coldboot_accesses.py'),str(out)+'.audit.tsv',*(['--allow-original-startup'] if state is None else [])],stdout=f,check=True)
  prefixes.append(str(out));state=Path(str(out)+'.state');print(n,flush=True)
 with (a.output/'rotation.json').open('w') as f:subprocess.run([sys.executable,str(R/'tools/check_demo_rotation.py'),*prefixes,'--rom',str(a.rom)],stdout=f,check=True)
 (a.output/'prefixes.json').write_text(json.dumps(prefixes,indent=2)+'\n')
if __name__=='__main__':main()
