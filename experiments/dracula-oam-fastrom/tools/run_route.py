import sys,os,json,subprocess
from pathlib import Path
root=Path(__file__).resolve().parents[1]
name,state,frames=sys.argv[1:4];frames=int(frames);kind=os.environ.get('ROM_KIND','original');p=root/f'tools/{name}.inputs.txt'
segments=json.loads(sys.argv[4]);inputs={}
for start,end,mask in segments:
 for i in range(start,end):inputs[i]=mask
p.write_text(''.join(f'{i} {v}\n' for i,v in sorted(inputs.items())))
env={**os.environ,'SFC_SNAP_STEP':os.environ.get('SFC_SNAP_STEP','60'),'SFC_TEST_MEMSEL':os.environ.get('SFC_TEST_MEMSEL','1' if kind=='fast' else '0')}
cmd=[sys.executable,str(root.parent/'goemon-rev2/recovery/run_bounded.py'),'--record',str(root/f'results/{name}-run.json'),'--',str(root/'private-next/dracula-probe'),str(root/f'private/{kind}.sfc'),str(root/'tools/manifest.bml'),str(root/'private/ipl.rom'),str(frames),str(root/f'private/{name}'),str(p),str(root/f'private/{state}.state')]
subprocess.run(cmd,check=True,env=env)
