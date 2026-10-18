#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Reproduce fixed-option branches from one ROM's own fresh boot.

Requires a built option-observation probe and private owner ROM/IPL. Every trial
uses run_coldboot_trial.py and its fixed process limits. Only movement trials use
the explicitly labelled D4 player-death-inhibition assist. No automatic controls,
RAM pokes, transition assistance, fast mode or disabled audit are permitted.
"""
import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

sys.dont_write_bytecode = True
from check_option_geometry import inspect as inspect_geometry, objects

ROOT = Path(__file__).resolve().parents[1]
TOOLS = Path(__file__).resolve().parent
SLOTS = (0x240, 0x280, 0x2c0, 0x300)


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def artifact(prefix, suffix):
    return Path(str(prefix) + suffix)


def write_json(path, value):
    with Path(path).open('x') as stream:
        json.dump(value, stream, indent=2)
        stream.write('\n')


def manifest_kind(path):
    boards = {line.strip().split(':', 1)[1].strip()
              for line in Path(path).read_text().splitlines()
              if line.strip().startswith('board:')}
    if boards == {'SA1-RAM'}:
        return 'sa1'
    if boards == {'LOROM'}:
        return 'original'
    raise ValueError('Use the supplied original.bml or coldboot-sa1.bml manifest')


def clean_environment(assisted=False, automatic=False):
    # getEnv treats even an empty or "0" SFC_* value as enabled in the probe.
    env = {key: value for key, value in os.environ.items() if not key.startswith('SFC_')}
    env['PYTHONDONTWRITEBYTECODE'] = '1'
    if assisted:
        env['SFC_ASSIST_INVULN'] = '1'
    if automatic:
        env['SFC_AUTO_OPTIONS'] = '1'
    return env


def read_memory(prefix, kind):
    data = artifact(prefix, '.bwram' if kind == 'sa1' else '.wram').read_bytes()
    if len(data) != 0x20000:
        raise ValueError('Expected complete 128 KiB logical memory dump')
    return data


def word(memory, address):
    return int.from_bytes(memory[address:address + 2], 'little')


def terminal_options(memory):
    return [[slot] + [word(memory, slot + offset)
                      for offset in (0x0a, 0x0e, 0x10, 0x12, 0x26, 0x36)]
            for slot in SLOTS]


def fields(text):
    return {int(address, 16): int(value, 16)
            for address, value in (pair.split(':') for pair in text.rstrip(';').split(';') if pair)}


def option_rows(path, expected_frames=None):
    rows = []
    with Path(path).open() as stream:
        for raw in csv.DictReader(stream):
            row = {'frame': int(raw['frame']), 'fields': fields(raw['fields']),
                   'objects': objects(raw['objects'])}
            if [obj[0] for obj in row['objects']] != [0x200, *SLOTS, 0x340]:
                raise ValueError('Unexpected or duplicate option observer slot layout')
            if any(len(obj) != 7 for obj in row['objects']):
                raise ValueError('Each observed object must contain seven hexadecimal words')
            rows.append(row)
    if not rows or [row['frame'] for row in rows] != list(range(len(rows))):
        raise ValueError('Option observer frames must be nonempty and contiguous from zero')
    if expected_frames is not None and len(rows) != expected_frames:
        raise ValueError(f'Expected {expected_frames} option rows, got {len(rows)}')
    return rows


def check_audit(prefix, kind):
    if kind == 'original':
        return {'passed': True, 'applied': False,
                'reason': 'Original source legitimately uses original WRAM; SA1 relocation audit is inapplicable.'}
    cmd = [sys.executable, str(TOOLS / 'check_coldboot_accesses.py'),
           str(artifact(prefix, '.audit.tsv')), '--allow-original-startup']
    checked = subprocess.run(cmd, text=True, capture_output=True, env=clean_environment())
    try:
        details = json.loads(checked.stdout)
    except json.JSONDecodeError:
        details = {'stdout': checked.stdout, 'stderr': checked.stderr}
    result = {'passed': checked.returncode == 0, 'applied': True,
              'returncode': checked.returncode, 'details': details}
    write_json(artifact(prefix, '.audit-check.json'), result)
    return result


def run_trial(args, label, input_path, frames, state=None, assisted=False, automatic=False):
    prefix = args.output / label
    if any(prefix.parent.glob(prefix.name + '.*')):
        raise ValueError(f'Refusing to overwrite trial evidence: {label}')
    cmd = [sys.executable, str(TOOLS / 'run_coldboot_trial.py'),
           '--probe', str(args.probe), '--rom', str(args.rom),
           '--manifest', str(args.manifest), '--ipl', str(args.ipl),
           '--input', str(input_path), '--frames', str(frames), '--output', str(prefix)]
    if state is not None:
        cmd += ['--state', str(state)]
    with artifact(prefix, '.driver.log').open('x') as log:
        subprocess.run(cmd, stdout=log, stderr=subprocess.STDOUT,
                       env=clean_environment(assisted, automatic), check=True)
    record = json.loads(artifact(prefix, '.inputs.json').read_text())
    if record.get('files', {}).get(args.rom.name) != digest(args.rom):
        raise ValueError('Trial metadata ROM hash differs from selected ROM')
    for flag in ('observer_off', 'fast_guarded', 'diagnostic_transition'):
        if record.get(flag):
            raise ValueError(f'Forbidden trial flag: {flag}')
    if bool(record.get('assisted_player_death_inhibition')) != assisted:
        raise ValueError('D4 assistance metadata does not match this trial')
    if bool(record.get('automatic_option_controller')) != automatic:
        raise ValueError('Automatic controller metadata does not match this trial')
    if state is not None and record['files'].get(state.name) != digest(state):
        raise ValueError('Trial did not consume the requested exact parent state')
    option_rows(artifact(prefix, '.options.csv'), frames)
    result = {'name': label, 'frames': frames, 'input': input_path.name,
              'prefix': label, 'state_sha256': digest(artifact(prefix, '.state')),
              'parent_state_sha256': digest(state) if state else None,
              'assisted_player_death_inhibition_D4_only': assisted,
              'automatic_option_controller': automatic,
              'audit': check_audit(prefix, args.kind)}
    print(json.dumps({'trial': label, 'audit_passed': result['audit']['passed'],
                      'D4_assisted': assisted}), flush=True)
    return prefix, result


def geometry_result(prefix, require_four=True):
    result = inspect_geometry(artifact(prefix, '.options.csv'))
    result['passed'] = (result['checked_option_frames'] > 0 and
                        result['bad_parent_count'] == 0 and
                        (not require_four or result['four_option_video_frames'] > 0))
    result['scope'] = 'Observed parent graph; signed coordinate deltas are diagnostic, not a visual oracle.'
    write_json(artifact(prefix, '.geometry.json'), result)
    return result


def common_arguments(parser):
    descriptions = {'rom': 'Private owner source ROM or built SA1 candidate',
                    'ipl': 'Private IPL ROM', 'probe': 'Built option observer/collection executable',
                    'manifest': 'source/original.bml or source/coldboot-sa1.bml',
                    'output': 'New evidence directory; must not already exist'}
    for name, help_text in descriptions.items():
        parser.add_argument('--' + name, type=Path, required=True, help=help_text)


def prepare(args, inputs):
    for path in (args.rom, args.ipl, args.probe, args.manifest, *inputs):
        if not path.is_file():
            raise ValueError(f'Missing required input: {path}')
    args.kind = manifest_kind(args.manifest)
    # run_coldboot_trial records inputs by basename; collisions lose provenance.
    names = [path.name for path in (args.rom, args.ipl, args.probe, args.manifest, *inputs)]
    if len(set(names)) != len(names):
        raise ValueError('ROM/IPL/probe/manifest/controller files must have distinct basenames')
    args.output.mkdir(parents=True, exist_ok=False)
    write_json(args.output / 'request.json', {
        'schema_version': 1, 'memory_model': args.kind,
        'inputs': {path.name: digest(path) for path in (args.rom, args.ipl, args.probe, args.manifest, *inputs)},
        'full_effective_address_audit': True, 'process_limits': 'run_coldboot_trial.py -> run_bounded.py',
        'environment_policy': 'All inherited SFC_* variables removed; only explicit D4/automatic flags are set.',
        'external_network': 'Not used',
    })


def run(args):
    inputs = ROOT / 'inputs'
    names = ('fix3-boot-menu960.txt', 'fixed-option-menu1200.txt',
             'fixed-option-shield1-menu1200.txt', 'canonical-cheat600.txt',
             'active-reported-cheat600.txt', 'option-movement1200.txt')
    prepare(args, [inputs / name for name in names])
    report = {'schema_version': 1, 'passed': False, 'memory_model': args.kind,
              'trials': [], 'checks': [],
              'assist_label': 'ASSISTED movement only: player death inhibition D4=1. Menus/cheat branches unassisted.',
              'scope': 'Own-ROM cold boot, fixed-option selection, canonical/short-code branches and two shields; finite regression.'}
    try:
        boot, result = run_trial(args, 'boot', inputs / names[0], 960)
        report['trials'].append(result)
        for shield, menu_input in ((2, names[1]), (1, names[2])):
            label = f'shield{shield}'
            menu, result = run_trial(args, label + '-menu', inputs / menu_input, 1200,
                                     artifact(boot, '.state'))
            report['trials'].append(result)
            memory = read_memory(menu, args.kind)
            equipment = [word(memory, address) for address in range(0xba, 0xc6, 2)]
            setup_ok = (equipment == [17, 2, 6, 4, shield, 2] and
                        all(option[3] == 0 for option in terminal_options(memory)))
            report['checks'].append({'name': label + '-menu-equipment',
                                     'passed': setup_ok, 'equipment': equipment})
            if not setup_ok:
                raise ValueError('Menu did not commit the expected fixed-option loadout with no acquired options')
            if shield == 2:
                short, result = run_trial(args, 'reported-short-code', inputs / names[4], 600,
                                          artifact(menu, '.state'))
                report['trials'].append(result)
                rows = option_rows(artifact(short, '.options.csv'), 600)
                acquired = sum(any(obj[3] != 0 for obj in row['objects'][1:5]) for row in rows)
                report['checks'].append({'name': 'reported-short-code-no-options',
                                         'passed': acquired == 0, 'frames_with_any_options': acquired,
                                         'scope': 'Parser-negative setup diagnostic; no successful cheat claimed.'})
            cheat, result = run_trial(args, label + '-canonical-cheat', inputs / names[3], 600,
                                      artifact(menu, '.state'))
            report['trials'].append(result)
            report['checks'].append({'name': label + '-canonical-geometry', **geometry_result(cheat)})
            movement, result = run_trial(args, label + '-movement-D4-assisted', inputs / names[5], 1200,
                                         artifact(cheat, '.state'), assisted=True)
            report['trials'].append(result)
            report['checks'].append({'name': label + '-movement-geometry', **geometry_result(movement)})
        report['passed'] = (all(trial['audit']['passed'] for trial in report['trials']) and
                            all(check['passed'] for check in report['checks']))
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        report['error'] = str(exc)
    write_json(args.output / 'regression.json', report)
    print(json.dumps(report, indent=2))
    return 0 if report['passed'] else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    common_arguments(parser)
    args = parser.parse_args()
    try:
        return run(args)
    except (OSError, ValueError) as exc:
        parser.exit(1, f'{exc}\n')


if __name__ == '__main__':
    raise SystemExit(main())
