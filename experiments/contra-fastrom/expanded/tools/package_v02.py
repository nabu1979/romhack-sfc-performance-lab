#!/usr/bin/env python3
"""Owner-private ROM bundle and ROM-free patch bundle, with exact roundtrip checks."""
import argparse,base64,hashlib,importlib.util,json,zipfile
from pathlib import Path
from build_revision import build

def make_ips(source,target):
 out=bytearray(b'PATCH');i=0
 while i<len(source):
  if source[i]==target[i]:i+=1;continue
  start=i
  while i<len(source) and source[i]!=target[i] and i-start<65535:i+=1
  out+=start.to_bytes(3,'big')+(i-start).to_bytes(2,'big')+target[start:i]
 return bytes(out+b'EOF')
def apply_ips(source,patch):
 if patch[:5]!=b'PATCH':raise ValueError('IPS header')
 out=bytearray(source);p=5
 while patch[p:p+3]!=b'EOF':
  off=int.from_bytes(patch[p:p+3],'big');n=int.from_bytes(patch[p+3:p+5],'big');p+=5
  if not n or off+n>len(out) or p+n>len(patch):raise ValueError('IPS range')
  out[off:off+n]=patch[p:p+n];p+=n
 if p+3!=len(patch):raise ValueError('IPS trailing data')
 return bytes(out)
def main():
 p=argparse.ArgumentParser();p.add_argument('source',type=Path);p.add_argument('output',type=Path);p.add_argument('--base-builder',type=Path,required=True);a=p.parse_args();r=Path(__file__).resolve().parents[1]
 summary=json.loads((r/'results/release-summary.json').read_text())
 if not summary['release_gate_pass']:raise SystemExit('Release gate is not complete')
 spec=importlib.util.spec_from_file_location('base',a.base_builder);base=importlib.util.module_from_spec(spec);spec.loader.exec_module(base)
 original=a.source.read_bytes();target=build(original,base.build);patch=make_ips(original,target);assert apply_ips(original,patch)==target
 h=lambda b:hashlib.sha256(b).hexdigest()
 if h(target)!=summary['candidate_sha256']:raise SystemExit('Release hash mismatch')
 a.output.mkdir(parents=True,exist_ok=False)
 files={'Contra Spirits (Japan) - FastROM v0.2.ips':patch,'README-ja.txt':(r/'README-ja.txt').read_bytes(),'EXPANDED-VALIDATION.md':(r/'EXPANDED-VALIDATION.md').read_bytes(),'RESULTS-GUIDE.md':(r/'RESULTS-GUIDE.md').read_bytes(),'release-summary.json':(r/'results/release-summary.json').read_bytes(),'build_revision.py':(r/'tools/build_revision.py').read_bytes(),'build_patch.py':a.base_builder.read_bytes()}
 artifacts=[]
 for kind in ['patch-only','private-playable']:
  content=dict(files)
  if kind=='private-playable':content['Contra Spirits (Japan) - FastROM v0.2.sfc']=target
  path=a.output/('Contra-Spirits-JP-FastROM-v0.2-'+kind+'.zip')
  with zipfile.ZipFile(path,'x',compression=zipfile.ZIP_DEFLATED) as z:
   for name,data in sorted(content.items()):
    info=zipfile.ZipInfo(name,(2026,10,18,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED;info.external_attr=0o600<<16;z.writestr(info,data)
  with zipfile.ZipFile(path) as z:assert z.testzip() is None and set(z.namelist())==set(content) and all(z.read(n)==b for n,b in content.items())
  raw=path.read_bytes();artifacts.append({'filename':path.name,'bytes':len(raw),'sha256':h(raw),'md5':hashlib.md5(raw).hexdigest(),'rom_included':kind=='private-playable','members':{n:{'bytes':len(b),'sha256':h(b)} for n,b in content.items()}})
 result={'source_sha256':h(original),'candidate_sha256':h(target),'source_file_still_unchanged':a.source.read_bytes()==original,'ips_roundtrip_exact':True,'changed_bytes':sum(x!=y for x,y in zip(original,target)),'artifacts':artifacts}
 (a.output/'delivery-manifest.json').write_text(json.dumps(result,indent=2)+'\n')
 (r/'results/patch-v02.json').write_text(json.dumps({'format':'IPS','base64':base64.b64encode(patch).decode(),'sha256':h(patch),'bytes':len(patch),'source_sha256':h(original),'target_sha256':h(target)},indent=2)+'\n');print(json.dumps(result,indent=2))
if __name__=='__main__':main()
