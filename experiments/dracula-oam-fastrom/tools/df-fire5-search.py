import subprocess,json
from pathlib import Path
for t in [111,115,119,127,131]:
 n=f'df-f5-{t}';s=[[t,t+3,18432]]
 subprocess.run(['python3','tools/run_route.py',n,'df-attack4c','180',json.dumps(s)],stdout=subprocess.DEVNULL,check=True)
 b=Path(f'private/{n}.wram').read_bytes();w=lambda a:int.from_bytes(b[a:a+2],'little');print(n,w(0x13f4),w(0x586),w(0x54a),w(0x58a),[(w(a+10),w(a+14),w(a+18))for a in [0x600,0x640]if w(a+16)==4],flush=True)
