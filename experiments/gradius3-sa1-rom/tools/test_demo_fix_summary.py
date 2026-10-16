import csv,tempfile,unittest
from pathlib import Path
from summarize_normal_play import compare
from summarize_demo_fix import summarize

class DemoFixSummaryTests(unittest.TestCase):
    def test_empty_comparison_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            for name in ['a','b']:(root/(name+'.updates.csv')).write_text('main,phase,substate,stage,world_timer,object_hash\n')
            with self.assertRaises(AssertionError):compare(root,'a','b')
    def test_partial_chunk_total_rejected(self):
        with self.assertRaises(AssertionError):summarize(Path('/unused'),'fix',601,Path('/unused/rom'))
    def test_zero_frames_rejected(self):
        with self.assertRaises(AssertionError):summarize(Path('/unused'),'fix',0,Path('/unused/rom'))
    def test_normal_milestones_require_pause_and_respawn(self):
        from summarize_demo_fix import normal_milestones
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            def save(name,rows):
                with (root/('fix-normal-'+name+'.scenes.csv')).open('w') as f:
                    w=csv.DictWriter(f,fieldnames=['frame','state','substate','stage','pause','world_timer']);w.writeheader()
                    for i,x in enumerate(rows):w.writerow(dict(frame=i,state=4,substate=x[0],stage=0,pause=x[1],world_timer=x[2]))
            save('play780',[(6,0,1)])
            save('pause240',[(6,1,2)]*120+[(6,0,3)])
            save('rush600',[(6,0,4),(7,0,0)])
            save('respawn600',[(8,0,0),(6,0,1)])
            self.assertTrue(normal_milestones(root,'fix')['pause_resumed'])
            save('respawn600',[(7,0,0)])
            with self.assertRaises(AssertionError):normal_milestones(root,'fix')
