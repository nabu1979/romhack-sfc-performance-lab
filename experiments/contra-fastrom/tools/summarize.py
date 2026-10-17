#!/usr/bin/env python3
"""Aggregate private replay output without publishing ROM/state/screens/raw traces."""
import argparse,csv,hashlib,json,statistics
from pathlib import Path
parser=argparse.ArgumentParser();parser.add_argument('--root',type=Path,default=Path(__file__).resolve().parents[1]);args=parser.parse_args();r=args.root;p=r/'private'
def av(n):return list(csv.DictReader((p/(n+'.av.csv')).open()))
def jobs(n):return [list(map(int,l.split())) for l in (p/(n+'.oam.tsv')).read_text().splitlines()]
def compare(a,b):
 x,y=av(a),av(b);assert len(x)==len(y)
 return {k:sum(v[k]!=w[k] for v,w in zip(x,y)) for k in ['video','audio_samples','audio_hash','dma_events','dma_hash','frame_counter']}
def commands(n):return [tuple(map(int,l.split()))[-2:] for l in (p/(n+'.ppu.tsv')).read_text().splitlines()]
def compare_jobs(a,b):
 x,y=jobs(a),jobs(b);n=min(len(x),len(y));pairs=list(zip(x,y))
 same=sum([u[0],u[3],u[5],u[6]]==[v[0],v[3],v[5],v[6]] for u,v in pairs)
 if same!=n:raise ValueError(f'Logical job mismatch: {a} vs {b}: {same}/{n}')
 cx=sum(u[4] for u,v in pairs);cy=sum(v[4] for u,v in pairs)
 return {'source_calls':len(x),'candidate_calls':len(y),'matched_prefix_calls':n,'same_entry_update_input_output':same,'source_master_clocks_matched_work':cx,'candidate_master_clocks_matched_work':cy,'reduction_percent':(1-cy/cx)*100,'timing_definition':'entry through pre-RTL; original and candidate include nested handler work; final RTL excluded','digest_scope':'WRAM $0200-$11DF, object/player/bullet state and OAM output; not the entire WRAM or a cryptographic proof'}
result={'one_player_1800':{'original_vs_slow_control':compare('advance-original-1800','advance-control-1800'),'original_vs_fast':compare('advance-original-1800','advance-fast-1800'),'jobs':compare_jobs('advance-original-1800','advance-fast-1800')},'cold_boot_to_continue_2700':{'first_900_video_differences':sum(x['video']!=y['video'] for x,y in zip(av('start-900'),av('cold-fast-2700')[:900])),'following_1800_video_differences':sum(x['video']!=y['video'] for x,y in zip(av('advance-original-1800'),av('cold-fast-2700')[900:]))}}
a='heavy-final-original-360';b='heavy-final-fast-360';c='heavy-final-control-360';x,y=av(a),av(b)
idx={v['frame_counter']:v for v in y};aligned=[(v,idx[v['frame_counter']]) for v in x if v['frame_counter'] in idx]
heavy={'video_frames':360,'source_updates':int(x[-1]['game_dispatch']),'candidate_updates':int(y[-1]['game_dispatch']),'source_busy_nmis':int(x[-1]['busy_nmi']),'candidate_busy_nmis':int(y[-1]['busy_nmi']),'original_vs_slow_control':compare(a,c),'jobs':compare_jobs(a,b),'apu_command_sequence_equal':commands(a)==commands(b),'apu_command_counts':[len(commands(a)),len(commands(b))],'video_frames_with_equal_display_at_same_reported_update':sum(v['video']==w['video'] for v,w in aligned),'aligned_video_frame_comparisons':len(aligned),'note':'Frame-counter increment begins an update, so an original frame interrupted mid-update can still show older output; four busy-boundary comparisons differ. Output jobs match all common logical updates. Faster run advances farther, so raw same-frame video/audio/DMA streams are not expected equal.'}
heavy['game_update_gain_percent']=(heavy['candidate_updates']/heavy['source_updates']-1)*100
for n in [a,b,c]:
 j=jobs(n);ret=[list(map(int,l.split())) for l in (p/(n+'.returns.tsv')).read_text().splitlines()]
 heavy[n]={'jobs_with_dma_events':sum(v[7]!=0 for v in j),'jobs_with_interrupt_nmis':sum(v[8]!=0 for v in j),'return_checks':len(ret),'return_mismatches':sum(v[1]!=v[2] for v in ret),'high_rom_reads_outside_target':int(av(n)[-1]['high_rom_other'])}
result['two_player_vehicle_explosion']=heavy
for name in ['original','fast']:
 n=f'basic-{name}-600';f=p/(n+'.av.csv')
 if f.exists() and len(av(n))==600:
  result.setdefault('basic_controls',{})[name]={'video_frames':600,'mode_at_end':av(n)[-1]['mode'],'returns':len((p/(n+'.returns.tsv')).read_text().splitlines())}
