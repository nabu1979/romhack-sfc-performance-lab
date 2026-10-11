#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Private negative fixtures; intentional mutations never modify provided source."""
import copy,json,sys,subprocess,hashlib
from pathlib import Path
from build_fixture import build_fixture
from core import finalize_header
from workspace import ROOT,WORK,ROM_DIR,IPL,PROBE
R=WORK;p=json.loads((ROOT/'profiles/contra-spirits-jp-palette-tail.json').read_text());source=(ROM_DIR/'contra-spirits-jp.sfc').read_bytes();seed=R/'private/palette-tail-unique-2400.case0';original=json.loads(Path(str(seed)+'.json').read_text())['entry'];results=[]
cases=[('a32',{'r':{0:32}}),('descriptor_low',{'r':{2:0x7fff}}),('descriptor_cross',{'r':{2:0xfffc}}),('source_low',{'patch':[(0x2a801,0x7fff)]}),('source_end',{'patch':[(0x2a801,0xfffe)]}),('count_even',{'patch':[(0x40254,0)]}),('count_over',{'patch':[(0x40254,513)]}),('count_signed_negative',{'patch':[(0x40254,0xffff)]}),('source_wrap',{'patch':[(0x2a801,0xfffd),(0x47ffd,3)]}),('destination_low',{'patch':[(0x2a803,0x21fe)]}),('destination_high',{'patch':[(0x2a803,0x2400)]}),('destination_odd',{'patch':[(0x2a803,0x23a1)]}),('destination_wrap',{'patch':[(0x2a803,0xfffe)]}),('forbidden_destination',{'forbidden':[0x23a0,0x23a2]}),('decimal_mode',{'test_p':8}),('index_width8',{'test_p':16}),('accumulator_width8',{'test_p':32})]
for name,c in cases:
 q=copy.deepcopy(p);r=original[:]
 for i,v in c.get('r',{}).items():r[i]=v
 if 'forbidden' in c:q['dynamic_transfer']['forbidden_wram_ranges'].append(c['forbidden'])
 rom,info=build_fixture(source,q,r)
 for off,v in c.get('patch',[]):rom[off:off+2]=v.to_bytes(2,'little')
 if 'test_p' in c:
  # Deliberately malformed caller context, after the ordinary builder admitted
  # the source profile; only the generated test bootstrap is changed.
  pat=bytes([0xe2,0x20,0xa9,r[5],0x48,0xc2,0x20,0xa9])+r[0].to_bytes(2,'little')+bytes([0x28,0x22]);off=rom.find(pat,q['layout']['boot_file_offset'],q['layout']['interface_file_offset']);assert off>=0 and rom.find(pat,off+1,q['layout']['interface_file_offset'])<0;rom[off+3]=c['test_p']
 finalize_header(rom,'SA1 CONTRACT FIXTURE ');target=R/f'private/reject-{name}.sfc';target.write_bytes(rom);out=R/f'private/reject-{name}'
 cmd=[sys.executable,str(ROOT/'tools/run_bounded.py'),'--record',str(R/f'resources/reject-{name}.json'),'--',str(PROBE),str(target),str(ROOT/'source/sa1-2m.bml'),str(IPL),'2',str(out),str(ROOT/'source/no-input.txt'),'fixture',f"{info['entry_pc']:x}",f"{info['reject_pc']:x}",'1',str(seed)];subprocess.run(cmd,check=True,stdout=subprocess.DEVNULL)
 a=json.loads(Path(str(out)+'.case0.json').read_text());ir=Path(str(out)+'.final.iram').read_bytes();bw=Path(str(out)+'.final.bwram').read_bytes();before=Path(str(out)+'.case0.input').read_bytes();after=Path(str(out)+'.case0.output').read_bytes();changed={i for i,(x,y) in enumerate(zip(before,after)) if x!=y};stack=set(range(a['entry'][3]-31,a['entry'][3]+1));ix=[0,1,2,4,5,6,7]
 checks={'failure_status':int.from_bytes(ir[0x21a:0x21c],'little')==1,'no_worker_dispatch':ir[0x200]==ir[0x201]==0,'no_sa1_kernel':not Path(str(out)+'.sa1.json').exists(),'bwram_unchanged':all(v==0xa5 for v in bw),'no_game_wram_writes':not(changed-stack),'caller_context_preserved':all(a['entry'][i]==a['exit'][i] for i in ix),'native_return_frame':a['exit'][3]==a['entry'][3]+3}
 assert all(checks.values()),(name,checks)
 results.append({'case':name,'intentional_mutation':c,'passed':True,'checks':checks,'fixture_sha256':hashlib.sha256(rom).hexdigest(),'cycles':a['cycles']})
(R/'evidence/dynamic-runtime-rejections.json').write_text(json.dumps({'passed':True,'cases':results},indent=2)+'\n');print(json.dumps({'passed':True,'rejection_cases':len(results)}))
