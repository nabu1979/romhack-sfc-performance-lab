#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Contradictory artifact controls, separate from emulator fault injection."""
import argparse,hashlib,json,tempfile
from pathlib import Path
from workspace import ROOT
from core import runtime,ContractError
from verify_cases import verify
from check_bus_contract import compare
p=argparse.ArgumentParser();p.add_argument('--rom',required=True);p.add_argument('--capture',required=True);p.add_argument('--oracle',required=True);p.add_argument('--fixture',required=True);p.add_argument('--out',required=True);a=p.parse_args()
profile=json.loads((ROOT/'profiles/rs1-jp-rev1-opening-scatter.json').read_text());src=Path(a.rom).read_bytes();image,_,info=runtime(src,profile);k=profile['kernel'];profile['_audit_control']=info['audit']['control'];profile['_source_code']=src[k['file_offset']:k['file_offset']+k['bytes']];profile['_device_code']=bytes(image[:k['bytes']]);result=[]
for name,suffix in [('worker-output','.sa1.iram.output'),('instruction-value','.sa1.bus.tsv'),('missing-opcode-fetch','.sa1.bus.tsv'),('truncated-wram','.case0.output'),('truncated-iram','.sa1.iram.output'),('empty-bwram','.sa1.bwram.output')]:
 with tempfile.TemporaryDirectory() as td:
  base=Path(a.fixture);stem=Path(td)/'fixture'
  for f in base.parent.glob(base.name+'.*'):
   s=f.name[len(base.name):];target=Path(str(stem)+s)
   if s==suffix:
    if name.startswith('truncated-') or name=='empty-bwram':target.write_bytes(f.read_bytes()[:{'truncated-wram':0x13000,'truncated-iram':0x400,'empty-bwram':0}[name]])
    elif name=='worker-output':b=bytearray(f.read_bytes());b[0x60]^=1;target.write_bytes(b)
    else:
     lines=f.read_text().splitlines();i=next(i for i,l in enumerate(lines) if l.split()[0]==l.split()[1] and l.split()[3]=='0')
     if name=='instruction-value':fields=lines[i].split();fields[2]=str(int(fields[2])^1);lines[i]=' '.join(fields)
     else:lines.pop(i)
     target.write_text('\n'.join(lines)+'\n')
   else:target.symlink_to(f.resolve())
  if name.startswith('truncated-') or name=='empty-bwram':
   try:verify(profile,Path(a.capture),Path(a.oracle),Path(str(stem)+'.case0'));detected=False
   except ValueError as e:detected='snapshot extent mismatch' in str(e)
  elif name=='worker-output':v=verify(profile,Path(a.capture),Path(a.oracle),Path(str(stem)+'.case0'));detected=not v['passed'] and not v['checks']['sa1_iram_output_bytes']
  else:
   try:compare(profile,dict(descriptor_bus_ranges=[],source_bus_range=[0x03b041,22]),Path(a.oracle),Path(str(stem)+'.sa1'));detected=False
   except ContractError:detected=True
  assert detected,name;result.append(dict(case=name,contradiction_detected=True))
Path(a.out).write_text(json.dumps(dict(passed=True,cases=result,scope='tampered copies of evidence, not emulated game faults'),indent=2)+'\n');print(json.dumps(dict(passed=True,cases=len(result))))
