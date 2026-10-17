import argparse,json,hashlib,difflib,csv
from pathlib import Path
sha=lambda b:hashlib.sha256(b).hexdigest()
def analyze(root):
 root=Path(root);p=root/'experiments/goemon-rev2/recovery/private/runs'
 def get(n,e):return (p/f'stage9-lanterncheck-{n}.{e}').read_bytes()
 def norm(n):
  rows=[list(map(int,l.split())) for l in get(n,'ppu.tsv').decode().splitlines()];out=[];i=0
  while i<len(rows):
   f,c,y,x,a,v=rows[i];a&=65535
   if a==0x2142 and i+1<len(rows) and rows[i+1][4]&65535==0x2143:item=(a,v,rows[i+1][5]);i+=2
   else:item=(a,v);i+=1
   if not out or out[-1][1]!=item:out.append((f,item))
  return len(rows),out
 ra,a=norm('source');rb,b=norm('fast');edits=[]
 for t,i,j,k,l in difflib.SequenceMatcher(None,[v for f,v in a],[v for f,v in b],autojunk=False).get_opcodes():
  if t!='equal':edits.append({'type':t,'source_indices':[i,j],'fast_indices':[k,l],'source_frames':[f for f,v in a[i:j]],'fast_frames':[f for f,v in b[k:l]],'ports':sorted(set(hex(v[0]) for f,v in a[i:j]+b[k:l]))})
 x,y=get('source','state'),get('fast','state')
 for s in [x,y]:assert s[:4]==b'BST1' and len(s)==int.from_bytes(s[4:8],'little')==287612 and s[536:538]==b'\1\0' and s[8:24].rstrip(b'\0')==b'115.1'
 off=len(x)-(65536+16384+8+640);apux=x[off:off+65536];apuy=y[off:off+65536]
 avs={n:list(csv.DictReader(get(n,'av.csv').decode().splitlines())) for n in ['source','fast']};keys=['video','dma_events','dma_hash','frame_counter','mode','state','normal_nmi','busy_nmi','state_dispatch','play_dispatch','scene_kind','pause']
 srcs=['sfc/system/serialization.cpp','sfc/dsp/serialization.cpp','sfc/dsp/dsp.hpp','sfc/dsp/SPC_DSP.h','sfc/dsp/SPC_DSP.cpp','sfc/controller/controller.cpp','sfc/expansion/expansion.cpp']
 return {'raw_write_counts':[ra,rb],'normalized_operation_counts':[len(a),len(b)],'normalization':'Adjacent2142/2143 pairs; collapse consecutive identical operations; excludes timing.','alignment_edit_regions':edits,'edit_region_count':len(edits),'ports2140_2141_values_equal':[v for f,v in a if v[0] in [0x2140,0x2141]]==[v for f,v in b if v[0] in [0x2140,0x2141]],'matching_tail':{'source_start_index':101,'fast_start_index':100,'count':832,'equal':[v for f,v in a[101:]]==[v for f,v in b[100:]]},'final_apuram':{'offset':off,'length':65536,'differing_bytes':sum(u!=v for u,v in zip(apux,apuy)),'source_sha256':sha(apux),'fast_sha256':sha(apuy)},'final_dsp_registers':{'offset':len(x)-640,'length':128,'differing_bytes':sum(x[-640+i]!=y[-640+i] for i in range(128))},'final_dsp_internal_state_640_equal':x[-640:]==y[-640:],'selected_av_different_frames':{k:sum(u[k]!=v[k] for u,v in zip(avs['source'],avs['fast'])) for k in keys},'input_sha256':{f'{n}.{e}':sha(get(n,e)) for n in ['source','fast'] for e in ['ppu.tsv','state','av.csv']},'serializer_source_sha256':{s:sha((root/'upstream/bsnes'/s).read_bytes()) for s in srcs},'offset_basis':'Synchronized serializer115.1, plain LOROM, normalPPU, no coprocessors; empty controller/expansion serialization. Final DSP payload=65536 APURAM+16384 samplebuffer+8 clock+640 internal.','limitations':['Net length difference1 is not a single sequence edit.','Identical final APURAM does not reconstruct accepted-write or ACK history.','No audio listening and no perceptual or full regression pass.']}
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('validation_root');a=p.parse_args();print(json.dumps(analyze(a.validation_root),indent=2))
