#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Two actual synthetic jobs using sequence mailbox and changed-value witnesses.
No game code. Addresses/byte counts follow the second sampled game's contract.
"""
from pathlib import Path
import os,json,sys,subprocess,hashlib
R=Path(os.environ.get('SFC_RESIDENT_WORK',Path(__file__).resolve().parents[1]));B=Path(os.environ.get('SFC_BSNES_WORK',R.parent/'sfc-bsnes-20261009'));sys.path.insert(0,str(B/'research'));from make_fixture import Code
# Import fixture helpers only; their driver is protected by __main__.
saved=sys.argv;sys.argv=['fixture_helpers','hybrid','job2']
import check_resident_handoff as helpers
sys.argv=saved
ins,out,spans,copy=helpers.ins,helpers.out,helpers.spans,helpers.copy
OUT=R/'private';rows=[]
def fixture(staged,omit_return=False):
 rom=bytearray([0xea])*32768;c=Code();w=Code();s=Code()
 c.emit(0x78,0x18,0xfb,0xc2,0x30).imm(0xa2,0x1fff,2).emit(0x9a,0xe2,0x20)
 for a in [0x4200,0x420b,0x420c]:c.store(a,0)
 for a,v in [(0x2100,0x80),(0x2229,255),(0x2226,0x80),(0x2203,0),(0x2204,0x90),(0x32e0,0),(0x32e1,0),(0x32e2,0),(0x32e3,0)]:c.store(a,v)
 c.store(0x2200,0);c.addr(0x5c,0x7e8000,3)
 w.label('ready');w.addr(0xad,0x32e3).imm(0xc9,1);w.branch(0xd0,'ready')
 for job in [1,2]:
  if job==2:w.imm(0xa9,0x3c).addr(0x8f,0x7e0020,3)
  w.mark(2*job-1)
  for first,last in spans(ins):copy(w,0x80,last-first+1,first,first)
  w.store(0x32e0,job);w.label('done'+str(job));w.addr(0xad,0x32e1).imm(0xc9,job);w.branch(0xd0,'done'+str(job))
  for first,last in spans(out):copy(w,0,last-first+1,first,first)
  w.mark(2*job)
 w.mark(255);w.emit(0xdb)
 s.emit(0x78,0x18,0xfb,0xc2,0x30).imm(0xa2,0x07ef,2).emit(0x9a,0xe2,0x20);s.store(0x222a,255);s.store(0x2227,0x80);s.store(0x02e3,1)
 s.label('loop');s.addr(0xad,0x02e0).addr(0xcd,0x02e1);s.branch(0xf0,'loop');s.addr(0x8d,0x02e2)
 if staged:
  for control in (0x81,0x86):
   if control==0x86:
    s.addr(0xee,0x0020) # Intentional changed-value witness in IRAM.
    if omit_return:continue
   for a,v in [(0x2230,control),(0x2232,0),(0x2233,0),(0x2234,0),(0x2238,0),(0x2239,1),(0x2235,0),(0x2236,0)]:s.store(a,v)
   if control&4:s.store(0x2237,0)
 else:s.addr(0xaf,0x400020,3).emit(0x1a).addr(0x8f,0x400020,3)
 s.addr(0xaf,0x400020,3).addr(0x8f,0x402800,3);s.addr(0xad,0x02e2).addr(0x8f,0x402801,3);s.addr(0xad,0x02e2).addr(0x8d,0x02e1);s.addr(0x4c,0x9000+s.labels['loop'])
 cb,wb,sb=c.finish(),w.finish(),s.finish();assert len(cb)<0x400 and len(wb)<=2048 and len(sb)<=256
 rom[:len(cb)]=cb;rom[0x400:0x400+len(wb)]=wb;rom[0x1000:0x1000+len(sb)]=sb;rom[0x7ffc:0x7ffe]=b'\0\x80';return rom
for staged,negative in [(False,False),(True,False),(True,True)]:
 name='reuse-'+('dp256' if staged else 'bw-only')+('-omit-return' if negative else '');rom=fixture(staged,negative);rp=OUT/(name+'.sfc');rp.write_bytes(rom);variants=[]
 for variant in (['negative'] if negative else ['on1','off','on2']):
  dump=OUT/(name+'-'+os.environ.get('SFC_RUN_TAG','run')+'-'+variant+'.bin');rec=R/'resources'/(name+'-'+os.environ.get('SFC_RUN_TAG','run')+'-'+variant+'.json');cmd=[str(R/'synthetic/layout-probe'),str(rp),str(B/'research/manifest.bml'),str(dump),'layout-rom']+(['observer-off'] if variant=='off' else [])
  subprocess.run([sys.executable,str(R/'run_bounded.py'),'--record',str(rec),'--']+cmd,check=True);obs=json.loads(rec.with_suffix('.log').read_text().splitlines()[-1]);raw=dump.read_bytes();wr=raw[:131072];ir=raw[131072:133120];bw=raw[133120:];ev=dict(obs['events']);assert len(ev)==len(obs['events'])==5
  expected=bytearray([0x96])*131072
  for a in ins:expected[a]=0xa5
  expected[0x20]=0x3c if negative else 0x3d;expected[0x2800]=expected[0x20];expected[0x2801]=2
  assert bw==expected
  for job,inputval in [(1,0xa5),(2,0x3c)]:
   snap=Path(str(dump)+'.checkpoint'+str(2*job)).read_bytes();want=inputval if negative else inputval+1
   assert snap[0x2800]==want and snap[0x2801]==job
   for a in out:
    val=(want if a==0x2800 else job if a==0x2801 else 0xa5 if a in ins else 0x96)
    assert snap[a]==val,(name,job,hex(a),snap[a],val)
  initial=bytearray(Path(str(dump)+'.start-wram').read_bytes());initial[0x20]=0x3c
  assert len(initial)==131072
  for a in range(131072):
   if a not in out:assert wr[a]==initial[a],(name,'whole-WRAM guard',hex(a))
  if staged:assert ir[0x20]==0x3d
  # Mailbox/working request are the sole IRAM data outside staged DP.
  assert ir[0x2e0:0x2e4]==bytes([2,2,2,1])
  ranges=[range(256,0x2e0),range(0x2e4,0x700)] if staged else [range(0x2e0),range(0x2e4,0x700)]
  for span in ranges:assert all(ir[a]==0x5a for a in span)
  if negative:assert wr[0x2800]!=0x3d # A removed return transfer must fail true contract.
  variants.append({'variant':variant,'observations':obs,'job_intervals_mc':[ev[2]-ev[1],ev[4]-ev[3]],'memory_sha256':hashlib.sha256(raw).hexdigest(),'state_sha256':hashlib.sha256(Path(str(dump)+'.state').read_bytes()).hexdigest(),'resources':json.loads(rec.read_text())})
 if not negative:
  assert variants[0]['observations']==variants[2]['observations'];assert len({tuple(v['job_intervals_mc']) for v in variants})==len({v['memory_sha256'] for v in variants})==len({v['state_sha256'] for v in variants})==1
 row={'name':name,'two_actual_synthetic_jobs':True,'game_computation':'absent; one-byte increment plus two-byte dependency/sequence witness only','input_shape':'second sampled game job, 8 bytes across 3 spans','output_shape':'second sampled game job, 634 bytes across 13 spans','cold_initialization_and_ready_handshake':'excluded before marker1','caller_context_preservation':'not implemented or included','job_intervals_mc':variants[0]['job_intervals_mc'],'negative_control_detected':negative,'whole_wram_non_output_guard':True,'variants':variants};rows.append(row);print(name,row['job_intervals_mc'],flush=True)
(R/'evidence/reusable-handoff.json').write_text(json.dumps(rows,indent=2)+'\n')
