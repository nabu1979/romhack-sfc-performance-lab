#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Validate the finite census, redaction contract, and generator metadata."""
import collections, hashlib, json
from pathlib import Path
root=Path(__file__).resolve().parent
path=root/'address-mode-census.json';d=json.loads(path.read_text())
checks={}
def check(name,value):
    assert value,name
    checks[name]=True
check('exact_complete_jobs',d['selected']['jobs']==[1,2])
expected={'job1:wide':13995,'job1:oam':7996,'job2:wide':9468,'job2:oam':7926}
check('partition_instruction_counts',{k:v['instructions'] for k,v in d['selected']['partitions'].items()}==expected)
check('instruction_count_sum',sum(expected.values())==d['selected']['instructions']==39385)
check('mode_count_sum',sum(v['instructions'] for v in d['mode_census'].values())==39385)
check('static_site_count',len(d['static_sites'])==d['selected']['static_instruction_sites']==1736)
check('byte_event_count',d['selected']['data_byte_events']==39686 and d['selected']['stack_byte_events']==3990 and d['validation']['selected_byte_events_accounted']==43676)
check('exclusions',d['selected']['excluded']=={'interrupt_steps_in_complete_windows':64,'partial_candidate_window_steps':13091})
check('native_D_zero',d['state_profile']['D_zero_steps']==d['state_profile']['native_mode_steps']==39385)
check('direct_window_fit',d['direct_window']['direct_instructions']==13570 and d['direct_window']['direct_instructions_outside_original_low8KiB']==0 and d['direct_window']['direct_data_byte_events_outside_original_low8KiB']==0)
check('indirect_pointer_window_fit',d['direct_window']['indirect_pointer_read_bytes']==600 and d['direct_window']['indirect_pointer_read_bytes_outside_translated_window']==0)
check('no_static_target_domain_mixing',not d['static_mixing']['mixed_static_pc_sites'])
check('literal_group_mixing_preserved',len(d['static_mixing']['mixed_mode_operand_groups'])==3)
check('DBR_bank_states',d['observed_DBR_bank_step_counts']=={'$01':21030,'$7e':18355})
check('PLB_transition_counts',{k:v['instructions'] for k,v in d['PLB_transitions_including_unchanged'].items()}=={'$01->$01':2,'$01->$7e':20,'$7e->$01':20})
a=d['selective_operand_alternative'];p=d['generator_site_metadata']['sites']
check('no_selective_static_delta_conflicts','cannot_use_single_tested_operand_delta' not in a['treatments'])
check('all_high_WRAM_in_full_bank',a['counts']['WRAM_instructions_with_byte_above_low8KiB']==a['counts']['WRAM_instructions_full_WRAM_DBR']==1732 and a['counts']['WRAM_instructions_system_DBR_with_byte_above_low8KiB']==0)
check('selective_patch_group_counts',collections.Counter(x['treatment'] for x in p)=={'absolute_low_WRAM':51,'long_WRAM':16,'bank0_JMP_pointer':13,'DBR_bank_load':3})
check('unique_patch_pcs',len({x['pc'] for x in p})==len(p)==83)
check('patch_metadata_moduli',all(x['arithmetic_modulus_bits']==8*x['operand_width_bytes'] and x['observed_jobs'] and x['observed_DBR_banks'] for x in p))
changed=[offset for x in p for offset in x['changed_ROM_file_offsets']]
check('no_patch_collisions',len(changed)==len(set(changed))==d['generator_site_metadata']['unique_ROM_bytes_that_would_change']==83)
check('long_carry_sites_preserved',set(d['long_WRAM_rewrite_classes']['full_WRAM_target_via_indexed_bank_carry']['pc_sites'])=={'008ee8','008eec','028247'})
check('long_carry_arithmetic_delta',all(x['operand_delta']==-0x3e0000 for x in p if x['pc'] in {'008ee8','008eec','028247'}))
check('A_liveness_all_bank_installs',d['bank_load_A_liveness']['executions']==20 and d['bank_load_A_liveness']['all_observed_overwritten_before_other_A_use'])
check('no_patch_data_overlap',all(v['byte_read_events']==0 for k,v in d['data_reads_overlapping_proposed_code_changes'].items() if k!='readers'))
check('no_stack_data_alias',d['stack']['original_stack_addresses_also_used_as_data']==0)
check('no_full_IRAM_fit_claim',d['selected']['unique_observed_instruction_byte_addresses']==3685 and sum(v['observed_instruction_bytes'] for v in d['observed_code_banks'].values())==3685)
# The artifact may identify addressing banks and static code addresses, but may
# not contain the private snapshots or instruction/loaded byte values.
def scan(o):
    if isinstance(o,dict):
        for k,v in o.items():
            assert k not in {'regs','registers','opcode','value','raw_bytes','source_bytes','operand','a','x','y','s','p','dbr','pbr'},('private field',k)
            scan(v)
    elif isinstance(o,list):
        for v in o:scan(v)
scan(d);checks['private_trace_and_ROM_fields_absent']=True
result={'schema_version':1,'all_checks_pass':True,'checks':checks,'artifact_sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'analyzer_sha256':hashlib.sha256((root/'analyze_address_modes.py').read_bytes()).hexdigest(),'scope':'Finite observed jobs 1 and 2 only. No emulator run, patch application, or whole-partition timing estimate.'}
(root/'validation.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result,indent=2))
