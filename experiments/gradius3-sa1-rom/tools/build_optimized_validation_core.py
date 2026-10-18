#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Portable compile-only recipe for an already prepared mixed-root validation core.

No download, install, source patching or emulator execution. A fresh output path
is required. Default is plan-only; --build executes the bounded serial recipe.
Prepared sources must already contain the pinned research hooks. This portable
recipe was reviewed against the validated local build; it did not produce the
historically validated binaries. See results/fix3-optimized-core-review.json.
"""
import argparse,hashlib,json,shlex,subprocess,sys
from pathlib import Path
COMMON=['-fno-strict-aliasing','-fwrapv','-Wno-multichar','-Wno-narrowing','-DGB_INTERNAL','-DGB_DISABLE_DEBUGGER','-DGB_DISABLE_CHEATS','-D_GNU_SOURCE','-DGB_VERSION="1.0.2"','-DNDEBUG']
FRONTENDS={'production':'coldboot-resident','diagnostic':'transition-diagnostic','assisted':'assisted-traversal','bubble':'bubble-observation','options':'option-observation','collector':'option-collection'}
def digest(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def units(bsnes,kernel,boundary):
 cpp=['emulator/emulator.cpp']+[f'sfc/{p}.cpp' for p in ['interface/interface','system/system','controller/controller','cartridge/cartridge','memory/memory','cpu/cpu','smp/smp','dsp/dsp','ppu/ppu','ppu-fast/ppu','expansion/expansion','coprocessor/coprocessor','slot/slot']]+[f'processor/{p}/{p}.cpp' for p in ['wdc65816','spc700','arm7tdmi']]
 c=['libco/libco.c']+[f'bsnes/gb/Core/{p}.c' for p in ['apu','camera','rumble','display','gb','joypad','mbc','memory','printer','random','rewind','save_state','sgb','sm83_cpu','timing']]
 result=[(bsnes/'upstream'/p,bsnes/'upstream') for p in c]+[(bsnes/'upstream/bsnes'/p,bsnes/'upstream') for p in cpp]
 result[22]=(boundary/'upstream/bsnes/sfc/cpu/cpu.cpp',boundary/'upstream');result[28]=(kernel/'upstream/bsnes/sfc/coprocessor/coprocessor.cpp',kernel/'upstream');assert len(result)==33
 return result
def compile_command(source,include,output,dependency,keep_inline=False):
 c=source.suffix=='.c'
 return ['gcc' if c else 'g++','-c',str(source),'-o',str(output),'-std=c11' if c else '-std=c++17','-O2',*COMMON,'-I'+str(include),'-I'+str(include/'bsnes'),*(['-fkeep-inline-functions'] if keep_inline else []),'-MD','-MF',str(dependency)]
def plan(bsnes,kernel,boundary,output,source_dir,frontends):
 tasks=[];objects=[]
 for i,(src,inc) in enumerate(units(bsnes,kernel,boundary)):
  obj=output/'build'/f'{i}.o';dep=output/'build'/f'{i}.d';objects.append(str(obj))
  tasks.append({'name':f'compile-{i}','source':str(src),'output':str(obj),'dependency':str(dep),'argv':compile_command(src,inc,obj,dep,i==22)})
 for frontend in frontends:
  name=FRONTENDS[frontend];src=source_dir/f'{name}-harness.cpp';obj=output/'build'/f'{name}-harness.o';dep=output/'build'/f'{name}-harness.d';probe=output/f'{name}-optimized-probe'
  tasks.append({'name':f'compile-{name}','source':str(src),'output':str(obj),'dependency':str(dep),'argv':compile_command(src,boundary/'upstream',obj,dep)+(['-fno-access-control'] if frontend in ['bubble','options','collector'] else [])})
  tasks.append({'name':f'link-{name}','output':str(probe),'argv':['g++','-o',str(probe),*objects,str(obj),'-ldl','-lm','-pthread']})
 return tasks
def main():
 p=argparse.ArgumentParser(description=__doc__)
 for name in ['bsnes','kernel','boundary','output']:p.add_argument('--'+name,type=Path,required=True)
 p.add_argument('--source-dir',type=Path,default=Path(__file__).resolve().parents[1]/'source')
 p.add_argument('--runner',type=Path,default=Path(__file__).with_name('run_bounded.py'))
 p.add_argument('--frontend',choices=FRONTENDS,action='append',help='Repeat to select multiple frontends; default production and diagnostic. Assisted is explicitly instrumented, not normal play.')
 p.add_argument('--build',action='store_true');a=p.parse_args()
 for name in ['bsnes','kernel','boundary','output','source_dir','runner']:setattr(a,name,getattr(a,name).resolve())
 for path in [a.bsnes/'upstream',a.kernel/'upstream',a.boundary/'upstream',a.source_dir]:assert path.is_dir(),f'Missing prepared source directory: {path}'
 assert a.runner.is_file(),'Missing existing bounded runner'
 tasks=plan(a.bsnes,a.kernel,a.boundary,a.output,a.source_dir,list(dict.fromkeys(a.frontend or ['production','diagnostic'])))
 for t in tasks:
  if 'source'in t:assert Path(t['source']).is_file(),t['source']
 report={'recipe_version':1,'recipe_sha256':digest(__file__),'runner_sha256':digest(a.runner),'mode':'plan-only' if not a.build else 'build','limits':'Existing runner: serial, one core, nice 10, 90 seconds, 2 GiB per command','historical_source_content_proven':False,'tasks':tasks,'dependency_sha256':{}}
 if not a.build:print(json.dumps(report,indent=2));return
 assert not a.output.exists(),'Use a fresh output directory; prior execution evidence is never overwritten'
 (a.output/'build').mkdir(parents=True)
 def save():(a.output/'build-manifest.json').write_text(json.dumps(report,indent=2)+'\n')
 save()
 for t in tasks:
  if 'source'in t:t['source_sha256_before']=digest(t['source'])
  record=a.output/'build'/(t['name']+'.json')
  subprocess.run([sys.executable,str(a.runner),'--record',str(record),'--',*t['argv']],check=True)
  t['output_sha256']=digest(t['output'])
  if 'dependency'in t:
   deps=shlex.split(Path(t['dependency']).read_text().replace('\\\n',' '))[1:]
   for dep in deps:
    value=digest(dep);previous=report['dependency_sha256'].get(dep);assert previous is None or previous==value,'Dependency changed during build';report['dependency_sha256'][dep]=value
   assert digest(t['source'])==t['source_sha256_before'],'Source changed during compilation'
  save()
 assert all(digest(path)==value for path,value in report['dependency_sha256'].items()),'Dependency changed during build'
 report['status']='compiled_and_linked_no_runtime_test';save()
 print('Compiled and linked. No emulator executed; runtime validation remains separate.')
if __name__=='__main__':main()
