#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Check the fixed option's logical parent graph, independent of shield position.

Consumes read-only option observer CSV. This is not a whole-game visual oracle.
Coordinates are recorded as signed deltas, not compared at unequal video phases.
"""
import argparse
import csv
import json
from pathlib import Path


def objects(text):
    return [[int(v, 16) for v in row.split(':')]
            for row in text.rstrip(';').split(';') if row]


def inspect(path):
    bad = []
    checked = 0
    four_frames = 0
    maximum_delta = 0
    last = None
    with Path(path).open() as stream:
        rows = list(csv.DictReader(stream))
    for row in rows:
        slots = objects(row['objects'])
        player = slots[0]
        active = [s for s in slots[1:5] if s[3] == 4 and s[4] == 1]
        four_frames += len(active) == 4
        for s in active:
            ordinal = s[6]
            if ordinal not in range(4) or sum(p[6] == ordinal for p in active) != 1:
                expected = None
            elif ordinal < 2:
                expected = 0x200
            else:
                parents = [p[0] for p in active if p[6] == ordinal - 2]
                expected = parents[0] if len(parents) == 1 else None
            checked += 1
            if expected is None or s[5] != expected:
                bad.append({'frame': int(row['frame']), 'slot': s[0],
                            'ordinal': ordinal, 'actual_parent': s[5],
                            'expected_parent': expected})
            delta = [((s[k] - player[k] + 32768) % 65536) - 32768
                     for k in (1, 2)]
            maximum_delta = max(maximum_delta, *map(abs, delta))
        last = slots
    return {'checked_option_frames': checked, 'four_option_video_frames': four_frames,
            'bad_parent_count': len(bad), 'first_bad_parents': bad[:8],
            'maximum_absolute_player_delta': maximum_delta, 'terminal_slots': last}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('csv', type=Path)
    p.add_argument('--require-four', action='store_true')
    p.add_argument('--expect-bad', action='store_true')
    a = p.parse_args()
    result = inspect(a.csv)
    assert result['checked_option_frames'] > 0, 'No active fixed option observed'
    if a.require_four:
        assert result['four_option_video_frames'] > 0, 'No four-option window'
    assert bool(result['bad_parent_count']) == a.expect_bad, result
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
