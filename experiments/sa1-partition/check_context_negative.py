#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
import json,hashlib,sys,subprocess
from make_combined_fixture import make,R
rom,values,meta,case=make(1,'consumers',context=True);needle=bytes([0xad,0x20,0x32,0x8d,0,0x43]);code=rom[0x90000:0xa0000];assert code.count(needle)==1;off=0x90000+code.index(needle);rom[off:off+3]=bytes([0xa9,0,0xea])
name='wrong-dma-restore-negative';rp=R/'private'/(name+'.sfc');ip=R/'private'/(name+'.input');dump=R/'private'/(name+'.bin');rec=R/'resources'/(name+'.json');rp.write_bytes(rom);ip.write_bytes(values)
subprocess.run([sys.executable,str(R/'run_bounded.py'),'--record',str(rec),'--',str(R/'source/partition-probe'),str(rp),str(R/'source/manifest.bml'),str(ip),str(dump),'combined'],check=True)
obs=json.loads(rec.with_suffix('.log').read_text().splitlines()[-1]);data=dump.read_bytes();out=dict(case['expected_writes']);assert obs['complete'] and obs['interface_complete'];assert all(data[a]==out[a] for a in case['return_addresses']);assert obs['dma_entry']==[255]*7 and obs['dma_exit']==[0]+[255]*6
result={'schema_version':1,'negative':'wrong DMA channel0 control restore','completion_and_consumer_outputs_would_pass':True,'DMA_context_mismatch_detected':True,'mismatched_DMA_registers':1,'invalid_for_timing_claim':True,'private_report_sha256':hashlib.sha256(rec.with_suffix('.log').read_bytes()).hexdigest(),'resources':json.loads(rec.read_text())}
(R/'evidence/context-negative.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps({k:v for k,v in result.items() if k!='resources'}))
