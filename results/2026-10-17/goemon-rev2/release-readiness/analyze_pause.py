#!/usr/bin/env python3
"""ROM-free aggregation of an existing three-way paused-state replay."""
from pathlib import Path
import csv,hashlib,json,sys
import numpy as np
from PIL import Image
p=Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).resolve().parent
sha=lambda f:hashlib.sha256(f.read_bytes()).hexdigest()
rows={n:list(csv.DictReader((p/f'pausehold-{n}.av.csv').open())) for n in ['source','control','fast']}
blocks={n:np.fromfile(p/f'pausehold-{n}.blocks',dtype='<u8').reshape(-1,240,64) for n in rows}
r={'test':'Lake ordinary-controller paused-state shared continuation; 300 no-input frames','date_utc':'2026-10-17','output_dimensions':[512,480],'block_dimensions':[8,2],'normal_gameplay':False,'comparisons':{},'execution_records':{},'inputs':{},'private_screenshots':{},'limitations':['Shared candidate-generated state, not independently reached source state','This is paused Ryujin Pond, not historical unpaused night condition','Block bounds cover all 300 frames; exact-pixel count covers replay frame 1 only','No normal-speed human visual judgment, hardware validation or audio listening is claimed']}
for n in rows:
 r['execution_records'][n]=json.loads((p/f'pausehold-{n}.run.json').read_text())
 r['inputs'][n]=json.loads((p/f'pausehold-{n}.inputs.json').read_text())
for n in ['control','fast']:
 a,b=rows['source'],rows[n];f,y,x=np.nonzero(blocks['source']!=blocks[n]);ra=np.fromfile(p/'pausehold-source.lowram',dtype='u1').reshape(-1,8192);rb=np.fromfile(p/f'pausehold-{n}.lowram',dtype='u1').reshape(-1,8192);rf,addr=np.nonzero(ra!=rb)
 A=[tuple(map(int,l.split())) for l in (p/'pausehold-source.ppu.tsv').open()];B=[tuple(map(int,l.split())) for l in (p/f'pausehold-{n}.ppu.tsv').open()]
 r['comparisons']['source_'+n]={'frames':len(a),'csv_fields_different_frames':{k:sum(v[k]!=w[k] for v,w in zip(a,b)) for k in a[0]},'changed_blocks':len(f),'changed_video_frames':len(set(f.tolist())),'block_bound_output_inclusive':[int(x.min())*8,int(y.min())*2,int(x.max())*8+7,int(y.max())*2+1] if len(f) else None,'different_video_frame_indices':sorted(set(f.tolist())),'ppu_trace_records':[len(A),len(B)],'ppu_frame_address_value_order_equal':len(A)==len(B) and all(v[0]==w[0] and v[4:]==w[4:] for v,w in zip(A,B)),'ppu_record_timing_differences':sum(v[1:4]!=w[1:4] for v,w in zip(A,B)),'raw_lowram_identical':not len(rf),'raw_lowram_different_bytes':len(rf),'raw_lowram_different_frames':len(set(rf.tolist())),'raw_lowram_different_addresses':[f'0x{x:04x}' for x in sorted(set(addr.tolist()))],'branch_trace_identical':(p/'pausehold-source.branches.tsv').read_bytes()==(p/f'pausehold-{n}.branches.tsv').read_bytes(),'final_wram_identical':(p/'pausehold-source.wram').read_bytes()==(p/f'pausehold-{n}.wram').read_bytes()}
a,b=[np.array(Image.open(p/f'pause-frame1-{n}.ppm')) for n in ['source','fast']];y,x=np.nonzero(np.any(a!=b,axis=2));r['representative_frame1']={'different_output_pixels':len(x),'exact_output_bbox_inclusive':[int(x.min()),int(y.min()),int(x.max()),int(y.max())],'native_equivalent':[4,1],'colors_source_unique':np.unique(a[y,x],axis=0).tolist(),'colors_fast_unique':np.unique(b[y,x],axis=0).tolist(),'image_content':'Top bevel of the far-left decorative metal border of bottom pause HUD; no text, number, face, character or terrain falls within the all-frame x0-15,y394-395 bound','trace_replay_same_av_fields':{n:list(csv.DictReader((p/f'pause-frame1-{n}.av.csv').open()))==rows[n][:2] for n in ['source','fast']},'color_math_write_example':{'frame':1,'register':'0x2131','value':0,'source_v_h':[189,1340],'fast_v_h':[189,1304]}}
for n in ['source','fast']:
 f=p/f'pause-frame1-{n}.ppm';r['private_screenshots'][str(f)]={'sha256':sha(f),'source_run_frame':1}
r['same_pause_conditions_all_frames']=all(x['pause']=='1' and x['pause_phase']=='1' and x['mode']=='6' and x['state']=='10' and x['scene_kind']=='3' and x['play_dispatch']=='0' for a in rows.values() for x in a)
r['historical_report_only']={'source':'Goemon v0.2 package VALIDATION.md and v02-observed-results.json','night_unpaused':{'frames':600,'different_video_frames':146,'block_bound_output_inclusive':[0,78,31,79],'native_max_equivalent':[16,1]},'pause_resume':{'frames':300,'paused_frames':135,'different_video_frames':40,'block_bound_output_inclusive':[0,394,15,395],'representative_frame7_exact_output_bbox':[4,394,5,395]},'warning':'Historical raw runs/images not present; not independently reproduced here. New held-pause condition differs from old pause/resume route.'}
(p/'pause-raster-results.json').write_text(json.dumps(r,indent=2)+'\n');print(json.dumps({'results':str(p/'pause-raster-results.json'),'all_condition_checks':r['same_pause_conditions_all_frames'],'raw_ram_difference_addresses':r['comparisons']['source_fast']['raw_lowram_different_addresses']},indent=2))
