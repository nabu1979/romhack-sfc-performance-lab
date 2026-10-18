import csv
import json
from pathlib import Path
import tempfile
import unittest

from check_stage_transition import check, digest


class StageTransitionTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        for name in ['probe', 'rom.sfc', 'manifest.bml', 'ipl.rom', 'input.txt']:
            (self.root/name).write_bytes(name.encode())
        self.rom_hash = digest(self.root/'rom.sfc')

    def rows(self, advancement=5):
        result = []
        for hp in [32768, *range(16,0,-1), 0]:
            result.append(dict(stage=0,boss_type=33 if hp else 3,boss_hp=hp,world_timer=len(result)))
        for i in range(advancement+1):
            result.append(dict(stage=1,boss_type=0,boss_hp=0,world_timer=100+i))
        return result

    def save(self, name, rows, prior=None, fast=False):
        prefix = self.root/name
        argv = [str(self.root/x) for x in ['probe','rom.sfc','manifest.bml','ipl.rom']]+[str(len(rows)),str(prefix),str(self.root/'input.txt')]
        if prior is not None:
            argv.append(str(prior)+'.state')
        env={'SFC_ASSIST_INVULN':'1'}
        if fast: env['SFC_FAST_GUARDED']='1'
        files={Path(x).name:digest(x) for x in argv[:4]+argv[6:]}
        meta=dict(files=files,frames=len(rows),observer_off=False,fast_guarded=fast,diagnostic_transition=False,assisted_player_death_inhibition=True)
        resources=dict(argv=argv,environment=env,executable_sha256=digest(argv[0]),returncode=0,timed_out=False)
        Path(str(prefix)+'.inputs.json').write_text(json.dumps(meta))
        Path(str(prefix)+'.resources.json').write_text(json.dumps(resources))
        Path(str(prefix)+'.state').write_bytes(name.encode())
        games=[];scenes=[]
        for i,r in enumerate(rows):
            game=dict(frame=i,main=4,substate=6,stage=0,world_timer=i,player_state=1,player_x=28,player_y=128,shield_hp=0,shield_type=0,boss_type=0,boss_hp=0,boss_timeout=900,clear=0)
            game.update({k:v for k,v in r.items() if k!='global_frame'}); games.append(game)
            scenes.append(dict(frame=i,state=game['main']&255,substate=game['substate']&255,stage=game['stage']&255,world_timer=game['world_timer'],busy=0,pause=0,completed=i,global_frame=r.get('global_frame',i)))
        for suffix,data in [('gameplay',games),('scenes',scenes)]:
            with Path(str(prefix)+'.'+suffix+'.csv').open('w') as handle:
                writer=csv.DictWriter(handle,fieldnames=data[0]);writer.writeheader();writer.writerows(data)
        return prefix

    def edit(self,prefix,suffix,**updates):
        file=Path(str(prefix)+suffix);data=json.loads(file.read_text());data.update(updates);file.write_text(json.dumps(data))

    def test_pass_requires_initialized_hits_death_and_advancement(self):
        prefix=self.save('pass',self.rows())
        report=check([prefix],self.rom_hash,5)
        self.assertEqual(report['status'],'passed')
        self.assertEqual(report['boss_hp_steps'],list(range(16,-1,-1)))
        self.assertEqual(report['stage1_advancing_updates'],5)

    def test_raw_32768_and_stage_flip_cannot_complete(self):
        rows=[dict(stage=0,boss_type=33,boss_hp=32768,world_timer=0)]+self.rows()[18:]
        report=check([self.save('raw',rows)],self.rom_hash,1)
        self.assertNotEqual(report['status'],'passed')
        self.assertIsNone(report['boss_initialized'])

    def test_hp_jump_is_rejected(self):
        rows=self.rows();rows[3]['boss_hp']=0
        self.assertEqual(check([self.save('hpjump',rows)],self.rom_hash,1)['status'],'failed')

    def test_flip_only_is_pending(self):
        report=check([self.save('short',self.rows(0))],self.rom_hash,5)
        self.assertEqual(report['status'],'pending')

    def test_freeze_is_failed_even_when_global_timer_stops(self):
        rows=self.rows(1)
        for _ in range(6):rows.append(dict(stage=1,boss_type=0,boss_hp=0,world_timer=101,global_frame=19))
        report=check([self.save('freeze',rows)],self.rom_hash,1,3)
        self.assertEqual(report['status'],'failed')
        self.assertIsNotNone(report['first_freeze'])

    def test_diagnostic_and_hp_pokes_rejected(self):
        for suffix,update in [('.inputs.json',{'diagnostic_transition':True}),('.resources.json',{'environment':{'SFC_POKES':'8c6=1'}})]:
            prefix=self.save('bad',self.rows());self.edit(prefix,suffix,**update)
            with self.assertRaises(ValueError):check([prefix],self.rom_hash,1)

    def test_rom_hash_and_chain_rejected(self):
        prefix=self.save('a',self.rows())
        with self.assertRaises(ValueError):check([prefix],'0'*64,1)
        other=self.save('b',self.rows())
        with self.assertRaises(ValueError):check([prefix,other],self.rom_hash,1)

    def test_linked_continuation_and_fast_coverage(self):
        rows=self.rows();a=self.save('a',rows[:15],fast=True)
        continuation=[dict(r,global_frame=i+15) for i,r in enumerate(rows[15:])]
        b=self.save('b',continuation,prior=a)
        report=check([a,b],self.rom_hash,5)
        self.assertEqual(report['status'],'passed')
        self.assertFalse(report['segments'][0]['effective_address_coverage'])
        self.assertTrue(report['segments'][1]['effective_address_coverage'])

    def test_timer_alone_without_completed_updates_does_not_pass(self):
        prefix=self.save('nocallbacks',self.rows())
        file=Path(str(prefix)+'.scenes.csv')
        with file.open() as handle: rows=list(csv.DictReader(handle))
        for row in rows: row['completed']='0'
        with file.open('w') as handle:
            writer=csv.DictWriter(handle,fieldnames=rows[0]);writer.writeheader();writer.writerows(rows)
        report=check([prefix],self.rom_hash,1)
        self.assertEqual(report['stage1_advancing_updates'],0)
        self.assertEqual(report['status'],'pending')

    def test_recorded_input_hash_tampering_is_rejected(self):
        prefix=self.save('tamper',self.rows())
        (self.root/'input.txt').write_text('modified')
        with self.assertRaisesRegex(ValueError,'input hash mismatch'):
            check([prefix],self.rom_hash,1)

    def test_coldboot_uninitialized_words_match_low_byte_scenes(self):
        rows=[dict(main=65535,substate=65535,stage=65535,boss_type=65535,boss_hp=65535,world_timer=65535)]+self.rows()
        report=check([self.save('coldboot',rows)],self.rom_hash,5)
        self.assertEqual(report['status'],'passed')

    def test_guard_failure_prevents_pass(self):
        prefix=self.save('guards',self.rows());self.edit(prefix,'.resources.json',returncode=10)
        self.assertEqual(check([prefix],self.rom_hash,1)['status'],'failed')


if __name__=='__main__':unittest.main()
