#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Replay a captured live input through unchanged original S-CPU OAM code.

Only private files contain input/output values. Public result has assertions,
hashes and timings. This is a same-input computational/ABI spot check, not
whole-game timing or visual equivalence.
"""
import hashlib,json,os,struct,subprocess,sys
from pathlib import Path
sys.dont_write_bytecode=True
R=Path(__file__).resolve().parents[1];P=Path(os.environ.get('SFC_PARTITION_WORK',R.parent/'sfc-sa1-partition-20261009'))
sys.path.insert(0,str(P));from make_partition_fixture import generate
stem=Path(sys.argv[1]);tag=sys.argv[2]
meta=json.loads(Path(str(stem)+'.json').read_text());data=Path(str(stem)+'.input').read_bytes();expected=Path(str(stem)+'.output').read_bytes()
assert len(data)==5664 and len(expected)==578
names=['a','x','y','s','d','p','dbr','e'];regs=dict(zip(names,meta['entry']));regs.update(pc=0x8ef1,pbr=0)
assert regs['d']==0 and regs['dbr']==1 and not regs['e']
addresses=list(range(0x1400))+list(range(0x3c00,0x3e20))
case={'entry':regs,'original_path':[0x8ef1],'cartridge_or_unmapped_data_events':[],'input_bytes':list(zip(addresses,data))}
rom,inputs,_=generate(case,'scpu');out=R/'private'/f'oracle-{tag}'
Path(str(out)+'.sfc').write_bytes(rom);Path(str(out)+'.input').write_bytes(inputs)
cmd=[str(P/'source/partition-probe'),str(out)+'.sfc',str(P/'source/manifest.bml'),str(out)+'.input',str(out)+'.ram','scpu']
record=R/'resources'/f'oracle-{tag}.json';subprocess.run([sys.executable,str(R/'tools/run_bounded.py'),'--record',str(record),'--',*cmd],check=True)
lines=record.with_suffix('.log').read_text().splitlines();result=json.loads(next(x for x in reversed(lines) if x.startswith('{')))
ram=Path(str(out)+'.ram').read_bytes();actual=ram[:32]+ram[0xfc:0xfe]+ram[0x3c00:0x3e20]
# The isolated original runs with a private test stack; all other ABI fields match.
a,x,y,s,d,p,db,e=meta['exit'];oracle=result['exit'];want=[a,x,y,p,d,db,None,e]
reg_matches=all(w is None or w==got for w,got in zip(want,oracle))
summary={'source_live_case':stem.name,'live_case_index':meta['index'],'input_sha256':hashlib.sha256(data).hexdigest(),'original_output_sha256':hashlib.sha256(actual).hexdigest(),'converted_output_sha256':hashlib.sha256(expected).hexdigest(),'output_bytes':len(expected),'all_output_bytes_equal':actual==expected,'A_X_Y_P_D_DBR_E_equal':reg_matches,'stack_scope':'isolated original uses independent test stack; caller return and live stack checked separately','original_scpu_oam_mc':result['partition_mc'],'live_sa1_interface_mc':meta['cycles'],'same_input_compute_check':True,'not_whole_game_or_same_clock_deadline_claim':True,'pass':actual==expected and reg_matches and result['complete']}
(R/'evidence'/f'oracle-{tag}.json').write_text(json.dumps(summary,indent=2)+'\n');print(json.dumps(summary));assert summary['pass']

