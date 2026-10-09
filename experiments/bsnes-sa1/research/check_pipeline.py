#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Measured serialized handoff templates with no game computation."""
from make_fixture import Code
from pathlib import Path
import hashlib,json,subprocess,sys
R=Path(__file__).resolve().parent.parent;OUT=R/'runs';rows=[]
def dma(c,direction,n,wram, bw):
 for a,v in [(0x2181,wram&255),(0x2182,wram>>8),(0x2183,0),(0x4300,direction),(0x4301,0x80),(0x4302,bw&255),(0x4303,bw>>8),(0x4304,0x40),(0x4305,n&255),(0x4306,n>>8),(0x420b,1)]:c.store(a,v)
def fixture(staged,place):
 rom=bytearray([0xea])*32768;c=Code();s=Code();w=Code()
 c.emit(0x78,0x18,0xfb,0xc2,0x30).imm(0xa2,0x1fff,2).emit(0x9a,0xe2,0x20)
 for a in [0x4200,0x420b,0x420c]:c.store(a,0)
 c.store(0x2100,0x80);c.store(0x2229,255);c.store(0x2226,0x80)
 c.store(0x2203,0);c.store(0x2204,0x90 if place=='rom' else 0)
 c.mark(1);dma(c,0x80,576,0x1000,0);c.store(0x2200,0);c.addr(0x5c,0x7e8000,3)
 w.label('poll');w.addr(0xad,0x2300);w.branch(0x10,'poll');dma(w,0,544,0x2000,0x800 if staged else 0);w.mark(2);w.mark(255);w.emit(0xdb)
 s.emit(0x78,0x18,0xfb,0xc2,0x30).imm(0xa2,0x07ef,2).emit(0x9a,0xe2,0x20);s.store(0x222a,255);s.store(0x2227,0x80);s.store(0x2209,1)
 if staged:
  for control,source,dest,n in [(0x81,0,0x300,576),(0x86,0x300,0x800,544)]:
   for a,v in [(0x2230,control),(0x2232,source&255),(0x2233,source>>8),(0x2234,0),(0x2238,n&255),(0x2239,n>>8),(0x2235,dest&255),(0x2236,dest>>8)]:s.store(a,v)
   if control&4:s.store(0x2237,0)
 s.store(0x2209,0x80);s.emit(0xdb)
 cb,sb,wb=c.finish(),s.finish(),w.finish();assert len(sb)<=256 and len(wb)<=256
 rom[:len(cb)]=cb;rom[0x1000:0x1000+len(sb)]=sb;rom[0x400:0x400+len(wb)]=wb;rom[0x7ffc:0x7ffe]=b'\0\x80';return rom
for staged in [False,True]:
 for place in ['rom','iram']:
  name=f'pipeline-{ "staged" if staged else "direct"}-{place}';rom=fixture(staged,place);rp=OUT/(name+'.sfc');rp.write_bytes(rom);variants=[]
  for variant in ['on1','off','on2']:
   base=OUT/(name+('-'+sys.argv[1] if len(sys.argv)>1 else '')+'-'+variant);dump=base.with_suffix('.bin');rec=base.with_suffix('.resources.json');argv=[str(R/'build/sa1-probe'),str(rp),str(R/'research/manifest.bml'),str(dump),'pipeline-'+place]+(['observer-off'] if variant=='off' else [])
   rc=subprocess.call([sys.executable,str(R/'research/run_bounded.py'),'--record',str(rec),'--']+argv);assert rc==0
   obs=json.loads(rec.with_suffix('.log').read_text().strip().splitlines()[-1]);raw=dump.read_bytes();wr=raw[:131072];ir=raw[131072:133120];bw=raw[133120:];pat=bytes((i*17+3)&255 for i in range(576))
   assert wr[0x1000:0x1400]==bytes((i*17+3)&255 for i in range(1024));assert wr[0x2000:0x2220]==pat[:544];assert wr[0x2220:0x2800]==b'\xa5'*(0x2800-0x2220);assert bw[:576]==pat
   if staged:assert ir[0x300:0x540]==pat and bw[0x800:0xa20]==pat[:544]
   assert bw[576:0x800]==b'\x96'*(0x800-576);assert bw[(0xa20 if staged else 0x800):]==b'\x96'*(131072-(0xa20 if staged else 0x800))
   ev=dict(obs['events']);assert len(ev)==len(obs['events'])==3
   variants.append({'variant':variant,'observations':obs,'handoff_mc':ev[2]-ev[1],'memory_sha256':hashlib.sha256(raw).hexdigest(),'state_sha256':hashlib.sha256(Path(str(dump)+'.state').read_bytes()).hexdigest(),'resources':json.loads(rec.read_text())})
  assert variants[0]['observations']==variants[2]['observations']
  assert all(v['observations']['events']==variants[0]['observations']['events'] for v in variants)
  assert variants[1]['observations']['sa1_start']==variants[1]['observations']['sa1_end']==0
  assert len({v['handoff_mc'] for v in variants})==1;assert len({v['memory_sha256'] for v in variants})==1;assert len({v['state_sha256'] for v in variants})==1
  row={'name':name,'sa1_code':place,'iram_staging':staged,'input_bytes':576,'return_bytes':544,'game_computation':'absent','initial_code_placement_cost':'excluded; preloaded synthetic code','handoff_mc':variants[0]['handoff_mc'],'hypothetical_2x_budget_remainder_mc':13687-variants[0]['handoff_mc'],'payload_source_guards_pass':True,'A_off_A_state_pass':True,'rom_sha256':hashlib.sha256(rom).hexdigest(),'variants':variants};rows.append(row);(OUT/'pipeline.json').write_text(json.dumps(rows,indent=2)+'\n');print(name,row['handoff_mc'],flush=True)
