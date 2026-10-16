from pathlib import Path
import subprocess,sys
R=Path(__file__).resolve().parent;U=R/'private/observer-upstream';B=R.parent/'sfc-bsnes-20261009'; tag=sys.argv[1]
flags=['-std=c++17','-O0','-fno-strict-aliasing','-fwrapv','-Wno-multichar','-Wno-narrowing','-DGB_INTERNAL','-DGB_DISABLE_DEBUGGER','-DGB_DISABLE_CHEATS','-D_GNU_SOURCE','-DGB_VERSION="1.0.2"','-DNDEBUG','-I'+str(U),'-I'+str(U/'bsnes')]
def run(n,cmd):subprocess.run([sys.executable,str(R/'repo/experiments/sa1-profile-runtime/tools/run_bounded.py'),'--record',str(R/'resources'/f'{n}-{tag}.json'),'--',*cmd],check=True)
run('harness',['g++','-c',str(R/'source/chou-probe.cpp'),'-o',str(R/'private/chou-harness.o'),*flags])
objs=[str(R/'private/cpu.o') if i==22 else str(R/'private/coprocessor.o') if i==28 else str(B/f'build/{i}.o') for i in range(33)]
run('link',['g++','-o',str(R/'private/chou-probe'),*objs,str(R/'private/chou-harness.o'),'-ldl','-lm','-pthread'])
