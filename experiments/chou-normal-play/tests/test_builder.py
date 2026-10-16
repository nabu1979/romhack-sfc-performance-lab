"""Negative tests need no proprietary input. Positive reproducibility takes --source."""
from pathlib import Path
import tempfile,subprocess,sys,hashlib,argparse,os
p=argparse.ArgumentParser();p.add_argument('--source',type=Path);a=p.parse_args()
builder=Path(__file__).resolve().parents[1]/'tools/build_chou_fastrom.py'
with tempfile.TemporaryDirectory()as tmp:
 t=Path(tmp);src=t/'invalid.sfc';out=t/'out.sfc';src.write_bytes(bytes(1048576))
 for opts in [[],['-O']]:
  r=subprocess.run([sys.executable,*opts,str(builder),str(src),str(out)],capture_output=True)
  assert r.returncode!=0 and not out.exists()
 if a.source:
  original=a.source.read_bytes()
  for control,expected in [(False,'be1abb3b6e80610bc871757d24853fcc42df9f94f569a41ff1a1a09cb016eff6'),(True,'eb8d1af577c03ca20988d99627a3a47d83d15305abf2f246519730bf90b332dd')]:
   subprocess.run([sys.executable,str(builder),str(a.source),str(out)]+(['--slow-control']if control else[]),check=True)
   b=out.read_bytes();assert len(b)==len(original)==1048576;assert hashlib.sha256(b).hexdigest()==expected
   assert int.from_bytes(b[0x7fde:0x7fe0],'little')==sum(b)&65535
   out.unlink();out.with_suffix('.build.json').unlink()
  copy=t/'valid-copy.sfc';copy.write_bytes(original);linked=t/'hardlink.sfc';os.link(copy,linked)
  r=subprocess.run([sys.executable,str(builder),str(copy),str(linked)],capture_output=True)
  assert r.returncode!=0 and copy.read_bytes()==original
  assert a.source.read_bytes()==original
print('PASS')
