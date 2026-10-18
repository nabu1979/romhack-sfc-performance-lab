#!/usr/bin/env python3
"""Verify a finite, hash-linked boss-defeat/stage2 evidence chain; never run an emulator."""
import argparse
import csv
import hashlib
import json
from pathlib import Path


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read_rows(path):
    with Path(path).open() as handle:
        return list(csv.DictReader(handle))


def check(prefixes, rom_sha256, min_stage1_updates=600, freeze_frames=120):
    require(len(rom_sha256) == 64 and all(c in '0123456789abcdef' for c in rom_sha256), 'Expected lowercase ROM SHA256')
    require(min_stage1_updates > 0 and freeze_frames > 0, 'Positive update/stall thresholds required')
    segments = []
    stream = []
    prior_prefix = None
    prior_global = None
    guard_failures = []
    for raw in prefixes:
        prefix = Path(raw).resolve()
        meta = json.loads(Path(str(prefix) + '.inputs.json').read_text())
        resources = json.loads(Path(str(prefix) + '.resources.json').read_text())
        env = resources.get('environment', {})
        require(not meta.get('diagnostic_transition', True) and not env.get('SFC_DIAGNOSTIC_TRANSITION'), f'{prefix.name}: diagnostic transition is forbidden')
        require(not meta.get('observer_off', True) and not env.get('SFC_OBSERVER_OFF'), f'{prefix.name}: observer-off evidence is insufficient')
        require(not env.get('SFC_POKES'), f'{prefix.name}: RAM pokes are forbidden')
        require(set(env) <= {'SFC_ASSIST_INVULN', 'SFC_FAST_GUARDED'}, f'{prefix.name}: unapproved environment controls')
        assisted = bool(meta.get('assisted_player_death_inhibition'))
        fast = bool(meta.get('fast_guarded'))
        require(assisted == bool(env.get('SFC_ASSIST_INVULN')), f'{prefix.name}: assistance metadata mismatch')
        require(fast == bool(env.get('SFC_FAST_GUARDED')), f'{prefix.name}: observer metadata mismatch')
        argv = resources['argv']
        require(len(argv) in [7, 8], f'{prefix.name}: unrecognized invocation shape')
        require(Path(argv[5]).resolve() == prefix, f'{prefix.name}: output-prefix mismatch')
        require(int(argv[4]) == meta['frames'], f'{prefix.name}: frame metadata mismatch')
        files = meta['files']
        checked_files = {}
        for arg in [argv[0], argv[1], argv[2], argv[3], argv[6]] + argv[7:]:
            file = Path(arg)
            require(file.is_file(), f'{prefix.name}: missing input {file}')
            actual = digest(file)
            require(files.get(file.name) == actual, f'{prefix.name}: input hash mismatch {file.name}')
            checked_files[file.name] = actual
        require(checked_files[Path(argv[1]).name] == rom_sha256, f'{prefix.name}: wrong ROM')
        require(resources.get('executable_sha256') == digest(argv[0]), f'{prefix.name}: executable hash mismatch')
        if prior_prefix is not None:
            require(len(argv) == 8 and Path(argv[7]).resolve() == Path(str(prior_prefix) + '.state'), f'{prefix.name}: broken state ancestry')
        if resources.get('timed_out') or resources.get('returncode') != 0:
            guard_failures.append({'prefix': prefix.name, 'returncode': resources.get('returncode'), 'timed_out': resources.get('timed_out')})
        game = read_rows(str(prefix) + '.gameplay.csv')
        scenes = read_rows(str(prefix) + '.scenes.csv')
        require(len(game) == len(scenes) == meta['frames'], f'{prefix.name}: incomplete frame rows')
        for i, (g, s) in enumerate(zip(game, scenes)):
            require(int(g['frame']) == int(s['frame']) == i, f'{prefix.name}: frame ordering mismatch')
            for ga, sa in [('main','state'), ('substate','substate'), ('stage','stage'), ('world_timer','world_timer')]:
                mask = 65535 if ga=='world_timer' else 255  # scenes stores low bytes; gameplay stores words.
                require((int(g[ga]) & mask) == int(s[sa]), f'{prefix.name}: gameplay/scenes mismatch at frame{i}: {ga}')
            global_frame = int(s['global_frame'])
            if prior_global is not None:
                require(((global_frame-prior_global) & 65535) <= 2, f'{prefix.name}: backward/discontinuous global frame')
            prior_global = global_frame
            stream.append({'prefix': prefix.name, 'local_frame': i, **{k:int(v) for k,v in g.items()},
                           'busy':int(s['busy']), 'pause':int(s['pause']), 'completed':int(s['completed']),
                           'global_frame':global_frame})
        segments.append({'prefix':prefix.name, 'frames':len(game), 'observer':'fast_guarded' if fast else 'full',
                         'effective_address_coverage':not fast, 'assisted_player_death_inhibition':assisted,
                         'input_state':Path(argv[7]).name if len(argv)==8 else None, 'checked_input_hashes':checked_files,
                         'artifact_hashes':{suffix:digest(str(prefix)+suffix) for suffix in ['.inputs.json','.resources.json','.gameplay.csv','.scenes.csv']}})
        prior_prefix = prefix
    require(stream, 'No evidence rows')
    initialized = defeated = transitioned = None
    hp = None
    hp_steps = []
    violations = []
    advances = stall = max_stall = 0
    first_stall = None
    previous = None
    for index, row in enumerate(stream):
        def event():
            return {'prefix':row['prefix'], 'frame':row['frame'], 'global_frame':row['global_frame']}
        if initialized is None and row['stage']==0 and row['boss_type']==33 and row['boss_hp']==16:
            initialized = event(); hp = 16; hp_steps.append(16)
        elif initialized is not None and defeated is None:
            if row['stage'] != 0:
                violations.append('Stage changed before verified boss defeat')
            elif row['boss_type']==33:
                new = row['boss_hp']
                if new != hp:
                    if new != hp-1 or not 0<=new<=16:
                        violations.append(f'Unexpected boss HP transition {hp}->{new}')
                    hp = new; hp_steps.append(new)
                    if new == 0:
                        defeated = event()
            elif row['boss_hp']==0 and hp==1 and row['boss_type']==3:
                # A killing hit replaces boss type21 with explosion/death type03 in the same frame.
                hp = 0; hp_steps.append(0); defeated = event()
            else:
                violations.append('Boss disappeared without observed final hit/death-object sequence')
                hp = None
                break
        if previous is not None and previous['stage']==0 and row['stage']==1:
            if defeated is not None:
                transitioned = event()
            else:
                violations.append('Stage0->1 lacks verified prior boss defeat')
        if transitioned is not None:
            if row['stage'] != 1:
                violations.append('Left stage1 before end of evidence')
            active = row['stage']==1 and row['main']==4 and row['substate']==6 and not row['pause']
            stable = previous is not None and previous['stage']==1 and active and previous['main']==4 and previous['substate']==6 and not previous['pause']
            if stable:
                delta = (row['world_timer']-previous['world_timer']) & 65535
                if delta:
                    require(delta < 0x8000, 'World timer moved backward during stage1')
                    completed_update = row['completed'] > (previous['completed'] if row['prefix']==previous['prefix'] else 0)
                    if completed_update:
                        advances += 1
                    stall = 0
                else:
                    stall += 1; max_stall = max(max_stall, stall)
                    if stall >= freeze_frames and first_stall is None:
                        first_stall = event()
            else:
                stall = 0
        previous = row
    passed = bool(initialized and defeated and transitioned and advances>=min_stage1_updates and not violations and not first_stall and not guard_failures)
    status = 'passed' if passed else 'failed' if violations or first_stall or guard_failures else 'pending'
    return {'schema':1,'status':status,'rom_sha256':rom_sha256,'segments':segments,
            'assistance_scope':'Only recorded SFC_ASSIST_INVULN player death inhibition (D4/D5) is allowed; no HP or transition pokes. This is assisted gameplay, not unassisted completion.',
            'assistance_verification_limit':'Metadata and executable hashes are verified; the checker does not independently prove arbitrary executable behavior.',
            'ancestry_scope':'Every provided continuation links to the preceding output state; ancestry before first provided segment is hash-anchored but not behaviorally rechecked.',
            'boss_initialized':initialized,'boss_hp_steps':hp_steps,'boss_defeated':defeated,'stage0_to1':transitioned,
            'stage1_advancing_updates':advances,'required_stage1_advancing_updates':min_stage1_updates,
            'max_stage1_stall_frames':max_stall,'first_freeze':first_stall,'guard_failures':guard_failures,
            'violations':sorted(set(violations)),'completion_claim':'Finite boss-hit sequence and stage2 advancement only; no whole-game claim.'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('prefixes', nargs='+', type=Path)
    parser.add_argument('--rom-sha256', required=True)
    parser.add_argument('--min-stage1-updates', type=int, default=600)
    parser.add_argument('--freeze-frames', type=int, default=120)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    try:
        result = check(args.prefixes, args.rom_sha256, args.min_stage1_updates, args.freeze_frames)
    except (ValueError, KeyError, OSError) as error:
        result = {'status':'invalid_evidence','error':str(error)}
    rendered = json.dumps(result, indent=2)+'\n'
    if args.output:
        args.output.write_text(rendered)
    print(rendered, end='')
    return 0 if result['status']=='passed' else 2 if result['status']=='invalid_evidence' else 1


if __name__ == '__main__':
    raise SystemExit(main())
