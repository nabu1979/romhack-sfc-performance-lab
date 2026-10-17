#!/usr/bin/env python3
import csv,json,hashlib
from pathlib import Path
R=Path(__file__).resolve().parent;P=R/'private/runs'
def av(n):return list(csv.DictReader((P/(n+'.av.csv')).open()))
def summarize(n):
 a=av(n);nmi=[list(map(int,l.split())) for l in (P/(n+'.nmi.tsv')).read_text().splitlines()];branches=[list(map(int,l.split())) for l in (P/(n+'.branches.tsv')).read_text().splitlines()]
 return {'frames':len(a),'normal_nmi':int(a[-1]['normal_nmi']),'busy_nmi':int(a[-1]['busy_nmi']),'play_dispatch':int(a[-1]['play_dispatch']),'all_gameplay':all(x['state']=='10' and x['mode']=='6' and x['pause']=='0' for x in a),'max_nmi_clocks':max((x[2] for x in nmi),default=None),'cross_frame_nmis':[{'start':x[0],'end':x[1],'clocks':x[2]} for x in nmi if x[0]!=x[1]],'busy_branches':[{'frame':x[0],'flag_003c':x[2],'mode':x[3],'stage_state':x[5],'pause':x[6],'scene_kind':x[8],'flag_1e2a':x[9]} for x in branches if x[1]==0x80f3]}
keys=['video','audio_samples','audio_hash','dma_events','dma_hash','frame_counter','mode','state','pause']
def compare(a,b,keys=keys):
 a,b=av(a),av(b);return {k:{'different_frames':sum(x[k]!=y[k] for x,y in zip(a,b)),'first_difference':next((i for i,(x,y) in enumerate(zip(a,b)) if x[k]!=y[k]),None)} for k in keys}
result={'schema':1,'units':'SNES master clocks, nominal 100% CPU, 1 output frame per core.run','runs':{n:summarize(n) for n in ['valley-step2','valley-step2-fast','valley-lefttower','valley-lefttower-control','valley-lefttower-fast','valley-lowcatch','valley-lowcatch-fast','valley-heavy-300','valley-heavy-300-fast']},'comparisons':{'source_vs_same_layout_slow':compare('valley-lefttower','valley-lefttower-control'),'source_vs_fast_65':compare('valley-lefttower','valley-lefttower-fast'),'source_observer_on_off':compare('valley-lefttower','valley-lefttower-unobserved',[k for k in keys if not k.startswith('dma')]),'fast_observer_on_off':compare('valley-lefttower-fast','valley-lefttower-fast-unobserved',[k for k in keys if not k.startswith('dma')])}}
a,b=av('valley-lefttower'),av('valley-lefttower-fast');result['one_update_ahead_video_check']={'fast_frames':[43,63],'original_frame_offset':1,'exact_matches':sum(b[i]['video']==a[i+1]['video'] for i in range(43,64)),'frames':21,'caution':'A one-frame timing gain changes input sampling phase; this is not a proof of all gameplay state equivalence.'}
result['initial_state_sha256']={n:hashlib.sha256((P/(n+'.state')).read_bytes()).hexdigest() for n in ['valley-step1up','valley-gap2','valley-landing']}
(R/'stage6-comparison.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result['runs']['valley-heavy-300-fast']))
