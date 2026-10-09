#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Validate this checkpoint's published bytes and explicit measured-scope claims."""
import hashlib,json,sys
from pathlib import Path
root=Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).resolve().parents[2]
base=root/'results/2026-10-09/sa1-partition'
def read(name):return json.loads((base/name).read_text())
m=read('manifest.json')
for row in m['files']:
 raw=(root/row['path']).read_bytes();assert len(raw)==row['bytes'] and hashlib.sha256(raw).hexdigest()==row['sha256'],row['path']
b=read('boundary/evidence/final-verified.json');assert b['pass'] and b['A_off_A_equal'];t=b['timings'];assert t['interface_mc']==t['interface_end']-t['interface_begin']==298276
assert t['busy_clear_to_handler_mc']==t['accepted_nmi_handler']-t['busy_clear']==3300 and t['DMA_bytes']==1112
assert len({r['full_state_sha256'] for r in b['runs']})==len({r['full_memory_sha256'] for r in b['runs']})==1
r=read('resident-chain/two-jobs-resident-relocated.json');assert r['A_off_A_pass'] and r['no_reset_or_snapshot_restore_between_invocations'] and r['ownership_check']['reserved_code_ownership_pass']
assert [x['runtime_input_bytes'] for x in r['rows']]==[1506,8] and [x['returned_consumer_bytes'] for x in r['rows']]==[633,634]
assert r['job2_input_sources']['retained_inputs_not_exported_to_CPU_after_job1']==318
for row in read('refresh-calibration.json'):assert row['difference_after_refresh']==0 and row['bsnes_mc']-row['original_mc']==row['measured_refresh_mc']
s=read('saved-isolated-revalidation.json');assert s['all_pass'] and s['run_count']==29
for p in root.rglob('*.py'):
 if str(p.relative_to(root)) in {x['path'] for x in m['files']}:compile(p.read_text(),str(p),'exec')
print(json.dumps({'manifest_files':len(m['files']),'hashes_and_sizes_pass':True,'published_evidence_consistency_pass':True,'python_syntax_pass':True,'private_replay_performed':False}))
