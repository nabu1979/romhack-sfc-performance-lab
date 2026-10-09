#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Self-authored empty-job handoff matching observed address spans, not game code."""
from pathlib import Path
import os,sys,json,subprocess,hashlib
R=Path(os.environ.get('SFC_RESIDENT_WORK',Path(__file__).resolve().parents[1]));B=Path(os.environ.get('SFC_BSNES_WORK',R.parent/'sfc-bsnes-20261009'));sys.path.insert(0,str(B/'research'));from make_fixture import Code
OUT=R/'private'; rows=[]
hybrid='hybrid' in sys.argv
job2='job2' in sys.argv
e=json.loads((R/'evidence/live-contract-analysis.json').read_text());res=json.loads((R/'evidence/residency-analysis.json').read_text());out=set();ins=set()
for tag,entry in (res['exports'] if job2 else e['exports']).items():
 if (tag.startswith('job2:') and (tag=='job2:outside' or 'DMA_' in tag)) if job2 else (tag=='wide:outside' or 'DMA_to_' in tag):
  for start,end in entry['ranges']:out.update(range(int(start,16)-0x7e0000,int(end,16)-0x7e0000+1))
for entry in res['second_job_refresh_from_post_first_entry_outside_writes'].values():
 for start,end in entry['ranges']:ins.update(range(int(start,16)-0x7e0000,int(end,16)-0x7e0000+1))
def spans(s):
 r=[]
 for a in sorted(s):
  if r and a==r[-1][1]+1:r[-1][1]=a
  else:r.append([a,a])
 return r
def dma(c,direction,n,wram,bw):
 for a,v in [(0x2181,wram&255),(0x2182,(wram>>8)&255),(0x2183,0),(0x4300,direction),(0x4301,0x80),(0x4302,bw&255),(0x4303,bw>>8),(0x4304,0x40),(0x4305,n&255),(0x4306,n>>8),(0x420b,1)]:c.store(a,v)
def copy(c,direction,n,wram,bw):
 if not hybrid or n>=56:return dma(c,direction,n,wram,bw)
 source,dest=(0x7e0000+wram,0x400000+bw) if direction else (0x400000+bw,0x7e0000+wram)
 c.emit(0xc2,0x20)
 for off in range(0,n-1,2):c.addr(0xaf,source+off,3).addr(0x8f,dest+off,3)
 c.emit(0xe2,0x20)
 if n&1:c.addr(0xaf,source+n-1,3).addr(0x8f,dest+n-1,3)
def fixture(staged):
 rom=bytearray([0xea])*32768;c=Code();w=Code();s=Code()
 c.emit(0x78,0x18,0xfb,0xc2,0x30).imm(0xa2,0x1fff,2).emit(0x9a,0xe2,0x20)
 for a in [0x4200,0x420b,0x420c]:c.store(a,0)
 c.store(0x2100,0x80);c.store(0x2229,255);c.store(0x2226,0x80);c.store(0x2203,0);c.store(0x2204,0x90)
 c.mark(1)
 for first,last in spans(ins):copy(c,0x80,last-first+1,first,first)
 c.store(0x2200,0);c.addr(0x5c,0x7e8000,3)
 w.label('poll');w.addr(0xad,0x2300);w.branch(0x10,'poll')
 for first,last in spans(out):copy(w,0,last-first+1,first,first)
 w.mark(2);w.mark(255);w.emit(0xdb)
 s.emit(0x78,0x18,0xfb,0xc2,0x30).imm(0xa2,0x07ef,2).emit(0x9a,0xe2,0x20);s.store(0x222a,255);s.store(0x2227,0x80);s.store(0x2209,1)
 if staged:
  for control in (0x81,0x86):
   for a,v in [(0x2230,control),(0x2232,0),(0x2233,0),(0x2234,0),(0x2238,0),(0x2239,1),(0x2235,0),(0x2236,0)]:s.store(a,v)
   if control&4:s.store(0x2237,0)
 s.store(0x2209,0x80);s.emit(0xdb)
 cb,wb,sb=c.finish(),w.finish(),s.finish();assert len(cb)<0x400 and len(wb)<=2048 and len(sb)<=256
 rom[:len(cb)]=cb;rom[0x400:0x400+len(wb)]=wb;rom[0x1000:0x1000+len(sb)]=sb;rom[0x7ffc:0x7ffe]=b'\0\x80';return rom
