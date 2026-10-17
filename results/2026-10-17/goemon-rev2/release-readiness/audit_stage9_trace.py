#!/usr/bin/env python3
"""Read existing trace files; output only summary metadata and minimal protocol examples."""
import argparse,csv,json,difflib,collections,hashlib
from pathlib import Path
def analyze(root):
 p=Path(root)/'experiments/goemon-rev2/recovery/private/runs'
 def path(n,ext):return p/f'stage9-escape-{n}.{ext}'
 def rows(n,ext):return [list(map(int,l.split())) for l in path(n,ext).read_text().splitlines()]
 def norm(n):
  r=rows(n,'ppu.tsv');o=[];i=0
  while i<len(r):
   f,c,y,x,a,v=r[i];a&=65535
   if a==0x2142 and i+1<len(r) and r[i+1][4]&65535==0x2143:item=(a,v,r[i+1][5]);i+=2
   else:item=(a,v);i+=1
   if not o or o[-1][1]!=item:o.append((f,item))
  return len(r),o
 av={n:list(csv.DictReader(path(n,'av.csv').open())) for n in ['source','control','fast']}
 runs={}
 for n in ['source','fast']:
  a=av[n];br=rows(n,'branches.tsv');nm=rows(n,'nmi.tsv')
  busy=collections.Counter((r[5],r[2]) for r in br if r[1]==0x80f3)
  runs[n]={'state_scene_changes':[{'frame':i,'state':int(x['state']),'scene_kind':int(x['scene_kind']),'play_dispatch':int(x['play_dispatch'])} for i,x in enumerate(a) if i==0 or x['state']!=a[i-1]['state'] or x['scene_kind']!=a[i-1]['scene_kind']], 'nmi_started_frame219':[dict(zip(['start_frame','end_frame','master_clocks','mode','state','pause'],r)) for r in nm if r[0]==219], 'busy_by_state_flag':[{'state':s,'flag_003c':f,'count':count} for (s,f),count in sorted(busy.items())], 'explicit_wait_0080_count':sum(count for (s,f),count in busy.items() if f==128),'ordinary_state10_busy_count':sum(count for (s,f),count in busy.items() if s==10),'ordinary_state10_crossframe_nmi_count':sum(r[4]==10 and r[0]!=r[1] for r in nm),'first_post_transition_play_dispatch_frame':next(r[0] for r in br if r[0]>41 and r[1]==0xb0d1),'last_state':{k:int(a[-1][k]) for k in ['mode','state','scene_kind','normal_nmi','busy_nmi','state_dispatch','play_dispatch']}}
 ra,a=norm('source');rb,b=norm('fast');ops=difflib.SequenceMatcher(None,[v for f,v in a],[v for f,v in b],autojunk=False).get_opcodes();edits=[]
 for tag,i,j,k,l in ops:
  if tag=='equal':continue
  edits.append({'edit':tag,'source_index_range':[i,j],'fast_index_range':[k,l],'source_frames':[f for f,v in a[i:j]],'fast_frames':[f for f,v in b[k:l]],'registers':sorted(set(hex(v[0]) for f,v in a[i:j]+b[k:l]))})
 out={'method':'Read-only existing traces; no new emulation. Frame labels are zero-based.','runs':runs,'source_control_byte_equal':{ext:path('source',ext).read_bytes()==path('control',ext).read_bytes() for ext in ['lowram','ppu.tsv','branches.tsv','nmi.tsv','state']},'video_fast_f232_through263_vs_source_next_frame':{'matches':sum(av['fast'][i]['video']==av['source'][i+1]['video'] for i in range(232,264)),'frames':32},'apu':{'raw_write_counts':[ra,rb],'normalized_counts':[len(a),len(b)],'normalization':'Pair adjacent 2142/2143 writes, collapse consecutive identical operations; timing discarded.','edit_count':len(edits),'edits':edits,'ports2140_2141_value_sequences_equal':[v for f,v in a if v[0] in [0x2140,0x2141]]==[v for f,v in b if v[0] in [0x2140,0x2141]],'first_edit_example':{'source_frame':a[27][0],'source_operation_hex':[hex(v) for v in a[27][1]],'description':'Source-only normalized operation'},'last_edit_example':{'fast_frame':b[232][0],'fast_operation_hex':[hex(v) for v in b[232][1]],'description':'Fast-only normalized operation'},'matching_tail':{'source_indices':[232,2433],'fast_indices':[233,2434],'count':2201,'equal':[v for f,v in a[232:]]==[v for f,v in b[233:]]}},'input_sha256':{f'{n}.{ext}':hashlib.sha256(path(n,ext).read_bytes()).hexdigest() for n in ['source','control','fast'] for ext in ['av.csv','ppu.tsv','branches.tsv','nmi.tsv']},'limitations':['Busy reduction is in transition state8, not ordinary state10 slowdown proof.','Flag1 differs from documented explicit wait flag128; no explicit wait classification claimed.','APU edits precede frame222 and cannot be dismissed as later input phase divergence.','CPU write logs lack SPC accepted-write and ACK/read tracing; protocol-repetition explanation remains unproven.','Matching normalized values and final upper APURAM do not prove audible equivalence or a full regression pass.']}
 assert out['apu']['matching_tail']['equal'] and len(edits)==7
 return out
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('validation_root');a=p.parse_args();print(json.dumps(analyze(a.validation_root),indent=2))
