#!/usr/bin/env python3
"""Independent output-integrity and prior sparse-contract cross-check."""
import hashlib,json
from pathlib import Path
R=Path(__file__).resolve().parent
P=R/'private'
def sha(b):return hashlib.sha256(b).hexdigest()
s=json.loads((R/'evidence/boundary-contract-summary.json').read_text())
c=json.loads((P/'boundary-contract.json').read_text())
assert sha((P/'boundary-contract.json').read_bytes())==s['private_contract_sha256']
assert sha((R/'extract_boundary_contract.py').read_bytes())==s['extraction_script_sha256']
for name,cp in c['checkpoints'].items():
    m=(P/cp['private_wram_file']).read_bytes()
    assert len(m)==0x20000 and sha(m)==cp['wram_sha256']
    assert all(m[a]==v for a,v in cp['stack_above_1df2_through_1dff'])
for d in c['gdma_payloads']:
    b=(P/d['private_payload_file']).read_bytes()
    m=(P/d['private_wram_at_trigger_file']).read_bytes()
    assert len(b)==d['bytes'] and sha(b)==d['payload_sha256']
    assert len(m)==0x20000 and sha(m)==d['wram_at_trigger_sha256']
    a,z=d['source_wram_offsets'];assert b==m[a:z+1]
prior=json.loads((R.parents[1]/'contracts/private/job1-combined.json').read_text())
wide=(P/'first-wide-entry-wram.bin').read_bytes()
out=(P/'after-oam-return-wram.bin').read_bytes()
assert all(wide[a]==v for a,v in prior['input_bytes'])
assert all(out[a]==v for a,v in prior['expected_writes'])
for a,b in zip(c['sections'],c['sections'][1:]):
    assert a['end_step_exclusive']==b['start_step']
    assert a['end_clock']==b['start_clock']
    assert a['exit_regs']==b['entry_regs']
report={'all_artifact_hashes_verified':True,'full_wram_checkpoints_verified':len(c['checkpoints']),'private_dma_payloads_verified':len(c['gdma_payloads']),'full_trigger_snapshots_verified':len({d['step'] for d in c['gdma_payloads']}),'earlier_combined_contract_input_bytes_match_first_wide_full_wram':len(prior['input_bytes']),'earlier_combined_contract_final_write_bytes_match_after_oam_full_wram':len(prior['expected_writes']),'all_six_sections_contiguous_in_steps_clocks_and_registers':True,'raw_values_published':False}
(R/'evidence/verification-summary.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report,indent=2))
