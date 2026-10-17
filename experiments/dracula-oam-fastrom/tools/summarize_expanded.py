import json,csv
from pathlib import Path
r=Path(__file__).resolve().parents[1];rows=[]
for p in sorted((r/'results').glob('*-comparison.json')):
 d=json.loads(p.read_text())
 if d.get('instruction_observer_enabled') is False:continue
 if 'builds' not in d or not all(k in d['builds'] for k in ['original','control','fast']):continue
 a=d['builds']['original'];f=d['builds']['fast'];c=d['builds']['control']
 if 'oam_clocks' not in a:continue
 equal=all(x.get('video_diff_frames')==0 and x.get('oam_output_diffs')==0 and x.get('oam_call_count_equal',x['oam_calls']==a['oam_calls']) for x in [c,f])
 rows.append({'sample':p.stem.removesuffix('-comparison'),'frames':d['frames'],'original_normal':a.get('normal',a.get('normal_nmi')),'fast_normal':f.get('normal',f.get('normal_nmi')),'original_busy':a.get('busy',a.get('busy_nmi')),'fast_busy':f.get('busy',f.get('busy_nmi')),'fast_video_diff_frames':f['video_diff_frames'],'control_video_diff_frames':c['video_diff_frames'],'equal_video_and_oam':equal,'fast_oam_clock_saving_percent_only_equal_work':round(100*(1-f['oam_clocks']/c['oam_clocks']),4) if equal and c['oam_clocks'] else None,'raw_apu_equal_fast':f.get('apu_commands_equal'),'high_rom_other_fast':f.get('high_rom_other')})
(r/'results/expanded-comparison-index.json').write_text(json.dumps({'status':json.loads((r/'results/verification-scope.json').read_text()).get('status','in_progress'),'note':'Overlapping segment samples; do not sum frames as unique coverage. Raw APU transfer differences may be handshake repeats; see dedicated lifecycle audio analyses. Video/OAM differences can follow documented idle-time PRNG divergence.','samples':rows},indent=2)+'\n')
with (r/'results/expanded-comparison-index.csv').open('w') as f:
 w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
print(len(rows),'sample comparisons indexed')
