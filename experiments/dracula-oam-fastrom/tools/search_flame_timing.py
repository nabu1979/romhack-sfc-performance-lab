import subprocess,json,sys
from pathlib import Path
r=Path(__file__).resolve().parents[1];state,prefix=sys.argv[1:3];rows=[]
for move in [0,12,25]:
 for t in [108,118,128,138]:
  n=f'{prefix}-{move}-{t}';s=([[0,move,512]] if move else [])+[[t,t+3,18432],[t+27,t+30,18432],[t+54,t+57,18432]]
  subprocess.run([sys.executable,str(r/'tools/run_route.py'),n,state,'260',json.dumps(s)],check=True,stdout=subprocess.DEVNULL)
  b=(r/f'private/{n}.wram').read_bytes();w=lambda a:int.from_bytes(b[a:a+2],'little');row={'name':n,'player_hp':w(0x13f4),'boss_hp':w(0x586),'x':w(0x54a),'boss_x':w(0x58a),'fires':sum(w(a+16)==4 for a in range(0x5c0,0xf00,0x40))};rows.append(row);print(row,flush=True)
(r/f'results/{prefix}-search.json').write_text(json.dumps(rows,indent=2))
