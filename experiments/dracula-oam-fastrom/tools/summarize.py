import csv,json,hashlib
from pathlib import Path
root=Path(__file__).resolve().parents[1]
def rows(n):return list(csv.DictReader((root/f'private/{n}.av.csv').open()))
def jobs(n):return [list(map(int,l.split())) for l in (root/f'private/{n}.oam.tsv').read_text().splitlines()]
def compare(a,b):
 x,y=rows(a),rows(b);p,q=jobs(a),jobs(b)
 assert len(x)==len(y) and len(p)==len(q)
 return {'frames':len(x),'video_hash_mismatches':sum(v['video']!=w['video'] for v,w in zip(x,y)), 'oam_calls':len(p),'oam_output_hash_mismatches':sum(v[3]!=w[3] for v,w in zip(p,q)), 'oam_master_clocks_source':sum(v[2] for v in p),'oam_master_clocks_candidate':sum(v[2] for v in q),'normal_nmi_source':int(x[-1]['normal_nmi']),'normal_nmi_candidate':int(y[-1]['normal_nmi']),'busy_nmi_source':int(x[-1]['busy_nmi']),'busy_nmi_candidate':int(y[-1]['busy_nmi']),'audio_hash_mismatches':sum(v['audio_hash']!=w['audio_hash'] for v,w in zip(x,y))}
r={'source_sha256':hashlib.sha256((root/'private/original.sfc').read_bytes()).hexdigest(),'fast_sha256':hashlib.sha256((root/'private/fast.sfc').read_bytes()).hexdigest(),'cold_title_source_fast':compare('source-demo','fast-demo'),'cold_title_source_control':compare('source-demo','control-demo'),'matched_basic_source_fast':compare('basic-source','basic-fast'),'matched_basic_source_control':compare('basic-source','basic-control'),'scope':'2400-frame cold boot/title; normal name entry and stage 1-1; movement, jump, whip, pause/unpause; 300-frame shared-state comparison. No whole-game test.'}
r['pause_check']={'paused_frames_155_204_unique_video_hashes':len({x['video'] for x in rows('basic-fast')[155:205]}),'resumed_frames_220_259_unique_video_hashes':len({x['video'] for x in rows('basic-fast')[220:260]})}
(root/'results/summary.json').write_text(json.dumps(r,indent=2)+'\n');print(json.dumps(r,indent=2))
