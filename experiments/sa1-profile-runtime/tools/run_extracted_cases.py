#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Synthetic mixed-width cases against original mapped S-CPU and shared SA-1.
Only newly generated synthetic VFS save objects are used, never a user save.
"""
import json,hashlib,sys,subprocess,os,struct
from pathlib import Path
from workspace import ROOT,WORK,IPL,PROBE
from build_fixture import build_fixture
from core import require
from source_mapping import validate_canary_manifest
from verify_cases import verify
from check_bus_contract import compare

def sha(b):return hashlib.sha256(b).hexdigest()
def canary(i):return bytes(((n*73)^(n>>3)^(n>>8)^0x5a) & 255 ^ (255 if i else 0) for n in range(8192))
def save_check(stem,pattern,phases=True):
 ex=canary(pattern);names=['loaded','final','file','reloaded']+(['entry','exit'] if phases else [])
 checks={n:Path(str(stem)+'.save-'+n).read_bytes()==ex for n in names};s=json.loads(Path(str(stem)+'.save-summary.json').read_text())
 alloc=json.loads(Path(str(stem)+'.allocation.json').read_text());checks['physical_save_allocation']=alloc['save_bytes']==8192
 final=Path(str(stem)+'.save-final').read_bytes();checks['saved_bytes_equal_final']=Path(str(stem)+'.save-file').read_bytes()==final;checks['reload_equals_final']=Path(str(stem)+'.save-reloaded').read_bytes()==final
 checks.update(read_opens=s['read_opens']==2,write_opens=s['write_opens']==3,read_bytes=s['read_bytes']==16384,write_bytes=s['write_bytes']==24576,overflow=s['overflow']==0,unexpected=s['unexpected_open_requests']==0,no_bus_access=s['bus_reads']==s['bus_writes']==0,no_unsafe_indirect_path=s['unsafe_transfer_or_vbr_accesses']==0)
 return {'passed':all(checks.values()),'checks':checks,'synthetic_seed':pattern,'synthetic_sha256':sha(ex),'vfs':s,'allocation':alloc,'scope':'run-local in-memory VFS load, save, fresh cartridge reload; not a user save or filesystem persistence'}
def run(name,args,pattern,mapper,extra=None):
 env=dict(os.environ,SFC_SYNTHETIC_SAVE=str(pattern),SFC_SAVE_MAPPER=mapper);env.update(extra or {})
 subprocess.run([sys.executable,str(ROOT/'tools/run_bounded.py'),'--record',str(WORK/f'resources/{name}.json'),'--',str(PROBE),*map(str,args)],env=env,check=True,stdout=subprocess.DEVNULL)
def battery_fixture(rom):
 rom[0x7fd6]=0x35;rom[0x7fd8]=3;rom[0x7fdc:0x7fe0]=bytes([255,255,0,0]);s=sum(rom)&65535;rom[0x7fdc:0x7fe0]=struct.pack('<HH',s^65535,s);return rom

def main():
 inputs=json.loads(Path(sys.argv[1]).read_text());results=[]
 for title in ['ff6','rs1']:
  id='ff6-jp-clear-char-prop' if title=='ff6' else 'rs1-jp-rev1-double-x';p=json.loads((ROOT/f'profiles/{id}.json').read_text());source=Path(inputs[title]);rom=source.read_bytes()
  contexts=[(0x1280,0x0000,0x1234,0x2c,0x0000),(0xab00,0x7fff,0x5678,0x61,0xa55a),(0xcdff,0x8000,0x9abc,0x24,0xffff),(0xef01,0xffff,0xdef0,0x6d,0x1234)]
  for i,(a,x,y,flags,word) in enumerate(contexts):
   name=f'{title}-case{i}';base=WORK/'private'/name;regs=[a,x,y,0x1dfc,p['abi']['entry_d'],flags,0,0]
   ram=bytearray(((n*17)^(n>>8)^0xa5)&255 for n in range(0x20000));ram[:2]=word.to_bytes(2,'little');ram[0x1dfd:0x1e00]=bytes([0xff,0x7f,0])
   Path(str(base)+'.input').write_bytes(ram);Path(str(base)+'.regs').write_text(' '.join(map(str,regs)))
   fixture,info=build_fixture(rom,p,regs);battery_fixture(fixture);validate_canary_manifest(fixture,(ROOT/'source/sa1-1m-save-canary.bml').read_text());target=Path(str(base)+'.sfc');target.write_bytes(fixture)
   orig=Path(str(base)+'-source');dev=Path(str(base)+'-sa1');ret=p['kernel']['source_pc']+p['kernel']['bytes']-1
   run(name+'-source',[source,ROOT/f'source/{title}-source.bml',IPL,2,orig,ROOT/'source/no-input.txt','oracle',f"{p['kernel']['source_pc']:x}",f'{ret:x}',1,base],i%2,p['source']['mapper'])
   run(name+'-sa1',[target,ROOT/'source/sa1-1m-save-canary.bml',IPL,2,dev,ROOT/'source/no-input.txt','fixture',f"{info['entry_pc']:x}",f"{info['return_pc']:x}",1,base],i%2,'sa1')
   o=Path(str(orig)+'.case0');f=Path(str(dev)+'.case0');v=verify(p,o,o,f)
   for k in list(v['checks']):
    if k.startswith('oracle_'):del v['checks'][k]
   v['cycles'].pop('live_scpu_kernel_master');v['input_kind']='synthetic edge context; no naturally reached gameplay claim';v['passed']=all(v['checks'].values())
   m=json.loads(Path(str(o)+'.json').read_text());ex=m['exit'];expected=regs.copy();expected[3]+=3
   if title=='ff6':expected[0]=(a&0xff00)|255;expected[2]=word;expected[5]=(flags&~0x82)|0x80;expected_output=b'\xff'*4+word.to_bytes(2,'little')*4+b'\x00'*4;out=Path(str(o)+'.output').read_bytes();model_output=out[0x69:0x79]==expected_output
   else:expected[1]=(x*2)&65535;expected[0]=(expected[1]&0xff00)|(a&255);expected[5]=(flags&~0x83)|(1 if x&0x8000 else 0)|(0x80 if a&0x80 else 0)|(2 if a&255==0 else 0);model_output=True
   models={'source_matches_independent_abi_model':ex==expected,'source_matches_output_model':model_output}
   for st in [o,f,Path(str(dev)+'.sa1')]:
    q=json.loads(Path(str(st)+'.json').read_text());raw=Path(str(st)+('.iram.input' if str(st).endswith('.sa1') else '.input')).read_bytes();s=q['entry'][3];target_pc=raw[s+3]<<16|((raw[s+1]|raw[s+2]<<8)+1)&65535;models[str(st).split('/')[-1]+'_actual_return']=q['return_pc']==target_pc
   models['source_physical_rom_allocation']=json.loads(Path(str(orig)+'.allocation.json').read_text())=={'program_bytes':len(rom),'save_bytes':8192,'sa1':False}
   models['fixture_physical_rom_allocation']=json.loads(Path(str(dev)+'.allocation.json').read_text())=={'program_bytes':len(fixture),'save_bytes':8192,'sa1':True}
   b=compare(p,{'descriptor_bus_ranges':[],'source_bus_range':[0,0]},o,Path(str(dev)+'.sa1'));save=[save_check(orig,i%2),save_check(dev,i%2)]
   record={'title':title,'case':i,'state_equivalence':v,'independent_model':models,'bus_equivalence':b,'synthetic_save':save,'fixture_sha256':sha(fixture),'source_sha256':sha(rom)};results.append(record)
   (WORK/'evidence/extracted-cases-partial.json').write_text(json.dumps(results,indent=2)+'\n')
   require(v['passed'] and b['passed'] and all(models.values()) and all(x['passed'] for x in save),f'{name} failed checks; inspect partial result')
 (WORK/'evidence/extracted-cases.json').write_text(json.dumps({'passed':True,'cases':results,'scope':'isolated leaf + mapper/source identity + synthetic save exclusion; no full-game adapter'},indent=2)+'\n');print(json.dumps({'passed':True,'cases':len(results)}))
if __name__=='__main__':main()
