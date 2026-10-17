import json,os,subprocess,sys
from pathlib import Path
r=Path('/workspace/scratch/879b949cdddc/goemon-release-validation/experiments/goemon-rev2/recovery');o=Path('/tmp/goemon-approach-diagnosis')
for n in ['source','fast']:
 m=json.loads((r/f'resources/stage9-approachcombat-{n}.inputs.json').read_text());cmd=m['argv'];cmd[4]='43';cmd[5]=str(o/'private'/n);env={k:v for k,v in os.environ.items() if not k.startswith('SFC_')};env.update(m['environment']);env['SFC_UNIQUE']='1'
 (o/'evidence'/f'{n}.inputs.json').write_text(json.dumps({'argv':cmd,'environment':{k:v for k,v in env.items() if k.startswith('SFC_')},'original_input_hashes':m['sha256']},indent=2))
 subprocess.run([sys.executable,str(r/'run_bounded.py'),'--record',str(o/'evidence'/f'{n}.run.json'),'--',*cmd],env=env,check=True)
