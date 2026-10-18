#!/usr/bin/env python3
"""Only the two explicitly investigated native-exit timing cases are qualified.
PCM inequality is reported, never called waveform/listening equivalence.
"""
import array,collections,csv,hashlib,itertools,json,math,sys
from pathlib import Path
r=Path(__file__).resolve().parents[1];d=r/'private';out=[]
SOURCE='61f42097ef04b8c0605fad8f994e8ed14a7a6408abf33a02b9a71b5049efca21';CONTROL='68d93d157ad73846f67fb7a13f3b5c5aaacaa0b0d46a684c8fabda52d89a5f3a'
def rows(path):return [tuple(map(int,l.split())) for l in path.read_text().splitlines()]
def sha(b):return hashlib.sha256(b).hexdigest()
for name in ['air-death','stage4-clear']:
 case='v02-'+name;diag='diagnostic-v02-'+name;prov=[json.loads((r/'results'/(diag+'-'+v+'-provenance.json')).read_text()) for v in ['original','control']]
 av=[list(csv.DictReader((d/(diag+'-'+v+'.av.csv')).open())) for v in ['original','control']]
 ordinary=[list(csv.DictReader((d/(case+'-'+v+'.av.csv')).open())) for v in ['original','control']]
 apu=[[x for x in rows(d/(case+'-'+v+'.ppu.tsv')) if (x[-2]&0x40ffc0)==0x2140] for v in ['original','control']]
 groups=[[(key,list(values)) for key,values in itertools.groupby(v,key=lambda x:(x[-2]&3,x[-1]))] for v in apu]
 keys=[[k for k,values in v] for v in groups];repeat_diffs=[{'group':i,'port':x[0][0],'value':x[0][1],'counts':[len(x[1]),len(y[1])]} for i,(x,y) in enumerate(zip(*groups)) if len(x[1])!=len(y[1])]
 deltas=[y[1][0][1]-x[1][0][1] for x,y in zip(*groups)]
 raw=[(d/(diag+'-'+v+'.audio.raw')).read_bytes() for v in ['original','control']];pcm=[]
 for b in raw:
  a=array.array('d');a.frombytes(b)
  if sys.byteorder!='little':a.byteswap()
  pcm.append(a)
 diffs=[(i,y-x) for i,(x,y) in enumerate(zip(*pcm)) if x!=y]
 dma=[rows(d/(diag+'-'+v+'.dma-detail.tsv')) for v in ['original','control']]
 mismatches=[(i,x,y) for i,(x,y) in enumerate(zip(*dma)) if x[2:]!=y[2:]]
 shifted=[{'ordinal':i,'frames':[x[0],y[0]],'master_delta':y[1]-x[1]} for i,(x,y) in enumerate(zip(*dma)) if x[0]!=y[0]]
 ppu=[rows(d/(diag+'-'+v+'.ppu.tsv')) for v in ['original','control']]
 gates={'exact_known_roms':[q['rom_sha256'] for q in prov]==[SOURCE,CONTROL],
 'complete_equal_frames':len(av[0])==len(av[1]) and all(q['exit_code']==0 and q['completed_video_frames']==q['frames']==len(v) for q,v in zip(prov,av)),
 'diagnostic_matches_primary_av':av==ordinary,
 'same_input_state_and_fixture':all(prov[0].get(k)==prov[1].get(k) for k in ['input_state_sha256','input_sha256','p2_input_sha256','fixture_expected_records','fixture_applied_records']),
 'same_visible_gameplay':all(all(x[k]==y[k] for k in ['video','frame_counter','mode','stage_index','pause','lives_p1','lives_p2']) for x,y in zip(*av)),
 'complete_pcm':all(len(b)>0 and len(b)==int(v[-1]['audio_samples'])*8 for b,v in zip(raw,av)),
 'physical_apu_order_equal_except_known_ff_poll':keys[0]==keys[1] and (not repeat_diffs if name=='stage4-clear' else repeat_diffs==[{'group':17,'port':0,'value':255,'counts':[426,427]}]),
 'equal_dma_event_count':len(dma[0])==len(dma[1]) and bool(dma[0])}
 windows=[q['options']['trace_window'] for q in prov]
 expected_window=[665,747] if name=='air-death' else [1585,1622]
 comparison=json.loads((r/'results'/(case+'-comparison.json')).read_text())
 gates['complete_recorded_dma_window']=windows==[expected_window,expected_window] and all(len(trace)==int(v[expected_window[1]-1]['dma_events'])-int(v[expected_window[0]-1]['dma_events']) and all(expected_window[0]<=z[0]<expected_window[1] for z in trace) for trace,v in zip(dma,av))
 gates['complete_physical_apu_write_counts']=list(map(len,apu))==([2123,2124] if name=='air-death' else [52261,52261])
 gates['primary_control_fast_all_frame_fields_equal']=not any(comparison['control_vs_fast']['frame_field_difference_counts'].values()) and comparison['variants']['control']['frames']==comparison['variants']['fast']['frames']==len(av[0])
 masked=[];convergence=[]
 if name=='air-death':
  gates['dma_exact_in_trace_and_all_frame_records']=not mismatches and all(x['dma_events']==y['dma_events'] and x['dma_hash']==y['dma_hash'] for x,y in zip(*av))
 else:
  # This fixed case contains open-bus reads from the inactive bank05 $38xx range.
  # Changed window-edge writes are accepted ONLY while both PPU displays are
  # forced blank and both edges reconverge before the next visible interval.
  gates['only_known_open_bus_read_or_window_write_differences']=len(mismatches)==286 and collections.Counter(y[1]-x[1] for _,x,y in mismatches)=={0:211,8:50,-8:25} and all(x[0]==y[0]==1616 and x[2]==y[2] and x[4]==y[4] and ((not x[4] and 0x053827<=x[2]<=0x0538b1) or (x[4] and x[2] in [0x2128,0x2129])) for _,x,y in mismatches)
  writes=[(i,x,y) for i,x,y in mismatches if x[4]];gates['expected_changed_window_write_count']=len(writes)==114
  for i,x,y in writes:
   controls=[]
   for j,event in enumerate([x,y]):
    prior=[z for z in ppu[j] if z[1]<=event[1] and (z[4]&0x40ffff)==0x2100]
    controls.append(prior[-1] if prior else None)
   masked.append({'dma_ordinal':i,'master_clocks':[x[1],y[1]],'address':x[2],'forced_blank_both':all(z is not None and z[5]&128 for z in controls)})
  gates['all_differing_ppu_writes_forced_blank']=all(x['forced_blank_both'] for x in masked)
  lasts=[max(pair[j][1] for _,*pair in writes) for j in range(2)]
  for j in range(2):
   last=lasts[j]
   visible=next((z for z in ppu[j] if z[1]>last and (z[4]&0x40ffff)==0x2100 and not z[5]&128),None)
   before={addr:next((z for z in ppu[j] if z[1]>last and z[4]==addr),None) for addr in [0x2128,0x2129]}
   convergence.append({'next_unblank':list(visible) if visible else None,'first_convergent_edge_writes':{hex(k):list(v) if v else None for k,v in before.items()}})
  gates['window_edges_restored_before_unblank']=all(x['next_unblank'] and all(v and v[5]==0 and v[1]<x['next_unblank'][1] for v in x['first_convergent_edge_writes'].values()) for x in convergence)
  gates['only_known_frame_cutpoint']=len(shifted)==4 and all(x['frames']==[1588,1587] and x['master_delta']==-16 for x in shifted)
 report={'case':case,'qualification':'native-exit timing variation; not PCM/listening equivalence','gates':gates,'qualified_scope_pass':all(gates.values()),'physical_apu_write_counts':list(map(len,apu)),'normalized_physical_apu_sequence_sha256':[sha(bytes(c for k in v for c in k)) for v in keys],'repeated_poll_differences':repeat_diffs,'matched_apu_run_start_master_clock_delta':[min(deltas),max(deltas)],'pcm_bytes':list(map(len,raw)),'pcm_sha256':[sha(b) for b in raw],'pcm_byte_identical':raw[0]==raw[1],'pcm_different_scalar_samples':len(diffs),'pcm_first_different_scalar_sample':diffs[0][0] if diffs else None,'pcm_max_abs_difference':max((abs(x) for _,x in diffs),default=0),'pcm_rms_difference':math.sqrt(sum(x*x for _,x in diffs)/len(pcm[0])),'dma_events':list(map(len,dma)),'dma_value_mismatches':len(mismatches),'mismatched_event_master_clock_delta_counts':dict(collections.Counter(y[1]-x[1] for _,x,y in mismatches)),'changed_ppu_writes':len(masked),'forced_blank_write_proof':masked,'window_convergence':convergence,'dma_frame_cutpoint':shifted,'ff_poll_evidence':'Original00991C writesFF toAPUport0 and00991F compares the reply in a retry loop. Only the one specified extra FF poll is waived, not arbitrary duplicate data writes.' if name=='air-death' else None}
 out.append(report)
(r/'results/v02-native-exit-qualification.json').write_text(json.dumps({'pass':all(x['qualified_scope_pass'] for x in out),'cases':out,'limits':'The audio program/command order is preserved, but native exit instruction overhead changes SMP/DSP startup or command onset. No waveform, perceptual or whole-game audio equivalence is claimed.'},indent=2)+'\n')
for x in out:print(x['case'],x['qualified_scope_pass'],{k:v for k,v in x['gates'].items() if not v})
if not all(x['qualified_scope_pass'] for x in out):raise SystemExit(1)
