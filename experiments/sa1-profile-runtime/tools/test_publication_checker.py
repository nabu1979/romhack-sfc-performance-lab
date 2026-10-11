#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Self-authored event streams test verifier failure behavior; no game ROM."""
import unittest,tempfile,json,copy,hashlib
from pathlib import Path
from check_publication import verify
from check_chou_boundaries import check
from publication_contract import validate_publication
from core import ContractError
R=Path(__file__).resolve().parents[1]
class CheckerTests(unittest.TestCase):
 def setUp(self):
  self.t=tempfile.TemporaryDirectory();self.root=Path(self.t.name);self.p=json.loads((R/'profiles/chou-makaimura-jp-oam-init-publication.json').read_text());self.rows=[];self.bounds=[];self.meta={'publication_jobs':2,'final_job_active':False};self.path=self.root/'case.publication.tsv';self.profile=self.root/'profile.json'
  offsets=sorted({i for t in self.p['transfers']['outputs'] for i in range(t['wram_offset'],t['wram_offset']+t['bytes'])})
  for job in [1,2]:
   for off in [0x379,0x37a]:self.event(job,off,0,1)
   for off in offsets:self.event(job,off,8 if off==0x44 else 128 if off==0x344 else 0,1)
   self.event(job,0x379,0,0,depth=1)
   self.event(job,0x379,1,1,active=0,pc=0x1b223)
   self.bounds.append([job,job,0,0,0,0x120,0,0x30,0,0,128,254,0,0x123,0,0x30,0,0,0x1b1c2,0x1b1c2])
 def tearDown(self):self.t.cleanup()
 def event(self,job,off,value,write,depth=0,active=1,pc=0x208250,dma=0):self.rows.append([job,pc,0x7e0000+off,value,write,dma,depth,job,active,len(self.rows)])
 def save(self):
  self.profile.write_text(json.dumps(self.p));self.path.write_text(''.join(' '.join(map(str,r))+'\n' for r in self.rows));(self.root/'case.publication-boundaries.tsv').write_text(''.join(' '.join(map(str,r))+'\n' for r in self.bounds));(self.root/'case.observer-summary.json').write_text(json.dumps(self.meta))
 def result(self):self.save();return verify(self.profile,self.path)
 def test_valid_stream(self):self.assertTrue(self.result()['passed']);self.assertTrue(check(self.root/'case.publication-boundaries.tsv')['passed'])
 def test_nonfinal_partial_rejected(self):self.rows=[r for r in self.rows if not(r[7]==1 and r[2]==0x7e0044)];self.assertFalse(self.result()['passed'])
 def test_open_tail_safety_not_exempt(self):self.bounds.pop();self.meta['final_job_active']=True;self.rows=[r for r in self.rows if not(r[7]==2 and r[2]==0x7e0044)];self.event(2,0x379,1,0,depth=1);self.assertFalse(self.result()['passed'])
 def test_only_actual_tail_may_be_open(self):self.bounds.pop(0);self.meta['final_job_active']=True;self.assertFalse(self.result()['passed'])
 def test_publication_required_between_jobs(self):self.rows=[r for r in self.rows if r[8]];self.assertFalse(self.result()['passed'])
 def test_wrong_publication_pc(self):
  for r in self.rows:
   if not r[8]:r[1]=0x208290
  self.assertFalse(self.result()['passed'])
 def test_wrong_output_value(self):
  for r in self.rows:
   if r[2]==0x7e0044:r[3]^=1
  self.assertFalse(self.result()['passed'])
 def test_wram_port_overlap_detected(self):self.event(1,0xf300,0,0,depth=1,dma=2);self.assertFalse(self.result()['passed'])
 def test_missing_summary(self):self.save();(self.root/'case.observer-summary.json').unlink();self.assertFalse(verify(self.profile,self.path)['passed'])
 def test_return_pc(self):self.bounds[0][-1]+=1;self.save();self.assertFalse(check(self.root/'case.publication-boundaries.tsv')['passed'])
 def test_emulation_precondition(self):self.bounds[0][9]=self.bounds[0][17]=1;self.save();self.assertFalse(check(self.root/'case.publication-boundaries.tsv')['passed'])
 def test_d_precondition(self):self.bounds[0][6]=self.bounds[0][14]=1;self.save();self.assertFalse(check(self.root/'case.publication-boundaries.tsv')['passed'])
 def test_dbr_precondition(self):self.bounds[0][8]=self.bounds[0][16]=1;self.save();self.assertFalse(check(self.root/'case.publication-boundaries.tsv')['passed'])
 def test_stack_overlap_rejected(self):
  self.p['transfers']['outputs'][0]['wram_offset']=0x120
  with self.assertRaises(ContractError):validate_publication(self.p)
if __name__=='__main__':unittest.main()
