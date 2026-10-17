import os,sys,subprocess,hashlib,json,csv
from pathlib import Path
r=Path(__file__).resolve().parents[1];out={}
for k,m in [('original','0'),('control','0'),('fast','1')]:
 stem='all-off-a-chain-'+k;record=r/f'results/{stem}-run.json'
 if record.exists():raise SystemExit('Refusing overwrite '+stem)
 env={**os.environ,'SFC_ALL_OBSERVERS_OFF':'1','SFC_TEST_MEMSEL':m}
 cmd=[sys.executable,str(r.parent/'goemon-rev2/recovery/run_bounded.py'),'--record',str(record),'--',str(r/'private-unobserved/dracula-probe'),str(r/f'private/{k}.sfc'),str(r/'tools/manifest.bml'),str(r/'private/ipl.rom'),'1270',str(r/f'private/{stem}'),str(r/'tools/late-a-replay.inputs.txt'),str(r/'private/simon-entry-A-1.state')]
 subprocess.run(cmd,env=env,check=True)
 a=list(csv.DictReader((r/f'private/late-cmp-a-chain-{k}.av.csv').open()));b=list(csv.DictReader((r/f'private/{stem}.av.csv').open()))
 out[k]={'frames':len(b),'video_audio_rows_equal':len(a)==len(b) and all([x[c] for c in ['video','audio_hash','audio_samples']]==[y[c] for c in ['video','audio_hash','audio_samples']] for x,y in zip(a,b)),'lowram_equal':(r/f'private/late-cmp-a-chain-{k}.lowram').read_bytes()==(r/f'private/{stem}.lowram').read_bytes(),'state_equal':(r/f'private/late-cmp-a-chain-{k}.state').read_bytes()==(r/f'private/{stem}.state').read_bytes(),'instruction_transfer_memory_hooks':'all null'}
(r/'results/all-off-observer-comparison.json').write_text(json.dumps({'new_probe_sha256':hashlib.sha256((r/'private-unobserved/dracula-probe').read_bytes()).hexdigest(),'builds':out},indent=2)+'\n');print(json.dumps(out))
