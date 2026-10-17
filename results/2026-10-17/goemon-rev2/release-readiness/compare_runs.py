import os
import csv,json,sys
from pathlib import Path
r=Path(__file__).resolve().parent/'experiments/goemon-rev2/recovery/private/runs'
a,b=sys.argv[1:3];x=list(csv.DictReader((r/(a+'.av.csv')).open()));y=list(csv.DictReader((r/(b+'.av.csv')).open()));assert len(x)==len(y)
keys=['video','audio_samples','audio_hash','dma_events','dma_hash','frame_counter','mode','state','normal_nmi','busy_nmi','aux_dispatch','pause','pause_phase','state_dispatch','play_dispatch','scene_kind']
out={'a':a,'b':b,'frames':len(x),'differences':{k:{'frames':sum(u[k]!=v[k] for u,v in zip(x,y)),'first':next((i for i,(u,v) in enumerate(zip(x,y)) if u[k]!=v[k]),None)} for k in keys},'last_a':x[-1],'last_b':y[-1]}
print(json.dumps(out,indent=2))
