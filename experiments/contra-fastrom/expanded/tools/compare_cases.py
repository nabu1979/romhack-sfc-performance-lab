#!/usr/bin/env python3
"""Compare finite samples; separate equal-work cost from timing-divergent progression."""
import argparse, collections, csv, hashlib, json, os
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('name');p.add_argument('--prefix',required=True)
a=p.parse_args();r=Path(os.environ.get('CONTRA_OUTPUT_ROOT',str(Path(__file__).resolve().parents[1])));d=r/'private'
def av(n):return list(csv.DictReader((d/(n+'.av.csv')).open()))
def numeric(n,ext):return [list(map(int,x.split())) for x in (d/(n+ext)).read_text().splitlines()]
def get(n):
 v=av(n);jobs=numeric(n,'.oam.tsv');ret=numeric(n,'.returns.tsv');catalog=numeric(n,'.handlers.tsv')
 return {'name':n,'av':v,'jobs':jobs,'summary':{'frames':len(v),'end':v[-1],
  'modes':sorted(set(int(x['mode']) for x in v)),'stages':sorted(set(int(x['stage_index']) for x in v)),
  'job_count':len(jobs),'return_checks':len(ret),'return_pc_mismatches':sum(x[1]!=x[2] for x in ret),
  'handler_calls':{f'{target:06x}':count for target,count in catalog},
  'state_sha256':hashlib.sha256((d/(n+'.state')).read_bytes()).hexdigest()}}
def pair(x,y):
 vx,vy=x['av'],y['av'];n=min(len(vx),len(vy))
 fields=['video','audio_samples','audio_hash','dma_events','dma_hash','frame_counter','mode','stage_index','pause','lives_p1','lives_p2']
 diff={key:sum(u[key]!=v[key] for u,v in zip(vx,vy)) for key in fields}
 def index(rows):
  ordinal=collections.Counter();out={}
  for row in rows:
   k=(row[0],row[3]);out[k+(ordinal[k],)]=row;ordinal[k]+=1
  return out
 ix,iy=index(x['jobs']),index(y['jobs']);keys=set(ix)&set(iy)
 basic_equal_in=[];complete_equal_in=[];complete_equal_work=[];bad_basic=[];bad_complete=[]
 for k in sorted(keys):
  u,v=ix[k],iy[k]
  if u[5]==v[5]:
   basic_equal_in.append(k)
   if u[6]!=v[6]:bad_basic.append(list(k))
  if [u[5],u[10],u[12]]==[v[5],v[10],v[12]]:
   complete_equal_in.append(k)
   if [u[6],u[11],u[13]]!=[v[6],v[11],v[13]]:bad_complete.append(list(k))
   else:complete_equal_work.append(k)
 cx=sum(ix[k][4] for k in complete_equal_work);cy=sum(iy[k][4] for k in complete_equal_work)
 strict=[k for k in complete_equal_work if len(ix[k])>=18 and len(iy[k])>=18 and ix[k][14:18]==iy[k][14:18]]
 strict_zero=[k for k in strict if ix[k][7:9]==iy[k][7:9]==[0,0]]
 def metrics(ks):
  return {'jobs':len(ks),'elapsed_master_clocks':[sum(z[k][4] for k in ks) for z in [ix,iy]],'cpu_eligible_high_rom_reads':[sum(z[k][9] for k in ks) for z in [ix,iy]]}

 readsx=sum(ix[k][9] for k in complete_equal_work);readsy=sum(iy[k][9] for k in complete_equal_work)
 def apu(n):
  file=d/(n+'.ppu.tsv')
  return [[row[-2]&3,row[-1]] for row in numeric(n,'.ppu.tsv') if (row[-2]&0x40ffc0)==0x2140] if file.exists() else None
 px,py=apu(x['name']),apu(y['name'])
 def collapse(rows):
  if rows is None:return None
  out=[]
  for row in rows:
   if not out or row!=out[-1]:out.append(row)
  return out
 cpx,cpy=collapse(px),collapse(py)
 return {'strict_full_wram_register_and_path_work':metrics(strict),'strict_zero_dma_nmi_work':metrics(strict_zero),'frame_field_difference_counts':diff,'common_job_keys':len(keys),'equal_basic_input_jobs':len(basic_equal_in),
  'different_basic_output_from_equal_input':bad_basic,'equal_extended_input_jobs':len(complete_equal_in),
  'different_extended_output_from_equal_input':bad_complete,'equal_extended_work_jobs':len(complete_equal_work),
  'equal_work_elapsed_master_clocks':[cx,cy],'equal_work_reduction_percent':(1-cy/cx)*100 if cx else None,
  'equal_work_high_rom_reads':[readsx,readsy],
  'apu_command_counts':[len(px) if px is not None else None,len(py) if py is not None else None],
  'apu_commands_equal':px==py if px is not None and py is not None else None,'apu_commands_equal_after_consecutive_identical_port_write_collapse':cpx==cpy if cpx is not None and cpy is not None else None,'apu_collapsed_command_counts':[len(cpx) if cpx is not None else None,len(cpy) if cpy is not None else None],
  'apu_shared_prefix_equal':px[:min(len(px),len(py))]==py[:min(len(px),len(py))] if px is not None and py is not None else None,
  'dma_equal_extended_work_jobs':sum(ix[k][7]==iy[k][7] for k in complete_equal_work),'zero_dma_nmi_extended_work_jobs':sum(ix[k][7]==iy[k][7]==ix[k][8]==iy[k][8]==0 for k in complete_equal_work),'dma_nmi_equal_extended_work_elapsed_clocks':[sum(rows[k][4] for k in complete_equal_work if ix[k][7:9]==iy[k][7:9]) for rows in [ix,iy]],'zero_dma_nmi_extended_work_elapsed_clocks':[sum(rows[k][4] for k in complete_equal_work if ix[k][7]==iy[k][7]==ix[k][8]==iy[k][8]==0) for rows in [ix,iy]],'path_hash_available':all(len(ix[k])>=16 and len(iy[k])>=16 for k in complete_equal_work) if complete_equal_work else False,'equal_instruction_path_jobs':sum(len(ix[k])>=16 and len(iy[k])>=16 and ix[k][14:16]==iy[k][14:16] for k in complete_equal_work),'equal_full_wram_without_stack_input_jobs':sum(len(ix[k])>=18 and len(iy[k])>=18 and ix[k][16]==iy[k][16] and ix[k][12]==iy[k][12] for k in keys),'different_full_wram_without_stack_output_given_equal_input':[list(k) for k in keys if len(ix[k])>=18 and len(iy[k])>=18 and ix[k][16]==iy[k][16] and ix[k][12]==iy[k][12] and ix[k][17]!=iy[k][17]],
  'notes':'Full-WRAM equality also requires equal input-register digest; only stack page 1D00..1DFF is excluded. Job identity uses routine entry, logical update counter and ordinal. Basic digest is WRAM0200..11DF; extended also checks WRAM1E00..1FFF and A/X/Y/S/D/DB/P. Elapsed routine clocks include concurrent DMA/refresh; unmatched or unequal-input jobs are excluded from equal-work speed claims.'}
