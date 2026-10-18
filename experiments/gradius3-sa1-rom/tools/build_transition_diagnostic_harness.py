#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
import os,subprocess,sys
from pathlib import Path
R=Path(__file__).resolve().parents[1]; W=R.parent
B=Path(os.environ.get('SFC_BSNES_WORK',W/'sfc-bsnes-20261009'))
K=Path(os.environ.get('SFC_KERNEL_WORK',W/'sfc-sa1-kernel-20261009'))
P=Path(os.environ.get('SFC_BOUNDARY_WORK',W/'sfc-sa1-partition-20261009/boundary'));U=P/'upstream'
for name in ['private','resources']:(R/name).mkdir(exist_ok=True)
flags=['-std=c++17','-O2','-fno-strict-aliasing','-fwrapv','-Wno-multichar','-Wno-narrowing','-DGB_INTERNAL','-DGB_DISABLE_DEBUGGER','-DGB_DISABLE_CHEATS','-D_GNU_SOURCE','-DGB_VERSION="1.0.2"','-DNDEBUG','-I'+str(U),'-I'+str(U/'bsnes')]
tag=sys.argv[1]
def run(name,cmd): subprocess.run([sys.executable,str(R/'tools/run_bounded.py'),'--record',str(R/'resources'/f'{name}-{tag}.json'),'--',*cmd],check=True)
run('compile',['g++','-c',str(R/'source/transition-diagnostic-harness.cpp'),'-o',str(R/'private/transition-diagnostic-harness.o'),*flags])
objs=[str(P/'source/cpu.o') if i==22 else str(K/'source/coprocessor.o') if i==28 else str(B/'build'/f'{i}.o') for i in range(33)]
run('link',['g++','-o',str(R/'private/transition-diagnostic-probe'),*objs,str(R/'private/transition-diagnostic-harness.o'),'-ldl','-lm','-pthread'])



