#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Continue the same verified ROM bubble chain through a bounded stage2 boss test.
D4-only death inhibition, normal shot input, full memory and execution auditing.
No host boss-HP, clear-event, stage, timer or script edits.
"""
import argparse,csv,hashlib,json,os,subprocess,sys
from pathlib import Path
R=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser(description=__doc__)
 for k in ('rom','ipl','probe','bubble-chain','output'):p.add_argument('--'+k,type=Path,required=True)
 a=p.parse_args();prior=json.loads((a.bubble_chain/'bubble-path.json').read_text());assert prior['passed'] and prior['rom_sha256']==sha(a.rom)
 state=a.bubble_chain/'bubble-06400.state';initial=sha(state);a.output.mkdir(parents=True,exist_ok=False);inp=a.output/'fire1200.txt';inp.write_text(''.join(f'{i} 32768\n' for i in range(1200)))
 env={k:v for k,v in os.environ.items() if not k.startswith('SFC_')};env['SFC_ASSIST_INVULN']='1';prefixes=[];rows=[]
 for n in (1200,2400):
  out=a.output/f'boss-{n:05d}';cmd=[sys.executable,str(R/'tools/run_coldboot_trial.py'),'--probe',str(a.probe),'--rom',str(a.rom),'--manifest',str(R/'source/coldboot-sa1.bml'),'--ipl',str(a.ipl),'--input',str(inp),'--frames','1200','--state',str(state),'--output',str(out)]
  with Path(str(out)+'.driver.log').open('w') as f:subprocess.run(cmd,env=env,stdout=f,stderr=subprocess.STDOUT,check=True)
  with Path(str(out)+'.access.json').open('w') as f:subprocess.run([sys.executable,str(R/'tools/check_coldboot_accesses.py'),str(out)+'.audit.tsv'],stdout=f,check=True)
  part=list(csv.DictReader(Path(str(out)+'.gameplay.csv').open()))
  for row in part:row['frame']=int(row['frame'])+n-1200
  rows+=part;prefixes.append(str(out));state=Path(str(out)+'.state');print(n,flush=True)
 hp=[];seen=False;transition=None;updates_after=0
 for row in rows:
  typ=int(row['boss_type']);health=int(row['boss_hp']);stage=int(row['stage'])
  if stage==1 and typ==0x54:
   seen=True
   if health<0x8000 and (not hp or hp[-1]!=health):hp.append(health)
  if stage==2 and transition is None:transition=row['frame']
  if stage==2:updates_after+=1
 defeated=any(int(row['stage'])==1 and int(row['boss_type'])==0x57 and int(row['boss_hp'])==0 for row in rows)
 passed=seen and hp==[5,4,3,2,1] and defeated and transition is not None and updates_after>=300
 report={'rom_sha256':sha(a.rom),'parent_bubble_report_sha256':sha(a.bubble_chain/'bubble-path.json'),'initial_state_sha256':initial,'prefixes':prefixes,'frames':2400,'full_effective_address_audit':True,'boss_type54_seen':seen,'vulnerable_hp_steps':hp,'normal_damage_death_effect_seen':defeated,'stage1_to2_internal_index_at_frame':transition,'stage3_observed_video_frames':updates_after,'assistance':'Separate frontend D4/D5=0001 only; absent from ROM. Normal shot input, no HP/CE/stage/timer edits.','passed':passed,'scope':'Stage2 boss entry, motion, normal-shot defeat and natural stage3 entry; later stage3 gameplay and whole-game completion not certified.'}
 (a.output/'stage2-boss.json').write_text(json.dumps(report,indent=2)+'\n');assert passed,report
if __name__=='__main__':main()
