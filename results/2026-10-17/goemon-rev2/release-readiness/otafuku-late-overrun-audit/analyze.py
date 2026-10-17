import argparse,json,csv,hashlib
from pathlib import Path
def analyze(root):
 p=Path(root)/'experiments/goemon-rev2/recovery/private/runs';sha=lambda b:hashlib.sha256(b).hexdigest()
 def get(n,e):return (p/f'stage9-otafukudefeat-{n}.{e}').read_bytes()
 a,b=get('source','lowram'),get('fast','lowram');av={n:list(csv.DictReader(get(n,'av.csv').decode().splitlines())) for n in ['source','fast']};regions={}
 for lo,hi,ex in [(0,0x1e00,[0x94,0x95]),(0x100,0x320,[]),(0x320,0x1c00,[])]:
  fs=[f for f in range(900) if any(a[f*8192+i]!=b[f*8192+i] for i in range(lo,hi) if i not in ex)];regions[f'{lo:#x}:{hi:#x}']={'excluded':[hex(i) for i in ex],'first':fs[0] if fs else None,'different_frames_before105':[f for f in fs if f<105]}
 nm={};ops={};rawcounts={}
 for n in av:
  ns=[list(map(int,l.split())) for l in get(n,'nmi.tsv').decode().splitlines()];nm[n]=[dict(zip(['start_frame','end_frame','clocks','mode','state','pause'],r)) for r in ns if r[0] in [104,105]]
  rs=[list(map(int,l.split())) for l in get(n,'ppu.tsv').decode().splitlines()];rawcounts[n]=len(rs);o=[];i=0
  while i<len(rs):
   f,c,y,x,ad,v=rs[i];ad&=65535
   if ad==0x2142 and i+1<len(rs) and rs[i+1][4]&65535==0x2143:item=(ad,v,rs[i+1][5]);i+=2
   else:item=(ad,v);i+=1
   if not o or o[-1][1]!=item:o.append((f,item))
  ops[n]=o
 iv=next(i for i,(x,y) in enumerate(zip(ops['source'],ops['fast'])) if x[1]!=y[1]);it=next(i for i,(x,y) in enumerate(zip(ops['source'],ops['fast'])) if x[0]!=y[0]);keys=['video','dma_events','dma_hash','normal_nmi','busy_nmi','play_dispatch','state','mode']
 return {'frames':900,'source_control_equal':{e:get('source',e)==get('control',e) for e in ['lowram','nmi.tsv','branches.tsv','ppu.tsv','state']},'regions':regions,'first_av_differences':{k:next((i for i,(x,y) in enumerate(zip(av['source'],av['fast'])) if x[k]!=y[k]),None) for k in keys},'nmi104_105':nm,'apu':{'raw_counts':rawcounts,'normalized_counts':{n:len(v) for n,v in ops.items()},'first_value_difference_index':iv,'first_frame_difference_index':it,'first_value_examples':{n:{'frame':v[iv][0],'operation_hex':[hex(x) for x in v[iv][1]]} for n,v in ops.items()},'first_time_examples':{n:{'frame':v[it][0],'operation_hex':[hex(x) for x in v[it][1]]} for n,v in ops.items()}},'state_transitions':{n:[{'frame':i,'state':int(x['state'])} for i,x in enumerate(v) if i==0 or x['state']!=v[i-1]['state']] for n,v in av.items()},'final_counters':{n:{k:int(v[-1][k]) for k in ['mode','state','play_dispatch','normal_nmi','busy_nmi']} for n,v in av.items()},'input_sha256':{f'{n}.{e}':sha(get(n,e)) for n in ['source','control','fast'] for e in ['av.csv','lowram','nmi.tsv','ppu.tsv']},'limitations':['Read-only; no replay or ROM edits.','Earlier OAM/scratch differences are partial execution snapshots; full semantic irrelevance not proven.','Later fixed-frame gameplay is not event-aligned after first overrun saving.','No accepted APU timing or audio listening equivalence.','No source defeat requirement failure inferred from this finite900-frame window; source continuation is separate work.']}
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('root');a=p.parse_args();print(json.dumps(analyze(a.root),indent=2))
