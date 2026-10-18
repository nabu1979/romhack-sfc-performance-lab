#!/usr/bin/env python3
"""Explicit source/slow-control cutpoint audit, not a blanket A/B tolerance."""
import argparse,csv,hashlib,json
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('prefix');p.add_argument('--root',type=Path,default=Path(__file__).resolve().parents[1]);p.add_argument('--out',type=Path);a=p.parse_args();r=a.root/'private'
h=lambda b:hashlib.sha256(b).hexdigest()
raw=[(r/(a.prefix+'-'+v+'.audio.raw')).read_bytes() for v in ['original','control']]
rows=[list(csv.DictReader((r/(a.prefix+'-'+v+'.av.csv')).open())) for v in ['original','control']]
fields=['video','audio_samples','audio_hash','dma_events','dma_hash','frame_counter','mode','stage_index','lives_p1','lives_p2']
diffs={k:[i for i,(x,y) in enumerate(zip(*rows)) if x[k]!=y[k]] for k in fields}
dma=[]
for v in ['original','control']:
 dma.append([tuple(map(int,l.split())) for l in (r/(a.prefix+'-'+v+'.dma-detail.tsv')).open()])
seq=[[x[2:] for x in d] for d in dma]
shifts=[{'ordinal':i,'original_frame':x[0],'control_frame':y[0],'master_clock_delta':y[1]-x[1]} for i,(x,y) in enumerate(zip(*dma)) if x[0]!=y[0]] if seq[0]==seq[1] else []
prov=[json.loads((a.root/'results'/(a.prefix+'-'+v+'-provenance.json')).read_text()) for v in ['original','control']]
windows=[q.get('options',{}).get('trace_window') for q in prov]
frame_complete=all(q['exit_code']==0 and q['frames']==q['completed_video_frames']==len(v) for q,v in zip(prov,rows)) and prov[0]['frames']==prov[1]['frames']
workload_equal=all(prov[0].get(k)==prov[1].get(k) for k in ['input_sha256','p2_input_sha256','input_state_sha256','fixture_expected_records','fixture_applied_records'])
pcm_complete=all(len(b)>0 and len(b)==int(v[-1]['audio_samples'])*8 for b,v in zip(raw,rows))
window_valid=windows[0]==windows[1] and windows[0] is not None and 0<=windows[0][0]<windows[0][1]<=min(map(len,rows))
coverage=bool(window_valid and all(windows[0][0]<=i and i+1<windows[0][1] for i in set(diffs['dma_events']+diffs['dma_hash'])))
trace_complete=bool(all(dma) and window_valid and all(windows[0][0]<=row[0]<windows[0][1] for d in dma for row in d))
trace_count_exact=bool(window_valid and all(len(d)==int(v[windows[0][1]-1]['dma_events'])-(int(v[windows[0][0]-1]['dma_events']) if windows[0][0] else 0) for d,v in zip(dma,rows)))
gates={'complete_equal_frame_counts':frame_complete,'equal_input_state_controller_and_fixture':workload_equal,'complete_nonempty_pcm':pcm_complete,'matched_nonempty_recorded_dma_window':trace_complete,'dma_window_event_count_matches_frame_counters':trace_count_exact,'all_dma_cutpoints_and_following_frames_covered':coverage}
out={'case':a.prefix,'scope':'original vs same-patch MEMSEL0 control only','frames':[len(x) for x in rows],'raw_frame_differences':diffs,'pcm_bytes':[len(x) for x in raw],'pcm_sha256':[h(x) for x in raw],'pcm_byte_identical':raw[0]==raw[1],'dma_event_counts':[len(x) for x in dma],'dma_ordered_address_value_direction_identical':seq[0]==seq[1],'dma_changed_frame_placement':shifts,'prerequisite_gates':gates,'trace_windows':windows,'qualified_scope_pass':all(gates.values()) and raw[0]==raw[1] and seq[0]==seq[1] and all(not diffs[k] for k in ['video','frame_counter','mode','stage_index','lives_p1','lives_p2']),'limitation':'DMA covers only the recorded diagnostic window; this does not waive other cases or timing differences against the accelerated ROM.'}
(a.out or a.root/'results'/(a.prefix+'-equivalence.json')).write_text(json.dumps(out,indent=2)+'\n');print(json.dumps({k:v for k,v in out.items() if k!='dma_changed_frame_placement'}))
