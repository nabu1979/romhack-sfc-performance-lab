from pathlib import Path
import os,sys,subprocess,hashlib,json
R=Path(__file__).resolve().parent
name,frames,inp=sys.argv[1:4];state=sys.argv[4] if len(sys.argv)>4 else None
if state:os.environ['SFC_RESUME_STATE']=str(R/'private/runs'/f'{state}.state')
os.environ['SFC_PROFILE']='1'
cmd=[str(R/'private'/os.environ.get('CHOU_PROBE','chou-probe-v7')),str(R/'private'/os.environ.get('CHOU_ROM','source.sfc')),str(R/'repo/experiments/sa1-profile-runtime/source'/os.environ.get('CHOU_MANIFEST','lorom-1m.bml')),str(R/'private/ipl.rom'),frames,str(R/'private/runs'/name),str(R/'private'/f'{inp}.txt'),'capture','ffffff','ffffff','0','-']
files={'rom':cmd[1],'manifest':cmd[2],'ipl':cmd[3],'input':cmd[6],'probe':cmd[0],'probe_source':str(R/'source'/os.environ.get('CHOU_PROBE_SOURCE','chou-probe-v7.cpp')),'driver':str(Path(__file__))}
if state:files['resume']=os.environ['SFC_RESUME_STATE']
(R/'resources'/f'{name}.inputs.json').write_text(json.dumps({'files':{k:{'path':v,'sha256':hashlib.sha256(Path(v).read_bytes()).hexdigest(),'size':Path(v).stat().st_size} for k,v in files.items()},'observer_environment':{k:v for k,v in os.environ.items()if k.startswith(('CHOU_','SFC_'))},'argv':cmd},indent=2)+'\n')
subprocess.run([sys.executable,os.environ.get('CHOU_BOUNDED_RUNNER',str(R/'repo/experiments/sa1-profile-runtime/tools/run_bounded.py')),'--record',str(R/'resources'/f'{name}.json'),'--',*cmd],check=True)
