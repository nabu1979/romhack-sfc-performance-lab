import json,csv,hashlib,argparse
from pathlib import Path
def analyze(root):
 r=Path(root)/'experiments/goemon-rev2/recovery';p=r/'private/runs';sha=lambda b:hashlib.sha256(b).hexdigest()
 def get(n,e):return (p/f'stage9-bossdefeatcheck-{n}.{e}').read_bytes()
 ram={n:get(n,'lowram') for n in ['source','fast']};a,b=ram.values();w=lambda n,f,i:int.from_bytes(ram[n][f*8192+i:f*8192+i+2],'little')
 first=next(f for f in range(1200) if any(a[f*8192+i]!=b[f*8192+i] for i in range(0x1e00) if i not in [0x94,0x95]));av={n:list(csv.DictReader(get(n,'av.csv').decode().splitlines())) for n in ram};keys=['video','dma_hash','dma_events','frame_counter','normal_nmi','busy_nmi','state','play_dispatch']
 rom={n:(r/f'private/{n}.sfc').read_bytes() for n in ['source','control','fast']};off=6*32768+0x3000;table=32768+0x6be5;targets=[]
 for n in ram:
  seed=w(n,537,0x94);idx=seed&7;dx=int.from_bytes(rom['source'][table+idx*4:table+idx*4+2],'little',signed=True);base=w(n,537,0x15c0);base_x=w(n,537,base+8);targets.append({'variant':n,'seed_at537':hex(seed),'index_low3bits':idx,'base_object':hex(base),'base_x':base_x,'table_dx':dx,'predicted_spawn_x':base_x+dx,'actual_object_x_at538':w(n,538,0xa48),'actual_object_type_at538':hex(w(n,538,0xa50)),'actual_oam_x_at538':ram[n][538*8192+0x138]})
 raw={};norm={}
 for n in ram:
  rows=[list(map(int,l.split())) for l in get(n,'ppu.tsv').decode().splitlines()];raw[n]=[(x[4]&65535,x[5]) for x in rows];o=[];i=0
  while i<len(raw[n]):
   ad,v=raw[n][i]
   if ad==0x2142 and i+1<len(raw[n]) and raw[n][i+1][0]==0x2143:item=(ad,v,raw[n][i+1][1]);i+=2
   else:item=(ad,v);i+=1
   if not o or o[-1]!=item:o.append(item)
  norm[n]=o
 ranges={}
 for name,start,size in [('random_effect_selector',off,0x40),('coordinate_offsets',table,32)]:
  v={n:data[start:start+size] for n,data in rom.items()};ranges[name]={'rom_offset':start,'size':size,'all_three_equal':len(set(v.values()))==1,'sha256':{n:sha(b) for n,b in v.items()}}
 result={'first_masked_lowram_difference':first,'mask':'Compare0000–1DFF except0094–0095','first_differences':[{'address':hex(i),'source':a[first*8192+i],'fast':b[first*8192+i]} for i in range(0x1e00) if i not in [0x94,0x95] and a[first*8192+i]!=b[first*8192+i]],'static_rng_prediction':targets,'static_range_integrity':ranges,'source_control_lowram_equal':get('source','lowram')==get('control','lowram'),'first_av_differences':{k:next((i for i,(x,y) in enumerate(zip(av['source'],av['fast'])) if x[k]!=y[k]),None) for k in keys},'state_transitions':{n:[{'frame':i,'state':int(x['state'])} for i,x in enumerate(v) if i==0 or x['state']!=v[i-1]['state']] for n,v in av.items()},'apu':{'raw_counts':{n:len(v) for n,v in raw.items()},'raw_values_equal':raw['source']==raw['fast'],'normalized_counts':{n:len(v) for n,v in norm.items()},'normalized_values_equal':norm['source']==norm['fast']},'input_sha256':{f'{n}.{e}':sha(get(n,e)) for n in ['source','control','fast'] for e in ['lowram','av.csv','ppu.tsv']},'limitations':['Read-only; no execution trace of this branch was captured. Static bank01 table interpretation matches observed coordinates exactly but is not a new dynamic trace.','Seed uses end-of-frame537 snapshot; runtime seed read was not directly captured.','Effect/explosion classification supported by object spawning pattern and existing599-frame screenshot, not a full object-ID semantic map.','No global equivalence, accepted APU history, or audible pass.']}
 result['parent_540frame_replay_verification']={}
 for n in ['source','fast']:
  replay=list(csv.DictReader((p/f'stage9-defeatframe540-{n}.av.csv').open()));rb=(p/f'stage9-defeatframe540-{n}.lowram').read_bytes()
  result['parent_540frame_replay_verification'][n]={'frames':len(replay),'all_av_fields_equal':replay==av[n][:len(replay)],'lowram_equal':rb==ram[n][:len(rb)]}
 return result
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('root');a=p.parse_args();print(json.dumps(analyze(a.root),indent=2))
