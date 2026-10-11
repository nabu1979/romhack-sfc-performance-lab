#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Title adapter's independently audited init ABI, checked at every live return."""
import json,sys,hashlib
from pathlib import Path

def check(path):
 rows=[list(map(int,line.split())) for line in Path(path).read_text().splitlines()];fail=[]
 for row in rows:
  assert len(row)==20;job,frame=row[:2];a,b=row[2:10],row[10:18];expected_pc,actual_pc=row[18:20]
  expected=[0x80,0xfe,a[2],(a[3]+3)&65535,a[4],(a[5]&0x4d)|0x30,a[6],a[7]]
  if b!=expected or a[4]!=0 or a[6]!=0 or a[7]!=0 or (a[5]&0x30)!=0x30 or expected_pc!=actual_pc or expected_pc==0xffffff:fail.append({'job':job,'frame':frame,'entry':a,'exit':b,'expected':expected})
 return {'passed':bool(rows) and not fail,'observed_returns':len(rows),'violations':fail,'native_rtl_stack_delta':3,'native_entry_d_dbr_widths_checked':True,'return_destination_pc_checked':True,'preserved_flags':'C/V/D(decimal)/I; fixed M8/X8; cleared N/Z','raw_boundaries_sha256':hashlib.sha256(Path(path).read_bytes()).hexdigest()}
if __name__=='__main__':r=check(sys.argv[1]);print(json.dumps(r,indent=2));raise SystemExit(0 if r['passed'] else 1)
