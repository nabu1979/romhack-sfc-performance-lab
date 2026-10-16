#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
import copy,json,unittest,hashlib,csv,tempfile
from pathlib import Path
from check_demo_rotation import analyze,expected_streams,read_chain

LAYOUT=json.loads((Path(__file__).resolve().parent.parent/'source/demo-rotation-layout.json').read_text())
# Small synthetic scripts keep tests readable; source-byte tests validate real durations.
for entry in LAYOUT['entries']:
    entry.update(terminator=entry['start']+2,records=1,duration_updates=5)
def fixture():
    rows=[];starts=[];exits=[];consumes=[]
    def add(selector,stage,main,phase,sub,cursor,timer):
        n=len(rows)
        rows.append(dict(frame=str(n),state=str(main),main_substate=str(phase),substate=str(sub),
          stage=str(stage),demo_selector=str(selector),demo_cursor=str(cursor),demo_remaining='0',accepted=str(n+1),completed=str(n+1),
          audio_samples=str(n*1600),framebuffer_hash=str(n),busy='0',pause='0',world_timer=str(timer),cpu_pc='0',sa1_pc='0'))
    for entry in LAYOUT['entries']+[LAYOUT['entries'][0]]:
        i=len(starts);sel=entry['selector'];stage=entry['stage']
        starts.append(dict(frame=len(rows),selector=str(sel),script_root=str(entry['start'])))
        for n in range(5):
            consumes.append(dict(frame=len(rows),completed_before=len(rows),selector=str(sel),cursor=str(entry['start']+2),remaining=str(5-n)))
            add(sel,stage,2,1,6,entry['start']+2,n)
            rows[-1]['demo_remaining']=str(4-n)
        if i==4:break
        exits.append(dict(frame=len(rows),selector=str(sel),stage=str(stage),substate='6',cursor=str(entry['terminator']),remaining='0',reason='script_zero'))
        for main,phase in [(2,2),(2,3),(2,4),(2,5),(0,0),(0,1)]:add(sel,stage,main,phase,6,entry['terminator'],5)
    return rows,starts,exits,consumes
