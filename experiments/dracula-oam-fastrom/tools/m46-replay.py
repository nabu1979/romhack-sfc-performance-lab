import sys,json,subprocess
from pathlib import Path
name,source,*refs=sys.argv[1:]
segments=[];off=0
for ref in refs:
 j=json.loads(Path('results/'+ref+'-run.json').read_text()); frames=int(j['argv'][4]); lines=Path('tools/'+ref+'.inputs.txt').read_text().splitlines()
 for line in lines:
  f,m=map(int,line.split());segments.append([off+f,off+f+1,m])
 off+=frames
subprocess.run(['python3','tools/run_route.py',name,source,str(off),json.dumps(segments)],check=True)
