#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
import hashlib,json,collections
from pathlib import Path
R=Path(__file__).resolve().parent;L=R.parent.parent/'sfc-live-contract-20261009/private'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def canon(a):
 b=a>>16;o=a&65535
 if b in [126,127]:return a-0x7e0000
 if b&127<64 and o<8192:return o
 return None
manifest=json.loads((R/'evidence/case-manifest.json').read_text());cases=json.loads((R/'private/partition-cases.json').read_text())
assert len(cases)==4 and [c['index'] for c in cases]==list(range(4))
reports=[]
for source in manifest['sources']:
 assert sha(L/source['source_filename'])==source['sha256']
 doc=json.loads((L/source['source_filename']).read_text());t=doc['candidate_timing_experiment'];live=t['candidate_access_observation']['private_live_contract'];ss=live['steps'];ee=live['events']
 for c in cases:
  if c['partition']!=source['partition']:continue
  assert c==json.loads((R/'private'/f'{c["name"]}.json').read_text())
  m=next(z for z in manifest['cases'] if z['case_id']==c['case_id']);assert sha(R/'private'/f'{c["name"]}.json')==m['private_contract_sha256']
  steps=[(i,s) for i,s in enumerate(ss) if s['owner']==1 and s['call_index']==c['job']]
  assert c['entry']==steps[0][1]['regs'] and c['expected']==ss[steps[-1][0]+1]['regs']
  assert c['original_path']==[(s['regs']['pbr']<<16)|s['regs']['pc'] for i,s in steps]
  assert c['original_cpu_mc']==sum(s['end_clock']-s['clock']-s['dma_cycles'] for i,s in steps)
  ids={i for i,s in steps};inputs={};outs={}
  for e in ee:
   if e['step'] not in ids or e['kind']!=0:continue
   a=canon(e['addr'])
   if a is None:continue
   if e['write']:outs[a]=e['value']
   elif a not in outs:
    assert a not in inputs or inputs[a]==e['value'];inputs[a]=e['value']
   else:assert outs[a]==e['value']
  assert c['input_bytes']==[list(x) for x in sorted(inputs.items())] and c['expected_writes']==[list(x) for x in sorted(outs.items())]
  assert c['stack_input_is_only_three_caller_return_bytes'] and c['caller_return_bytes_decode_correctly'] and not c['data_stack_alias_offsets']
  assert all(i['all_registers_preserved'] and not i['candidate_data_intersections'] for i in c['interrupts'])
  assert not c['interrupt_write_consumption'] and not c['read_before_local_write_versions'] and not c['post_local_write_read_drift']
  assert len(c['math_transactions'])==(10 if c['partition']=='wide' else 0)
  assert all(v['same_instruction'] and v['native_mx16_dbr1'] and len(v['next_product_reads'])==2 for v in c['math_transactions'])
  ext=c['external_data_events'];sys=[e for e in ext if e['space']=='system_mmio_or_unmapped']
  assert {e['addr']&65535 for e in sys if e['write']}<=set([0x4202,0x4203])
  assert {e['addr']&65535 for e in sys if not e['write']}<=set([0x4216,0x4217])
  assert not any(e['write'] for e in c['cartridge_or_unmapped_data_events'])
  reports.append({'case_id':c['case_id'],'independent_trace_reconstruction_pass':True,'native_boundaries_pass':True,'private_hash_pass':True,'stack_and_interrupt_proofs_pass':True,'math_transaction_counts_pass':True})
for s in manifest['combined_cases']:
 c=json.loads((R/'private'/f'{s["case_id"]}.json').read_text());assert sha(R/'private'/f'{s["case_id"]}.json')==s['private_contract_sha256'];assert not c['forwarding_value_mismatch_offsets'] and not c['read_before_local_write_versions'] and not c['post_local_write_read_drift']
assert not manifest['rom_bytes_published'] and not manifest['data_values_published']
out={'schema_version':1,'all_checks_pass':True,'isolated_case_count':len(cases),'combined_case_count':len(manifest['combined_cases']),'checks':reports,'checked_script_sha256':sha(R/'extract_contracts.py'),'completion_equivalence_proven':False}
(R/'evidence/validation.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2))
