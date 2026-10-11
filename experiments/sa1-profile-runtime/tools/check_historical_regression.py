#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Compare deterministic outputs with a separately supplied historical checkout."""
import argparse,sys,json,subprocess,hashlib
from pathlib import Path
from workspace import ROOT
p=argparse.ArgumentParser();p.add_argument('--baseline-root',required=True);p.add_argument('--rom-dir',required=True);p.add_argument('--gradius-artifact',required=True);p.add_argument('--out',required=True);a=p.parse_args()
program='''import json,sys,hashlib
from pathlib import Path
sys.path.insert(0,str(Path(sys.argv[1])/'tools'))
from core import runtime,build_live
from build_publication_probe import build
root=Path(sys.argv[1]);roms=Path(sys.argv[2]);r=[]
for profile in sorted(root.glob('profiles/*.json')):
 p=json.loads(profile.read_text());name=p['id']
 if name.startswith(('ff6-','rs1-')):continue
 title=next(x for x in ['gradius3-jp','chou-makaimura-jp','akumajou-dracula-jp','contra-spirits-jp'] if name.startswith(x));src=(roms/(title+'.sfc')).read_bytes();image,interface,_=runtime(src,p);rec={'profile':name,'image_sha256':hashlib.sha256(image).hexdigest(),'interface_sha256':hashlib.sha256(interface).hexdigest()}
 if name=='gradius3-jp-oam-v01':b,_=build_live(src,p);rec['full_rom_sha256']=hashlib.sha256(b).hexdigest()
 if 'publication' in p:
  b,_=build(src,p,False,65535);rec['full_publication_rom_sha256']=hashlib.sha256(b).hexdigest()
 r.append(rec)
print(json.dumps(r))'''
old=json.loads(subprocess.check_output([sys.executable,'-c',program,a.baseline_root,a.rom_dir]));new=json.loads(subprocess.check_output([sys.executable,'-c',program,str(ROOT),a.rom_dir]));assert old==new
sha=hashlib.sha256(Path(a.gradius_artifact).read_bytes()).hexdigest();assert next(x['full_rom_sha256'] for x in new if x['profile']=='gradius3-jp-oam-v01')==sha
out={'passed':True,'historical_profiles_unchanged':new,'gradius_fixed_completed_artifact_sha256':sha,'scope':'exact code/image/full-ROM output regression where listed; not a fresh six-title gameplay run'};Path(a.out).write_text(json.dumps(out,indent=2)+'\n');print(json.dumps({'passed':True,'profiles':len(new)}))
