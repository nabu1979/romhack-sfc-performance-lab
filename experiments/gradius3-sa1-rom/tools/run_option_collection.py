#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Collect four fixed options through recorded normal controller purchases.

Continue a verified same-ROM menu state. The collection probe chooses directions,
fire and the configured power-up button; its only RAM assistance is D4 player
death inhibition. It must not spawn capsules or edit equipment/count/coordinates.
Runs at most --max-frames (default 24000), in bounded 1200-frame segments.
"""
import argparse
import json
from pathlib import Path
import subprocess
import sys

sys.dont_write_bytecode = True
from check_option_geometry import inspect as inspect_geometry
from run_option_regression import (
    ROOT, SLOTS, artifact, common_arguments, digest, manifest_kind,
    option_rows, prepare, read_memory, run_trial, terminal_options, word, write_json,
)


def verify_state_chain(args):
    """Verify exact parent hashes back to a known controller-only fresh boot.

    Legacy inputs.json records use basenames. Search only adjacent files and
    explicitly supplied --ancestor-state paths; never guess another ROM's state.
    """
    sources = {path.name: path for path in args.ancestor_state}
    if len(sources) != len(args.ancestor_state):
        raise ValueError('Ancestor state basenames must be unique')
    expected = {'ROM': digest(args.rom), 'manifest': digest(args.manifest), 'IPL': digest(args.ipl)}
    boot_input = ROOT / 'inputs/fix3-boot-menu960.txt'
    menus = [ROOT / 'inputs/fixed-option-menu1200.txt',
             ROOT / 'inputs/fixed-option-shield1-menu1200.txt']
    menu_hashes = {digest(path) for path in menus}
    chain, visited = [], set()
    current = args.state
    while True:
        resolved = current.resolve()
        if resolved in visited:
            raise ValueError('Cycle in source state ancestry')
        visited.add(resolved)
        if current.suffix != '.state':
            raise ValueError('Source and ancestor states must use the .state suffix')
        prefix = current.with_suffix('')
        record = json.loads(artifact(prefix, '.inputs.json').read_text())
        files = record.get('files', {})
        for name, wanted in expected.items():
            if wanted not in files.values():
                raise ValueError(f'{current.name}: recorded {name} hash does not match selected input')
        for flag in ('observer_off', 'fast_guarded', 'diagnostic_transition',
                     'assisted_player_death_inhibition', 'automatic_option_controller'):
            if record.get(flag):
                raise ValueError(f'{current.name}: source ancestry must be unassisted/full-audit ({flag})')
        resources = json.loads(artifact(prefix, '.resources.json').read_text())
        if resources.get('returncode') != 0 or resources.get('timed_out'):
            raise ValueError(f'{current.name}: source trial did not finish successfully')
        if resources.get('environment'):
            raise ValueError(f'{current.name}: unexpected SFC_* environment in source ancestry')
        parents = [(name, value) for name, value in files.items() if name.endswith('.state')]
        item = {'state': current.name, 'state_sha256': digest(current),
                'inputs_record_sha256': digest(artifact(prefix, '.inputs.json')),
                'resource_record_sha256': digest(artifact(prefix, '.resources.json')),
                'frames': record.get('frames')}
        chain.append(item)
        if len(chain) == 1:
            if record.get('frames') != 1200 or not (set(files.values()) & menu_hashes):
                raise ValueError('Supplied state must be a recorded 1200-frame fixed-option menu branch')
        if not parents:
            if record.get('frames') != 960 or files.get(boot_input.name) != digest(boot_input):
                raise ValueError('Ancestry must end at the supplied 960-frame fresh-boot input sequence')
            break
        if len(parents) != 1:
            raise ValueError('A trial must have exactly one parent state')
        name, wanted = parents[0]
        adjacent = current.parent / name
        parent = adjacent if adjacent.is_file() else sources.get(name)
        if parent is None or not parent.is_file():
            raise ValueError(f'Missing ancestor {name}; supply its exact file with --ancestor-state')
        if digest(parent) != wanted:
            raise ValueError(f'Ancestor state hash mismatch: {name}')
        item['parent_state_sha256'] = wanted
        current = parent
    if len(chain) != 2:
        raise ValueError('Expected a direct menu continuation of one fresh boot, without intervening cheat or gameplay states')
    return chain


def driven_inputs(path, frames):
    values = []
    with Path(path).open() as stream:
        for line in stream:
            frame_text, mask_text = line.split()
            frame, mask = int(frame_text), int(mask_text)
            if frame != len(values) or not 0 <= mask <= 0xffff:
                raise ValueError('Invalid actual driven-input frame or button mask')
            values.append(mask)
    if len(values) != frames:
        raise ValueError('Actual driven-input log does not cover every frame')
    return values


def observe_purchases(rows, masks, previous, label):
    purchases = []
    for row in rows:
        old_slots = {obj[0] for obj in previous['objects'][1:5] if obj[3] == 4}
        new_slots = {obj[0] for obj in row['objects'][1:5] if obj[3] == 4}
        added = new_slots - old_slots
        if added:
            before, after = previous['fields'], row['fields']
            button = after[0xae]
            proof = (len(added) == 1 and before[0xb0] == 5 and after[0xb0] == 0 and
                     button != 0 and bool(after[0xa2] & button) and
                     bool(masks[row['frame']] & button))
            purchases.append({'trial': label, 'frame': row['frame'], 'added_slots': sorted(added),
                              'meter_before': before[0xb0], 'meter_after': after[0xb0],
                              'configured_powerup_mask': button,
                              'observed_fresh_input': after[0xa2],
                              'actual_driven_mask': masks[row['frame']],
                              'normal_meter_purchase_verified': proof})
        previous = row
    return purchases, previous


def run(args):
    if not 1200 <= args.max_frames <= 24000 or args.max_frames % 1200:
        raise ValueError('--max-frames must be a multiple of 1200 from 1200 through 24000')
    for path in (args.state, args.rom, args.ipl, args.probe, args.manifest):
        if not path.is_file():
            raise ValueError(f'Missing required input: {path}')
    args.kind = manifest_kind(args.manifest)
    ancestry = verify_state_chain(args)
    source_prefix = args.state.with_suffix('')
    memory = read_memory(source_prefix, args.kind)
    if word(memory, 0xc0) != 4 or any(obj[3] for obj in terminal_options(memory)):
        raise ValueError('Source menu must select C0=4 and have no acquired options')
    idle = ROOT / 'inputs/normal-idle.txt'
    if idle.read_text().strip():
        raise ValueError('The collection runner requires the empty idle input file')
    prepare(args, [idle])
    report = {'schema_version': 1, 'passed': False, 'memory_model': args.kind,
              'max_frames': args.max_frames, 'executed_frames': 0, 'source_ancestry': ancestry,
              'assist_label': 'ASSISTED: D4 player death inhibition only; capsule targeting and purchases are controller input.',
              'scope': 'Normal acquisition; no pause cheat, capsule spawning or option/count/coordinate RAM pokes.',
              'trials': [], 'normal_meter_purchases': [], 'termination': 'not_started',
              'provenance_limit': 'Local input/resource records identify generating inputs and exact parent hashes; they are not signed attestations of output-state bytes.'}
    previous = {'fields': {address: word(memory, address) for address in range(0x80, 0xe0, 2)},
                'objects': [[0x200] + [word(memory, 0x200 + offset)
                                      for offset in (0xa, 0xe, 0x10, 0x12, 0x26, 0x36)],
                            *terminal_options(memory), [0x340, 0, 0, 0, 0, 0, 0]]}
    state = args.state
    try:
        for total in range(1200, args.max_frames + 1, 1200):
            label = f'collect-{total:05d}-D4-assisted'
            prefix, trial = run_trial(args, label, idle, 1200, state, assisted=True, automatic=True)
            rows = option_rows(artifact(prefix, '.options.csv'), 1200)
            actual_path = artifact(prefix, '.driven-inputs.txt')
            masks = driven_inputs(actual_path, 1200)
            purchases, previous = observe_purchases(rows, masks, previous, label)
            report['normal_meter_purchases'].extend(purchases)
            geometry = inspect_geometry(artifact(prefix, '.options.csv'))
            geometry['passed'] = geometry['bad_parent_count'] == 0
            # Early zero-option segments are valid, but cannot establish success.
            write_json(artifact(prefix, '.geometry.json'), geometry)
            trial['geometry'] = geometry
            trial['actual_driven_inputs'] = actual_path.name
            trial['actual_driven_inputs_sha256'] = digest(actual_path)
            report['trials'].append(trial)
            report['executed_frames'] = total
            memory = read_memory(prefix, args.kind)
            options = terminal_options(memory)
            report['terminal_options'] = options
            report['terminal_meter'] = word(memory, 0xb0)
            state = artifact(prefix, '.state')
            four_initialized = all(obj[3] == 4 and obj[4] == 1 for obj in options)
            print(json.dumps({'frames': total, 'fixed_options': sum(obj[3] == 4 for obj in options),
                              'normal_purchases': len(report['normal_meter_purchases']),
                              'bad_parents': geometry['bad_parent_count']}), flush=True)
            if four_initialized:
                report['termination'] = 'four_initialized_fixed_options'
                break
        else:
            report['termination'] = 'explicit_frame_limit_reached'
        report['passed'] = (
            report['termination'] == 'four_initialized_fixed_options' and
            all(trial['audit']['passed'] and trial['geometry']['passed'] for trial in report['trials']) and
            len(report['normal_meter_purchases']) >= 4 and
            all(purchase['normal_meter_purchase_verified'] for purchase in report['normal_meter_purchases']))
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as exc:
        report['termination'] = 'error'
        report['error'] = str(exc)
    write_json(args.output / 'collection.json', report)
    print(json.dumps(report, indent=2))
    return 0 if report['passed'] else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    common_arguments(parser)
    parser.add_argument('--state', type=Path, required=True, help='Own-ROM fixed-option menu .state')
    parser.add_argument('--ancestor-state', type=Path, action='append', default=[],
                        help='Exact ancestor file if it is not adjacent to its descendant state')
    parser.add_argument('--max-frames', type=int, default=24000)
    args = parser.parse_args()
    try:
        return run(args)
    except (OSError, ValueError, KeyError) as exc:
        parser.exit(1, f'{exc}\n')


if __name__ == '__main__':
    raise SystemExit(main())
