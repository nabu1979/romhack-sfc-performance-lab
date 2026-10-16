from pathlib import Path
import json,csv,collections,hashlib
R=Path(__file__).resolve().parent;P=R/'private/runs'
def rows(name,suffix):return list(csv.DictReader((P/f'{name}.{suffix}').open()))
c=rows('candidate5_continuous14400','frames-av.csv');chunks=[];updates=[]
for f in range(150,14401,150):
 chunks+=rows(f'candidate5_{f}','frames-av.csv')
 for r in rows(f'candidate5_{f}','updates.csv'):updates.append({**r,'frame':str(f-150+int(r['frame']))})
cu=rows('candidate5_continuous14400','updates.csv');assert len(c)==len(chunks)==14400 and len(cu)==len(updates)==4356
v=sum(a['video_hash']!=b['video_hash']for a,b in zip(c,chunks));ud={k:sum(a[k]!=b[k]for a,b in zip(cu,updates))for k in cu[0]if k!='ordinal'};assert v==0 and not any(ud.values())
state={s:(P/f'candidate5_14400.{s}').read_bytes()==(P/f'candidate5_continuous14400.{s}').read_bytes()for s in ['state','wram','ppm']};assert all(state.values())
a=rows('original_continuous9600','frames-av.csv');b=rows('control5_continuous9600','frames-av.csv');assert len(a)==len(b)==9600
av={k:sum(x[k]!=y[k]for x,y in zip(a,b))for k in ['video_hash','audio_samples','audio_hash','dma_events','dma_hash']};assert all(av[k]==0 for k in ['video_hash','audio_samples','audio_hash','dma_events'])
a=rows('original_continuous9600','updates.csv');b=rows('control5_continuous9600','updates.csv');assert len(a)==len(b)==3344
control_updates={k:sum(x[k]!=y[k]for x,y in zip(a,b))for k in ['frame','objects_bank_normalized','oam','slot','mode','camx','camy']};assert not any(control_updates.values())
origchunks=[]
for f in range(600,9601,600):
 for r in rows(f'original_attract{f}','updates.csv'):origchunks.append({**r,'frame':str(f-600+int(r['frame']))})
assert all(all(x[k]==y[k]for k in ['frame','objects','objects_bank_normalized','oam','slot','mode','camx','camy'])for x,y in zip(a,origchunks))
runs={}
for name in ['candidate5_continuous14400','original_continuous9600','control5_continuous9600']:
 j=json.loads((R/'resources'/f'{name}.json').read_text());assert j['returncode']==0 and not j['timed_out'];runs[name]={'wall_seconds':j['wall_seconds'],'probe_sha256':j['executable_sha256'],'limits':j['limits']}
out={'candidate_frames':14400,'candidate_vs_chunked_video_differences':v,'candidate_vs_chunked_update_differences':ud,'candidate_vs_chunked_final_byte_equality':state,'original_vs_chunked_updates_equal':True,'continuous_original_control_frames':9600,'continuous_original_control_av_differences':av,'continuous_original_control_update_differences':control_updates,'dma_note':'Cumulative hash remains different after the known masked six-value transition; this is not a count of erroneous transfers. Video/audio and transfer event counts match.','runs':runs,'runner_sha256':hashlib.sha256((R/'run_continuous_bounded.py').read_bytes()).hexdigest()}
(R/'report/continuous-validation.json').write_text(json.dumps(out,indent=2)+'\n')
j=json.loads((R/'report/final-fastrom-validation.json').read_text());j['continuous_confirmation']=out;(R/'report/final-fastrom-validation.json').write_text(json.dumps(j,indent=2)+'\n');print(json.dumps(out,indent=2))
