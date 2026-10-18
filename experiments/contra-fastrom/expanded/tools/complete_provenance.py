#!/usr/bin/env python3
"""Explicitly label metadata reconstructed from retained launch records/inputs."""
import hashlib,json,shutil
from pathlib import Path
r=Path(__file__).resolve().parents[1];h=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
p=r/'results/menu-provenance.json'
if not p.exists():
 run=json.loads((r/'results/menu-run.json').read_text());shutil.copyfile(r/'private/menu-input.txt',r/'inputs/menu.txt')
 data={'name':'menu','frames':360,'rom_kind':'original','rom_sha256':'61f42097ef04b8c0605fad8f994e8ed14a7a6408abf33a02b9a71b5049efca21','input':'menu.txt','input_sha256':h(r/'inputs/menu.txt'),'input_state':None,'input_state_sha256':None,'memsel_override':None,'state_injection':None,'exit_code':run['returncode'],'output_state_sha256':h(r/'private/menu.state'),'metadata_kind':'reconstructed_from_retained_run_and_input','reconstruction_note':'Original boot launch predates expanded run_case. Source argv, input and state were retained; no missing environment flags are asserted.'}
 p.write_text(json.dumps(data,indent=2)+'\n')
for p in (r/'results').glob('*-provenance.json'):
 j=json.loads(p.read_text());n=j['name'];q=r/'inputs'/(n+'-p2.txt');f=r/'inputs'/(n+'-test-patches.txt');e=r/'private'/(n+'.test-patches.tsv');v=r/'private'/(n+'.av.csv')
 if j.get('metadata_kind')=='captured_at_execution':continue
 j.setdefault('metadata_kind','legacy_capture_with_reconstructed_file_metadata');j['reconstruction_note']='P2/fixture file hashes and completed frame count reconstructed from retained artifacts; omitted launch environment/options were not captured and are not invented.'
 j.update(p2_input=q.name if q.exists() else None,p2_input_sha256=h(q) if q.exists() else None,fixture_file_sha256=h(f) if f.exists() else None,fixture_expected_records=j['state_injection']['patches'] if j.get('state_injection') else [],fixture_applied_records=[list(map(int,l.split())) for l in e.read_text().splitlines()] if e.exists() else [],completed_video_frames=sum(1 for _ in v.open())-1 if v.exists() else None)
 p.write_text(json.dumps(j,indent=2)+'\n')
