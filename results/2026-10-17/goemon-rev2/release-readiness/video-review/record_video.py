from pathlib import Path
import json,subprocess,os,sys,hashlib,csv
out=Path('/tmp/goemon-video-review');rec=Path('/workspace/scratch/879b949cdddc/goemon-release-validation/experiments/goemon-rev2/recovery');results=[]
for scene,folder,prefix in [('night','/tmp/goemon-night-recheck-20261017','night'),('pause','/tmp/goemon-raster-20261017','pausehold')]:
 for rom in ['source','fast']:
  old=Path(folder)/f'{prefix}-{rom}.inputs.json';meta=json.loads(old.read_text());cmd=meta['argv'];name=f'{scene}-{rom}';dest=out/'private'/name;dest.mkdir(exist_ok=True);cmd[0]=str(out/'private/goemon-video-probe');cmd[5]=str(dest/name)
  env={**os.environ,**meta['environment'],'SFC_VIDEO_CAPTURE':'1'}
  record=dict(argv=cmd,environment={k:v for k,v in env.items() if k.startswith('SFC_')},sha256={f:hashlib.sha256(Path(f).read_bytes()).hexdigest() for f in cmd if Path(f).is_file()},reference_manifest=str(old))
  (out/'evidence'/f'{name}.inputs.json').write_text(json.dumps(record,indent=2)+'\n')
  subprocess.run([sys.executable,str(rec/'run_bounded.py'),'--record',str(out/'evidence'/f'{name}.run.json'),'--',*cmd],env=env,check=True,stdout=subprocess.DEVNULL)
  av=Path(cmd[5]+'.av.csv').read_bytes();ref=Path(folder)/f'{prefix}-{rom}.av.csv';same=av==ref.read_bytes();frames=len(list(dest.glob('*.frame-*.ppm')))
  results.append(dict(name=name,all_av_bytes_equal_reference=same,frames=frames));print(results[-1],flush=True);assert same and frames==int(cmd[4])
(out/'evidence/observer-equivalence.json').write_text(json.dumps(results,indent=2)+'\n')