variants={kind:get(a.prefix+'-'+kind) for kind in ['original','control','fast']}
report={'name':a.name,'variants':{k:v['summary'] for k,v in variants.items()},'original_vs_control':pair(variants['original'],variants['control']),'original_vs_fast':pair(variants['original'],variants['fast']),'control_vs_fast':pair(variants['control'],variants['fast'])}
report['basic_invariants']={k: v['summary']['return_pc_mismatches']==0 and v['summary']['return_checks']==v['summary']['job_count'] and int(v['summary']['end']['high_rom_other'])==0 for k,v in variants.items()}
report['release_gates']={'all_basic_invariants':all(report['basic_invariants'].values()),'slow_control_exact':not any(report['original_vs_control']['frame_field_difference_counts'].values()),'slow_control_apu_exact_or_redundant_poll_equivalent':report['original_vs_control']['apu_commands_equal'] is not False or (report['original_vs_control']['apu_commands_equal_after_consecutive_identical_port_write_collapse'] is True and report['original_vs_control']['frame_field_difference_counts']['audio_hash']==0 and report['original_vs_control']['frame_field_difference_counts']['audio_samples']==0),'fast_extended_output_equal_given_equal_observed_input':not report['original_vs_fast']['different_extended_output_from_equal_input'],'control_fast_extended_output_equal_given_equal_observed_input':not report['control_vs_fast']['different_extended_output_from_equal_input']}
for pair_name in ['original_vs_control','original_vs_fast','control_vs_fast']:
 report['release_gates'][pair_name+'_full_wram_output_equal_when_observed_input_and_registers_equal']=not report[pair_name]['different_full_wram_without_stack_output_given_equal_input']
for k,v in variants.items():
 prov=json.loads((r/'results'/(v['name']+'-provenance.json')).read_text());report['release_gates'][k+'_complete_requested_frames']=v['summary']['frames']==prov['frames'] and prov['exit_code']==0
report['release_gate_pass']=all(report['release_gates'].values())
path=r/'results'/(a.name+'-comparison.json');path.write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({'name':a.name,'basic_invariants':report['basic_invariants'],'control_diffs':report['original_vs_control']['frame_field_difference_counts'],'fast_diffs':report['original_vs_fast']['frame_field_difference_counts'],'common_jobs':report['original_vs_fast']['common_job_keys'],'equal_extended_work':report['original_vs_fast']['equal_extended_work_jobs'],'equal_work_reduction':report['original_vs_fast']['equal_work_reduction_percent'],'bad_complete':len(report['original_vs_fast']['different_extended_output_from_equal_input'])}))
if not report['release_gate_pass']:raise SystemExit('Comparison gate failed: '+', '.join(k for k,v in report['release_gates'].items() if not v))
