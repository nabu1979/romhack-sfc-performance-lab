#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Validate all four unattended demo selections and advancing wrapped gameplay.

Requires instruction-level start/exit observations. A lifecycle exit is identified
but requires a separate equal-update control comparison before release approval.
"""
import argparse,csv,json,hashlib
from pathlib import Path
from check_game_progress import check

def read_chain(prefixes):
    rows=[];starts=[];exits=[];consumes=[];offset=updates=accepted=audio=0
    for prefix in prefixes:
        def read(suffix):
            with Path(str(prefix)+suffix).open() as f:return list(csv.DictReader(f))
        part=read('.scenes.csv')
        for x in part:
            x['frame']=str(int(x['frame'])+offset)
            x['completed']=str(int(x['completed'])+updates)
            x['accepted']=str(int(x['accepted'])+accepted)
            x['audio_samples']=str(int(x['audio_samples'])+audio)
        for suffix,target in [('.demo-starts.csv',starts),('.demo-exits.csv',exits),('.demo-consumes.csv',consumes)]:
            for x in read(suffix):
                x['frame']=int(x['frame'])+offset
                if 'completed_before' in x:x['completed_before']=int(x['completed_before'])+updates
                target.append(x)
        rows.extend(part);offset+=len(part)
        if part:updates=int(part[-1]['completed']);accepted=int(part[-1]['accepted']);audio=int(part[-1]['audio_samples'])
    return rows,starts,exits,consumes

def expected_streams(rom,layout):
    streams={}
    for e in layout['entries']:
        start=layout['script_bank']*0x8000+(e['start']&0x7fff)
        end=layout['script_bank']*0x8000+(e['terminator']&0x7fff)+2
        data=rom[start:end]
        assert hashlib.sha256(data).hexdigest()==e['script_sha256'],'Demo script changed'
        assert data[-2:]==b'\0\0'
        sequence=[]
        for i in range(0,len(data)-2,2):
            assert data[i]>0
            sequence.extend((e['start']+i+2,n) for n in range(data[i],0,-1))
        assert len(sequence)==e['duration_updates']
        streams[e['selector']]=sequence
    return streams

def analyze(rows,starts,exits,consumes,layout,wrap_updates=600,expected=None):
    errors=[];cycles=[];order=layout['unattended_order'];entries={x['selector']:x for x in layout['entries']}
    selection_order=order+[order[0]]
    if expected is None:errors.append('Source-verified script sequence is required')
    if not rows:errors.append('No scene observations')
    for name,events,strict in [('scenes',rows,True),('starts',starts,True),('exits',exits,True),('consumes',consumes,False)]:
        frames=[int(e['frame']) for e in events]
        if any(b<=a if strict else b<a for a,b in zip(frames,frames[1:])):
            errors.append(name+': nonchronological events')
    if any(int(b['completed'])<int(a['completed']) for a,b in zip(rows,rows[1:])):
        errors.append('Completed-update counter went backwards')
    scene_by_frame={int(r['frame']):r for r in rows}
    previous_ordinal=-1
    for c in consumes:
        f=int(c['frame']);ordinal=int(c['completed_before']);r=scene_by_frame.get(f);before=scene_by_frame.get(f-1)
        if r is None or ordinal<=previous_ordinal:
            errors.append('Invalid or duplicate consume update ordinal');break
        lower=int(before['completed']) if before else 0
        upper=int(r['completed'])
        if not lower<=ordinal<=upper or int(r['accepted'])<ordinal+1 or (ordinal==upper and int(r['accepted'])!=upper+1):
            errors.append('Consume ordinal outside its frame update range');break
        previous_ordinal=ordinal
    if rows:
        last=rows[-1]
        if (int(last['state']),int(last['main_substate']),int(last['substate']),int(last['demo_selector']),int(last['stage']),int(last['pause']))!=(2,1,6,order[0],entries[order[0]]['stage'],0):
            errors.append('Final wrapped snapshot is not unpaused active gameplay')
    if len(exits)!=4:errors.append('Expected exactly four exits and no wrapped exit')
    if starts and any(int(e['frame'])<int(starts[0]['frame']) or (rows and int(e['frame'])>int(rows[-1]['frame'])) for e in exits+consumes):
        errors.append('Orphan script event')
    if len(starts)!=5:errors.append('Expected four selections plus one wrapped start')
    for i,start in enumerate(starts[:5]):
        sel=int(start['selector']);want=selection_order[i];entry=entries[want]
        if sel!=want:errors.append(f'Selection {i}: expected {want}, got {sel}')
        if int(start['script_root'])!=entry['start']:errors.append(f'Selection {i}: wrong script root')
        end=starts[i+1]['frame'] if i+1<len(starts) else (int(rows[-1]['frame'])+1 if rows else 0)
        part=[r for r in rows if start['frame']<=int(r['frame'])<end]
        active=[r for r in part if int(r['state'])==2 and int(r['main_substate'])==1 and int(r['substate'])==6]
        if not active:errors.append(f'Selection {i}: no active gameplay')
        for r in active:
            cursor=int(r['demo_cursor'])
            if int(r['demo_selector'])!=want or int(r['stage'])!=entry['stage']:
                errors.append(f'Selection {i}: corrupt selector/stage');break
            if not entry['start']<=cursor<=entry['terminator'] or (cursor-entry['start'])%2:
                errors.append(f'Selection {i}: invalid script cursor');break
        used=[c for c in consumes if start['frame']<=int(c['frame'])<end]
        previous=None
        actual=[(int(c['cursor']),int(c['remaining'])) for c in used]
        if expected is not None and actual!=expected[want][:len(actual)]:
            errors.append(f'Selection {i}: consumed sequence differs from original script')
        for c in used:
            cursor,remaining=int(c['cursor']),int(c['remaining'])
            if int(c['selector'])!=want or not 1<=remaining<=255 or not entry['start']+2<=cursor<=entry['terminator']:
                errors.append(f'Selection {i}: invalid consumed script record');break
            if previous is None:
                if cursor!=entry['start']+2:errors.append(f'Selection {i}: skipped first script record')
            else:
                oldcursor,oldremaining=previous
                if cursor==oldcursor:
                    if remaining!=oldremaining-1 or oldremaining<=1:errors.append(f'Selection {i}: invalid script countdown')
                elif cursor==oldcursor+2:
                    if oldremaining!=1:errors.append(f'Selection {i}: premature script record advance')
                else:errors.append(f'Selection {i}: skipped or backwards script cursor')
            previous=(cursor,remaining)
        # A quiescent completed update cannot still expose a pre-DEC cursor/countdown.
        latest=None;consume_index=0
        for r in part:
            while consume_index<len(used) and int(used[consume_index]['frame'])<=int(r['frame']):
                latest=used[consume_index];consume_index+=1
            if latest is None:continue
            if int(r['state'])!=2 or int(r['main_substate'])!=1 or int(r['substate']) not in [6,7,8]:continue
            if int(r['busy']) or r['accepted']!=r['completed']:continue
            if int(r['completed'])<=int(latest['completed_before']):continue
            if (int(r['demo_cursor']),int(r['demo_remaining']))!=(int(latest['cursor']),int(latest['remaining'])-1):
                errors.append(f'Selection {i}: quiescent scene differs from consumed script state');break
        event={'consumed_script_updates':len(used),'selector':want,'stage':entry['stage'],'start_frame':start['frame'],'active_frames':len(active)}
        if i<4:
            endings=[e for e in exits if start['frame']<=e['frame']<end]
            if len(endings)!=1:errors.append(f'Selection {i}: expected exactly one exit')
            else:
                e=endings[0];event['exit']=e
                if any(int(c['frame'])>int(e['frame']) for c in used):
                    errors.append(f'Selection {i}: consumed script after exit')
                if int(e['selector'])!=want or int(e['stage'])!=entry['stage']:errors.append(f'Selection {i}: corrupt exit identity')
                if e['reason']=='script_zero':
                    if len(used)!=entry['duration_updates'] or previous!=(entry['terminator'],1):
                        errors.append(f'Selection {i}: premature or malformed script completion')
                    if len(set(int(c['cursor']) for c in used))!=entry['records']:
                        errors.append(f'Selection {i}: skipped script records')
                    if int(e['cursor'])!=entry['terminator'] or int(e['remaining'])!=0 or int(e['substate'])!=6:
                        errors.append(f'Selection {i}: invalid script terminator')
                elif e['reason']=='death_or_lifecycle':
                    if int(e['substate'])<8:errors.append(f'Selection {i}: invalid lifecycle exit')
                    if previous is None or (int(e['cursor']),int(e['remaining']))!=(previous[0],previous[1]-1):
                        errors.append(f'Selection {i}: lifecycle exit differs from consumed state')
                else:errors.append(f'Selection {i}: unexpected exit reason')
                phase=0
                sequence=[(2,2),(2,3),(2,4),(2,5),(0,0),(0,1)]
                for r in part:
                    if int(r['frame'])<e['frame']:continue
                    if phase<len(sequence) and (int(r['state']),int(r['main_substate']))==sequence[phase]:phase+=1
                if phase!=len(sequence):errors.append(f'Selection {i}: incomplete cleanup/ranking/logo chain')
        elif active:
            if len(used)<wrap_updates:errors.append('Wrapped first demo lacks validated script consumption')
            progressed=len(set((r['completed'],r['world_timer'],r['demo_cursor']) for r in active))
            event['distinct_progress_observations']=progressed
            actual_updates=sum(max(0,int(b['completed'])-int(a['completed'])) for a,b in zip(active,active[1:]))
            event['completed_update_increments']=actual_updates
            if actual_updates<wrap_updates:errors.append('Wrapped first demo lacks completed updates')
            if progressed<wrap_updates or len({r['world_timer'] for r in active})<wrap_updates:
                errors.append('Wrapped first demo has insufficient advancing gameplay')
        cycles.append(event)
    progress=check(rows)
    if progress['stalls']:errors.append('Dispatcher/video stall detected')
    return {'complete':not errors,'errors':errors,'selections':cycles,'progress':progress,
            'lifecycle_exits_require_control_comparison':any(e['reason']=='death_or_lifecycle' for e in exits),
            'frames':len(rows),'required_wrap_updates':wrap_updates}

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('prefixes',nargs='+',type=Path)
    p.add_argument('--layout',type=Path,default=Path(__file__).resolve().parent.parent/'source/demo-rotation-layout.json')
    p.add_argument('--rom',type=Path,required=True)
    p.add_argument('--wrap-updates',type=int,default=600)
    a=p.parse_args();layout=json.loads(a.layout.read_text());r=analyze(*read_chain(a.prefixes),layout,a.wrap_updates,expected_streams(a.rom.read_bytes(),layout))
    print(json.dumps(r,indent=2));raise SystemExit(not r['complete'])
