#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Continue a verified own-ROM fresh stage1-to2 chain through the bubble section.

Run run_fix3_stage_regression.py first with this exact ROM. This continuation
uses full auditing and the separately instrumented D4-only assisted observer.
It stops at timer3631, before the next boss-entry event at3632. No ROM edits.
"""
import argparse,csv,hashlib,json,os,subprocess,sys
from pathlib import Path
R=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser(description=__doc__)
 for k in ('rom','ipl','probe','fresh-chain','output'):p.add_argument('--'+k,type=Path,required=True)
 a=p.parse_args();old=json.loads((a.fresh_chain/'transition.json').read_text());assert old['status']=='passed' and old['rom_sha256']==sha(a.rom)
 a.output.mkdir(parents=True,exist_ok=False);inp=a.output/'fire1200.txt';inp.write_text(''.join(f'{i} 32768\n' for i in range(1200)))
 state=a.fresh_chain/'stage2.state';initial=sha(state);prefixes=[];total=0
 env={k:v for k,v in os.environ.items() if not k.startswith('SFC_')};env['SFC_ASSIST_INVULN']='1'
 for count in [1200]*5+[400]:
  total+=count;out=a.output/f'bubble-{total:05d}'
  cmd=[sys.executable,str(R/'tools/run_coldboot_trial.py'),'--probe',str(a.probe),'--rom',str(a.rom),'--manifest',str(R/'source/coldboot-sa1.bml'),'--ipl',str(a.ipl),'--input',str(inp),'--frames',str(count),'--state',str(state),'--output',str(out)]
  with Path(str(out)+'.driver.log').open('w') as f:subprocess.run(cmd,env=env,stdout=f,stderr=subprocess.STDOUT,check=True)
  with Path(str(out)+'.access.json').open('w') as f:subprocess.run([sys.executable,str(R/'tools/check_coldboot_accesses.py'),str(out)+'.audit.tsv'],stdout=f,check=True)
  prefixes.append(str(out));state=Path(str(out)+'.state');print(total,flush=True)
 b=Path(prefixes[-1]+'.bwram').read_bytes();word=lambda addr:int.from_bytes(b[addr:addr+2],'little')
 terminal={'timer128a':word(0x128a),'script_cursor_cc':word(0xcc),'animation_slot_zero':b[0x14a0:0x14b0]==bytes(16),'bubble_slots':[x for x in range(0x8c0,0x1200,64) if 0x36<=word(x+16)<=0x39]}
 passed=terminal=={'timer128a':3631,'script_cursor_cc':0xbe00,'animation_slot_zero':True,'bubble_slots':[]}
 report={'rom_sha256':sha(a.rom),'fresh_chain_report_sha256':sha(a.fresh_chain/'transition.json'),'initial_state_sha256':initial,'prefixes':prefixes,'frames':total,'full_effective_address_audit':True,'assistance':'D4/D5=0001 only; ROM unchanged','terminal':terminal,'passed':passed,'scope':'Bubble generation, splits and animation removal; excludes subsequent stage2 boss and unassisted full playthrough'}
 (a.output/'bubble-path.json').write_text(json.dumps(report,indent=2)+'\n');assert passed,terminal
if __name__=='__main__':main()
