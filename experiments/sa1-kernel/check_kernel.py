#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
import os,json,sys,hashlib,subprocess
from pathlib import Path
from make_kernel_fixture import generate
R=Path(os.environ.get('SFC_KERNEL_WORK',Path(__file__).resolve().parent));B=Path(os.environ.get('SFC_BSNES_WORK',R.parent/'sfc-bsnes-20261009'));cases=json.loads((R/'private/kernel-cases.json').read_text());manifest=json.loads((R/'evidence/case-manifest.json').read_text());mode=sys.argv[1] if len(sys.argv)>1 else 'smoke';tag=os.environ.get('SFC_RUN_TAG','a');rows=[]
if mode=='smoke':selection=[cases[0]];placements=['iram'];variants=['on1','off','on2']
elif mode=='paths':selection=[cases[g['representative']] for g in manifest['path_groups']];placements=['iram','rom'];variants=['on1','off','on2']
elif mode=='revalidate':selection=[cases[g['representative']] for g in manifest['path_groups']];placements=['iram'];variants=['on1']
elif mode=='bwdp':selection=[cases[g['representative']] for g in manifest['path_groups']];placements=['iram-bwdp'];variants=['on1','off','on2']
elif mode=='body':selection=[cases[g['representative']] for g in manifest['path_groups']];placements=['iram-body'];variants=['on1','off','on2']
elif mode=='scpu':selection=[cases[g['representative']] for g in manifest['path_groups']];placements=['scpu'];variants=['on1','off','on2']
elif mode=='all':selection=cases;placements=['iram'];variants=['on1']
else:raise SystemExit('choose smoke, paths, revalidate, bwdp, body, scpu, or all')
for case in selection:
 for place in placements:
  name=f'case{case["index"]:03d}-{place}-{tag}';rom,private,meta=generate(case,place);rp=R/'private'/(name+'.sfc');ip=R/'private'/(name+'.input');rp.write_bytes(rom);ip.write_bytes(private);runs=[]
  for variant in variants:
   dump=R/'private'/(name+'-'+variant+'.bin');record=R/'resources'/(name+'-'+variant+'.json');cmd=[str(R/'source/kernel-probe'),str(rp),str(B/'research/manifest.bml'),str(ip),str(dump),place]+(['observer-off'] if variant=='off' else [])
   subprocess.run([sys.executable,str(R/'run_bounded.py'),'--record',str(record),'--']+cmd,check=True)
   obs=json.loads(record.with_suffix('.log').read_text().splitlines()[-1]);data=dump.read_bytes();assert len(data)==264192;ir=data[131072:133120];bw=data[133120:];expectedir=bytearray([0x5a])*2048;expectedbw=bytearray([0x96])*131072
   if place.startswith('iram'):expectedir[0x400:0x500]=rom[0x2000:0x2100]
   expectedwram=bytearray([0xa5])*131072
   if place!='scpu':
    expectedwram[0x8000:0x8100]=rom[0x400:0x500]
    expectedwram[0x1fd:0x200]=bytes([0x24,0,0]) # pinned bsnes reset interrupt pushes P, PCL, PCH
   for ad,v in case['input_bytes']+case['expected_writes']:
    if place=='scpu':expectedwram[ad]=v
    elif ad<256 and 'bwdp' not in place:expectedir[ad]=v
    else:expectedbw[ad]=v
   assert bw==expectedbw,('BW memory mismatch',name)
   if place!='scpu':assert data[:131072]==expectedwram,('SCPU WRAM guard mismatch',name)
   if place=='scpu':
    for ad in range(131072):
     if 0x100<=ad<0x200 or 0x1fe0<=ad<0x2000:continue
     assert data[ad]==expectedwram[ad],('SCPU WRAM mismatch',name,hex(ad))
   for ad in range(2048):
    if place!='scpu' and 0x1e0<=ad<0x200:continue # Declared private stack; not a game output.
    assert ir[ad]==expectedir[ad],('IRAM mismatch',name,hex(ad),ir[ad],expectedir[ad])
   if variant!='off':
    assert obs['complete'];r=case['entry'];want=[r['a'],r['x'],r['y'],r['p'],0x6000 if 'bwdp' in place else r['d'],0x40 if ('body' in place or 'bwdp' in place) else r['dbr'],0x1ffc if place=='scpu' else 0x1ec,0];assert obs['entry']==want,('entry ABI',name,obs['entry'],want)
    r=case['expected'];want=[r['a'],r['x'],r['y'],r['p'],0x6000 if 'bwdp' in place else r['d'],0x40 if ('body' in place or 'bwdp' in place) else r['dbr'],0x1fff if place=='scpu' else 0x1ef,0];assert obs['exit']==want,('exit ABI',name,obs['exit'],want)
    leafpcs=set(meta['mapping'].values());actual=[p for p in obs['path'] if p in leafpcs];wanted=[meta['mapping'][p] for p in case['original_path']];assert actual==wanted,('branch path mismatch',name)
   else:assert not obs['complete'] and obs['kernel_with_wrapper_mc']==0 and not obs['path']
   runs.append({'variant':variant,'measured_kernel_mc':obs['kernel_with_wrapper_mc'],'events':obs['events'],'memory_sha256':hashlib.sha256(data).hexdigest(),'full_state_sha256':hashlib.sha256(Path(str(dump)+'.state').read_bytes()).hexdigest(),'private_report_sha256':hashlib.sha256(record.with_suffix('.log').read_bytes()).hexdigest(),'resources':json.loads(record.read_text())})
  if len(runs)==3:
   assert len({r['memory_sha256'] for r in runs})==len({r['full_state_sha256'] for r in runs})==1;assert all(r['events']==runs[0]['events'] for r in runs);assert runs[0]['measured_kernel_mc']==runs[2]['measured_kernel_mc']
  row={'case_index':case['index'],'place':place,'original_kernel_cpu_mc':case['original_kernel_cpu_mc'],'measured_kernel_mc':runs[0]['measured_kernel_mc'],'logical_ram_and_registers_match':True,'DBR_contract':'translated BW-resident caller/callee requires DBR40' if ('body' in place or 'bwdp' in place) else 'original DBR1 preserved','branch_path_matches':True,'unchanged_memory_guards_pass':True,'A_off_A_pass':len(runs)==3,'leaf_bytes':meta['relocated_leaf_bytes'],'wrapper_bytes_each':meta['wrapper_bytes_each'],'outer_dispatch_JSL':'excluded; measured boundary includes final RTL and any wrapper instructions' ,'memory_layout':('original SCPU WRAM' if place=='scpu' else 'D6000 + CBM0 direct window and DBR40 absolute data = BW400000-403fff; private IRAM stack01e0-01ff' if 'bwdp' in place else 'DP=IRAM0000-00ff; private stack01e0-01ff; objects=BW400100-403fff'),'runs':runs};rows.append(row)
  (R/'evidence'/f'{mode}-{tag}.json').write_text(json.dumps(rows,indent=2)+'\n');print(name,row['original_kernel_cpu_mc'],runs[0]['measured_kernel_mc'],flush=True)
