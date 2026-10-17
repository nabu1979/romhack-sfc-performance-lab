import hashlib,json,sys,zipfile
from pathlib import Path
p=Path('goemon-delivery-v02-20261017');sys.path.insert(0,str(p/'package'))
from build_patch import build
source=(p/'private/source.sfc').read_bytes();target=(p/'private/Goemon-Rev2-FastROM-v0.2.sfc').read_bytes();patch=(p/'package/Goemon-Rev2-FastROM-v0.2.ips').read_bytes()
a=bytearray(source);i=5;assert patch[:5]==b'PATCH'
while patch[i:i+3]!=b'EOF':
 at=int.from_bytes(patch[i:i+3],'big');n=int.from_bytes(patch[i+3:i+5],'big');i+=5
 if n: a[at:at+n]=patch[i:i+n];i+=n
 else:
  n=int.from_bytes(patch[i:i+2],'big');a[at:at+n]=patch[i+2:i+3]*n;i+=3
assert bytes(a)==target==build(source)
archives=[]
for z in p.glob('*.zip'):
 with zipfile.ZipFile(z) as f:
  assert f.testzip() is None
  archives.append({'filename':z.name,'bytes':z.stat().st_size,'sha256':hashlib.sha256(z.read_bytes()).hexdigest(),'files':len(f.namelist()),'crc_pass':True})
r={'source_sha256':hashlib.sha256(source).hexdigest(),'candidate_sha256':hashlib.sha256(target).hexdigest(),'builder_reproduced':True,'independent_ips_reconstruction':True,'changed_offsets':[i for i,(x,y) in enumerate(zip(source,target)) if x!=y],'archives':archives}
Path('goemon-release-validation/artifact-recheck.json').write_text(json.dumps(r,indent=2)+'\n');print(json.dumps(r,indent=2))
