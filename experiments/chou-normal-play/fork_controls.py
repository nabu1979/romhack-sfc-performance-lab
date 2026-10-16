from pathlib import Path
import subprocess,os,sys,time
R=Path(__file__).resolve().parent
prefix,rom,base,waitfor=sys.argv[1:5]
while not (R/'private/runs'/f'{waitfor}.state').exists():time.sleep(5)
for label,inp in [('pause','pause'),('advance','advance')]:
 prev=base;masks={int(a):int(b)for a,b in(line.split()for line in(R/'private'/f'{inp}.txt').read_text().splitlines())}
 for off in range(0,600,150):
  stem=f'{prefix}_{label}_in{off}';(R/'private'/f'{stem}.txt').write_text(''.join(f'{f-off} {v}\n'for f,v in masks.items()if off<=f<off+150))
  name=f'{prefix}_{label}_{off+150}';subprocess.run([sys.executable,str(R/'run.py'),name,'150',stem,prev],env={**os.environ,'CHOU_ROM':rom},check=True);prev=name
