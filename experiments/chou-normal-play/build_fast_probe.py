from pathlib import Path
exec((Path(__file__).resolve().parent/'build_harness.py').read_text().split("run('harness'")[0])
flags[flags.index('-O0')]='-O2'
for i,f in [(22,'sfc/cpu/cpu.cpp'),(23,'sfc/smp/smp.cpp'),(24,'sfc/dsp/dsp.cpp'),(25,'sfc/ppu/ppu.cpp'),(30,'processor/wdc65816/wdc65816.cpp'),(31,'processor/spc700/spc700.cpp')]:
 run('opt'+str(i),['g++','-c',str(U/'bsnes'/f),'-o',str(R/f'private/opt{i}.o'),*flags])
run('optharness',['g++','-c',str(R/'source/chou-probe.cpp'),'-o',str(R/'private/opt-harness.o'),*flags])
objs=[str(R/f'private/opt{i}.o') if i in (22,23,24,25,30,31) else str(R/'private/coprocessor.o') if i==28 else str(B/f'build/{i}.o') for i in range(33)]
run('optlink',['g++','-o',str(R/'private/chou-probe-fast'),*objs,str(R/'private/opt-harness.o'),'-ldl','-lm','-pthread'])
