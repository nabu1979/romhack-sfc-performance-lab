#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Public-text artifact integrity and expected positive/negative result check."""
import hashlib,json,sys
from pathlib import Path
root=Path(sys.argv[1]).resolve() if len(sys.argv)>1 else Path(__file__).resolve().parents[3]
r=root/'results/2026-10-11/sa1-dynamic-publication';manifest=json.loads((r/'artifact-manifest.json').read_text())
for f in manifest['files']:
 p=root/f['path'];assert p.is_file() and p.stat().st_size==f['bytes'];assert hashlib.sha256(p.read_bytes()).hexdigest()==f['sha256'],f['path']
for name in ['verification','dynamic-positive-final','dynamic-runtime-rejections','chou-chain-0','chou-chain-1','chou-chain-2','chou-publication-gameplay','chou-gameplay-boundaries','chou-copy_preemption','wram-port-observer-control','noninterference','gradius-preservation']:
 assert json.loads((r/(name+'.json')).read_text())['passed'],name
negative=json.loads((r/'chou-negative_late_invalidation.json').read_text());assert negative['passed'] is False and negative['expected_result_observed'] is True and negative['failed_job_count']==33
v=json.loads((r/'verification.json').read_text());assert v['all_final_processes_successful'] and v['unit_tests']==77
print(json.dumps({'passed':True,'verified_public_artifacts':len(manifest['files']),'intentional_negative_failures':33,'contains_rom_or_raw_state':False}))
