#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Produce a clean-source BPS with relocated original code as SourceCopy."""
import argparse,hashlib,json
from pathlib import Path
from build_stage6_collision import build_stage6
from bps_patch import create,apply
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('source');p.add_argument('patch');p.add_argument('--report',required=True);a=p.parse_args()
 source=Path(a.source).read_bytes();target,meta=build_stage6(source)
 patch,info=create(source,target,b'Gradius III JP SA-1 OAM v0.1 + stage6 collision experiment; authored tools GPL-3.0-only',[(0xef1,0x81000,678),(0x6a7a,0x86a7a,1079)])
 assert apply(source,patch)==target
 Path(a.patch).write_bytes(patch);info.update(patch_bytes=len(patch),patch_sha256=hashlib.sha256(patch).hexdigest(),target_sha256=meta['output_sha256'],clean_source_roundtrip_equal=True);Path(a.report).write_text(json.dumps(info,indent=2)+'\n');print(json.dumps(info))
