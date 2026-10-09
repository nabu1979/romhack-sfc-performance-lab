#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Verify pinned Git blob identities, then apply passive measurement hooks."""
import hashlib,json,difflib
from pathlib import Path
R=Path(__file__).resolve().parent.parent;U=R/'upstream'
def blob(b):return hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
rows=[]
for ent in json.loads((R/'source-tree.json').read_text()):
 p=U/ent['path']
 if not p.exists():raise SystemExit('Missing: '+str(p))
 b=p.read_bytes()
 if blob(b)!=ent['sha']:
  if b.endswith(b'\n') and blob(b[:-1])==ent['sha']:b=b[:-1];p.write_bytes(b)
  else:raise SystemExit('Git blob mismatch: '+str(p))
 rows.append({'path':ent['path'],'git_blob_sha1':ent['sha'],'sha256':hashlib.sha256(b).hexdigest()})
(R/'verified-upstream.json').write_text(json.dumps(rows,indent=2)+'\n')
changes={
 'bsnes/sfc/cpu/cpu.hpp':('  //cpu.cpp','  auto researchMasterCycles() const -> uint { return counter.cpu; }\n\n  //cpu.cpp'),
 'bsnes/sfc/coprocessor/sa1/sa1.hpp':('  //sa1.cpp','  static bool researchEnabled;\n  uint64 researchCycles = 0, researchStart = 0, researchEnd = 0;\n\n  //sa1.cpp'),
 'bsnes/sfc/coprocessor/sa1/sa1.cpp':('auto SA1::step() -> void {','bool SA1::researchEnabled = true;\n\nauto SA1::step() -> void {\n  if(researchEnabled) researchCycles += 2;'),
 'bsnes/sfc/coprocessor/sa1/io.cpp':('  case 0x2209: {','  case 0x2209: {\n    if(researchEnabled && data == 1) researchStart = researchCycles;\n    if(researchEnabled && data == 0x80) researchEnd = researchCycles;')}
patch=[]
for name,(a,b) in changes.items():
 p=U/name;s=p.read_text();assert s.count(a)==1;t=s.replace(a,b);p.write_text(t)
 patch.extend(difflib.unified_diff(s.splitlines(True),t.splitlines(True),fromfile='a/'+name,tofile='b/'+name))
(R/'research/passive-timing.patch').write_text(''.join(patch))
print('Verified',len(rows),'pinned source files; applied four passive hooks')
