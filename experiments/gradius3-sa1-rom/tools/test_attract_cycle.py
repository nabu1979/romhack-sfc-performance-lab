import csv,tempfile,unittest
from pathlib import Path
from check_attract_cycle import analyze

class AttractCycleTests(unittest.TestCase):
    def run_phases(self,phases):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'scenes.csv'
            fields=['frame','state','main_substate','substate','stage','pause','busy','completed','world_timer','framebuffer_hash','audio_samples','cpu_pc','sa1_pc']
            with path.open('w') as f:
                writer=csv.DictWriter(f,fieldnames=fields);writer.writeheader()
                for i,p in enumerate(phases):writer.writerow(dict(frame=i,state=0 if p in [0,-1] else 2,main_substate=1 if p==0 else 0 if p==-1 else p,substate=6,stage=2,pause=0,busy=0,completed=i,world_timer=i,framebuffer_hash=i,audio_samples=i*1600,cpu_pc=0x81c6,sa1_pc=0x426))
            return analyze([path])
    def test_short_demo_is_not_completion(self):self.assertFalse(self.run_phases([1]*10)['first_demo_exit_to_attract_restart'])
    def test_exit_cleanup_ranking_restart_required(self):self.assertTrue(self.run_phases([1,1,2,3,4,5,-1,0])['first_demo_exit_to_attract_restart'])
    def test_next_demo_is_distinguished(self):
        self.assertFalse(self.run_phases([1,2,3,4])['full_cycle_and_next_entry'])
        self.assertTrue(self.run_phases([1,2,3,4,5,-1,0,1])['full_cycle_and_next_entry'])
    def test_missing_cleanup_rejected(self):self.assertFalse(self.run_phases([1,2,4])['first_demo_exit_to_attract_restart'])

    def test_ranking_is_not_full_restart(self):self.assertFalse(self.run_phases([1,2,3,4])["first_demo_exit_to_attract_restart"])
