#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
import hashlib,json,subprocess,sys
from pathlib import Path
R=Path(__file__).resolve().parent.parent;OUT=R/'runs';rows=[]
for name in ['dma-576-rom-wram','sa1-576-rom-rom','sa1-576-iram-iram','sa1dma-576-iram-bwram','sa1-0-rom-wram']:
 kind='sa1-iram' if '-iram-' in name and name.startswith('sa1') else ('sa1-rom' if name.startswith('sa1') else 'dma')
 variants=[]
 for variant in ['on1','off','on2']:
  base=OUT/(name+('-'+sys.argv[1] if len(sys.argv)>1 else '')+'-seeded-'+variant);dump=base.with_suffix('.bin');record=base.with_suffix('.resources.json');cmd=[str(R/'build/sa1-probe'),str(OUT/(name+'.sfc')),str(R/'research/manifest.bml'),str(dump),kind]
  if variant=='off':cmd.append('observer-off')
  rc=subprocess.call([sys.executable,str(R/'research/run_bounded.py'),'--record',str(record),'--']+cmd);assert rc==0
  obs=json.loads(record.with_suffix('.log').read_text().strip().splitlines()[-1]);variants.append({'variant':variant,'observation':obs,'memory_sha256':hashlib.sha256(dump.read_bytes()).hexdigest(),'state_sha256':hashlib.sha256(Path(str(dump)+'.state').read_bytes()).hexdigest(),'resources':json.loads(record.read_text())})
 assert variants[0]['observation']==variants[2]['observation']
 assert variants[0]['observation']['events']==variants[1]['observation']['events']
 assert len({v['memory_sha256'] for v in variants})==1
 assert len({v['state_sha256'] for v in variants})==1
 assert variants[1]['observation']['sa1_start']==variants[1]['observation']['sa1_end']==0
 rows.append({'name':name,'passed':True,'variants':variants});(OUT/'repeat-observer.json').write_text(json.dumps(rows,indent=2)+'\n')
print('All five A/off/A timing, memory, full serialized-state comparisons passed')
