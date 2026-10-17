"""Read-only emulator comparisons from a shared ordinary-play continuation state."""
import os,subprocess,sys
from pathlib import Path
r=Path(os.environ.get("GOEMON_RECOVERY_ROOT", "experiments/goemon-rev2/recovery")).resolve()
stage=sys.argv[1];state=sys.argv[2];inp=sys.argv[3];frames=sys.argv[4]
for rom,memsel in [('source','0'),('control','0'),('fast','1')]:
 name=stage+'-'+rom
 subprocess.run([sys.executable,str(r/'run.py'),rom,name,frames,inp,state],check=True,env={**os.environ,'SFC_TEST_MEMSEL':memsel,'SFC_BLOCK_HASHES':'1','SFC_PPU_TRACE':'1','SFC_APU_ONLY':'1'})
