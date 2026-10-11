#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Self-authored synthetic cartridges: original mapper and physical save aliases.
Direct bus probes do not test instruction-observer coverage.
"""
import json,hashlib,os,sys
from pathlib import Path
from workspace import ROOT,WORK,IPL
from source_mapping import source_pc,decode_source,mirror
from run_extracted_cases import run,canary,save_check

def main():
 results=[]
 for kind,n in [('hirom',0x300000),('lorom',0x100000),('sa1',0x100000)]:
  pattern=bytes(((i*29)^(i>>8)^(i>>16)*113^(i>>20)*59)&255 for i in range(n));rom=WORK/f'private/mapping-{kind}.sfc';rom.write_bytes(pattern)
  manifest=ROOT/('source/ff6-source.bml' if kind=='hirom' else 'source/rs1-source.bml' if kind=='lorom' else 'source/sa1-1m-save-canary.bml');script=WORK/f'private/mapping-{kind}.txt';out=WORK/f'private/mapping-{kind}';ops=[];expected=[];s={'mapper':kind,'bytes':n}
  def read(a,value,reason):ops.append(f'r {a:x} a7');expected.append({'bus':a,'expected':value,'reason':reason})
  if kind!='sa1':
   for off in range(n):
    if decode_source(s,source_pc(s,off))!=('rom',off):raise AssertionError(off)
   for bank in range(256):
    for lo in [0,1,0x1fff,0x2000,0x5fff,0x6000,0x7fff,0x8000,0x8001,0xfffe,0xffff]:
     a=bank<<16|lo;typ,o=decode_source(s,a)
     if typ=='rom':read(a,pattern[o],f'ROM:{o:x}')
     if typ=='save':read(a,canary(0)[o],f'SRAM:{o:x}')
   for a in ([0xd4ca00,0xc37087,0xff00,0xfffc,0xefffff,0xf00000,0xffffff] if kind=='hirom' else [0x8312,0x9a38]):
    typ,o=decode_source(s,a);read(a,pattern[o],f'anchor-ROM:{o:x}')
   w=0x306000 if kind=='hirom' else 0x700000;ops.append(f'w {w:x} 39');aliases=[0x306000,0xa06000] if kind=='hirom' else [0x700000,0x708000,0xf08000]
   for a in aliases:read(a,0x39,'native-SRAM-write-alias')
   ops.append(f'w {w:x} {canary(0)[0]:x}')
  else:
   for a,off in [(0xff00,0x7f00),(0xfffc,0x7ffc),(0xd4ca00,0x4ca00)]:read(a,pattern[off],'SA1-default-ROM')
   ops.append('w 2226 80')
   for a in [0x400000,0x402000,0x410000,0x306000]:read(a,canary(0)[0],'8KiB-BW-alias')
   ops.append('w 2224 1');read(0x306000,canary(0)[0],'SBM1-aliases-save')
   ops.append('w 402000 39');read(0x400000,0x39,'wrong-page-workspace-corrupts-save');read(0x306000,0x39,'low-window-alias');ops.append(f'w 400000 {canary(0)[0]:x}')
   read(0x700000,0xa7,'bank70-unmapped-open-bus');ops.append('w 700000 13');read(0x400000,canary(0)[0],'bank70-does-not-write-save')
  script.write_text('\n'.join(ops)+'\n');run('mapping-'+kind,[rom,manifest,IPL,0,out,ROOT/'source/no-input.txt','capture','0','0',0,'-'],0,kind,{'SFC_BUS_PROBE':str(script)})
  actual=[list(map(int,line.split())) for line in Path(str(out)+'.mapping.tsv').read_text().splitlines()];assert len(actual)==len(expected)
  failures=[{'expected':ex,'actual':v} for ex,(a,v) in zip(expected,actual) if a!=ex['bus'] or v!=ex['expected']];preserved=save_check(out,0,False);assert not failures and preserved['passed'],(kind,failures[:10],preserved)
  results.append({'mapper':kind,'passed':True,'canonical_roundtrip_physical_bytes':n if kind!='sa1' else 0,'pinned_core_bus_read_assertions':len(expected),'native_alias_write_restore':True,'fixture_pattern_sha256':hashlib.sha256(pattern).hexdigest(),'manifest_sha256':hashlib.sha256(manifest.read_bytes()).hexdigest(),'synthetic_save':preserved,'special_assertions':[ex for ex in expected if not ex['reason'].startswith(('ROM:','SRAM:'))],'scope':'self-authored cartridge, direct bus probes without CPU execution; CPU save-access counters not used as evidence of these explicit probes'})
 (WORK/'evidence/source-mapping.json').write_text(json.dumps({'passed':True,'mappers':results},indent=2)+'\n');print(json.dumps({'passed':True,'checks':sum(x['pinned_core_bus_read_assertions'] for x in results)}))
if __name__=='__main__':main()
