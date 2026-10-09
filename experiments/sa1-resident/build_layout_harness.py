#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Relink a tiny frontend against the already pinned, bounded bsnes build."""
import os,sys,subprocess
from pathlib import Path
R=Path(os.environ['SFC_RESIDENT_WORK']);B=Path(os.environ['SFC_BSNES_WORK']);tag=os.environ.get('SFC_RUN_TAG','run');src=Path(__file__).resolve().parent/'synthetic/layout-harness.cpp';out=R/'synthetic';out.mkdir(exist_ok=True)
# These 33 core units are the exact ordered list in the pinned bsnes build.py.
objects=[B/'build'/f'{i}.o' for i in range(33)]
assert all(p.is_file() for p in objects),'Build the pinned bsnes workspace first; no alternate core/source is selected.'
cmd=['g++','-c',str(src),'-o',str(out/'layout-harness.o'),'-std=c++17','-O0','-fno-strict-aliasing','-fwrapv','-Wno-multichar','-Wno-narrowing','-DGB_INTERNAL','-DGB_DISABLE_DEBUGGER','-DGB_DISABLE_CHEATS','-D_GNU_SOURCE','-DGB_VERSION="1.0.2"','-DNDEBUG','-I'+str(B/'upstream'),'-I'+str(B/'upstream/bsnes')]
for name,command in [('compile',cmd),('link',['g++','-o',str(out/'layout-probe'),*map(str,objects),str(out/'layout-harness.o'),'-ldl','-lm','-pthread'])]:
 subprocess.run([sys.executable,str(R/'run_bounded.py'),'--record',str(R/'resources'/f'{name}-layout-{tag}.json'),'--',*command],check=True)
