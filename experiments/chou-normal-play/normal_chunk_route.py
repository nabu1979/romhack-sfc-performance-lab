from pathlib import Path
import os,sys,subprocess
R=Path(__file__).resolve().parent
prefix,rom,prev=sys.argv[1:4]
phases=[('startA','start'),('startB','start'),('idleA','idle'),('idleB','idle'),('idleC','idle'),('rush','rush'),('recoverA','idle'),('recoverB','idle')]
for phase,inp in phases:
 masks={int(a):int(b) for a,b in (line.split() for line in (R/'private'/f'{inp}.txt').read_text().splitlines())}
 for off in range(0,600,150):
  inpname=f'{prefix}_{phase}_input{off}';(R/'private'/f'{inpname}.txt').write_text(''.join(f'{f-off} {m}\n' for f,m in masks.items()if off<=f<off+150))
  name=f'{prefix}_{phase}_{off+150}';subprocess.run([sys.executable,str(R/'run.py'),name,'150',inpname,prev],env={**os.environ,'CHOU_ROM':rom},check=True);prev=name
