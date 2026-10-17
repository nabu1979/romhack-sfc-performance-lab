from pathlib import Path
import os,sys,subprocess,json,hashlib
R=Path(__file__).resolve().parent
rom,name,frames,inp,*rest=sys.argv[1:];state=str(R/'private/runs'/f'{rest[0]}.state') if rest else '-'
cmd=[str(R/'private/goemon-probe'),str(R/'private'/f'{rom}.sfc'),str(R/'source/manifest.bml'),str(R/'private/ipl.rom'),frames,str(R/'private/runs'/name),str(R/'private'/f'{inp}.txt'),state]
p=R/'resources'/f'{name}.inputs.json';assert not p.exists()
p.write_text(json.dumps({'argv':cmd,'environment':{k:v for k,v in os.environ.items() if k.startswith('SFC_')},'sha256':{p:hashlib.sha256(Path(p).read_bytes()).hexdigest() for p in [cmd[0],cmd[1],cmd[2],cmd[3],cmd[6]]+([state] if state!='-' else [])+([os.environ['SFC_P2_INPUT']] if 'SFC_P2_INPUT' in os.environ else [])}},indent=2))
subprocess.run([sys.executable,str(R/'run_bounded.py'),'--record',str(R/'resources'/f'{name}.json'),'--',*cmd],check=True)

