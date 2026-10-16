from pathlib import Path
import csv,json,statistics,collections,hashlib
R=Path(__file__).resolve().parent;P=R/'private/runs';g=[];kernels=collections.defaultdict(list);irq=nmi=0
for f in range(150,9601,150):
 for row in csv.DictReader((P/f'sa1v3_{f}.updates.csv').open()):
  row={**row,'global_frame':f-150+int(row['frame'])}
  if not g or row['global_frame']-g[-1][-1]['global_frame']>60:g.append([])
  g[-1].append(row)
 for row in csv.DictReader((P/f'sa1v3_{f}.kernels.csv').open()):kernels[row['kernel']].append(int(row['clocks_before_return']))
 j=json.loads((P/f'sa1v3_{f}.chou-bridge.json').read_text());irq+=j['irq_inside'];nmi+=j['nmi_inside'];assert not j['active_final']
 res=json.loads((R/'resources'/f'sa1v3_{f}.json').read_text());assert res['returncode']==0 and not res['timed_out']
o=json.loads((R/'private/original-demo-events.json').read_text());groups=[]
for i,a in enumerate(g):
 assert len(a)==len(o[i]);groups.append({'first':a[0]['global_frame'],'last':a[-1]['global_frame'],'updates':len(a),'non_update_frames':a[-1]['global_frame']-a[0]['global_frame']+1-len(a),'normalized_object_differences':sum(x['objects_bank_normalized']!=y['obj']for x,y in zip(a,o[i])),'oam_differences':sum(x['oam']!=y['oam']for x,y in zip(a,o[i]))})
b=(P/'sa1v3_9600.final.iram').read_bytes();out={'scope':'Experimental live SA-1 v3, strict-serialized 150-frame chunks, not distributed','rom_sha256':hashlib.sha256((R/'private/sa1-oam-live-v3.sfc').read_bytes()).hexdigest(),'frames':9600,'groups':groups,'accepted_jobs':int.from_bytes(b[0x258:0x25a],'little'),'fallback_jobs':int.from_bytes(b[0x25a:0x25c],'little'),'ever_enabled_hdma_mask':b[0x21b],'irq_during_bridge':irq,'nmi_during_bridge':nmi,'kernel_clock_summary':{k:{'count':len(v),'mean':statistics.mean(v),'max':max(v)}for k,v in kernels.items()},'decision':'Do not distribute: no offload in measured heavy demo, plus transfer overhead in light scenes; use bounded FastROM v5'}
(R/'report/sa1-live-summary.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2))
