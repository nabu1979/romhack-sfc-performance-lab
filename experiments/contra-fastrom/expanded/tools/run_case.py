#!/usr/bin/env python3
"""Run one bounded local-only comparison/route step, preserving input provenance."""
import argparse, hashlib, json, os, subprocess, sys
from pathlib import Path
p=argparse.ArgumentParser()
p.add_argument('name');p.add_argument('frames',type=int)
p.add_argument('--rom',choices=['original','control','fast'],default='original')
p.add_argument('--memsel',choices=['auto','0','1','preserve'],default='auto');p.add_argument('--state');p.add_argument('--input',default='[]');p.add_argument('--p2')
p.add_argument('--patch',help='Explicit synthetic WRAM fixture records: frame,address,width,expected,value')
p.add_argument('--fixture-note')
p.add_argument('--snap',type=int,default=300);p.add_argument('--unique',action='store_true')
p.add_argument('--apu',action='store_true');p.add_argument('--off',action='store_true')
p.add_argument('--raw-audio',action='store_true');p.add_argument('--trace-window',nargs=2,type=int);p.add_argument('--snap-frames',default='')
p.add_argument('--repeat',type=int,default=0);p.add_argument('--repeat2',type=int,default=0)
a=p.parse_args();t=Path(__file__).resolve().parent;r=Path(os.environ.get('CONTRA_OUTPUT_ROOT',str(t.parent))).resolve();r.mkdir(parents=True,exist_ok=True)
# Published layout is experiments/contra-fastrom/expanded/tools. Overrides also
# work from a shallow unpack; do not index a fixed number of ancestors.
previous=t.parent.parent
if not (previous/'private/original.sfc').exists():
 previous=next((d/'contra-playable/experiments/contra-fastrom' for d in t.parents if (d/'contra-playable/experiments/contra-fastrom/private/original.sfc').exists()),previous)
private=r/'private';results=r/'results';inputs=r/'inputs'
for d in [private,results,inputs]:d.mkdir(exist_ok=True)
output=private/a.name
if Path(str(output)+'.state').exists():raise SystemExit('Refusing to replace prior run')
def make_input(name,text,repeat):
 data={i:repeat for i in range(a.frames)} if repeat else {}
 for row in json.loads(text):
  if len(row)==2:data[row[0]]=row[1]
  else:
   for i in range(row[0],row[1]):data[i]=row[2]
 dest=inputs/(name+'.txt');dest.write_text(''.join(f'{i} {m}\n' for i,m in sorted(data.items())))
 return dest
i=make_input(a.name,a.input,a.repeat)
env={k:v for k,v in os.environ.items() if not k.startswith('SFC_')};env['SFC_SNAP_STEP']=str(a.snap)
if a.patch:
 if not a.fixture_note or not a.state:raise SystemExit('WRAM fixtures require a source state and explicit note')
 patches=json.loads(a.patch);patchfile=inputs/(a.name+'-test-patches.txt');patchfile.write_text(''.join(' '.join(map(str,row))+'\n' for row in patches));env['SFC_TEST_WRAM_PATCHES']=str(patchfile)
if a.raw_audio:env['SFC_AUDIO_RAW']=str(output)+'.audio.raw'
if a.unique:env['SFC_UNIQUE']='1'
if a.apu:env.update(SFC_PPU_TRACE='1',SFC_APU_ONLY='1')
if a.trace_window:
 env.update(SFC_TRACE_START=str(a.trace_window[0]),SFC_TRACE_END=str(a.trace_window[1]),SFC_PPU_TRACE='1');env.pop('SFC_APU_ONLY',None)
if a.snap_frames:env['SFC_SNAP_FRAMES']=a.snap_frames
if a.off:env['SFC_ALL_OBSERVERS_OFF']='1'
if a.p2 is not None:env['SFC_P2_INPUT']=str(make_input(a.name+'-p2',a.p2,a.repeat2))
state=Path(a.state).resolve() if a.state else None
if a.memsel!='auto' and not state:raise SystemExit('MEMSEL override requires restored state')
if state and a.memsel!='preserve':env['SFC_TEST_MEMSEL']=('1' if a.rom=='fast' else '0') if a.memsel=='auto' else a.memsel
source_private=t.parent/'private'
binary=next((source_private/f'{b}/contra-probe' for b in ['build-ioqualified','build-detail','build-verified','build-memory','build-path','build-fixture','build'] if (source_private/f'{b}/contra-probe').exists()),previous/'private/build/contra-probe')
if not binary.exists():binary=previous/'private/build/contra-probe'
binary=Path(os.environ.get('CONTRA_PROBE',str(binary)))
rom=Path(os.environ.get('CONTRA_ROM_DIR',str(previous/'private')))/(a.rom+'.sfc')
ipl=Path(os.environ.get('CONTRA_IPL_ROM',str(previous/'private/ipl.rom')))
command=[sys.executable,str(t/'run_bounded.py'),'--record',str(results/(a.name+'-run.json')),'--',str(binary),str(rom),str(t/'manifest.bml'),str(ipl),str(a.frames),str(output),str(i),str(state) if state else '-']
with (results/(a.name+'-launcher.log')).open('w') as log:
 result=subprocess.run(command,env=env,stdout=log,stderr=subprocess.STDOUT)
h=lambda path:hashlib.sha256(path.read_bytes()).hexdigest()
prov={'name':a.name,'frames':a.frames,'rom_kind':a.rom,'rom_sha256':h(rom),'input':i.name,'input_sha256':h(i),'input_state':state.name if state else None,'input_state_sha256':h(state) if state else None,'memsel_override':int(env['SFC_TEST_MEMSEL']) if 'SFC_TEST_MEMSEL' in env else None,'state_injection':{'note':a.fixture_note,'patches':json.loads(a.patch)} if a.patch else None,'exit_code':result.returncode,'output_state_sha256':h(Path(str(output)+'.state')) if Path(str(output)+'.state').exists() else None}
prov.update({'options':vars(a),'sfc_environment':{k:v for k,v in env.items() if k.startswith('SFC_')},'p2_input':(a.name+'-p2.txt') if a.p2 is not None else None,'p2_input_sha256':h(inputs/(a.name+'-p2.txt')) if a.p2 is not None else None,'fixture_file_sha256':h(patchfile) if a.patch else None,'fixture_expected_records':json.loads(a.patch) if a.patch else [],'fixture_applied_records':[list(map(int,line.split())) for line in Path(str(output)+'.test-patches.tsv').read_text().splitlines()] if Path(str(output)+'.test-patches.tsv').exists() else [],'completed_video_frames':sum(1 for _ in Path(str(output)+'.av.csv').open())-1 if Path(str(output)+'.av.csv').exists() else 0,'metadata_kind':'captured_at_execution','build_metadata':json.loads((binary.parent/'build-metadata.json').read_text()) if (binary.parent/'build-metadata.json').exists() else None})
if result.returncode==0 and (prov['completed_video_frames']!=a.frames or prov['fixture_expected_records']!=prov['fixture_applied_records']):raise SystemExit('Incomplete frame or fixture application evidence')
(results/(a.name+'-provenance.json')).write_text(json.dumps(prov,indent=2)+'\n')
print(json.dumps(prov));raise SystemExit(result.returncode)
