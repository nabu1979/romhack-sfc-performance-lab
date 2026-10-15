#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Aggregate passive Stage6 profiles; never treat budget models as measured ports."""
import argparse,csv,hashlib,json,math,statistics
from pathlib import Path
NAMES=['opening-current-v2','dense-current-v2','opening-v01-v2','opening-scpu-control-v2']
FRAME_MC=357368

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def summarize(root):
 out={'schema_version':1,'frame_budget_mc':FRAME_MC,'frame_budget_note':'NTSC nominal 262 lines x1364 clocks minus short-line adjustment; measured elapsed per video frame ~357366. Actual accepted-NMI interval can vary slightly.','counterfactuals_are_not_emulated_results':True,'windows':{}}
 for name in NAMES:
  p=root/'private'/name
  rows=[{k:int(v) for k,v in r.items()} for r in csv.DictReader(p.with_suffix('.update-costs.csv').open())]
  log=(root/'results'/(name+'.resources.log')).read_text().splitlines()
  m=json.loads(next(x for x in reversed(log) if x.startswith('{')));m.pop('oam_times')
  phase=json.loads(p.with_suffix('.phases.json').read_text())
  count=min(280,len(rows));r=rows[:count]
  means={k:statistics.mean(x[k] for x in r) for k in r[0] if k.endswith('_mc')}
  totals=[x['elapsed_mc']+x['prologue_mc'] for x in r]
  prediction=[math.ceil(t/FRAME_MC)-1 for t in totals]
  scenarios={
   'measured_cost_unchanged':lambda x:0,
   'ideal_zero_oam_total':lambda x:x['oam_mc'],
   'ideal_zero_collision':lambda x:x['collision_mc'],
   'hypothetical_collision_3x_no_new_overhead':lambda x:x['collision_mc']*2/3,
   'hypothetical_dispatch_3x_no_new_overhead':lambda x:x['dispatch_mc']*2/3,
   'hypothetical_dispatch_3x_and_remove_oam_dma_instructions':lambda x:x['dispatch_mc']*2/3+x['oam_dma_instruction_mc'],
  }
  models={label:{'within_one_frame':sum(t-f(x)<=FRAME_MC for x,t in zip(r,totals)),'outside_one_frame':sum(t-f(x)>FRAME_MC for x,t in zip(r,totals)),'mean_mc':statistics.mean(t-f(x) for x,t in zip(r,totals)),'max_mc':max(t-f(x) for x,t in zip(r,totals))} for label,f in scenarios.items()}
  out['windows'][name]={'whole_600_frames':m,'phase_accounting':phase,'complete_updates':len(rows),'prefix_updates':count,'prefix_mean_mc':means,'prefix_total_mean_mc':statistics.mean(totals),'prefix_total_max_mc':max(totals),'prefix_nested_nmis':sum(x['nested_nmis'] for x in r),'budget_prediction_mismatch_count':sum(p!=x['nested_nmis'] for p,x in zip(prediction,r)),'analytical_budget_only':models,'private_asset_sha256':{ext:sha(p.with_suffix(ext)) for ext in ['.wram','.iram','.ppm','.state']},'guards':json.loads(p.with_suffix('.guards.json').read_text())}
 # Compare all three actual ROM variants over precisely the same first279 updates.
 out['same_first_279_updates']={}
 for name in ['opening-current-v2','opening-v01-v2','opening-scpu-control-v2']:
  p=root/'private'/name;r=[{k:int(v) for k,v in x.items()} for x in csv.DictReader(p.with_suffix('.update-costs.csv').open())][:279]
  out['same_first_279_updates'][name]={'mean_nmi_to_release_mc':statistics.mean(x['elapsed_mc']+x['prologue_mc'] for x in r),'mean_dispatch_mc':statistics.mean(x['dispatch_mc'] for x in r),'mean_oam_mc':statistics.mean(x['oam_mc'] for x in r),'mean_collision_mc':statistics.mean(x['collision_mc'] for x in r),'nested_nmis':sum(x['nested_nmis'] for x in r)}
 return out
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('root',type=Path);p.add_argument('output',type=Path);a=p.parse_args();a.output.write_text(json.dumps(summarize(a.root),indent=2)+'\n')
