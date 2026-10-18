#!/usr/bin/env python3
"""Replay persisted controller/fixture input. Never requires distributed save states.

--recursive reconstructs every ancestor from power-on; --variant only changes the
requested leaf for same-state A/B work. State injection ancestry remains explicit.
Provide CONTRA_PROBE, CONTRA_ROM_DIR and CONTRA_IPL_ROM for an independent workspace.
"""
import argparse, hashlib, json, os, subprocess, sys
from materialize_inputs import load as load_input
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('case');p.add_argument('--source-root',type=Path,default=Path(__file__).resolve().parents[1]);p.add_argument('--output-root',type=Path);p.add_argument('--variant',choices=['original','control','fast']);p.add_argument('--name');p.add_argument('--recursive',action='store_true');p.add_argument('--verify-state',action='store_true');p.add_argument('--raw-audio',action='store_true');p.add_argument('--off',action='store_true');p.add_argument('--memsel',choices=['auto','0','1','preserve']);p.add_argument('--trace-window',nargs=2,type=int);a=p.parse_args()
src=a.source_root.resolve();out=(a.output_root or src).resolve();tools=Path(__file__).resolve().parent
def rows(file):return [list(map(int,line.split())) for line in load_input(file).decode().splitlines() if line.strip()]
def replay(case,leaf=False):
 prov=json.loads((src/'results'/(case+'-provenance.json')).read_text());variant=(a.variant if leaf else None) or prov['rom_kind'];name=(a.name if leaf else None) or case
 state=prov['input_state'];target=out/'private'/(name+'.state')
 if target.exists():raise SystemExit('Refusing overwrite '+str(target))
 if state:
  parent=state.removesuffix('.state');state_path=out/'private'/state
  if a.recursive and not state_path.exists():replay(parent)
  if not state_path.exists():state_path=src/'private'/state
  if not state_path.exists():raise SystemExit('Missing ancestor; use --recursive: '+parent)
  if hashlib.sha256(state_path.read_bytes()).hexdigest()!=prov['input_state_sha256']:raise SystemExit('Ancestor state hash mismatch '+parent)
 else:state_path=None
 cmd=[sys.executable,str(tools/'run_case.py'),name,str(prov['frames']),'--rom',variant,'--input',json.dumps(rows(src/'inputs'/prov['input'])),'--apu','--unique','--snap','120']
 if state_path:cmd+=['--state',str(state_path)]
 memsel=(a.memsel if leaf else None) or prov.get('options',{}).get('memsel','auto')
 if memsel!='auto':cmd+=['--memsel',memsel]
 p2=prov.get('p2_input') or (case+'-p2.txt' if (src/'inputs'/(case+'-p2.txt')).exists() else None)
 if p2:cmd+=['--p2',json.dumps(rows(src/'inputs'/p2))]
 patch=prov.get('state_injection')
 if patch:cmd+=['--patch',json.dumps(patch['patches']),'--fixture-note',patch['note']]
 if a.raw_audio:cmd+=['--raw-audio']
 if a.trace_window and leaf:cmd+=['--trace-window',*map(str,a.trace_window)]
 if a.off and leaf:cmd+=['--off']
 env=dict(os.environ,CONTRA_OUTPUT_ROOT=str(out));subprocess.run(cmd,env=env,check=True)
 if a.verify_state and variant==prov['rom_kind']:
  actual=hashlib.sha256(target.read_bytes()).hexdigest()
  if actual!=prov['output_state_sha256']:raise SystemExit(f'Replay state mismatch {case}: {actual}')
 return target
replay(a.case,True)
