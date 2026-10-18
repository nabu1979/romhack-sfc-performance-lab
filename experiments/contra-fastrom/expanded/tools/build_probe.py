#!/usr/bin/env python3
"""Reuse the lab's pinned Goemon recovery core objects; compile this frontend only."""
import argparse,subprocess,hashlib,json
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('upstream',type=Path);p.add_argument('core_build',type=Path);p.add_argument('output',type=Path);a=p.parse_args();a.output.mkdir(parents=True,exist_ok=True)
root=Path(__file__).resolve().parent;obj=a.output/'probe.o'
flags=['-std=c++17','-O2','-fno-strict-aliasing','-fwrapv','-Wno-multichar','-Wno-narrowing','-DGB_INTERNAL','-DGB_DISABLE_DEBUGGER','-DGB_DISABLE_CHEATS','-D_GNU_SOURCE','-DGB_VERSION="1.0.2"','-DNDEBUG','-I'+str(a.upstream),'-I'+str(a.upstream/'bsnes')]
subprocess.run(['g++','-c',str(root/'contra-probe.cpp'),'-o',str(obj),*flags],check=True)
subprocess.run(['g++','-o',str(a.output/'contra-probe'),*[str(a.core_build/f'{i}.o') for i in range(33)],str(obj),'-ldl','-lm','-pthread'],check=True)

h=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
(a.output/"build-metadata.json").write_text(json.dumps({"frontend_sha256":h(root/"contra-probe.cpp"),"binary_sha256":h(a.output/"contra-probe"),"core_objects_sha256":{str(i)+".o":h(a.core_build/(str(i)+".o")) for i in range(33)},"flags":flags},indent=2)+"\n")
