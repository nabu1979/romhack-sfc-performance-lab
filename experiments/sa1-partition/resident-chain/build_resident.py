#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
import subprocess,sys
from pathlib import Path
R=Path(__file__).resolve().parent;P=R.parent;K=P.parent/'sfc-sa1-kernel-20261009';B=P.parent/'sfc-bsnes-20261009';U=P/'upstream';tag=sys.argv[1]
flags=['-std=c++17','-O0','-fno-strict-aliasing','-fwrapv','-Wno-multichar','-Wno-narrowing','-DGB_INTERNAL','-DGB_DISABLE_DEBUGGER','-DGB_DISABLE_CHEATS','-D_GNU_SOURCE','-DGB_VERSION="1.0.2"','-DNDEBUG','-I'+str(U),'-I'+str(U/'bsnes')]
run=lambda name,args:subprocess.run([sys.executable,str(P/'run_bounded.py'),'--record',str(R/'resources'/f'{name}-{tag}.json'),'--']+args,check=True)
run('compile',['g++','-c',str(R/'source/resident-harness.cpp'),'-o',str(R/'source/harness.o'),*flags]);objs=[str(P/'source/cpu.o') if i==22 else str(K/'source/coprocessor.o') if i==28 else str(B/'build'/f'{i}.o') for i in range(33)]
run('link',['g++','-o',str(R/'source/resident-probe'),*objs,str(R/'source/harness.o'),'-ldl','-lm','-pthread'])
