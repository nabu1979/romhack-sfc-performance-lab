#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Reproduce two additional source contracts; all artifacts remain private.
The mapper/save fixtures are isolated. This never discovers or reads user saves.
"""
import argparse,json,os,subprocess,sys,hashlib
from pathlib import Path
from workspace import ROOT
p=argparse.ArgumentParser();p.add_argument('--ff6',required=True);p.add_argument('--rs1',required=True);p.add_argument('--ipl',required=True);p.add_argument('--probe',required=True);p.add_argument('--out',required=True);a=p.parse_args();w=Path(a.out).resolve();assert not w.exists(),'new output directory required'
for n in ['private','resources','evidence']:(w/n).mkdir(parents=True)
inputs={n:str(Path(getattr(a,n)).resolve()) for n in ['ff6','rs1']};manifest=w/'private/source-inputs.json';manifest.write_text(json.dumps(inputs));hashes={n:hashlib.sha256(Path(v).read_bytes()).hexdigest() for n,v in inputs.items()}
env={**os.environ,'SFC_DYNAMIC_WORK':str(w),'SFC_IPL':str(Path(a.ipl).resolve()),'SFC_PROBE':str(Path(a.probe).resolve())}
for script in ['run_extracted_cases.py','run_save_controls.py','probe_source_mapping.py']:
 cmd=[sys.executable,str(ROOT/'tools'/script)]+([str(manifest)] if script!='probe_source_mapping.py' else []);subprocess.run(cmd,env=env,check=True)
assert hashes=={n:hashlib.sha256(Path(v).read_bytes()).hexdigest() for n,v in inputs.items()}
record={'complete':True,'input_sha256':hashes,'source_files_unchanged':True,'probe_sha256':hashlib.sha256(Path(a.probe).read_bytes()).hexdigest(),'scope':'8 isolated mixed-width cases, 3 mapper fixtures, 6 negative save controls; no game conversion, live hook, user save, OS filesystem persistence, or performance promise'}
(w/'evidence/reproduction.json').write_text(json.dumps(record,indent=2)+'\n');print(json.dumps(record))
