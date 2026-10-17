import subprocess,sys,os
from pathlib import Path
root=Path(__file__).resolve().parents[1];kind=sys.argv[1];name=sys.argv[2];frames=int(sys.argv[3]);inp=sys.argv[4] if len(sys.argv)>4 else str(root/'private/no-input.txt')
runner=Path(os.environ.get('SFC_BOUNDED_RUNNER',str(root.parent/'goemon-rev2/recovery/run_bounded.py')))
if not runner.exists():raise SystemExit('Set SFC_BOUNDED_RUNNER to the lab recovery/run_bounded.py')
cmd=[sys.executable,str(runner),'--record',str(root/f'results/{name}-run.json'),'--',str(root/'private/dracula-probe'),str(root/f'private/{kind}.sfc'),str(root/'tools/manifest.bml'),str(root/'private/ipl.rom'),str(frames),str(root/f'private/{name}'),inp,sys.argv[5] if len(sys.argv)>5 else '-']
subprocess.run(cmd,check=True,env={**os.environ,'SFC_UNIQUE':'1'})
