#!/usr/bin/env python3
"""ROM-free analysis of the reconstructed original-state night comparison."""
from pathlib import Path
import csv,json,hashlib,collections,sys
import numpy as np
P=Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).resolve().parent
rows={n:list(csv.DictReader((P/f'night-{n}.av.csv').open())) for n in ['source','control','fast']}
assert all(len(v)==600 for v in rows.values())
blocks={n:np.memmap(P/f'night-{n}.blocks',dtype='<u8',mode='r',shape=(600,240,64)) for n in rows}
r={'candidate_sha256':hashlib.sha256(Path(json.loads((P/'night-fast.inputs.json').read_text())['argv'][1]).read_bytes()).hexdigest(),'output_size':[512,480],'conditions':{},'comparisons':{}}
for n,rr in rows.items():
 r['conditions'][n]={'states':dict(collections.Counter(x['state'] for x in rr)),'paused_frames':sum(x['pause']!='0' for x in rr),'first_gameover_frame':next((int(x['frame']) for x in rr if x['state']=='13'),None),'final':rr[-1]}
for n in ['control','fast']:
 a,b=rows['source'],rows[n];D=blocks['source']!=blocks[n];f,y,x=np.nonzero(D)
 q={'frames':600,'csv_field_differing_frames':{k:sum(v[k]!=w[k] for v,w in zip(a,b)) for k in a[0]},'different_video_frames':len(set(f.tolist())),'different_blocks':len(f),'block_bbox_inclusive':[int(x.min())*8,int(y.min())*2,int(x.max())*8+7,int(y.max())*2+1] if len(f) else None,'different_video_frame_indices':sorted(set(f.tolist())),'by_condition':{}}
 for label,check in [('state10_unpaused',lambda v:v['state']=='10' and v['pause']=='0'),('gameover_state13',lambda v:v['state']=='13'),('paused',lambda v:v['pause']!='0'),('other',lambda v:v['state'] not in ['10','13'] and v['pause']=='0')]:
  mask=np.array([check(v) for v in a]);fs,ys,xs=np.nonzero(D&mask[:,None,None]);q['by_condition'][label]={'frames':int(mask.sum()),'different_video_frames':len(set(fs.tolist())),'changed_blocks':len(fs),'block_bbox_inclusive':[int(xs.min())*8,int(ys.min())*2,int(xs.max())*8+7,int(ys.max())*2+1] if len(fs) else None,'first_differing_frame':int(fs.min()) if len(fs) else None,'max_block_extent_sample_frame':int(np.argmax((D&mask[:,None,None]).sum(axis=(1,2)))) if len(fs) else None}
 A=np.loadtxt(P/'night-source.ppu.tsv',dtype=np.uint64).reshape(-1,6);B=np.loadtxt(P/f'night-{n}.ppu.tsv',dtype=np.uint64).reshape(-1,6)
 q['ppu_record_counts']=[len(A),len(B)];q['ppu_frame_address_value_order_equal']=len(A)==len(B) and bool(np.array_equal(A[:,[0,4,5]],B[:,[0,4,5]]));q['ppu_timing_differences']=int(np.any(A[:,1:4]!=B[:,1:4],axis=1).sum()) if len(A)==len(B) else None
 q['raw_lowram_equal']=(P/'night-source.lowram').read_bytes()==(P/f'night-{n}.lowram').read_bytes();q['branch_trace_equal']=(P/'night-source.branches.tsv').read_bytes()==(P/f'night-{n}.branches.tsv').read_bytes()
 r['comparisons']['source_'+n]=q
(P/'night-raster-results.json').write_text(json.dumps(r,indent=2)+'\n');print(json.dumps(r,indent=2))
