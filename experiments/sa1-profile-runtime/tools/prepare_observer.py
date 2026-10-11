#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Copy a previously approved pinned source tree and apply passive hooks only."""
import hashlib,json,shutil,subprocess,sys
from pathlib import Path
from workspace import ROOT
src,dst=map(Path,sys.argv[1:]);manifest=json.loads((ROOT/'source/passive-bus-hooks-provenance.json').read_text());assert not dst.exists(),'destination must be new'
for f in manifest['files']:assert hashlib.sha256((src/f['path']).read_bytes()).hexdigest()==f['base_sha256'],f['path']
shutil.copytree(src,dst)
with (ROOT/'source/passive-bus-hooks.patch').open('rb') as patch:subprocess.run(['patch','-p1','--batch','--forward'],cwd=dst,stdin=patch,check=True)
for f in manifest['files']:assert hashlib.sha256((dst/f['path']).read_bytes()).hexdigest()==f['observer_sha256'],f['path']
print('Pinned base and patched files verified; no tool download or installation performed.')
