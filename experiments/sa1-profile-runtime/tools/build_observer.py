#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
import os,subprocess,sys
from pathlib import Path
from workspace import ROOT,WORK
R=WORK;B=Path(os.environ.get('SFC_BSNES_WORK',ROOT.parent/'sfc-bsnes-20261009'));U=Path(os.environ.get('SFC_OBSERVER_SOURCE',WORK/'private/observer-upstream'));tag=sys.argv[1]
flags=['-std=c++17','-O0','-fno-strict-aliasing','-fwrapv','-Wno-multichar','-Wno-narrowing','-DGB_INTERNAL','-DGB_DISABLE_DEBUGGER','-DGB_DISABLE_CHEATS','-D_GNU_SOURCE','-DGB_VERSION="1.0.2"','-DNDEBUG','-I'+str(U),'-I'+str(U/'bsnes')]
def run(name,args):subprocess.run([sys.executable,str(ROOT/'tools/run_bounded.py'),'--record',str(R/f'resources/{name}-{tag}.json'),'--',*args],check=True)
for name,source in [('cpu',U/'bsnes/sfc/cpu/cpu.cpp'),('coprocessor',U/'bsnes/sfc/coprocessor/coprocessor.cpp'),('harness',ROOT/'source/profile-harness.cpp')]:run('compile-'+name,['g++','-c',str(source),'-o',str(R/f'private/{name}.o'),*flags])
objs=[str(R/'private/cpu.o') if i==22 else str(R/'private/coprocessor.o') if i==28 else str(B/f'build/{i}.o') for i in range(33)]
run('link',['g++','-o',os.environ.get('SFC_PROBE',str(R/'private/bus-probe')),*objs,str(R/'private/harness.o'),'-ldl','-lm','-pthread'])
