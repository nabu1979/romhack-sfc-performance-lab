#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Four private-artifact rejection tests; no emulator or source-input writes.

Required evidence is symlinked into a temporary directory. Only the selected
mutant artifact is copied and changed there. Temporary private data is removed
on completion. Output contains pass flags and failed-check names, not payloads.
"""
import argparse
import json
from pathlib import Path
import tempfile
from check_ff6_phase_challenge import Inputs, audit_one


def prepare(source, temporary):
    source = Path(source).resolve()
    prefix = Path(temporary) / 'mutant'
    for item in source.parent.glob(source.name + '.*'):
        (Path(str(prefix) + item.name[len(source.name):])).symlink_to(item)
    return prefix


def replace(prefix, suffix, data):
    target = Path(str(prefix) + suffix)
    target.unlink()
    target.write_bytes(data)


def mutate_count(prefix):
    p = Path(str(prefix) + '.phase-summary.json')
    data = json.loads(p.read_bytes())
    data['executed_nops'] -= 1
    replace(prefix, '.phase-summary.json', json.dumps(data).encode())


def mutate_unfinished(prefix):
    p = Path(str(prefix) + '.phase-summary.json')
    data = json.loads(p.read_bytes())
    data['finished'] = False
    data['byte_left_patched'] = True
    replace(prefix, '.phase-summary.json', json.dumps(data).encode())


def mutate_cgram(prefix):
    suffix = '.job-transfer.tsv'
    lines = Path(str(prefix) + suffix).read_bytes().splitlines(keepends=True)
    for index, line in enumerate(lines):
        row = list(map(int, line.split()))
        if row[0] == 6 and row[3] == 0x2122 and row[5] == 1:
            del lines[index]
            break
    else:
        raise ValueError('No destination event to mutate')
    replace(prefix, suffix, b''.join(lines))


def mutate_partial_palette(prefix):
    suffix = '.phase-start.wram'
    data = bytearray(Path(str(prefix) + suffix).read_bytes())
    data[0x30C2] ^= 1
    replace(prefix, suffix, bytes(data))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ['control', 'valid', 'early', 'out']:
        p.add_argument('--' + name, required=True)
    a = p.parse_args()
    results = []
    cases = [
        ('wrong_nop_count', a.valid, False, mutate_count, 'challenge_completed_unpatched'),
        ('unfinished_patched_summary', a.valid, False, mutate_unfinished, 'challenge_completed_unpatched'),
        ('missing_cgram_write', a.early, True, mutate_cgram, 'negative_observes_full_partial_palette_consumption'),
        ('altered_partial_palette_value', a.early, True, mutate_partial_palette, 'negative_dma_source_and_destination_equal_partial_snapshot'),
    ]
    for name, source, fault, mutation, expected_failure in cases:
        with tempfile.TemporaryDirectory(prefix='ff6-phase-artifact-rejection-') as temporary:
            prefix = prepare(source, temporary)
            mutation(prefix)
            report = audit_one(Inputs(prefix), Inputs(a.control), fault)
            rejected = not report['passed'] and expected_failure in report['failed_checks']
            results.append({'case': name, 'passed': rejected,
                            'failed_checks': report['failed_checks']})
    result = {'passed': all(item['passed'] for item in results), 'tests': results,
              'scope': 'Artifact-integrity rejection tests only; no emulator execution.'}
    Path(a.out).write_text(json.dumps(result, indent=2, sort_keys=True) + '\n')
    print(json.dumps({'passed': result['passed'], 'tests': len(results)}))
    return 0 if result['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
