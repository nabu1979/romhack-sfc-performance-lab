import csv,json,subprocess,sys,tempfile,unittest
from pathlib import Path
class StreamGuards(unittest.TestCase):
 def fixture(self,r):
  (r/'private').mkdir();(r/'results').mkdir()
  keys=['video','audio_samples','audio_hash','dma_events','dma_hash','frame_counter','mode','stage_index','lives_p1','lives_p2']
  for v in ['original','control']:
   base=r/'private'/('x-'+v);Path(str(base)+'.audio.raw').write_bytes(bytes(16))
   with Path(str(base)+'.av.csv').open('w') as f:
    w=csv.DictWriter(f,fieldnames=keys);w.writeheader()
    for i in range(2):
     row=dict.fromkeys(keys,0);row.update(audio_samples=i+1,frame_counter=i,dma_events=int(i==1 or v=='original'),dma_hash=int(i==1 or v=='original'));w.writerow(row)
   Path(str(base)+'.dma-detail.tsv').write_text(f'{0 if v=="original" else 1} 1 8192 7 0\n')
   prov={'exit_code':0,'frames':2,'completed_video_frames':2,'input_sha256':'a','input_state_sha256':'b','fixture_expected_records':[],'fixture_applied_records':[],'options':{'trace_window':[0,2]}}
   (r/'results'/('x-'+v+'-provenance.json')).write_text(json.dumps(prov))
 def check(self,mutate=lambda r:None):
  with tempfile.TemporaryDirectory() as d:
   r=Path(d);self.fixture(r);mutate(r);result=subprocess.run([sys.executable,str(Path(__file__).with_name('check_stream_equivalence.py')),'x','--root',str(r)],capture_output=True,text=True);self.assertEqual(result.returncode,0,result.stderr);return json.loads((r/'results/x-equivalence.json').read_text())['qualified_scope_pass']
 def test_complete_fixture(self):self.assertTrue(self.check())
 def test_empty_pcm(self):self.assertFalse(self.check(lambda r:(r/'private/x-control.audio.raw').write_bytes(b'')))
 def test_empty_dma(self):self.assertFalse(self.check(lambda r:(r/'private/x-control.dma-detail.tsv').write_bytes(b'')))
 def edit_prov(self,r,**updates):
  p=r/'results/x-control-provenance.json';q=json.loads(p.read_text());q.update(updates);p.write_text(json.dumps(q))
 def test_short_frame_count(self):self.assertFalse(self.check(lambda r:self.edit_prov(r,completed_video_frames=1)))
 def test_other_input(self):self.assertFalse(self.check(lambda r:self.edit_prov(r,input_sha256='different')))
 def test_missing_window(self):self.assertFalse(self.check(lambda r:self.edit_prov(r,options={})))
 def test_uncovered_cutpoint(self):self.assertFalse(self.check(lambda r:self.edit_prov(r,options={'trace_window':[1,2]})))
 def test_missing_dma_event(self):self.assertFalse(self.check(lambda r:(r/'private/x-control.dma-detail.tsv').write_text('1 1 8192 7 0\n1 2 8193 8 0\n')))
if __name__=='__main__':unittest.main()
