#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
import json,hashlib,subprocess,sys
from pathlib import Path
from make_boundary_fixture import generate,R,P
sha=lambda b:hashlib.sha256(b).hexdigest()
tag=sys.argv[1];negative='negative' in sys.argv[2:];rom,meta,case=generate()
if negative:
 assert rom[0x2ba:0x2bc]==bytes([0x64,0x3c]);rom[0x2ba:0x2bc]=bytes([0xea,0xea])
rp=R/'private'/f'{tag}.sfc';rp.write_bytes(rom)
contract=json.loads((R/'contract/private/boundary-contract.json').read_text());sections=contract['sections'];runs=[]
variants=['on1'] if negative else ['on1','off','on2']
for variant in variants:
 dump=R/'private'/f'{tag}-{variant}.bin';rec=R/'resources'/f'{tag}-{variant}.json'
 args=[str(R/'source/boundary-probe'),str(rp),str(P/'source/manifest.bml'),str(R/'contract/private/first-wide-entry-wram.bin'),str(dump),'combined']+(['observer-off'] if variant=='off' else [])
 result=subprocess.run([sys.executable,str(P/'run_bounded.py'),'--record',str(rec),'--']+args)
 assert result.returncode==(6 if negative else 0)
 obs=json.loads(rec.with_suffix('.log').read_text().splitlines()[-1]);data=dump.read_bytes()
 if variant!='off':
  assert obs['complete'] and obs['interface_complete'];assert obs['dma_entry']==obs['dma_exit']
  shim=[0x20400+n for n in [0,1,3,4,7,11,12,13,14,17,21,22,23,24,25,26]]
  assert [pc for pc in obs['path'] if 0x20400<=pc<0x20500]==shim*10
  assert [pc for pc in obs['path'] if not 0x20400<=pc<0x20500 and pc!=meta['interpartition_jsl_pc']]==case['original_path']
  expectedbw=bytearray([0x96])*131072
  for ad,v in case['input_bytes']+case['expected_writes']:expectedbw[ad]=v
  assert data[133120:]==expectedbw
  ei=bytearray([0x5a])*2048;ei[0x400:0x500]=rom[0x81000:0x81100];ei[0x200:0x204]=bytes([1,1,1,1]);ei[0x220:0x227]=bytes([255])*7
  for base,r in [(0x204,case['entry']),(0x20c,case['expected'])]:
   for delta,k in [(0,'a'),(2,'x'),(4,'y')]:ei[base+delta:base+delta+2]=r[k].to_bytes(2,'little')
   ei[base+6]=r['p']
  assert all(a==b or 0x1d5<=i<0x1f0 for i,(a,b) in enumerate(zip(data[131072:133120],ei)))
  if negative:
   assert not obs['transfers'] and not any(x[0]==0x829e for x in obs['timeline']);assert all(x[2]==1 for x in obs['timeline'] if x[0]==0x8223)
  else:
   path=obs['continuation'];tail=sections[0]['ordered_opcode_pcs']+sections[1]['ordered_opcode_pcs'];ni=path.index(0x8223);ci=path.index(0x829e)
   assert path[:len(tail)]==tail
   main=path[len(tail):ni];assert main==sections[2]['ordered_opcode_pcs'][:len(main)]
   assert path[ni:ci]==sections[4]['ordered_opcode_pcs']
   expected=[]
   for step,ch,addr,target in [(34784,0,0x7e3c00,4),(34784,1,0x7e2200,0x22),(34813,0,0x7e2c00,0x18)]:
    raw=(R/f'contract/private/accepted-nmi-step{step}-ch{ch}.bin').read_bytes();expected += [[addr+i,target+(i%2 if target==0x18 else 0),v] for i,v in enumerate(raw)]
   assert [row[:3] for row in obs['transfers']]==expected
   clear=next(x for x in obs['timeline'] if x[0]==0x82bc);nm=[x for x in obs['timeline'] if x[0]==0x8223];assert len(nm)==1 and nm[0][2]==0 and clear[2]==0 and clear[1]<nm[0][1]
   # Original fixed tail and interrupted main prefix retain full observed ABI.
   steps=sections[0]['steps']+sections[1]['steps']+sections[2]['steps'][:len(main)]
   keys=['a','x','y','p','d','dbr','s','e']
   for i,step in enumerate(steps):assert obs['continuation_regs'][i]==[step['regs'][k] for k in keys],('register',i)
   # NMI starts at a different main-loop phase. Stack depth and saved flags are
   # phase-dependent; post-prologue work registers and caller ABI still match.
   actual=obs['continuation_regs'][ci];expectedregs=sections[4]['exit_regs'];assert actual[:6]==[expectedregs[k] for k in keys[:6]] and actual[7]==0
   # Replay only source writes actually executed, with private helper and CPU
   # stack as explicit exclusions. All unexported candidate writes stay resident.
   ew=bytearray((R/'contract/private/first-wide-entry-wram.bin').read_bytes());ew[0x18000:0x18000+meta['helper_size']]=rom[0x90000:0x90000+meta['helper_size']]
   for a,v in case['expected_writes']:
    if a in case['return_addresses']:ew[a]=v
   for section in [sections[0],sections[1],sections[2],sections[4]]:
    for event in section['events']:
     if section is sections[2] and event['step']>=section['start_step']+len(main):continue
     a=event['addr'];bank=a>>16;off=a&65535
     if event['write'] and (bank in [0x7e,0x7f] or (bank&0x7f)<0x40 and off<0x2000):
      dest=(a-0x7e0000) if bank in [0x7e,0x7f] else off;ew[dest]=event['value']
   diff=[i for i,(a,b) in enumerate(zip(data[:131072],ew)) if a!=b and not 0x1de6<=i<0x1e00]
   assert not diff,('WRAM guard',len(diff),[hex(x) for x in diff[:15]])
   timings={'interface_mc':obs['handoff_mc'],'SA1_mc':obs['partition_mc'],'interface_begin':obs['interface_begin'],'interface_end':obs['interface_end'],'busy_clear':clear[1],'accepted_nmi_handler':nm[0][1],'busy_clear_to_handler_mc':nm[0][1]-clear[1],'next_wide_caller':next(x[1] for x in obs['timeline'] if x[0]==0x829e),'main_prefix_instructions':len(main),'tail_instructions':len(tail),'NMI_prelude_instructions':ci-ni,'DMA_bytes':len(expected),'caller_stack_delta_vs_source':actual[6]-expectedregs['s'],'phase_setup':next({'clock':x[1],'vcounter':x[11],'hcounter':x[12]} for x in obs['timeline'] if x[0]==meta['phase_setup_pc']),'interface_start_phase':next({'vcounter':x[11],'hcounter':x[12]} for x in obs['timeline'] if x[0]==meta['interface_start_pc'])}
 else:assert not obs['continuation'] and not obs['transfers']
 runs.append({'variant':variant,'full_memory_sha256':sha(data),'full_state_sha256':sha(Path(str(dump)+'.state').read_bytes()),'private_log_sha256':sha(rec.with_suffix('.log').read_bytes()),'resource_record':str(rec.relative_to(R))})
if not negative:assert len({r['full_state_sha256'] for r in runs})==len({r['full_memory_sha256'] for r in runs})==1
row={'schema_version':1,'negative_busy_clear_omitted':negative,'pass':True,'A_off_A_equal':not negative,'runs':runs,'timings':None if negative else timings,'scope':'Actual sampled SA1 work, original retained tail and main-loop prefix, next PPU-triggered accepted NMI and original DMA consumer. Cold synthetic phase, not full-game state or hardware validation.','WRAM_guard_excluded_CPU_stack':[0x1de6,0x1e00],'layout':meta}
(R/'evidence'/f'{tag}.json').write_text(json.dumps(row,indent=2)+'\n');print(json.dumps({k:v for k,v in row.items() if k not in ['runs','layout']}))
