import argparse,csv,json,hashlib
from pathlib import Path
def analyze(root):
 p=Path(root)/'experiments/goemon-rev2/recovery/private/runs'
 def get(n,e):return (p/f'stage9-bossuppercheck-{n}.{e}').read_bytes()
 a,b=get('source','lowram'),get('fast','lowram');av={n:list(csv.DictReader(get(n,'av.csv').decode().splitlines())) for n in ['source','fast']};keys=['video','dma_events','dma_hash','frame_counter','state','mode','scene_kind','normal_nmi','busy_nmi','state_dispatch','play_dispatch','pause'];diff={k:{'first':next((i for i,(x,y) in enumerate(zip(av['source'],av['fast'])) if x[k]!=y[k]),None),'count':sum(x[k]!=y[k] for x,y in zip(av['source'],av['fast']))} for k in keys}
 first=next(f for f in range(600) if any(a[f*8192+i]!=b[f*8192+i] for i in range(0x1e00) if i not in [0x94,0x95]));regions={f'{lo:#x}:{hi:#x}':next((f for f in range(600) if a[f*8192+lo:f*8192+hi]!=b[f*8192+lo:f*8192+hi]),None) for lo,hi in [(0x100,0x320),(0x320,0x1e00),(0x560,0x1520)]}
 shifted=[i for i in range(137,599) if av['fast'][i]['video']==av['source'][i+1]['video']];nm={};apu={};seqs={}
 for n in ['source','fast']:
  rows=[list(map(int,l.split())) for l in get(n,'nmi.tsv').decode().splitlines()];nm[n]=[dict(zip(['start_frame','end_frame','clocks','mode','state','pause'],r)) for r in rows if r[0] in [136,137]]
  raw=[list(map(int,l.split())) for l in get(n,'ppu.tsv').decode().splitlines()];seq=[]
  for r in raw:
   v=(r[4]&65535,r[5]);assert v[0]==0x2140
   if not seq or seq[-1]!=v:seq.append(v)
  apu[n]={'raw_count':len(raw),'normalized_count':len(seq)};seqs[n]=seq
 return {'frame_count':600,'source_control_byte_equal':{e:get('source',e)==get('control',e) for e in ['lowram','ppu.tsv','nmi.tsv','branches.tsv','state']},'source_fast_av':diff,'first_lowram_difference_masking_0094_0095_and_1e00_1fff':first,'first_difference_addresses':[hex(i) for i in range(0x1e00) if i not in [0x94,0x95] and a[first*8192+i]!=b[first*8192+i]],'regions_first_difference':regions,'nmi_136_137':nm,'flag003c_at136':{'source':a[136*8192+0x3c],'fast':b[136*8192+0x3c]},'video_shift_plus1_comparison':{'fast_frames_inclusive':[137,598],'source_offset':1,'matching_frames':len(shifted),'total_frames':462,'first_mismatch':next(i for i in range(137,599) if i not in shifted)},'shifted_object_region_0320_1e00_first_mismatch':next((f for f in range(137,599) if a[(f+1)*8192+0x320:(f+1)*8192+0x1e00]!=b[f*8192+0x320:f*8192+0x1e00]),None),'apu':{'runs':apu,'normalized_values_equal':seqs['source']==seqs['fast']},'final_selected_counters':{n:{k:int(av[n][-1][k]) for k in ['normal_nmi','busy_nmi','play_dispatch','state','mode']} for n in av},'input_sha256':{f'{n}.{e}':hashlib.sha256(get(n,e)).hexdigest() for n in ['source','control','fast'] for e in ['lowram','av.csv','ppu.tsv','nmi.tsv','branches.tsv']},'limitations':['Read-only analysis, no new execution.','Shared candidate-derived checkpoint with MEMSEL0/0/1; not independent cold boot equivalence.','Masking scratch/stack and RNG for comparisons does not assert all masked differences harmless.','No earlier enemy/object divergence found in captured lowRAM, but not all WRAM is captured per frame.','Initial overrun savings do not prove all later shifted gameplay or video equivalent.','No audio listening or accepted APU write-history proof.']}
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('root');a=p.parse_args();print(json.dumps(analyze(a.root),indent=2))
