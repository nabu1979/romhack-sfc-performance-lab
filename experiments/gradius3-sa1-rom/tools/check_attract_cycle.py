#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Check sustained progress through first attract exit and next gameplay entry."""
import argparse,csv,json
from pathlib import Path
from check_game_progress import check

def analyze(paths):
    rows=[];frames=updates=audio=0
    for path in paths:
        with path.open() as stream:part=list(csv.DictReader(stream))
        for x in part:
            x['frame']=str(int(x['frame'])+frames)
            x['completed']=str(int(x['completed'])+updates)
            x['audio_samples']=str(int(x['audio_samples'])+audio)
        rows.extend(part);frames+=len(part)
        if part:updates=int(part[-1]['completed']);audio=int(part[-1]['audio_samples'])
    progress=check(rows);events=[];phase=0
    for x in rows:
        main,sub,game=int(x['state']),int(x['main_substate']),int(x['substate'])
        match=(phase==0 and main==2 and sub==1 and game==6) or (phase==1 and main==2 and sub==2) or (phase==2 and main==2 and sub==3) or (phase==3 and main==2 and sub==4) or (phase==4 and main==2 and sub==5) or (phase==5 and main==0 and sub==0) or (phase==6 and main==0 and sub==1) or (phase==7 and main==2 and sub==1 and game==6)
        if match:
            events.append({'event':['first_demo_play','first_demo_end','cleanup','ranking','ranking_end','restart_initialize','attract_restart','next_demo_play'][phase],'frame':int(x['frame']),'stage':int(x['stage'])});phase+=1
    return {'frame_index_base':0,'frames':frames,'events':events,'first_demo_exit_to_attract_restart':phase>=7,'full_cycle_and_next_entry':phase==8,'progress':progress}

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('scenes',nargs='+',type=Path);p.add_argument('--require-next-demo',action='store_true');a=p.parse_args();r=analyze(a.scenes);print(json.dumps(r,indent=2));raise SystemExit(bool(r['progress']['stalls']) or not r['first_demo_exit_to_attract_restart'] or (a.require_next_demo and not r['full_cycle_and_next_entry']))
