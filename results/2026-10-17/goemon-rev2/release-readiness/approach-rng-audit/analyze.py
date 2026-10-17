import json,csv,hashlib,re
from pathlib import Path
R=Path('/workspace/scratch/879b949cdddc/goemon-release-validation/experiments/goemon-rev2/recovery');P=R/'private/runs';O=Path('/tmp/goemon-approach-diagnosis');sha=lambda b:hashlib.sha256(b).hexdigest()
def ram(n):return (P/f'stage9-approachcombat-{n}.lowram').read_bytes()
a,b=ram('source'),ram('fast');first=None
for f in range(500):
 d=[i for i in range(0x1e00) if i not in [0x94,0x95] and a[f*8192+i]!=b[f*8192+i]]
 if d:first={'frame':f,'addresses':[hex(i) for i in d]};break
avs={n:list(csv.DictReader((P/f'stage9-approachcombat-{n}.av.csv').open())) for n in ['source','control','fast']}
keys=['video','dma_hash','dma_events','mode','state','frame_counter','normal_nmi','busy_nmi','state_dispatch','play_dispatch','scene_kind','pause']
compare={k:{'different_frames':sum(x[k]!=y[k] for x,y in zip(avs['source'],avs['fast'])),'first':next((i for i,(x,y) in enumerate(zip(avs['source'],avs['fast'])) if x[k]!=y[k]),None)} for k in keys}
ops={}
for n in ['source','fast']:
 seq=[]
 for l in (P/f'stage9-approachcombat-{n}.ppu.tsv').read_text().splitlines():
  f,c,v,h,addr,value=map(int,l.split());item=(addr&65535,value)
  assert item[0]==0x2140
  if not seq or seq[-1][1]!=item:seq.append((f,item))
 ops[n]=seq
pref=0
for x,y in zip(ops['source'],ops['fast']):
 if x!=y:break
 pref+=1
roms={n:(R/f'private/{n}.sfc').read_bytes() for n in ['source','control','fast']};ranges=[]
for start,end in [(0x0080b4,0x0080c4),(0x03bb40,0x03bb5b),(0x06c51b,0x06c52d)]:
 off=((start>>16)&0x7f)*0x8000+(start&0x7fff);length=end-start;parts={n:r[off:off+length] for n,r in roms.items()};ranges.append({'cpu_range':[hex(start),hex(end)],'rom_offset':off,'length':length,'all_equal':len(set(parts.values()))==1,'sha256':{n:sha(v) for n,v in parts.items()}})
traces={n:(O/f'private/{n}.unique.txt').read_text().splitlines() for n in ['source','fast']};parsed={}
for n,lines in traces.items():
 parsed[n]={}
 for pc in ['03bb4a','03bb50','03bb53','06c51d']:
  rows=[l for l in lines if l.startswith('41 '+pc+' ')];parsed[n][pc]={'seen':bool(rows),'accumulator_before':re.search(r'A:([0-9a-f]{4})',rows[0]).group(1) if rows else None}
 nm=[list(map(int,l.split())) for l in (P/f'stage9-approachcombat-{n}.nmi.tsv').read_text().splitlines()];parsed[n]['crossframe_nmis']=sum(x[0]!=x[1] for x in nm)
out={'first_lowram_difference_excluding_0094_0095_and_1e00_1fff':first,'state41_spawn_word':{'source':hex(int.from_bytes(a[41*8192+0xa48:41*8192+0xa4a],'little')),'fast':hex(int.from_bytes(b[41*8192+0xa48:41*8192+0xa4a],'little'))},'comparisons':compare,'source_control_lowram_equal':ram('source')==ram('control'),'replay43_lowram_matches_original_prefix':{n:(O/f'private/{n}.lowram').read_bytes()==ram(n)[:43*8192] for n in ['source','fast']},'cpu_path_observations':parsed,'unaltered_code_ranges':ranges,'apu':{'normalized_counts':{n:len(v) for n,v in ops.items()},'identical_initial_operations_including_frame':pref,'first_sequence_divergence':{n:{'frame':ops[n][pref][0],'port':hex(ops[n][pref][1][0]),'value':hex(ops[n][pref][1][1])} for n in ops},'normalization':'All captured writes target2140; collapse adjacent identical commands.'},'input_hashes':{f'{n}.{ext}':sha((P/f'stage9-approachcombat-{n}.{ext}').read_bytes()) for n in ['source','control','fast'] for ext in ['lowram','av.csv','branches.tsv','nmi.tsv','ppu.tsv']},'prefix_trace_hashes':{n:sha((O/f'private/{n}.unique.txt').read_bytes()) for n in traces},'limits':['Unique instruction trace records first visit per PC/width, not every loop iteration. Exact idle-loop iteration counts were not measured.','Exclusion of upper lowRAM is a diagnostic comparison mask, not a claim that every excluded byte is semantically irrelevant.','First spawn difference is explained; later outcomes and overall safety/equivalence are not proven.']}
out['replay43_all_av_fields_match_original_prefix']={n:list(csv.DictReader((O/f'private/{n}.av.csv').open()))==avs[n][:43] for n in ['source','fast']}
print(json.dumps(out,indent=2))
