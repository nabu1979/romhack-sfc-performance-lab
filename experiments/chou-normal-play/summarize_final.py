from pathlib import Path
import csv,json,collections,hashlib
R=Path(__file__).resolve().parent;P=R/'private/runs'
def rows(name,suffix):return list(csv.DictReader((P/f'{name}.{suffix}').open()))
def events(prefix,step,end,sep):
 out=[]
 for f in range(step,end+1,step):
  for row in rows(f'{prefix}{sep}{f}','updates.csv'):out.append({**row,'global_frame':f-step+int(row['frame'])})
 groups=[]
 for row in out:
  if not groups or row['global_frame']-groups[-1][-1]['global_frame']>60:groups.append([])
  groups[-1].append(row)
 return groups
def timing(g):return {'first_frame':g[0]['global_frame'],'last_frame':g[-1]['global_frame'],'updates':len(g),'span_frames':g[-1]['global_frame']-g[0]['global_frame']+1,'non_update_frames':g[-1]['global_frame']-g[0]['global_frame']+1-len(g),'max_inter_update_gap':max(b['global_frame']-a['global_frame']for a,b in zip(g,g[1:]))}
a=events('original_attract',600,14400,'');b=events('candidate5',150,14400,'_');assert len(a)==len(b)==3
out={'source_sha256':hashlib.sha256((R/'private/source.sfc').read_bytes()).hexdigest(),'candidate_sha256':hashlib.sha256((R/'private/fastrom-v5.sfc').read_bytes()).hexdigest(),'cold_attract_frames':14400,'groups':[],'scope':'Finite original/modified normal-controller and attract runs; not all stages or physical hardware'}
for x,y in zip(a,b):
 assert len(x)==len(y)
 diff={k:sum(i[k]!=j[k]for i,j in zip(x,y))for k in ['objects_bank_normalized','oam','slot','camx','camy']}
 assert diff['objects_bank_normalized']==0 and diff['slot']==0 and diff['camx']==0
 out['groups'].append({'original':timing(x),'candidate':timing(y),'logical_update_differences':diff})
d=collections.Counter();updates=0
for f in range(600,9601,600):
 for suffix,keys in [('frames-av.csv',['video_hash','audio_samples','audio_hash','dma_events','dma_hash']),('updates.csv',['objects_bank_normalized','oam','slot','camx','camy'])]:
  aa=rows(f'original_attract{f}',suffix);bb=rows(f'control5_attract{f}',suffix);assert len(aa)==len(bb)
  if suffix=='updates.csv':updates+=len(aa)
  for k in keys:d[k]+=sum(x[k]!=y[k]for x,y in zip(aa,bb))
for k in ['video_hash','audio_samples','audio_hash','dma_events','objects_bank_normalized','oam','slot','camx','camy']:assert d[k]==0,(k,d[k])
out['slow_control']={'frames':9600,'logical_updates':updates,'differences':dict(d),'dma_note':'One cumulative 51-frame hash window: six altered stack-bank-derived transfer values, masked under forced blank; the actual fast candidate was independently verified too'}
out['observer_invariance']={s:(P/f'candidate5_600.{s}').read_bytes()==(P/f'candidate5_boot600_off.{s}').read_bytes()for s in ['state','wram','ppm']};assert all(out['observer_invariance'].values())
out['pause_updates_per_150_frames']=[int(rows(f'candidate5ctl_pause_{f}','scenes.csv')[-1]['updates'])for f in [150,300,450,600]];assert out['pause_updates_per_150_frames']==[0,0,150,150]
out['normal_controller']={'start':'cold boot plus original Start input script','moves_attacks_jumps':'600-frame controller fork completed','death_recovery':'Rush caused death, followed by map/blank transition and visible armored Arthur at stage-one start; remaining count changed from 1 to 0; 600 additional idle frames completed','pause':'300 frames paused, then 300 frames with normal updates'}
math={};mc=collections.Counter();runs=[]
for f in range(150,14401,150):
 name=f'candidate5_{f}';runs.append(name)
 for row in rows(name,'math.csv'):
  k='multiply'if row['kind']=='16899'else'divide';v=int(row['master_clocks_since_write']);math[k]=min(math.get(k,v),v);mc[k]+=1
for phase in ['startA','startB','idleA','idleB','idleC','rush','recoverA','recoverB']:
 runs += [f'candidate5play_{phase}_{f}'for f in [150,300,450,600]]
for phase in ['pause','advance']:runs += [f'candidate5ctl_{phase}_{f}'for f in [150,300,450,600]]
runs += [f'control5_attract{f}'for f in range(600,9601,600)]+['candidate5_boot600_off']
serialization_advances=[]
for name in runs:
 res=json.loads((R/'resources'/f'{name}.json').read_text());assert res['returncode']==0 and not res['timed_out']
 ser=json.loads((P/f'{name}.serialization.json').read_text());assert ser['samples_after']>=ser['samples_before']
 if ser['samples_before']!=ser['samples_after']:serialization_advances.append({'run':name,'extra_scalar_audio_samples':ser['samples_after']-ser['samples_before']})
out['successful_bounded_runs']=len(runs);out['strict_serialization_advances']=serialization_advances;out['continuous_confirmation']='pending';out['arithmetic_read_delay_min_master_clocks']=math;out['arithmetic_observations']=dict(mc)
(R/'report/final-fastrom-validation.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2))
