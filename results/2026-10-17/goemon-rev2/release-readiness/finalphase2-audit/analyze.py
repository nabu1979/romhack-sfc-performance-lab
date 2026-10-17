import argparse,csv,json,hashlib
from pathlib import Path
def analyze(root):
 r=Path(root)/'experiments/goemon-rev2/recovery';p=r/'private/runs';sha=lambda b:hashlib.sha256(b).hexdigest()
 def get(n,e):return (p/f'stage9-finalphase2check-{n}.{e}').read_bytes()
 names=['source','control','fast'];av={n:list(csv.DictReader(get(n,'av.csv').decode().splitlines())) for n in names};assert all(len(v)==400 for v in av.values());keys=list(av['source'][0]);comp={}
 for n in ['control','fast']:
  comp[n]={k:{'different_frames':sum(x[k]!=y[k] for x,y in zip(av['source'],av[n])),'first':next((i for i,(x,y) in enumerate(zip(av['source'],av[n])) if x[k]!=y[k]),None)} for k in keys}
 raw={};ops={};nmi={};inputs={}
 for n in names:
  rows=[list(map(int,l.split())) for l in get(n,'ppu.tsv').decode().splitlines()];raw[n]=[(x[4]&65535,x[5]) for x in rows];o=[];i=0
  while i<len(rows):
   f,c,y,x,ad,v=rows[i];ad&=65535
   if ad==0x2142 and i+1<len(rows) and rows[i+1][4]&65535==0x2143:item=(ad,v,rows[i+1][5]);i+=2
   else:item=(ad,v);i+=1
   if not o or o[-1][1]!=item:o.append((f,item))
  ops[n]=o;nr=[list(map(int,l.split())) for l in get(n,'nmi.tsv').decode().splitlines()];nmi[n]={'count':len(nr),'crossframe_count':sum(x[0]!=x[1] for x in nr),'maximum_clocks':max(x[2] for x in nr)}
  inp=json.loads((r/f'resources/stage9-finalphase2check-{n}.inputs.json').read_text());inputs[n]={'state_path':inp['argv'][7],'input_path':inp['argv'][6],'environment':inp['environment'],'sha256':inp['sha256']}
 a,b=get('source','lowram'),get('fast','lowram');masked=[f for f in range(400) if any(a[f*8192+i]!=b[f*8192+i] for i in range(0x1e00) if i not in [0x94,0x95])]
 return {'frames':400,'av_comparison_to_source':comp,'source_control_lowram_equal':get('source','lowram')==get('control','lowram'),'lowram_masked_comparison':{'range':'0000–1DFF','exclude':['0094','0095'],'different_frames':masked},'nmi':nmi,'apu':{'raw_counts':{n:len(v) for n,v in raw.items()},'normalized_counts':{n:len(v) for n,v in ops.items()},'all_raw_value_sequences_equal':raw['source']==raw['control']==raw['fast'],'all_normalized_values_equal':len(set(tuple(v for f,v in o) for o in ops.values()))==1,'all_normalized_operations_and_frame_labels_equal':ops['source']==ops['control']==ops['fast']},'final_counters':{n:{k:int(v[-1][k]) for k in ['mode','state','normal_nmi','busy_nmi','play_dispatch','scene_kind']} for n,v in av.items()},'input_manifest':inputs,'file_sha256':{f'{n}.{e}':sha(get(n,e)) for n in names for e in ['av.csv','lowram','ppu.tsv','nmi.tsv']},'limitations':['Read-only existing400-frame shared-state window; no new execution.','Raw APU equality here compares address/value sequences, not master-cycle timing.','Audio sample/hash difference begins38; cumulative hash is not a perceptual test.','Masked RAM excludes known RNG and upper stack vicinity and is not whole machine equality.','No claim of audible equivalence, accepted-write-history equality, independent cold-boot validation, or full regression pass.']}
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('root');a=p.parse_args();print(json.dumps(analyze(a.root),indent=2))
