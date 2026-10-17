"""Replay a published ordinary-input ancestry using the owner's original ROM.
No external save state or RAM edits; checkpoints are generated from cold boot.
"""
import os,sys,json,hashlib,subprocess
from pathlib import Path
r=Path(__file__).resolve().parents[1];p=Path(sys.argv[1]);d=json.loads(p.read_text());target=d['target'];out=r/'private'/('replay-'+target);out.mkdir(exist_ok=False);rows=[];source='-'
for i,step in enumerate(d['normal_input_steps']):
 inp=r/step['input'];assert hashlib.sha256(inp.read_bytes()).hexdigest()==step['input_sha256'];stem=out/step['state'];record=r/f'results/replay-{target}-{i:02d}-run.json'
 env={k:v for k,v in os.environ.items() if k not in ['SFC_TEST_MEMSEL','SFC_OBSERVER_OFF','SFC_AUDIO_RAW','SFC_PPU_TRACE','SFC_APU_ONLY']}
 if source!='-':env['SFC_TEST_MEMSEL']='0'
 cmd=[sys.executable,str(r.parent/'goemon-rev2/recovery/run_bounded.py'),'--record',str(record),'--',str(r/'private-next/dracula-probe'),str(r/'private/original.sfc'),str(r/'tools/manifest.bml'),str(r/'private/ipl.rom'),str(step['frames']),str(stem),str(inp),source]
 subprocess.run(cmd,env=env,check=True,stdout=subprocess.DEVNULL);source=str(stem)+'.state';sha=hashlib.sha256(Path(source).read_bytes()).hexdigest();row={'step':step['state'],'state_sha256':sha,'reference_state_sha256':step['state_sha256'],'state_equal':sha==step['state_sha256']};rows.append(row);print(json.dumps(row),flush=True)
 # Preserve any mismatch as evidence; later states are still replayed normally.
(r/f'results/replay-{target}-summary.json').write_text(json.dumps({'cold_start':True,'all_states_equal':all(x['state_equal'] for x in rows),'steps':rows},indent=2)+'\n')
