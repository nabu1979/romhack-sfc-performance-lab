import argparse,csv,json,hashlib,difflib,collections
from pathlib import Path
def analyze(root):
 r=Path(root)/'experiments/goemon-rev2/recovery';p=r/'private/runs';sha=lambda b:hashlib.sha256(b).hexdigest()
 def get(n,e):return (p/f'stage9-endingfinalcheck-{n}.{e}').read_bytes()
 names=['source','control','fast'];av={n:list(csv.DictReader(get(n,'av.csv').decode().splitlines())) for n in names};assert all(len(v)==2400 for v in av.values());keys=list(av['source'][0]);comp={}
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
  inp=json.loads((r/f'resources/stage9-endingfinalcheck-{n}.inputs.json').read_text());inputs[n]={'state_path':inp['argv'][7],'input_path':inp['argv'][6],'environment':inp['environment'],'sha256':inp['sha256']}
 a,b=get('source','lowram'),get('fast','lowram');masked=[f for f in range(2400) if any(a[f*8192+i]!=b[f*8192+i] for i in range(0x1e00) if i not in [0x94,0x95])]
 result={'frames':2400,'av_comparison_to_source':comp,'source_control_lowram_equal':get('source','lowram')==get('control','lowram'),'lowram_masked_comparison':{'range':'0000–1DFF','exclude':['0094','0095'],'different_frames':masked},'nmi':nmi,'apu':{'raw_counts':{n:len(v) for n,v in raw.items()},'normalized_counts':{n:len(v) for n,v in ops.items()},'all_raw_value_sequences_equal':raw['source']==raw['control']==raw['fast'],'all_normalized_values_equal':len(set(tuple(v for f,v in o) for o in ops.values()))==1,'all_normalized_operations_and_frame_labels_equal':ops['source']==ops['control']==ops['fast']},'final_counters':{n:{k:int(v[-1][k]) for k in ['mode','state','normal_nmi','busy_nmi','play_dispatch','scene_kind']} for n,v in av.items()},'input_manifest':inputs,'file_sha256':{f'{n}.{e}':sha(get(n,e)) for n in names for e in ['av.csv','lowram','ppu.tsv','nmi.tsv']},'limitations':['Read-only existing2400-frame shared-state window; no new execution.','Raw APU equality here compares address/value sequences, not master-cycle timing.','Any cumulative audio sample/hash difference is not by itself a perceptual test.','Masked RAM excludes known RNG and upper stack vicinity and is not whole machine equality.','No claim of audible equivalence, accepted-write-history equality, independent cold-boot validation, or full regression pass.']}
 edits=[]
 for tag,i,j,k,l in difflib.SequenceMatcher(None,[v for f,v in ops['source']],[v for f,v in ops['fast']],autojunk=False).get_opcodes():
  if tag!='equal':edits.append({'type':tag,'source_indices':[i,j],'fast_indices':[k,l],'source_frames':[f for f,v in ops['source'][i:j]],'fast_frames':[f for f,v in ops['fast'][k:l]],'ports':sorted(set(hex(v[0]) for f,v in ops['source'][i:j]+ops['fast'][k:l]))})
 result['apu']['alignment_edit_regions']=edits
 result['apu']['ports2140_2141_value_sequences_equal']=[v for f,v in ops['source'] if v[0] in [0x2140,0x2141]]==[v for f,v in ops['fast'] if v[0] in [0x2140,0x2141]]
 sx,sy=get('source','state'),get('fast','state')
 for state in [sx,sy]:assert len(state)==287612 and state[:4]==b'BST1' and state[536:538]==bytes([1,0]) and state[8:24].rstrip(bytes([0]))==b'115.1'
 off=len(sx)-82568;px,py=sx[off:off+65536],sy[off:off+65536]
 result['final_apuram']={'offset':off,'bytes':65536,'differing_bytes':sum(x!=y for x,y in zip(px,py)),'source_sha256':sha(px),'fast_sha256':sha(py),'layout_basis':'Pinned synchronized115.1 plain LOROM; final DSP payload=65536+16384+8+640, empty controller/expansion serializers, no coprocessors.'}
 result['final_dsp_register_difference_addresses']=[hex(i) for i in range(128) if sx[-640+i]!=sy[-640+i]]
 result['state_transitions']={n:[{'frame':i,'state':int(x['state'])} for i,x in enumerate(v) if i==0 or x['state']!=v[i-1]['state']] for n,v in av.items()}
 result['main_object_0320_1bff_different_frames']=[f for f in range(2400) if a[f*8192+0x320:f*8192+0x1c00]!=b[f*8192+0x320:f*8192+0x1c00]]
 result['first_masked_lowram_difference_addresses']=[] if not masked else [hex(i) for i in range(0x1e00) if i not in [0x94,0x95] and a[masked[0]*8192+i]!=b[masked[0]*8192+i]]
 result['busy_by_state_flag']={}
 for n in names:
  br=[list(map(int,l.split())) for l in get(n,'branches.tsv').decode().splitlines()];count=collections.Counter((x[5],x[2]) for x in br if x[1]==0x80f3)
  result['busy_by_state_flag'][n]=[{'state':state,'flag003c':flag,'count':v} for (state,flag),v in sorted(count.items())]
 src=['sfc/system/serialization.cpp','sfc/dsp/serialization.cpp','sfc/dsp/dsp.hpp','sfc/dsp/SPC_DSP.h','sfc/dsp/SPC_DSP.cpp','sfc/controller/controller.cpp','sfc/expansion/expansion.cpp']
 result['serializer_source_sha256']={name:sha((Path(root)/'upstream/bsnes'/name).read_bytes()) for name in src}
 result['apu']['first_normalized_frame_difference']=next(({'index':i,'source_frame':x[0],'fast_frame':y[0]} for i,(x,y) in enumerate(zip(ops['source'],ops['fast'])) if x[0]!=y[0]),None)
 differing=[i for i in range(2400) if av['source'][i]['video']!=av['fast'][i]['video']]
 result['video_transition_alignment']={'differing_frame_indices':differing,'count':len(differing),'matching_source_next_frame_count':sum(i+1<2400 and av['fast'][i]['video']==av['source'][i+1]['video'] for i in differing),'final_video_equal':av['source'][-1]['video']==av['fast'][-1]['video'],'final_video_hash':av['source'][-1]['video']}
 result['crossframe_nmi_records']={}
 for n in names:
  ns=[list(map(int,l.split())) for l in get(n,'nmi.tsv').decode().splitlines()]
  result['crossframe_nmi_records'][n]=[dict(zip(['start_frame','end_frame','clocks','mode','state','pause'],x)) for x in ns if x[0]!=x[1]]
 result['dma_progress_1031_1034']={n:[{'frame':i,'dma_events':int(av[n][i]['dma_events']),'dma_hash':av[n][i]['dma_hash']} for i in range(1031,1035)] for n in names}
 result['dsp49_interpretation']={'field':'voice index4 (fifth voice) OUTX','basis':'SPC_DSP.h v_outx=0x09; voice[i].regs=i*0x10; V6/V8 buffer and expose upper byte of envelope-scaled output','limit':'Output-phase observation; no audible-equivalence proof.'}
 return result

if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('root');a=p.parse_args();print(json.dumps(analyze(a.root),indent=2))
