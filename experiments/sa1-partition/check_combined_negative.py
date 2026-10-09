#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
import json,sys,hashlib,subprocess
from make_combined_fixture import make,R
rom,values,meta,case=make(1,'consumers');initial=dict(case['input_bytes']);outputs=dict(case['expected_writes']);bad=next(a for a in case['return_addresses'] if outputs[a]!=initial.get(a,0xa5))
rom,values,meta,case=make(1,'consumers',omit=bad);name='job1-omit-return-negative';rp=R/'private'/(name+'.sfc');ip=R/'private'/(name+'.input');dump=R/'private'/(name+'.bin');rp.write_bytes(rom);ip.write_bytes(values);rec=R/'resources'/(name+'.json')
subprocess.run([sys.executable,str(R/'run_bounded.py'),'--record',str(rec),'--',str(R/'source/partition-probe'),str(rp),str(R/'source/manifest.bml'),str(ip),str(dump),'combined'],check=True)
obs=json.loads(rec.with_suffix('.log').read_text().splitlines()[-1]);data=dump.read_bytes();assert obs['complete'] and obs['interface_complete'];mismatch=[a for a in case['return_addresses'] if data[a]!=outputs[a]];assert mismatch==[bad]
expected=bytearray([0x96])*131072
for a,v in case['input_bytes']+case['expected_writes']:expected[a]=v
assert data[133120:]==expected
result={'schema_version':1,'negative':'omit one required consumer-visible returned byte','omitted_logical_WRAM_offset':f'{bad:04x}','completion_markers_would_pass':True,'all_SA1_logical_output_bytes_match':True,'consumer_visible_output_mismatch_detected':True,'mismatching_required_bytes':1,'invalid_for_timing_claim':True,'private_report_sha256':hashlib.sha256(rec.with_suffix('.log').read_bytes()).hexdigest(),'resources':json.loads(rec.read_text())}
(R/'evidence/combined-negative.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps({k:v for k,v in result.items() if k!='resources'}))
