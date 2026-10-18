#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
import copy
import tempfile
from pathlib import Path
import unittest
from check_menu_navigation import analyze, read_rows, equipment_words, EQUIPMENT


def fixture(latency=1):
    rows=[]
    for frame in range(18):
        preset=1 if latency <= frame < 6+latency else 0
        rows.append(dict(frame=frame,main=4,phase=0,menu_state=0,preset=preset,edit_column=0,edit_phase=0,shield=0,loadout_words=(0,)*6))
    intent={'frames':18,'events':[
        {'start_frame':0,'end_frame_exclusive':3,'button':'up','expected_after_settling':{'1504':1,'1502':1}},
        {'start_frame':6,'end_frame_exclusive':9,'button':'down','expected_after_settling':{'1504':0}},
        {'start_frame':12,'end_frame_exclusive':15,'button':'A','expected_after_settling':{EQUIPMENT:[17,2,6,2,2,2]}}], 'checkpoints':[{'frame':11,'logical_words':{'1504':0}}]}
    memory=bytearray(0x20000)
    for p,v in zip(range(0xba,0xc6,2),[17,2,6,2,2,2]):memory[p:p+2]=v.to_bytes(2,'little')
    return rows,intent,bytes(memory)

class MenuNavigationTests(unittest.TestCase):
    def test_complete_and_one_frame_latency(self):
        a,intent,memory=fixture(1);b,_,_=fixture(2)
        report=analyze(a,b,memory,memory,intent)
        self.assertTrue(report['logical_navigation_passed'])
        self.assertEqual(report['candidate']['unverified_fields'],['1502'])

    def test_frozen_cursor_fails_even_equal_runs(self):
        rows,intent,memory=fixture()
        for row in rows:row['preset']=0
        report=analyze(rows,rows,memory,memory,intent)
        self.assertFalse(report['logical_navigation_passed'])
        self.assertTrue(report['logical_sequence']['passed'])
        self.assertGreater(report['candidate']['deviation_count'],0)

    def test_missing_frame_fails(self):
        rows,intent,memory=fixture();broken=copy.deepcopy(rows);broken.pop(4)
        self.assertFalse(analyze(rows,broken,memory,memory,intent)['logical_navigation_passed'])

    def test_transient_wrong_state_detected(self):
        rows,intent,memory=fixture();broken=copy.deepcopy(rows);broken[2]['preset']=3
        report=analyze(rows,broken,memory,memory,intent)
        self.assertTrue(report['candidate']['passed'])
        self.assertFalse(report['logical_sequence']['passed'])

    def test_equipment_mismatch_detected(self):
        rows,intent,memory=fixture();broken=bytearray(memory);broken[0xba]^=1
        report=analyze(rows,rows,memory,bytes(broken),intent)
        self.assertFalse(report['final_equipment']['passed'])
        self.assertFalse(report['logical_navigation_passed'])

    def test_equal_wrong_equipment_rejected(self):
        rows,intent,memory=fixture();broken=bytes(0x20000)
        report=analyze(rows,rows,broken,broken,intent)
        self.assertTrue(report['final_equipment']['original_candidate_equal'])
        self.assertFalse(report['final_equipment']['passed'])

    def test_short_memory_rejected(self):
        with self.assertRaises(ValueError):equipment_words(bytes(0xc6))

    def test_hex_byte_csv_and_trailing_colon(self):
        text='frame,main,phase,menu_state,preset,edit_column,edit_phase,shield,loadout\n0,4,0,1,0,2,0,0,11:0:2:0:6:0:2:0:2:0:2:0:\n'
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'menu.csv';p.write_text(text)
            self.assertEqual(read_rows(p)[0]['loadout_words'],(17,2,6,2,2,2))
            p.write_text(text.replace('11:0:2:0:6:0:2:0:2:0:2:0:', '1:2:'))
            with self.assertRaises(ValueError):read_rows(p)

if __name__=='__main__':unittest.main()
