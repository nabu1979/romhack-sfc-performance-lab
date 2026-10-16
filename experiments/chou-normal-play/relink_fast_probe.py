from pathlib import Path
exec((Path(__file__).resolve().parent/'build_harness.py').read_text().split("run('harness'")[0])
flags[flags.index('-O0')]='-O2'
run('optharness',['g++','-c',str(R/'source/chou-probe.cpp'),'-o',str(R/'private/opt-harness.o'),*flags])
objs=[str(R/f'private/opt{i}.o') if i in (22,23,24,25,30,31) else str(R/'private/coprocessor.o') if i==28 else str(B/f'build/{i}.o') for i in range(33)]
run('optlink',['g++','-o',str(R/'private/chou-probe-fast'),*objs,str(R/'private/opt-harness.o'),'-ldl','-lm','-pthread'])
