#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Check observed menu fields and equipment, without inferring unlogged phases."""
import argparse
import csv
import hashlib
import json
from pathlib import Path

FIELDS = {'0032':'main','0034':'phase','1500':'menu_state','1504':'preset','1506':'shield','1508':'edit_column','1516':'edit_phase'}
ORDER = tuple(FIELDS.values()) + ('loadout_words',)
LOADOUT = '150A_150C_150E_1510_1512_1514'
EQUIPMENT = 'equipment_words_BA_BC_BE_C0_C2_C4'

def read_rows(path):
    rows = []
    with Path(path).open() as f:
        for raw in csv.DictReader(f):
            row = {key:int(raw[key]) for key in ('frame',) + tuple(FIELDS.values())}
            values = [int(v,16) for v in raw['loadout'].split(':') if v]
            if len(values) != 12 or any(not 0 <= v <= 255 for v in values):
                raise ValueError(f"Invalid 12-byte loadout at frame {row['frame']}")
            row['loadout_words'] = tuple(values[i] | values[i+1]<<8 for i in range(0,12,2))
            rows.append(row)
    return rows

def observable(expected):
    result = {}; omitted = []
    for key, value in expected.items():
        if key in FIELDS:
            result[FIELDS[key]] = value
        elif key == LOADOUT:
            result['loadout_words'] = tuple(value)
        elif key in ('150A','150C','150E','1510','1512','1514'):
            result['choice_' + str((int(key,16)-0x150a)//2)] = value
        else:
            omitted.append(key)
    return result, omitted

def differences(row, expected):
    diff = {}
    for key,value in expected.items():
        actual = row['loadout_words'][int(key[7:])] if key.startswith('choice_') else row[key]
        if actual != value:
            diff[key] = {'expected':value,'actual':actual}
    return diff

def check_trace(rows, intent):
    count = intent['frames']; deviations = []; omitted = set(); checks = 0
    frame_ids = [r['frame'] for r in rows]
    if frame_ids != list(range(count)):
        deviations.append({'kind':'frame_coverage','expected_frames':count,'actual_rows':len(rows),'contiguous_exact':False})
    by_frame = {r['frame']:r for r in rows}
    events = intent['events']
    for i,event in enumerate(events):
        expected, skip = observable(event.get('expected_after_settling',{}))
        omitted.update(skip)
        if not expected:
            continue
        checks += 1
        next_frame = events[i+1]['start_frame'] if i+1<len(events) else count
        # Three stable observations immediately before the next input. This
        # allows one-frame poll latency and all explicit scroll/blink waits.
        window = list(range(max(event['end_frame_exclusive']+1,next_frame-3),next_frame))
        if not window or any(frame not in by_frame for frame in window):
            deviations.append({'kind':'settling_window_missing','event':i,'button':event['button'],'window':window})
            continue
        bad = [{'frame':frame,'fields':differences(by_frame[frame],expected)} for frame in window]
        bad = [r for r in bad if r['fields']]
        if bad:
            deviations.append({'kind':'settled_expectation','event':i,'button':event['button'],'window':window,'first_bad':bad[0]})
    for checkpoint in intent.get('checkpoints',[]):
        if 'logical_words' not in checkpoint:
            continue
        checks += 1
        expected, skip = observable(checkpoint['logical_words']);omitted.update(skip)
        frame = checkpoint['frame']
        if frame not in by_frame:
            deviations.append({'kind':'checkpoint_missing','frame':frame})
        else:
            diff = differences(by_frame[frame],expected)
            if diff:
                deviations.append({'kind':'checkpoint','frame':frame,'fields':diff})
    return {'passed':not deviations,'frames':len(rows),'observable_checks':checks,'deviation_count':len(deviations),'deviations':deviations[:12],'unverified_fields':sorted(omitted-{EQUIPMENT}), 'equipment_checked_separately':EQUIPMENT in omitted}

def logical_sequence(rows, end_exclusive):
    sequence = []
    for row in rows:
        if row['frame'] >= end_exclusive:
            break
        value = tuple(row[k] for k in ORDER)
        if not sequence or value != sequence[-1]['state']:
            sequence.append({'frame':row['frame'],'state':value})
    return sequence

def compare_sequences(original, candidate, end_exclusive):
    a = logical_sequence(original,end_exclusive);b = logical_sequence(candidate,end_exclusive)
    mismatch = next((i for i in range(min(len(a),len(b))) if a[i]['state'] != b[i]['state']),None)
    if mismatch is None and len(a)!=len(b):
        mismatch = min(len(a),len(b))
    result = {'passed':mismatch is None,'end_frame_exclusive':end_exclusive,'method':'Run-length-compressed observed logical states; repeated-frame duration may differ. Compare only before final confirmation; gameplay reuse of menu RAM excluded.','fields':ORDER,'original_states':len(a),'candidate_states':len(b)}
    if mismatch is not None:
        result['first_difference'] = {'index':mismatch,'original':a[mismatch] if mismatch<len(a) else None,'candidate':b[mismatch] if mismatch<len(b) else None}
    return result

def equipment_words(memory):
    if len(memory) != 0x20000:
        raise ValueError('Expected complete 128 KiB WRAM/BW-RAM dump')
    return [int.from_bytes(memory[p:p+2],'little') for p in range(0xba,0xc6,2)]

def analyze(original, candidate, original_memory, candidate_memory, intent):
    a = check_trace(original,intent);b = check_trace(candidate,intent)
    commit = [e for e in intent['events'] if EQUIPMENT in e.get('expected_after_settling',{})]
    if len(commit)!=1:
        raise ValueError('Intent must identify exactly one final equipment commit')
    expected = commit[0]['expected_after_settling'][EQUIPMENT]
    sequence = compare_sequences(original,candidate,commit[0]['start_frame'])
    wa = equipment_words(original_memory);wb = equipment_words(candidate_memory)
    equipment = {'passed':wa==wb==expected,'offsets_hex':['00BA','00BC','00BE','00C0','00C2','00C4'],'expected':expected,'original':wa,'candidate':wb,'original_candidate_equal':wa==wb}
    return {'schema_version':1,'logical_navigation_passed':a['passed'] and b['passed'] and sequence['passed'] and equipment['passed'],'original':a,'candidate':b,'logical_sequence':sequence,'final_equipment':equipment,'limitations':['1502 is not recorded and is not proven by this checker.','No screenshot/pixel equality or complete gameplay-transition claim.','Settling checks use three frames immediately before the next planned input; sequence comparison ignores repeated-frame duration.']}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--original',type=Path,required=True,help='Original run prefix (without .menu.csv/.wram)')
    p.add_argument('--candidate',type=Path,required=True,help='Candidate run prefix (without .menu.csv/.bwram)')
    p.add_argument('--intent',type=Path,default=Path(__file__).resolve().parents[1]/'inputs/menu-full-navigation-intent.json')
    p.add_argument('--output',type=Path,required=True);args=p.parse_args()
    paths={'original_csv':Path(str(args.original)+'.menu.csv'),'candidate_csv':Path(str(args.candidate)+'.menu.csv'),'original_memory':Path(str(args.original)+'.wram'),'candidate_memory':Path(str(args.candidate)+'.bwram')}
    try:
        report=analyze(read_rows(paths['original_csv']),read_rows(paths['candidate_csv']),paths['original_memory'].read_bytes(),paths['candidate_memory'].read_bytes(),json.loads(args.intent.read_text()))
        report['sha256']={name:hashlib.sha256(path.read_bytes()).hexdigest() for name,path in paths.items()}
        report['sha256']['intent']=hashlib.sha256(args.intent.read_bytes()).hexdigest()
    except (ValueError,KeyError,OSError) as e:
        report={'schema_version':1,'logical_navigation_passed':False,'error':str(e)}
    args.output.parent.mkdir(parents=True,exist_ok=True);args.output.write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2));return 0 if report['logical_navigation_passed'] else 1

if __name__=='__main__':
    raise SystemExit(main())
