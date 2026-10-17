#!/usr/bin/env python3
"""Add PPU-vs-APU separation and capture checks to analyze_night.py results."""
from pathlib import Path
import numpy as np,json,csv,hashlib,sys
p=Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).resolve().parent;r=json.loads((p/'night-raster-results.json').read_text());A,B=[np.loadtxt(p/f'night-{n}.ppu.tsv',dtype=np.uint64).reshape(-1,6) for n in ['source','fast']]
ppus=[];apus=[];raw_counts=[]
for n,v in zip(['source','fast'],[A,B]):
 addr=v[:,4]&65535;m=(addr>=0x2140)&(addr<=0x2143);ppus.append(v[~m]);rows=[(int(x[4])&65535,int(x[5])) for x in v[m]];raw_counts.append(len(rows));out=[];i=0
 while i<len(rows):
  a,val=rows[i]
  if a==0x2142 and i+1<len(rows) and rows[i+1][0]==0x2143:item=(a,val,rows[i+1][1]);i+=2
  else:item=(a,val);i+=1
  if not out or out[-1]!=item:out.append(item)
 apus.append(out)
a,b=ppus
for n,v in zip(['source','fast'],[A,B]):
 vv=v[(v[:,0]<7)&((v[:,4]&65535)==0x2131)&(v[:,2]==32)];r['conditions'][n]['first7_color_math_v32_records']=vv.tolist()
r['non_APU_PPU_trace']={'record_counts':list(map(len,ppus)),'frame_address_value_order_equal':bool(np.array_equal(a[:,[0,4,5]],b[:,[0,4,5]])),'record_timing_differences':int(np.any(a[:,1:4]!=b[:,1:4],axis=1).sum())}
r['apu_diagnostics']={'raw_write_counts':raw_counts,'normalized_operation_counts':list(map(len,apus)),'normalized_order_equal':apus[0]==apus[1],'normalization':'Mask address to low 16 bits. Combine adjacent 2142/2143 write pair, collapse consecutive duplicate operations. Does not establish accepted timing or listening quality.'}
r['representative_pixels']=json.loads((p/'capture-pixels.json').read_text());r['capture_replay_av_exact']={};r['private_capture_sha256']={}
for target in [6,196]:
 r['capture_replay_av_exact'][str(target)]={n:list(csv.DictReader((p/f'frame{target}-{n}.av.csv').open()))==list(csv.DictReader((p/f'night-{n}.av.csv').open()))[:target+1] for n in ['source','fast']}
 for n in ['source','fast']:
  f=p/f'frame{target}-{n}.ppm';r['private_capture_sha256'][f.name]=hashlib.sha256(f.read_bytes()).hexdigest()
old=json.loads((Path(__file__).resolve().parent/'historical-pixel-comparison.json').read_text());r['original_first7_color_math_exactly_matches_historical_source']=r['conditions']['source']['first7_color_math_v32_records']==old['2131_v32_source']
ra,rb=[np.fromfile(p/f'night-{n}.lowram',dtype='u1').reshape(-1,8192) for n in ['source','fast']];f,addr=np.nonzero(ra!=rb);r['raw_RAM_source_fast']={'differing_byte_observations':len(f),'differing_snapshot_frames':len(set(f.tolist())),'addresses':[f'0x{x:04x}' for x in sorted(set(addr.tolist()))],'interpretation':'No full-RAM equivalence is claimed. The differing contents, including stack-region bytes, were not semantically audited here.'}
(p/'night-raster-results.json').write_text(json.dumps(r,indent=2)+'\n');print(json.dumps({'apu':r['apu_diagnostics'],'raw_ram':r['raw_RAM_source_fast'],'capture_av_exact':r['capture_replay_av_exact'],'original_timing_matches_historical':r['original_first7_color_math_exactly_matches_historical_source']},indent=2))
