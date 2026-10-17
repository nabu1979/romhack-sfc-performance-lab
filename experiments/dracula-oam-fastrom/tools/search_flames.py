import subprocess,json,sys
from pathlib import Path
r=Path(__file__).resolve().parents[1];rows=[]
for t in [100,120,140]:
 for direction in [2048,2560,2304]:
  for jump in [False,True]:
   n=f'final-flames-{t}-{direction}-{int(jump)}';s=[]
   if jump:s.append([t,t+3,32768])
   s += [[t+8,t+11,16384+direction],[t+35,t+38,16384+direction],[t+62,t+65,16384+direction]]
   subprocess.run([sys.executable,str(r/'tools/run_route.py'),n,'final-cycle6b','260',json.dumps(s)],check=True,stdout=subprocess.DEVNULL)
   b=(r/f'private/{n}.wram').read_bytes();w=lambda a:int.from_bytes(b[a:a+2],'little');row={'name':n,'player_hp':w(0x13f4),'boss_hp':w(0x586),'x':w(0x54a),'boss_x':w(0x58a),'fires':sum(w(a+16)==4 for a in range(0x5c0,0xf00,0x40))};rows.append(row);print(row,flush=True)
(r/'results/final-flames-search.json').write_text(json.dumps(rows,indent=2))
