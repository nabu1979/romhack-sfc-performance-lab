import subprocess,json
from pathlib import Path
for t in [0,4,8,12]:
 for mask in [16384,18688]:
  n=f'df-m-{t}-{mask}';s=[[t,t+40,mask]]
  subprocess.run(['python3','tools/run_route.py',n,'df-sixbar','60',json.dumps(s)],stdout=subprocess.DEVNULL,check=True)
  b=Path(f'private/{n}.wram').read_bytes();w=lambda a:int.from_bytes(b[a:a+2],'little');print(n,w(0x13f4),w(0x586),w(0x54a),[(w(a+6),w(a+10),w(a+14),w(a+16),w(a+18))for a in range(0x600,0xa00,0x40)if w(a+16)],flush=True)
