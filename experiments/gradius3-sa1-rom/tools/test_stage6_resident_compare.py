# SPDX-License-Identifier: GPL-3.0-only
import csv,tempfile,unittest,json
from pathlib import Path
import numpy as np
from compare_stage6_resident import SIZE,state_compare,load,audio_check,guard_review
class NegativeTests(unittest.TestCase):
 def setUp(self):self.a=np.zeros((2,SIZE),np.uint8);self.b=self.a.copy()
 def test_valid_typed_pointer_mapping(self):
  self.a[:,0x1a05]=0x7e;self.b[:,0x1a05]=0x40
  self.assertTrue(state_compare(self.a,self.b,2)['pass'])
 def test_wrong_pointer_target_not_hidden(self):
  self.a[:,0x1a05]=0x7e;self.b[:,0x1a05]=0x41
  self.assertFalse(state_compare(self.a,self.b,2,True)['pass'])
 def test_arbitrary_equal_bank_pattern_not_hidden(self):
  self.a[:,0x1200]=0x7e;self.b[:,0x1200]=0x40
  self.assertFalse(state_compare(self.a,self.b,2)['pass'])
 def test_wrong_dma_record_type_not_hidden(self):
  self.a[:,0x2801]=self.b[:,0x2801]=1;self.a[:,0x2808]=0x7e;self.b[:,0x2808]=0x40
  self.assertFalse(state_compare(self.a,self.b,2)['pass'])
 def test_dma_adjacent_payload_not_hidden(self):
  self.a[:,0x2808]=0x7e;self.b[:,0x2808]=0x40;self.b[:,0x2807]=1
  self.assertFalse(state_compare(self.a,self.b,2)['pass'])
 def test_audio_bank_mismatch_not_hidden_by_audio_exclusion(self):
  self.a[:,0x1f05]=0x7e;self.b[:,0x1f05]=0x41
  self.assertFalse(state_compare(self.a,self.b,2,True)['pass'])
 def test_audio_requires_separate_evidence(self):
  self.b[:,0x1f06]=1
  self.assertFalse(state_compare(self.a,self.b,2,False)['pass'])
 def test_short_prefix_rejected(self):
  with self.assertRaises(ValueError):state_compare(self.a,self.b[:1],2)
 def make_fixture(self,p,events,entries=2,exits=2):
  Path(str(p)+'.events.csv').write_text(events)
  Path(str(p)+'.entries').write_bytes(bytes(SIZE*entries));Path(str(p)+'.exits').write_bytes(bytes(SIZE*exits))
  Path(str(p)+'.costs.csv').write_text('update,start_frame,end_frame,nmi_to_release_mc\n1,1,1,1\n2,2,2,1\n')
 def test_snapshot_count_mismatch_rejected(self):
  with tempfile.TemporaryDirectory() as t:
   p=Path(t)/'f';self.make_fixture(p,'1,entry\n1,complete\n2,entry\n2,complete\n',exits=1)
   with self.assertRaises(ValueError):load(p)
 def test_duplicate_completion_rejected(self):
  with tempfile.TemporaryDirectory() as t:
   p=Path(t)/'f';self.make_fixture(p,'1,entry\n1,complete\n2,entry\n1,complete\n')
   with self.assertRaises(ValueError):load(p)
 def test_completion_before_entry_rejected(self):
  with tempfile.TemporaryDirectory() as t:
   p=Path(t)/'f';self.make_fixture(p,'1,complete\n1,entry\n2,entry\n2,complete\n')
   with self.assertRaises(ValueError):load(p)
 def test_missing_audio_completion_rejected(self):
  with tempfile.TemporaryDirectory() as t:
   a=Path(t)/'a';b=Path(t)/'b'
   for p in (a,b):Path(str(p)+'.audio-transfer.csv').write_text('99c2,177,383,128,48042,0,35392\n')
   with self.assertRaises(ValueError):audio_check(a,b,'dense')
 def guard_fixture(self,t):
  root=Path(t);(root/'private').mkdir();(root/'results').mkdir();p=root/'private'/'case'
  Path(str(p)+'.guards.json').write_text(json.dumps(dict(abi_checks=280,dma_checks=280,abi_bad=0,dma_bad=0,sa1_entry_bad=0,scope_bad=0,hdma_bad=0)))
  (root/'results'/'case.resources.json').write_text(json.dumps(dict(returncode=0,timed_out=False)))
  return p
 def test_clean_covered_process_passes(self):
  with tempfile.TemporaryDirectory() as t:
   p=self.guard_fixture(t);Path(str(p)+'.bad-contexts.csv').write_text('')
   self.assertTrue(guard_review(p,True)['review_pass'])
 def test_missing_candidate_context_evidence_rejected(self):
  with tempfile.TemporaryDirectory() as t:
   p=self.guard_fixture(t);self.assertFalse(guard_review(p,True)['review_pass'])
 def test_nonempty_context_rejected_despite_zero_guard_counts(self):
  with tempfile.TemporaryDirectory() as t:
   p=self.guard_fixture(t);Path(str(p)+'.bad-contexts.csv').write_text('8223,7f00,40,0,1\n')
   self.assertFalse(guard_review(p,True)['review_pass'])
 def test_failed_process_rejected_despite_empty_context(self):
  with tempfile.TemporaryDirectory() as t:
   p=self.guard_fixture(t);Path(str(p)+'.bad-contexts.csv').write_text('')
   (p.parent.parent/'results'/'case.resources.json').write_text(json.dumps(dict(returncode=11,timed_out=False)))
   self.assertFalse(guard_review(p,True)['review_pass'])
 def test_observer_off_not_treated_as_clean_guard_run(self):
  with tempfile.TemporaryDirectory() as t:
   p=self.guard_fixture(t);Path(str(p)+'.guards.json').write_text(json.dumps(dict(abi_checks=280,dma_checks=280,abi_bad=0,dma_bad=0,sa1_entry_bad=0,scope_bad=0,hdma_bad=0,evaluated=False)))
   Path(str(p)+'.bad-contexts.csv').write_text('');self.assertFalse(guard_review(p,True)['review_pass'])
if __name__=='__main__':unittest.main(verbosity=2)

