import subprocess,json
from pathlib import Path
for t in [180,190,200,210]:
 for direction in [2048,2560]:
  n=f'df-f2-{t}-{direction}';s=[[90,183,256],[t,t+3,16384+direction],[t+27,t+60,256]]
  subprocess.run(['python3','tools/run_route.py',n,'df-clear5','300',json.dumps(s)],stdout=subprocess.DEVNULL,check=True)
  b=Path(f'private/{n}.wram').read_bytes();w=lambda a:int.from_bytes(b[a:a+2],'little');print(n,w(0x13f4),w(0x586),w(0x54a),w(0x58a),[(w(a+10),w(a+14),w(a+18))for a in [0x600,0x640]if w(a+16)==4],flush=True)
