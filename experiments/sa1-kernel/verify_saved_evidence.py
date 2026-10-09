#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Validate saved private dumps after checker hardening; no emulator reruns."""
import os,json,hashlib
from pathlib import Path
from make_kernel_fixture import validate_window
R=Path(os.environ.get('SFC_KERNEL_WORK',Path(__file__).resolve().parent));L=Path(os.environ.get('SFC_RESIDENT_WORK',R.parent/'sfc-live-contract-20261009'))
cases=json.loads((R/'private/kernel-cases.json').read_text());source=(L/'private/gradius3-jp.sfc').read_bytes()
assert hashlib.sha256(source).hexdigest()=='47ddf3204dc99421f6029eaaed4eaa1a6660b5ddf2f07a5c2cd5879c70ca9043'
for c in cases:validate_window(c,source)
files=['smoke-smoke1.json','paths-paths1.json','all-all1.json','scpu-scpu1.json','revalidate-passive2.json','body-body1.json','bwdp-bwdp1.json']
checks=[]
for name in files:
 rows=json.loads((R/'evidence'/name).read_text());count=0
 for row in rows:
  if row['place']=='scpu':continue
  for run in row['runs']:
   argv=run['resources']['argv'];rom=Path(argv[1]).read_bytes();data=Path(argv[4]).read_bytes();expected=bytearray([0xa5])*131072;expected[0x8000:0x8100]=rom[0x400:0x500];expected[0x1fd:0x200]=bytes([0x24,0,0])
   assert data[:131072]==expected,(name,row['case_index'],run['variant'])
   assert hashlib.sha256(data).hexdigest()==run['memory_sha256']
   count+=1
 checks.append({'evidence':name,'source_evidence_sha256':hashlib.sha256((R/'evidence'/name).read_bytes()).hexdigest(),'additional_full_SCPU_WRAM_guards_passed':count})
old=json.loads((R/'evidence/paths-paths1.json').read_text());new=json.loads((R/'evidence/revalidate-passive2.json').read_text());old={r['case_index']:r for r in old if r['place']=='iram'}
for r in new:
 x=old[r['case_index']];assert x['sa1_kernel_with_wrapper_mc']==r['sa1_kernel_with_wrapper_mc'];assert x['runs'][0]['full_state_sha256']==r['runs'][0]['full_state_sha256']
result={'schema_version':1,'static_window_preconditions_checked_cases':len(cases),'saved_dump_checks':checks,'CPU_hook_addition_revalidation_paths':len(new),'CPU_hook_addition_same_timing_and_full_state':True,'emulator_rerun':False,'guard_scope':'Final memory values; no claim to detect all transient writes or out-of-contract reads.'}
(R/'evidence/saved-evidence-revalidation.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))
