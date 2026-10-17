import argparse,json,csv,hashlib
from pathlib import Path
def analyze(root):
 p=Path(root)/'experiments/goemon-rev2/recovery/private/runs';sha=lambda b:hashlib.sha256(b).hexdigest()
 def get(n,e):return (p/f'stage9-otafukucheck-{n}.{e}').read_bytes()
 a,b=get('source','lowram'),get('fast','lowram');av={n:list(csv.DictReader(get(n,'av.csv').decode().splitlines())) for n in ['source','fast']}
 regions={}
 for lo,hi,ex in [(0,0x1e00,[0x94,0x95]),(0x100,0x320,[]),(0x320,0x1c00,[]),(0x560,0x1520,[]),(0x1c00,0x1e00,[])]:
  fs=[f for f in range(1200) if any(a[f*8192+i]!=b[f*8192+i] for i in range(lo,hi) if i not in ex)];first=fs[0] if fs else None;regions[f'{lo:#x}:{hi:#x}']={'excluded_addresses':[hex(i) for i in ex],'first':first,'different_frames_before304':[f for f in fs if f<304],'first_difference_addresses':[hex(i) for i in range(lo,hi) if i not in ex and first is not None and a[first*8192+i]!=b[first*8192+i]]}
 ops={};rawcounts={};nm={}
 for n in av:
  raw=[list(map(int,l.split())) for l in get(n,'ppu.tsv').decode().splitlines()];rawcounts[n]=len(raw);o=[];i=0
  while i<len(raw):
   f,c,y,x,ad,v=raw[i];ad&=65535
   if ad==0x2142 and i+1<len(raw) and raw[i+1][4]&65535==0x2143:item=(ad,v,raw[i+1][5]);i+=2
   else:item=(ad,v);i+=1
   if not o or o[-1][1]!=item:o.append((f,item))
  ops[n]=o
  ns=[list(map(int,l.split())) for l in get(n,'nmi.tsv').decode().splitlines()];nm[n]=[dict(zip(['start_frame','end_frame','clocks','mode','state','pause'],r)) for r in ns if r[0] in [303,304]]
 firstvalue=next(i for i,(x,y) in enumerate(zip(ops['source'],ops['fast'])) if x[1]!=y[1]);firsttime=next(i for i,(x,y) in enumerate(zip(ops['source'],ops['fast'])) if x[0]!=y[0]);keys=['video','dma_hash','dma_events','audio_hash','audio_samples','normal_nmi','busy_nmi','frame_counter','play_dispatch','state','mode','scene_kind']
 return {'frames':1200,'source_control_byte_equal':{e:get('source',e)==get('control',e) for e in ['lowram','ppu.tsv','nmi.tsv','branches.tsv','state']},'regions':regions,'first_av_differences':{k:next((i for i,(x,y) in enumerate(zip(av['source'],av['fast'])) if x[k]!=y[k]),None) for k in keys},'nmi303_304':nm,'apu':{'raw_counts':rawcounts,'normalized_counts':{n:len(v) for n,v in ops.items()},'first_value_difference_index':firstvalue,'first_frame_difference_index':firsttime,'first_value_difference_examples':{n:{'frame':v[firstvalue][0],'operation':[hex(x) for x in v[firstvalue][1]]} for n,v in ops.items()},'first_frame_difference_examples':{n:{'frame':v[firsttime][0],'operation':[hex(x) for x in v[firsttime][1]]} for n,v in ops.items()}},'state_transitions':{n:[{'frame':i,'state':int(x['state'])} for i,x in enumerate(v) if i==0 or x['state']!=v[i-1]['state']] for n,v in av.items()},'final_selected_counters':{n:{k:int(v[-1][k]) for k in ['state','mode','normal_nmi','busy_nmi','play_dispatch']} for n,v in av.items()},'input_sha256':{f'{n}.{e}':sha(get(n,e)) for n in ['source','control','fast'] for e in ['av.csv','lowram','ppu.tsv','nmi.tsv']},'limitations':['Read-only existing data; no new execution.','Transient low scratch and1Cxx differences predate frame304; their complete meanings are not established.','No prior divergence in0320–1BFF is not a proof that all unrecorded memory matches.','Later APU ordering differences follow divergent simulation timing; exact sound-event meanings/accepted timings not proven.','State24 transition interpretation as death/damage outcome is not established solely by the numeric state.','No audible equality or full regression pass.']}
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('root');a=p.parse_args();print(json.dumps(analyze(a.root),indent=2))
