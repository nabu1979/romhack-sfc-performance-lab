from pathlib import Path
import subprocess,os,sys
R=Path(__file__).resolve().parent
pre,rom,start,end,step=sys.argv[1:];start,end,step=map(int,(start,end,step));prev=f'{pre}_{start}'
for f in range(start+step,end+1,step):
 name=f'{pre}_{f}';subprocess.run([sys.executable,str(R/'run.py'),name,str(step),'idle',prev],env={**os.environ,'CHOU_ROM':rom},check=True);prev=name
