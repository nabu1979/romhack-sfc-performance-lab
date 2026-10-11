#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
import json,sys,subprocess,os
from pathlib import Path
from build_publication_probe import build
from check_publication import verify
from workspace import ROOT,WORK,ROM_DIR,IPL,PROBE
R=WORK;pfile=ROOT/'profiles/chou-makaimura-jp-oam-init-publication.json';p=json.loads(pfile.read_text());source=(ROM_DIR/'chou-makaimura-jp.sfc').read_bytes();results=[]
for name,copy_delay,omit in [('copy_preemption',65535,False),('negative_late_invalidation',0,True)]:
 rom,info=build(source,p,delay=65535,copy_delay=copy_delay,omit_invalidation=omit);file=R/f'private/chou-{name}.sfc';file.write_bytes(rom);(R/f'private/chou-{name}.build.json').write_text(json.dumps(info,indent=2)+'\n');out=R/f'private/chou-{name}-600';env={**os.environ,'SFC_PUBLICATION_CONFIG':str(ROOT/'source/chou-publication-watch.txt')};cmd=[sys.executable,str(ROOT/'tools/run_bounded.py'),'--record',str(R/f'resources/chou-{name}-600.json'),'--',str(PROBE),str(file),str(ROOT/'source/sa1-2m.bml'),str(IPL),'600',str(out),str(ROOT/'source/capture-chou-inputs.txt'),'capture',f"{info['entry_pc']:x}",f"{info['return_pc']:x}",'0','-'];subprocess.run(cmd,env=env,check=True,stdout=subprocess.DEVNULL);r=verify(pfile,Path(str(out)+'.publication.tsv'));assert r['passed']==(not omit);r['expected_to_pass']=not omit;r['expected_result_observed']=True;r['test_parameters']=info;(R/f'evidence/chou-{name}.json').write_text(json.dumps(r,indent=2)+'\n');results.append({'case':name,'actual_pass':r['passed'],'expected_result_observed':True,'jobs_seen':r['jobs_seen'],'preempted_complete_jobs':r['preempted_complete_jobs']})
print(json.dumps(results))