if len(result.get('basic_controls',{}))==2:
 result['basic_controls']['original_vs_fast']=compare('basic-original-600','basic-fast-600');result['basic_controls']['apu_commands_equal']=commands('basic-original-600')==commands('basic-fast-600');result['basic_controls']['jobs']=compare_jobs('basic-original-600','basic-fast-600');ca,cb=commands('basic-original-600'),commands('basic-fast-600');result['basic_controls']['apu_command_counts']=[len(ca),len(cb)];result['basic_controls']['apu_common_prefix_equal']=ca==cb[:len(ca)]
for n,ref in [('no-input-fast-3600','baseline-3600'),('heavy-off-fast-360','heavy-final-fast-360'),('bus-off-fast-360','bus-fast-360'),('cpu-only-off-fast-360','cpu-only-fast-360')]:
 if (p/(n+'.av.csv')).exists() and len(av(n))==len(av(ref)):result[n]=compare(ref,n)
if (p/'bus-fast-360.oam.tsv').exists():
 a,b=jobs('bus-control-360'),jobs('bus-fast-360');n=len(a);same=sum(x[9]==y[9] for x,y in zip(a,b));reads=sum(y[9] for y in b[:n]);saving=sum(x[4]-y[4] for x,y in zip(a,b))
 result['cpu_bus_attribution']={'matched_calls':n,'equal_eligible_read_counts':same,'eligible_mirrored_rom_reads':reads,'rom_bus_cycles_saved_8_to_6':reads*2,'elapsed_master_clocks_saved':saving,'remaining_clock_difference':saving-reads*2,'interpretation':'Elapsed costs include concurrent HDMA and DRAM refresh. DMA/PPU transfer bandwidth and video clocks are unchanged. Only high-ROM reads in audited code use FastROM. Do not call elapsed routine reduction a CPU-only or whole-game multiplier.'}
gates={}
def require(name,condition):gates[name]=bool(condition)
require('basic_test_present','jobs' in result.get('basic_controls',{}))
require('opening_test_present','no-input-fast-3600' in result)
require('observer_off_test_present','bus-off-fast-360' in result)
for label in ['one_player_1800']:
 require(label+'_slow_control_exact',not any(result[label]['original_vs_slow_control'].values()))
 require(label+'_video_exact',result[label]['original_vs_fast']['video']==0)
require('cold_boot_video_exact',not any(result['cold_boot_to_continue_2700'].values()))
require('heavy_slow_control_exact',not any(heavy['original_vs_slow_control'].values()))
require('heavy_actual_update_gain',heavy['source_updates']==346 and heavy['candidate_updates']==360 and heavy['source_busy_nmis']==14 and heavy['candidate_busy_nmis']==0)
require('heavy_common_jobs_equal',heavy['jobs']['same_entry_update_input_output']==1038)
require('heavy_apu_sequence_equal',heavy['apu_command_sequence_equal'])
for n in ['heavy-final-original-360','heavy-final-fast-360','heavy-final-control-360']:
 v=heavy[n];require(n+'_returns',v['return_checks']==len(jobs(n)) and v['return_mismatches']==0);require(n+'_scope',v['high_rom_reads_outside_target']==0)
if 'basic_controls' in result and 'jobs' in result['basic_controls']:
 require('basic_common_jobs_equal',result['basic_controls']['jobs']['same_entry_update_input_output']==1440)
 require('basic_apu_prefix_equal',result['basic_controls']['apu_common_prefix_equal'])
if 'no-input-fast-3600' in result:require('opening_video_updates_exact',all(result['no-input-fast-3600'][k]==0 for k in ['video','frame_counter']))
for a,b in [('bus-off-fast-360','bus-fast-360'),('heavy-off-fast-360','heavy-final-fast-360'),('cpu-only-off-fast-360','cpu-only-fast-360')]:
 if a in result:
  require(a+'_av_updates_exact',all(result[a][k]==0 for k in ['video','audio_samples','audio_hash','frame_counter']))
  eq={ext:(p/(a+ext)).read_bytes()==(p/(b+ext)).read_bytes() for ext in ['.wram','.state','.lowram','.sound.txt']}
  result[a]['full_state_noninterference']=eq;require(a+'_full_state_exact',all(eq.values()))
if (p/'cpu-only-fast-360.oam.tsv').exists():
 a,b=jobs('cpu-only-control-360'),jobs('cpu-only-fast-360');n=len(a);reads=sum(v[9] for v in b[:n]);bs=json.loads((p/'cpu-only-fast-360.bus-summary.json').read_text())
 result['cpu_bus_attribution']['independent_transfer_read_separation']=bs
 require('cpu_bus_count_confirmed',reads==1886970 and all(v[9]==w[9] for v,w in zip(a,b)))
 require('no_dma_high_rom_reads_in_sample',bs['dma_high_rom_reads']==0)
result['release_gates']=gates;result['release_gate_pass']=all(gates.values())
(r/'results/validation-summary.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))

if not result['release_gate_pass']:raise SystemExit('Release invariants failed: '+', '.join(k for k,v in gates.items() if not v))
