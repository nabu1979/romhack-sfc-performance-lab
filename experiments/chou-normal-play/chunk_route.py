from pathlib import Path
import os,sys,subprocess
R=Path(__file__).resolve().parent
prefix,rom,end,step=sys.argv[1:5];prev=sys.argv[5]if len(sys.argv)>5 else None
for n in range(int(step),int(end)+1,int(step)):
 name=f'{prefix}_{n}';cmd=[sys.executable,str(R/'run.py'),name,step,'idle']
 if prev:cmd.append(prev)
 subprocess.run(cmd,env={**os.environ,'CHOU_ROM':rom},check=True);prev=name
