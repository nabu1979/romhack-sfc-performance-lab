#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Same-input execution verifier. Raw ROM/RAM stays in the private directory."""
import hashlib,json,sys
from pathlib import Path

def read(stem,ext):return Path(str(stem)+ext).read_bytes()
def jread(stem):return json.loads(read(stem,'.json'))
def ranges(profile,direction,region=None):
 s=set()
 for t in profile['transfers'][direction]:
  if region is None:s.update(range(t['wram_offset'],t['wram_offset']+t['bytes']))
  elif t['region']==region:s.update(range(t['device_offset'],t['device_offset']+t['bytes']))
 return s

def verify(p,capture,oracle,fixture):
 c,o,f=[jread(x) for x in (capture,oracle,fixture)];sa=jread(Path(str(fixture).replace('.case0','')+'.sa1'));ix=[0,1,2,4,5,6,7]
 out=ranges(p,'outputs');ci,co=read(capture,'.input'),read(capture,'.output');oi,oo=read(oracle,'.input'),read(oracle,'.output');fi,fo=read(fixture,'.input'),read(fixture,'.output')
 checks={
  'oracle_entry_registers':c['entry']==o['entry'],
  'oracle_full_wram_input':ci==oi,
  'oracle_full_wram_output':co==oo,
  'oracle_exit_registers':c['exit']==o['exit'],
  'interface_input_bytes':all(ci[i]==fi[i] for i in ranges(p,'inputs')),
  'sa1_entry_axy_p':p['abi']['pass_registers']!='a-x-y-p' or all(c['entry'][i]==sa['entry'][i] for i in [0,1,2,5,7]),
  'sa1_entry_d_dbr':sa['entry'][4]==p['abi']['worker_d'] and sa['entry'][6]==p['abi']['worker_dbr'],
  'interface_entry_context':all(c['entry'][i]==f['entry'][i] for i in ix),
  'interface_output_bytes':all(co[i]==fo[i] for i in out),
  'interface_exit_context':all(c['exit'][i]==f['exit'][i] for i in ix),
  'sa1_exit_context':all(c['exit'][i]==sa['exit'][i] for i in ix),
  'all_three_stack_deltas':all(((v['exit'][3]-v['entry'][3])&65535)==3 for v in [o,f,sa]),
  'executed_relative_instruction_trace': [v-p['kernel']['source_pc'] for v in c['trace']]==[v-p['layout']['kernel_iram'] for v in sa['trace']],
 }
 # The caller's return stack is local scratch, not a transferred game-data result.
 # Validate the explicit 32-byte reserved scratch extent, not arbitrary RAM changes.
 stack=set(range(f['entry'][3]-31,f['entry'][3]+1));changed={i for i,(a,b) in enumerate(zip(fi,fo)) if a!=b}
 checks['no_uncontracted_wram_mutation']=not (changed-out-stack)
 diffs={}
 for region in ['iram','bwram']:
  stem=Path(str(fixture).replace('.case0','')+'.sa1.'+region);a,b=read(stem,'.input'),read(stem,'.output');mut={i for i,(x,y) in enumerate(zip(a,b)) if x!=y};allowed=ranges(p,'outputs',region)
  if region=='iram':allowed|=set(range(sa['entry'][3]-31,sa['entry'][3]+1))
  checks[f'sa1_{region}_input_bytes']=all(a[t['device_offset']+i]==ci[t['wram_offset']+i] for t in p['transfers']['inputs'] if t['region']==region for i in range(t['bytes']))
  checks[f'no_uncontracted_sa1_{region}_mutation']=not(mut-allowed);diffs[region]={'changed_bytes':len(mut),'unexpected_offsets':sorted(mut-allowed)}
 sha=lambda b:hashlib.sha256(b).hexdigest()
 return {'passed':all(checks.values()),'checks':checks,'output_bytes_checked':len(out),'output_sha256':sha(bytes(co[i] for i in sorted(out))),'capture_input_sha256':sha(ci),'capture_output_sha256':sha(co),'oracle_wram_sha256':sha(oo),'fixture_wram_sha256':sha(fo),'entry_registers':c['entry'],'exit_registers':c['exit'],'stack_scratch_window_bytes':32,'source_kernel_instructions':len(c['trace']),'cycles':{'live_scpu_kernel_master':c['cycles'],'isolated_scpu_kernel_master':o['cycles'],'sa1_kernel_clock_counter':sa['cycles'],'scpu_interface_including_transfer_wait_master':f['cycles']},'sa1_mutation_census':diffs,'uncontracted_wram_offsets':sorted(changed-out-stack)}
if __name__=='__main__':
 profile,capture,oracle,fixture=sys.argv[1:];r=verify(json.loads(Path(profile).read_text()),Path(capture),Path(oracle),Path(fixture));print(json.dumps(r,indent=2));raise SystemExit(0 if r['passed'] else 1)
