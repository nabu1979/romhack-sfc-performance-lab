#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Detect a stalled gameplay dispatcher/video while emulated audio continues."""
import argparse,csv,json
from pathlib import Path

def check(rows,limit=120):
    stalls=[];same=0;waiting=0;last=None;max_same=max_wait=0;timer_same=max_timer=0
    for row in rows:
        active=(int(row['state'])==4 or (int(row['state'])==2 and int(row['main_substate'])==1)) and int(row['substate'])==6 and not int(row['pause'])
        if last:
            unchanged=all(row[k]==last[k] for k in ['completed','world_timer','framebuffer_hash'])
            same=same+1 if active and unchanged else 0
            waiting=waiting+1 if int(row['busy'])==1 and row['completed']==last['completed'] else 0
            stable=active and all(row[k]==last[k] for k in ['state','main_substate','substate','pause'])
            timer_same=timer_same+1 if stable and row['world_timer']==last['world_timer'] else 0
            max_timer=max(max_timer,timer_same)
            max_same=max(max_same,same);max_wait=max(max_wait,waiting)
            if (same==limit or waiting==limit or timer_same==limit):
                stalls.append({'frame':int(row['frame']),'unchanged_game_video_frames':same,'busy_wait_frames':waiting,'unchanged_active_world_timer_frames':timer_same,'audio_advancing':int(row['audio_samples'])>int(last['audio_samples']),'cpu_pc':int(row['cpu_pc']),'sa1_pc':int(row['sa1_pc'])})
        else:same=waiting=0
        last=row
    return {'stalls':stalls,'max_unchanged_game_video_frames':max_same,'max_busy_wait_frames':max_wait,'max_unchanged_active_world_timer_frames':max_timer,'limit_frames':limit}

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('scenes',type=Path);p.add_argument('--limit',type=int,default=120);a=p.parse_args()
    result=check(list(csv.DictReader(a.scenes.open())),a.limit);print(json.dumps(result,indent=2));raise SystemExit(bool(result['stalls']))
