#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
import hashlib,json,sys
from pathlib import Path
R=Path(__file__).resolve().parent;m=json.loads((R/'fixture.json').read_text());rows=[]
for name,negative in [('positive',False),('negative',True)]:
    p=R/(name+'.dump');b=p.read_bytes();iram=b[0x20000:0x20800]
    sc=list(iram[:7]);sa=list(iram[32:39]);expected=m['expected_czn'];neg_expected=[3,*expected[1:]]
    passed=sc==(neg_expected if negative else expected) and sa==expected
    rows.append({'test':name,'scpu':dict(zip(m['cases'],sc)),'sa1':dict(zip(m['cases'],sa)),'expected_positive':expected,'passed':passed,'rejects_unchanged_positive_expectation':sc!=expected if negative else None,'dump_sha256':hashlib.sha256(b).hexdigest()})
out={'scope':'Runtime fixture on previously approved pinned official bsnes with existing passive hooks; not a Ghidra runtime test.','tests':rows,'all_passed':all(r['passed'] for r in rows),'ghidra_status':'not installed; CPY SLEIGH concern remains source-level, not runtime-reproduced'}
(R/'results.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2));sys.exit(0 if out['all_passed'] else 1)