def run():
 for staged in (False,True):
  name=('resident-job2-' if job2 else 'resident-job1-')+('hybrid-' if hybrid else 'dma-')+('dp256' if staged else 'bw-only');rom=fixture(staged);rp=OUT/(name+'.sfc');rp.write_bytes(rom);variants=[]
  for variant in ('on1','off','on2'):
   dump=OUT/(name+'-'+os.environ.get('SFC_RUN_TAG','run')+'-'+variant+'.bin');record=R/'resources'/(name+'-'+os.environ.get('SFC_RUN_TAG','run')+'-'+variant+'.json');cmd=[str(R/'synthetic/layout-probe'),str(rp),str(B/'research/manifest.bml'),str(dump),'layout-rom']+(['observer-off'] if variant=='off' else [])
   subprocess.run([sys.executable,str(R/'run_bounded.py'),'--record',str(record),'--']+cmd,check=True)
   obs=json.loads(record.with_suffix('.log').read_text().splitlines()[-1]);raw=dump.read_bytes();wr=raw[:131072];ir=raw[131072:133120];bw=raw[133120:];expected=bytearray([0x96])*131072
   for a in ins:expected[a]=0xa5
   assert bw==expected
   for a in out:assert wr[a]==expected[a],(name,hex(a),wr[a],expected[a])
   # Marker-1 snapshot removes assumptions about reset-time stack writes.
   initial=Path(str(dump)+'.start-wram').read_bytes();assert len(initial)==131072
   for a in range(131072):
    if a not in out:assert wr[a]==initial[a],(name,'whole-WRAM guard',hex(a))
   if staged:assert ir[:256]==expected[:256] and ir[256:0x700]==b'\x5a'*(0x700-256)
   else:assert ir[:0x700]==b'\x5a'*0x700
   ev=dict(obs['events']);assert len(ev)==len(obs['events'])==3
   variants.append({'variant':variant,'observations':obs,'handoff_mc':ev[2]-ev[1],'memory_sha256':hashlib.sha256(raw).hexdigest(),'full_state_sha256':hashlib.sha256(Path(str(dump)+'.state').read_bytes()).hexdigest(),'resources':json.loads(record.read_text())})
  assert variants[0]['observations']==variants[2]['observations']
  assert len({v['handoff_mc'] for v in variants})==len({v['memory_sha256'] for v in variants})==len({v['full_state_sha256'] for v in variants})==1
  assert variants[1]['observations']['sa1_start']==variants[1]['observations']['sa1_end']==0
  rows.append({'name':name,'input_bytes':len(ins),'input_shape':'second sampled job outside-produced liveins; resident initialization assumed','output_shape':'second sampled job' if job2 else 'first sampled job','small_copy_strategy':'CPU long words' if hybrid else 'GDMA per span','input_spans':spans(ins),'output_bytes':len(out),'output_spans':spans(out),'iram_roundtrip_bytes_each_way':256 if staged else 0,'computation':'absent; synthetic resident state preinitialized; prior game outputs only define address spans','handoff_mc':variants[0]['handoff_mc'],'hypothetical_2x_remainder_mc':13687-variants[0]['handoff_mc'],'assertions_pass':True,'whole_wram_non_output_equals_marker1':True,'variants':variants});print(name,rows[-1]['handoff_mc'],flush=True)
 (R/('evidence/resident-'+('job2' if job2 else 'job1')+'-'+('hybrid' if hybrid else 'dma')+'.json')).write_text(json.dumps(rows,indent=2)+'\n')

if __name__=='__main__':run()
