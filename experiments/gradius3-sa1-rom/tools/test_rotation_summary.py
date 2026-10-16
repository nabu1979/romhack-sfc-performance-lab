import copy,csv,hashlib,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from summarize_demo_rotation import verify_chain,summarize,verify_update_log,delayed_milestones

class RotationSummaryTests(unittest.TestCase):
    def setup_cases(self,root):
        rom=root/'rom.sfc';rom.write_bytes(b'unit-test-rom')
        empty=hashlib.sha256(b'').hexdigest()
        cases={}
        for name in ['a','b']:
            files={'rom.sfc':hashlib.sha256(rom.read_bytes()).hexdigest(),'idle.input':empty,'coldboot-resident-probe':'same','coldboot-sa1.bml':'manifest','ipl.rom':'ipl'}
            if name=='b':files['a.state']=hashlib.sha256((root/'a.state').read_bytes()).hexdigest()
            rows=[dict(frame=i,state=2,main_substate=1,substate=6,pause=0,busy=0,completed=i+1,world_timer=i+1,framebuffer_hash=i+1,audio_samples=i*1600,cpu_pc=0,sa1_pc=0) for i in range(600)]
            with (root/(name+'.scenes.csv')).open('w') as f:
                w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
            (root/(name+'.state')).write_bytes(name.encode())
            cases[name]={'name':name,'frames':600,'input_provenance':{'files':files,'frames':600,'observer_off':False},'last_scene':{'busy':'0'},'metrics':{'accepted':600,'completed':600,'vram_bw_bytes':0,'vram_bw_byte_bad':0,'vram_original_wram_bytes':0,'save_video_frames':0,'save_updates':0,'save_accepted':0,'save_audio_samples':0,'save_sa1_cycles':0,'audio_samples':960000}}
        return rom,cases
    def run_case(self,mutate=None,idle=True,mutate_files=None):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);rom,cases=self.setup_cases(root)
            if mutate:mutate(cases)
            for name,c in cases.items():
                positions=[min(i,599) for i in range(c['metrics']['completed'])]
                scenes=[]
                for frame in range(600):
                    completed=sum(n<=frame for n in positions)
                    accepted=min(frame+1,c['metrics']['accepted']) if frame<599 else c['metrics']['accepted']
                    scenes.append(dict(frame=frame,state=2,main_substate=1,substate=6,pause=0,busy=0,accepted=accepted,completed=completed,world_timer=frame+1,framebuffer_hash=frame+1,audio_samples=(frame+1)*1600,cpu_pc=0,sa1_pc=0))
                with (root/(name+'.scenes.csv')).open('w') as f:
                    writer=csv.DictWriter(f,fieldnames=scenes[0]);writer.writeheader();writer.writerows(scenes)
                c['last_scene']=scenes[-1]
                (root/(name+'.updates.csv')).write_text('completed,frame\n'+''.join(f'{i+1},{frame}\n' for i,frame in enumerate(positions)))
            if mutate_files:mutate_files(root,cases)
            with patch('summarize_demo_rotation.read_case',side_effect=lambda r,n:copy.deepcopy(cases[n])):
                return verify_chain(root,['a','b'],rom,idle)
    def test_complete_provenance(self):self.assertEqual(len(self.run_case()),2)
    def test_mixed_rom_rejected(self):
        with self.assertRaises(AssertionError):
            self.run_case(lambda c:c['b']['input_provenance']['files'].update({'rom.sfc':'wrong'}))
    def test_wrong_state_rejected(self):
        with self.assertRaises(AssertionError):
            self.run_case(lambda c:c['b']['input_provenance']['files'].update({'a.state':'wrong'}))
    def test_probe_change_rejected(self):
        with self.assertRaises(AssertionError):
            self.run_case(lambda c:c['b']['input_provenance']['files'].update({'coldboot-resident-probe':'different'}))
    def test_nonidle_input_rejected(self):
        with self.assertRaises(AssertionError):
            self.run_case(lambda c:c['b']['input_provenance']['files'].update({'idle.input':'nonempty'}))
    def test_save_crossing_video_frame_rejected(self):
        with self.assertRaises(AssertionError):
            self.run_case(lambda c:c['b']['metrics'].update(save_video_frames=1))
    def test_normal_probe_change_rejected(self):
        with self.assertRaises(AssertionError):
            self.run_case(lambda c:c['b']['input_provenance']['files'].update({'coldboot-resident-probe':'different'}),idle=False)
    def test_save_delta_larger_than_final_frame_rejected(self):
        with self.assertRaises(AssertionError):
            self.run_case(lambda c:c['b']['metrics'].update(save_updates=2))
    def test_audio_total_mismatch_rejected(self):
        with self.assertRaises(AssertionError):
            self.run_case(lambda c:c['b']['metrics'].update(audio_samples=1))
    def test_update_frame_outside_segment_rejected(self):
        def mutate(root,cases):
            p=root/'b.updates.csv';p.write_text(p.read_text().replace('600,599','600,600'))
        with self.assertRaises(AssertionError):self.run_case(mutate_files=mutate)
    def test_multiple_pending_updates_rejected(self):
        with self.assertRaises(AssertionError):
            self.run_case(lambda c:c['b']['metrics'].update(accepted=602))
    def test_inflight_update_can_cross_snapshot(self):
        result=self.run_case(lambda c:(c['a']['metrics'].update(completed=599),c['b']['metrics'].update(completed=601)))
        self.assertEqual([x['pending_updates_at_snapshot'] for x in result],[1,0])
    def test_final_single_pending_update_rejected(self):
        with self.assertRaises(AssertionError):
            self.run_case(lambda c:c['b']['metrics'].update(accepted=601))
    def test_truncated_update_log_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);(root/'a.updates.csv').write_text('completed\n1\n')
            with self.assertRaises(AssertionError):
                verify_update_log(root,dict(name='a',metrics={'completed':600},last_scene={},frames=600))
    def test_observer_disabled_rejected(self):
        with self.assertRaises(AssertionError):
            self.run_case(lambda c:c['b']['input_provenance'].update(observer_off=True))
    def delayed_case(self,active=True,progress=True,menu=True):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            for label in ['menu780','play1080']:
                rows=[dict(state=1 if label=='menu780' and menu else 4 if label=='play1080' and active else 0,substate=6,stage=0,world_timer=i if progress else 0) for i in range(780)]
                with (root/('t-delayed-'+label+'.scenes.csv')).open('w') as f:
                    w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
            return delayed_milestones(root,'t')
    def test_delayed_start_gameplay(self):self.assertEqual(self.delayed_case()['active_gameplay_frames'],780)
    def test_delayed_start_stays_in_menu_rejected(self):
        with self.assertRaises(AssertionError):self.delayed_case(active=False)
    def test_delayed_start_frozen_world_rejected(self):
        with self.assertRaises(AssertionError):self.delayed_case(progress=False)
    def test_delayed_start_missing_menu_rejected(self):
        with self.assertRaises(AssertionError):self.delayed_case(menu=False)
    def test_partial_or_empty_rotation_rejected(self):
        for frames in [0,601]:
            with self.assertRaises(AssertionError):summarize(Path('/unused'),Path('/unused/rom'),'fix',frames,{})
if __name__=='__main__':unittest.main()
