#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
import subprocess,sys
from pathlib import Path
R=Path(__file__).resolve().parent;K=R.parent.parent/'sfc-sa1-kernel-20261009';B=R.parent.parent/'sfc-bsnes-20261009';U=R/'upstream';tag=sys.argv[1]
flags=['-std=c++17','-O0','-fno-strict-aliasing','-fwrapv','-Wno-multichar','-Wno-narrowing','-DGB_INTERNAL','-DGB_DISABLE_DEBUGGER','-DGB_DISABLE_CHEATS','-D_GNU_SOURCE','-DGB_VERSION="1.0.2"','-DNDEBUG','-I'+str(U),'-I'+str(U/'bsnes')]
run=lambda name,args:subprocess.run([sys.executable,str(R.parent/'run_bounded.py'),'--record',str(R/'resources'/f'{name}-{tag}.json'),'--']+args,check=True)
if len(sys.argv)<3 or sys.argv[2]!='harness':run('compile-cpu',['g++','-c',str(U/'bsnes/sfc/cpu/cpu.cpp'),'-o',str(R/'source/cpu.o'),*flags]);
run('compile',['g++','-c',str(R/'source/boundary-harness.cpp'),'-o',str(R/'source/harness.o'),*flags]);objs=[str(R/'source/cpu.o') if i==22 else str(K/'source/coprocessor.o') if i==28 else str(B/'build'/f'{i}.o') for i in range(33)]
run('link',['g++','-o',str(R/'source/boundary-probe'),*objs,str(R/'source/harness.o'),'-ldl','-lm','-pthread'])
