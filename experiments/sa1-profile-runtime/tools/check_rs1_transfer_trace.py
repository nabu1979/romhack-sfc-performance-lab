#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Read-only census of hardware transfers while a natural source job is active."""
import argparse,collections,hashlib,json
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('--prefix',required=True);p.add_argument('--out',required=True);a=p.parse_args();base=Path(a.prefix)
raw=Path(str(base)+'.job-transfer.tsv').read_bytes();rows=[tuple(map(int,l.split())) for l in raw.splitlines()];assert all(len(r)==7 for r in rows)
summary=json.loads(Path(str(base)+'.observer-summary.json').read_text());assert summary['publication_jobs']==236 and not summary['final_job_active']
assert len(rows)==85 and {(r[0],r[1]) for r in rows}=={(1,124)}
reads=collections.Counter(r[3] for r in rows if not r[5]);writes=collections.Counter(r[3] for r in rows if r[5]);assert writes=={0x2126:17,0x2127:17};assert reads=={**dict.fromkeys(range(0x7f0074,0x7f0096),1),0x7f0003:17}
watched=set(range(0x7f0308,0x7f0446))|set(range(0x7f2b50,0x7f2b5a))|set(range(0x7e121c,0x7e122e));assert not any(r[3] in watched for r in rows)
out=dict(passed=True,complete_jobs=236,hardware_transfer_events=85,jobs_with_events=[1],frames_with_events=[124],read_events=51,write_events=34,groups=17,source_ranges=[{'first':'7F0074','last':'7F0095','reads':34},{'address':'7F0003','reads':17}],destinations={'002126':17,'002127':17},watched_job_data_hardware_accesses=0,raw_sha256=hashlib.sha256(raw).hexdigest(),scope='unfiltered transfer bus hook while original source job active; hardware HDMA, not CPU instruction reads/writes',timing_limit='coincides with first natural case extra 700 master clocks; no measured exact transfer/alignment decomposition, isolated oracle is the comparison baseline',live_integration_validated=False)
Path(a.out).write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(dict(passed=True,events=len(rows))))
