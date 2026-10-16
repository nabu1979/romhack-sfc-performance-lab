# SPDX-License-Identifier: GPL-3.0-only
import copy,csv,hashlib,io,json,tempfile,unittest
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch
import summarize_demo_rotation as summary

class FullRotationSummaryTests(unittest.TestCase):
    def run_summary(self,mutate=None):
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp);root=base/'private'
            for p in [root,base/'inputs',base/'source']:p.mkdir()
            sha=lambda b:hashlib.sha256(b).hexdigest()
            rom=root/'rom.sfc';rom.write_bytes(b'synthetic ROM')
            core={k:sha(k.encode()) for k in summary.CORE_KEYS}
            for k in core:
                p=base/'source'/k if k=='coldboot-sa1.bml' else root/k;p.write_bytes(k.encode())
            inputs=[('coldboot-inputs-boot600.txt',600),('coldboot-inputs-stage2-select780.txt',780),('normal-pause240.txt',240),('coldboot-inputs-rush600.txt',600),('normal-idle.txt',600)]
            for name,_ in inputs+[('normal-delayed-start1080.txt',1080)]:(base/'inputs'/name).write_bytes(name.encode())
            idle=[f't-idle-{n}' for n in range(600,4201,600)]
            normal=[f't-normal-{n}' for n in ['boot600','play780','pause240','rush600','respawn600']]
            layout=Path(summary.__file__).resolve().parent.parent/'source/demo-rotation-layout.json'
            entries={e['selector']:e for e in json.loads(layout.read_text())['entries']};cases={}
            def csvfile(name,suffix,rows,fields=None):
                with (root/(name+suffix)).open('w') as f:
                    w=csv.DictWriter(f,fieldnames=fields or list(rows[0]));w.writeheader();w.writerows(rows)
            def make(name,selector=None,previous=None,exit_case=False,duration=600,input_name='idle.input',control=False):
                stage=entries[selector]['stage'] if selector is not None else 0
                files=dict(core);files['t-control.sfc' if control else 'rom.sfc']=sha(b'synthetic ROM')
                files[input_name]=sha(b'' if input_name=='idle.input' else input_name.encode())
                if previous:files[previous+'.state']=sha(b'state')
                scenes=[];updates=[];consumes=[]
                for i in range(duration):
                    main=2 if selector is not None else 0;phase=1 if main==2 else 0;sub=6 if main==2 else 0
                    if exit_case and i>=300:sub=7 if i<320 else 8
                    if exit_case and i>=340:phase=2
                    scenes.append(dict(frame=i,state=main,main_substate=phase,substate=sub,stage=stage,pause=0,busy=0,accepted=i+1,completed=i+1,audio_samples=i+1,world_timer=i+1,framebuffer_hash=i,cpu_pc=0,sa1_pc=0))
                    updates.append(dict(frame=i,completed=i+1,main=main,phase=phase,substate=sub,stage=stage,world_timer=i+1,object_hash=i))
                    if selector is not None and (not exit_case or i<300):consumes.append(dict(frame=i,completed_before=i,selector=selector,cursor=entries[selector]['start']+2,remaining=255-i%255))
                csvfile(name,'.scenes.csv',scenes);csvfile(name,'.updates.csv',updates)
                csvfile(name,'.demo-consumes.csv',consumes,['frame','completed_before','selector','cursor','remaining'])
                exits=[dict(frame=340,selector=selector,stage=stage,substate=8,cursor=entries[selector]['start']+2,remaining=0,world_timer=341,reason='death_or_lifecycle')] if exit_case else []
                csvfile(name,'.demo-exits.csv',exits,['frame','selector','stage','substate','cursor','remaining','world_timer','reason'])
                metrics=dict(accepted=duration,completed=duration,audio_samples=duration,audio_hash_fnv64=5,audio_energy=1,save_video_frames=0,save_updates=0,save_accepted=0,save_audio_samples=0,save_sa1_cycles=0)
                cases[name]=dict(name=name,frames=duration,metrics=metrics,last_scene=scenes[-1],pending_updates_at_snapshot=0,input_provenance=dict(files=files,frames=duration,observer_off=False))
                (root/(name+'.inputs.json')).write_text(json.dumps(cases[name]['input_provenance']))
                for suffix in ['.state','.bwram','.iram','.ppm']:(root/(name+suffix)).write_bytes(b'state' if suffix=='.state' else suffix.encode())
            for i,selector in enumerate([None,1,2,3,0,0,1]):make(idle[i],selector,idle[i-1] if i else None,exit_case=i==5)
            for i,(name,(input_name,duration)) in enumerate(zip(normal,inputs)):make(name,previous=normal[i-1] if i else None,duration=duration,input_name=input_name)
            for i,label in enumerate(['boot600','menu780','play1080']):
                previous=None if i==0 else 't-delayed-'+['boot600','menu780'][i-1]
                make('t-delayed-'+label,previous=previous,duration=[600,780,1080][i],input_name=['normal-idle.txt','coldboot-inputs-stage2-select780.txt','normal-delayed-start1080.txt'][i])
            controls=[]
            for i,selector in [(1,1),(2,2),(3,3),(4,0),(5,0)]:
                right=f't-control-{i}';make(right,selector,idle[i-1],exit_case=i==5,control=True)
                pair=dict(accelerated=idle[i],control=right,selector=selector)
                if i==5:pair['verify_exit']=True
                controls.append(pair)
            for on in [normal[0],idle[0],idle[1]]:
                off=on+'-off';cases[off]=copy.deepcopy(cases[on]);cases[off]['name']=off;cases[off]['input_provenance']['observer_off']=True
                for suffix in ['.state','.bwram','.iram','.ppm']:(root/(off+suffix)).write_bytes((root/(on+suffix)).read_bytes())
            for name in ['t-control.sfc','t-rebuild.sfc']:(root/name).write_bytes(b'synthetic ROM')
            (root/'t-patch.json').write_text(json.dumps(dict(roundtrip_equal=True,target_sha256=sha(b'synthetic ROM'))))
            log='Ran 91 tests\n\nOK\n';(root/'t-tests-final.log').write_text(log)
            (root/'t-tests-final.json').write_text(json.dumps(dict(command='python3 -m unittest discover -s tools -p test_*.py',returncode=0,skipped=0,passed=91,source_rom_sha256=json.loads(layout.read_text())['source_sha256'],target_rom_sha256=sha(b'synthetic ROM'),source_hashes=summary.source_hashes(),log_sha256=sha(log.encode()))))
            config=dict(probe_sha256=core['coldboot-resident-probe'],controls=controls,observer_on=[normal[0],idle[1]])
            rotation=dict(complete=True,errors=[],selections=[dict(exit=dict(selector=s,reason='death_or_lifecycle' if s==0 else 'script_zero')) for s in [1,2,3,0]])
            if mutate:mutate(root,cases,config)
            replacements=dict(verify_chain=lambda r,names,*a:[copy.deepcopy(cases[n]) for n in names],read_case=lambda r,n,*a:copy.deepcopy(cases[n]),read_chain=lambda *a:([],[],[],[]),expected_streams=lambda *a:{},analyze=lambda *a,**k:rotation,control_build=lambda data:data,normal_milestones=lambda *a:{},delayed_milestones=lambda *a:{})
            with ExitStack() as stack:
                for name,replacement in replacements.items():stack.enter_context(patch.object(summary,name,replacement))
                return summary.summarize(root,rom,'t',4200,config)
    def test_success(self):
        result=self.run_summary();self.assertEqual(result['lifecycle_exit_selectors_verified'],[0]);self.assertEqual(len(result['observer_noninterference']),2)
        self.assertTrue(all(n>=300 for n in result['active_control_coverage'].values()))
    def test_mixed_core(self):
        def mutate(r,c,k):c['t-normal-play780']['input_provenance']['files']['coldboot-resident-probe']='different'
        with self.assertRaises(AssertionError):self.run_summary(mutate)
    def test_duplicate_observers(self):
        with self.assertRaises(AssertionError):self.run_summary(lambda r,c,k:k.update(observer_on=['t-normal-boot600']*2))
    def test_nonactive_observers(self):
        with self.assertRaises(AssertionError):self.run_summary(lambda r,c,k:k.update(observer_on=['t-normal-boot600','t-idle-600']))
    def test_missing_selector(self):
        with self.assertRaises(AssertionError):self.run_summary(lambda r,c,k:k.update(controls=[p for p in k['controls'] if p['selector']!=3]))
    def test_mismatched_exit_prefix(self):
        def mutate(root,cases,config):
            p=root/'t-control-5.updates.csv';rows=list(csv.DictReader(io.StringIO(p.read_text())));rows[330]['object_hash']='99999'
            with p.open('w') as f:w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
        with self.assertRaises(AssertionError):self.run_summary(mutate)
    def test_stale_test_record(self):
        def mutate(root,cases,config):
            p=root/'t-tests-final.json';data=json.loads(p.read_text());data['source_hashes']={};p.write_text(json.dumps(data))
        with self.assertRaises(AssertionError):self.run_summary(mutate)
    def test_wrong_target_test_record(self):
        def mutate(root,cases,config):
            p=root/'t-tests-final.json';data=json.loads(p.read_text());data['target_rom_sha256']='different';p.write_text(json.dumps(data))
        with self.assertRaises(AssertionError):self.run_summary(mutate)
if __name__=='__main__':unittest.main()
