import subprocess,json,sys
from pathlib import Path
r=Path(__file__).resolve().parents[1];state=sys.argv[1];prefix=sys.argv[2];frames=int(sys.argv[3]);cases={}
for name,mask in [('left',16896),('right',16640),('up',18432),('upleft',18944),('upright',18688),('down',17408)]:
 cases[name]=[[2,frames,mask]]
for name,mask in [('pulseleft',16896),('pulseright',16640),('pulseup',18432)]:cases[name]=[[i,i+2,mask] for i in range(2,frames-2,24)]
rows=[]
for k,s in cases.items():
 n=prefix+'-'+k;subprocess.run([sys.executable,str(r/'tools/run_route.py'),n,state,str(frames),json.dumps(s)],check=True,stdout=subprocess.DEVNULL)
 b=(r/f'private/{n}.wram').read_bytes();w=lambda a:int.from_bytes(b[a:a+2],'little');rows.append({'name':n,'player_hp':w(0x13f4),'boss_hp':w(0x586),'player_x':w(0x54a),'boss_x':w(0x58a),'boss_phase':w(0x592)});print(rows[-1],flush=True)
(r/f'results/{prefix}-search.json').write_text(json.dumps(rows,indent=2))
