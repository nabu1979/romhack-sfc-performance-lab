import json,sys,hashlib
from pathlib import Path
end,out=sys.argv[1:];chain=[];cur=end
while Path('results/'+cur+'-run.json').exists():
 j=json.loads(Path('results/'+cur+'-run.json').read_text());a=j['argv'];source=Path(a[-1]).stem
 b=Path('private/'+cur+'.lowram').read_bytes()[-8192:]
 chain.append(dict(name=cur,source=source,frames=int(a[4]),input='tools/'+cur+'.inputs.txt',state='private/'+cur+'.state',rom=Path(a[1]).name,end={k:int.from_bytes(b[o:o+2],'little') for k,o in [('x',0x54a),('y',0x54e),('hp',0x13f4),('boss_hp',0x13f6),('room',0x86)]}))
 cur=source
chain.reverse();Path(out).write_text(json.dumps(dict(start=cur,end=end,total_frames=sum(x['frames'] for x in chain),segments=chain),indent=2)+'\n')