class RotationTests(unittest.TestCase):
    def run_case(self,parts):return analyze(*parts,LAYOUT,wrap_updates=4,expected={e['selector']:[(e['start']+2,n) for n in range(5,0,-1)] for e in LAYOUT['entries']})
    def test_full_rotation(self):self.assertTrue(self.run_case(fixture())['complete'])
    def test_future_consume_ordinals_rejected(self):
        p=fixture()
        for c in p[3]:c['completed_before']=10**9
        p[0][-1]['demo_remaining']='99'
        self.assertFalse(self.run_case(p)['complete'])
    def test_duplicate_consume_ordinals_rejected(self):
        p=fixture();p[3][1]['completed_before']=p[3][0]['completed_before']
        self.assertFalse(self.run_case(p)['complete'])
    def test_frozen_wrapped_lifecycle_tail_rejected(self):
        p=fixture()
        for _ in range(125):
            r=dict(p[0][-1]);r.update(frame=str(len(p[0])),substate='7');p[0].append(r)
        self.assertFalse(self.run_case(p)['complete'])
    def test_missing_last_selection(self):
        p=fixture();p[1].pop();self.assertFalse(self.run_case(p)['complete'])
    def test_wrong_order(self):
        p=fixture();p[1][1]['selector']='3';self.assertFalse(self.run_case(p)['complete'])
    def test_wrong_root(self):
        p=fixture();p[1][2]['script_root']='0';self.assertFalse(self.run_case(p)['complete'])
    def test_corrupt_stage(self):
        p=fixture();p[0][12]['stage']='225';self.assertFalse(self.run_case(p)['complete'])
    def test_cursor_alignment(self):
        p=fixture();p[0][0]['demo_cursor']=str(LAYOUT['entries'][0]['start']+1);self.assertFalse(self.run_case(p)['complete'])
    def test_invalid_terminator(self):
        p=fixture();p[2][0]['remaining']='1';self.assertFalse(self.run_case(p)['complete'])
    def test_invalid_reason(self):
        p=fixture();p[2][0]['reason']='unexpected';self.assertFalse(self.run_case(p)['complete'])
    def test_lifecycle_requires_control(self):
        p=fixture();p[2][0].update(reason='death_or_lifecycle',substate='8')
        r=self.run_case(p);self.assertTrue(r['complete']);self.assertTrue(r['lifecycle_exits_require_control_comparison'])
    def test_incomplete_cleanup(self):
        p=fixture();p[0][8]['main_substate']='0';self.assertFalse(self.run_case(p)['complete'])
    def test_wrap_without_progress(self):
        p=fixture()
        for r in p[0][-5:]:r['world_timer']='0'
        self.assertFalse(self.run_case(p)['complete'])

    def test_premature_script_zero(self):
        p=fixture();p[3].pop(0);self.assertFalse(self.run_case(p)['complete'])
    def test_backwards_cursor(self):
        p=fixture();p[3][2]['cursor']=str(int(p[3][2]['cursor'])-2);self.assertFalse(self.run_case(p)['complete'])
    def test_completed_counter_stuck_during_wrap(self):
        p=fixture()
        for r in p[0][-5:]:r['completed']=p[0][-6]['completed']
        self.assertFalse(self.run_case(p)['complete'])
    def test_extra_wrapped_exit(self):
        p=fixture();e=dict(p[2][0]);e['frame']=len(p[0])-1;p[2].append(e)
        self.assertFalse(self.run_case(p)['complete'])
    def test_unordered_events(self):
        p=fixture();p[1][1]['frame']=0;self.assertFalse(self.run_case(p)['complete'])
    def test_orphan_event(self):
        p=fixture();p[3][0]['frame']=-1;self.assertFalse(self.run_case(p)['complete'])

    def test_wrong_record_duration(self):
        p=fixture();p[3][0]['remaining']='6';self.assertFalse(self.run_case(p)['complete'])
    def test_consume_after_exit(self):
        p=fixture();p[3][4]['frame']=p[2][0]['frame']+1;self.assertFalse(self.run_case(p)['complete'])
    def test_lifecycle_bad_countdown(self):
        p=fixture();p[2][0].update(reason='death_or_lifecycle',substate='8',remaining='2')
        self.assertFalse(self.run_case(p)['complete'])
    def test_missing_original_sequence(self):
        self.assertFalse(analyze(*fixture(),LAYOUT,wrap_updates=4)['complete'])

    def test_no_wrapped_consumption(self):
        p=fixture();p[3][:]=p[3][:-5];self.assertFalse(self.run_case(p)['complete'])
    def test_one_wrapped_consumption(self):
        p=fixture();p[3][:]=p[3][:-4];self.assertFalse(self.run_case(p)['complete'])

    def test_scene_cursor_diverges(self):
        p=fixture();p[0][-1]['demo_cursor']=str(int(p[0][-1]['demo_cursor'])-2)
        self.assertFalse(self.run_case(p)['complete'])
    def test_scene_countdown_diverges(self):
        p=fixture();p[0][-1]['demo_remaining']='2'
        self.assertFalse(self.run_case(p)['complete'])
    def test_inflight_predecrement_allowed(self):
        p=fixture();p[0][-1]['accepted']=str(int(p[0][-1]['completed'])+1);p[0][-1]['demo_remaining']='1'
        self.assertTrue(self.run_case(p)['complete'])

    def test_source_verified_stream(self):
        layout=copy.deepcopy(LAYOUT);rom=bytearray(0x80000)
        for e in layout['entries']:
            at=layout['script_bank']*0x8000+(e['start']&0x7fff)
            data=bytes([5,1,0,0]);rom[at:at+4]=data
            e['script_sha256']=hashlib.sha256(data).hexdigest()
        streams=expected_streams(rom,layout)
        self.assertEqual([len(x) for x in streams.values()],[5]*4)
        at=layout['script_bank']*0x8000+(layout['entries'][0]['start']&0x7fff);rom[at]=4
        with self.assertRaises(AssertionError):expected_streams(rom,layout)
    def test_balanced_wrong_durations(self):
        layout=copy.deepcopy(LAYOUT);p=fixture();expected={}
        for i,e in enumerate(layout['entries']+[layout['entries'][0]]):
            e.update(terminator=e['start']+4,records=2)
            expected[e['selector']]=[(e['start']+2,n) for n in [2,1]]+[(e['start']+4,n) for n in [3,2,1]]
            actual=[(e['start']+2,n) for n in [3,2,1]]+[(e['start']+4,n) for n in [2,1]]
            for j,(cursor,remaining) in enumerate(actual):
                c=p[3][i*5+j];c.update(cursor=str(cursor),remaining=str(remaining))
                row=p[0][int(c['frame'])];row.update(demo_cursor=str(cursor),demo_remaining=str(remaining-1))
            if i<4:p[2][i]['cursor']=str(e['terminator'])
        result=analyze(*p,layout,wrap_updates=4,expected=expected)
        self.assertFalse(result['complete'])
        self.assertTrue(any('differs from original script' in e for e in result['errors']))

    def test_inflight_counter_offsets_across_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            prefixes=[Path(tmp)/'a',Path(tmp)/'b']
            for i,prefix in enumerate(prefixes):
                values={'frame':'0','accepted':str(1-i),'completed':str(i),'audio_samples':'100'}
                for suffix,rows,fields in [
                  ('.scenes.csv',[values],list(values)),
                  ('.demo-starts.csv',[],['frame','selector','script_root']),
                  ('.demo-exits.csv',[],['frame','selector']),
                  ('.demo-consumes.csv',[dict(frame='0',completed_before='0',selector='1',cursor='10',remaining='1')] if i==0 else [],['frame','completed_before','selector','cursor','remaining'])]:
                    with Path(str(prefix)+suffix).open('w') as f:
                        w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(rows)
            rows,_,_,consumes=read_chain(prefixes)
            self.assertEqual([(r['accepted'],r['completed']) for r in rows],[('1','0'),('1','1')])
            self.assertEqual(consumes[0]['completed_before'],0)
if __name__=='__main__':unittest.main()






