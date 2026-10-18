#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Pure CSV/provenance fixtures; no game emulator or probe is executed."""
import argparse
import copy
import csv
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import check_option_geometry as geometry
import run_option_collection as collection
import run_option_regression as regression


def fixture_objects():
    return [[0x200, 128, 112, 1, 1, 0, 0],
            [0x240, 112, 96, 4, 1, 0x200, 0],
            [0x280, 112, 128, 4, 1, 0x200, 1],
            [0x2c0, 104, 80, 4, 1, 0x240, 2],
            [0x300, 104, 144, 4, 1, 0x280, 3],
            [0x340, 0, 0, 2, 1, 0, 0]]


class GeometryFixtures(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def csv(self, observations):
        path = self.root / 'options.csv'
        with path.open('w') as stream:
            writer = csv.writer(stream)
            writer.writerow(('frame', 'fields', 'objects'))
            for frame, objects in enumerate(observations):
                writer.writerow((frame, 'a2:0;ae:80;b0:0;',
                                 ''.join(':'.join(f'{value:x}' for value in obj) + ';' for obj in objects)))
        return path

    def cli(self, path, *flags):
        return subprocess.run([sys.executable, '-B', str(Path(geometry.__file__)), str(path), *flags],
                              text=True, capture_output=True, env=regression.clean_environment())

    def test_correct_four_parents(self):
        result = geometry.inspect(self.csv([fixture_objects()]))
        self.assertEqual(result['checked_option_frames'], 4)
        self.assertEqual(result['four_option_video_frames'], 1)
        self.assertEqual(result['bad_parent_count'], 0)
        self.assertEqual(result['maximum_absolute_player_delta'], 32)

    def test_wrong_shield_parents_are_detected_even_with_close_coordinates(self):
        objects = fixture_objects()
        objects[3][5] = objects[4][5] = 0x340
        result = geometry.inspect(self.csv([objects]))
        self.assertEqual(result['bad_parent_count'], 2)
        self.assertEqual([bad['actual_parent'] for bad in result['first_bad_parents']], [0x340, 0x340])
        self.assertEqual([bad['expected_parent'] for bad in result['first_bad_parents']], [0x240, 0x280])

    def test_reused_slots_resolve_by_ordinal(self):
        objects = fixture_objects()
        for obj, ordinal, parent in zip(objects[1:5], (3, 2, 1, 0), (0x2c0, 0x300, 0x200, 0x200)):
            obj[6], obj[5] = ordinal, parent
        result = geometry.inspect(self.csv([objects]))
        self.assertEqual(result['bad_parent_count'], 0)
        self.assertEqual(result['four_option_video_frames'], 1)

    def test_duplicate_zero_ordinals_cannot_pass_as_four_options(self):
        objects = fixture_objects()
        for obj in objects[1:5]:
            obj[6], obj[5] = 0, 0x200
        path = self.csv([objects])
        result = geometry.inspect(path)
        self.assertEqual(result['bad_parent_count'], 4)
        self.assertTrue(all(bad['expected_parent'] is None for bad in result['first_bad_parents']))
        self.assertNotEqual(self.cli(path, '--require-four').returncode, 0)

    def test_out_of_range_ordinal_four_is_rejected(self):
        objects = fixture_objects()
        objects[4][6] = 4
        objects[4][5] = 0x2c0  # Would otherwise satisfy the unchecked ordinal-2 rule.
        path = self.csv([objects])
        result = geometry.inspect(path)
        self.assertGreater(result['bad_parent_count'], 0)
        self.assertTrue(any(bad['ordinal'] == 4 and bad['expected_parent'] is None
                            for bad in result['first_bad_parents']))
        self.assertNotEqual(self.cli(path, '--require-four').returncode, 0)

    def test_no_active_options_cannot_pass_positive_or_negative_cli(self):
        objects = fixture_objects()
        for obj in objects[1:5]:
            obj[3] = 0
        path = self.csv([objects])
        result = geometry.inspect(path)
        self.assertEqual(result['checked_option_frames'], 0)
        self.assertEqual(result['four_option_video_frames'], 0)
        for flags in ((), ('--expect-bad',), ('--require-four',)):
            output = self.cli(path, *flags)
            self.assertNotEqual(output.returncode, 0)
            self.assertIn('No active fixed option observed', output.stderr)

    def test_signed_coordinate_wrap_reports_small_delta(self):
        objects = fixture_objects()
        objects[0][1:3] = [2, 2]
        for obj in objects[1:5]:
            obj[1:3] = [0xfffa, 0xfffe]
        wrapped = geometry.inspect(self.csv([objects]))
        self.assertEqual(wrapped['maximum_absolute_player_delta'], 8)
        for obj in objects[1:5]:
            obj[1:3] = [-6, -2]
        signed = geometry.inspect(self.csv([objects]))
        self.assertEqual(signed['maximum_absolute_player_delta'], 8)
        self.assertEqual(signed['bad_parent_count'], 0)

    def test_missing_or_ambiguous_ordinal_parent_is_bad(self):
        for remove in (True, False):
            objects = fixture_objects()
            if remove:
                objects[1][3] = 0
            else:
                objects[2][6] = 0
            result = geometry.inspect(self.csv([objects]))
            self.assertGreater(result['bad_parent_count'], 0)
            self.assertTrue(any(bad['expected_parent'] is None for bad in result['first_bad_parents']))

    def test_uninitialized_objects_do_not_create_false_parent_errors(self):
        objects = fixture_objects()
        objects[3][4] = objects[4][4] = 0
        objects[3][5] = objects[4][5] = 0x340
        result = geometry.inspect(self.csv([objects]))
        self.assertEqual(result['checked_option_frames'], 2)
        self.assertEqual(result['bad_parent_count'], 0)
        output = self.cli(self.csv([objects]), '--require-four')
        self.assertNotEqual(output.returncode, 0)
        self.assertIn('No four-option window', output.stderr)

    def test_cli_positive_and_negative_expectations_are_distinct(self):
        good = self.csv([fixture_objects()])
        self.assertEqual(self.cli(good, '--require-four').returncode, 0)
        self.assertNotEqual(self.cli(good, '--expect-bad').returncode, 0)
        objects = fixture_objects()
        objects[4][5] = 0x340
        bad = self.csv([objects])
        self.assertNotEqual(self.cli(bad).returncode, 0)
        self.assertEqual(self.cli(bad, '--expect-bad', '--require-four').returncode, 0)

    def test_runner_rejects_duplicate_slot_layout_and_missing_frames(self):
        objects = fixture_objects()
        objects[2][0] = objects[1][0]
        with self.assertRaisesRegex(ValueError, 'slot layout'):
            regression.option_rows(self.csv([objects]), 1)
        with self.assertRaisesRegex(ValueError, 'Expected 2'):
            regression.option_rows(self.csv([fixture_objects()]), 2)


class ReproductionFixtures(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def file(self, name, data):
        path = self.root / name
        path.write_bytes(data)
        return path

    def record(self, path, data):
        path.write_text(json.dumps(data))

    def source_chain(self):
        rom = self.file('owner.sfc', b'ROM fixture')
        ipl = self.file('ipl.rom', b'IPL fixture')
        manifest = self.file('original.bml', b'game\n  board: LOROM\nboard: LOROM\n')
        probe = self.file('probe', b'not executable; fixture only')
        boot = self.file('boot.state', b'own boot fixture')
        menu = self.file('menu.state', b'own menu fixture')
        common = {path.name: regression.digest(path) for path in (rom, ipl, manifest, probe)}
        boot_input = regression.ROOT / 'inputs/fix3-boot-menu960.txt'
        menu_input = regression.ROOT / 'inputs/fixed-option-menu1200.txt'
        records = (
            (boot, {'frames': 960, 'files': {**common, boot_input.name: regression.digest(boot_input)}}),
            (menu, {'frames': 1200, 'files': {**common, menu_input.name: regression.digest(menu_input),
                                             boot.name: regression.digest(boot)}}),
        )
        for state, record in records:
            prefix = state.with_suffix('')
            self.record(regression.artifact(prefix, '.inputs.json'), record)
            self.record(regression.artifact(prefix, '.resources.json'),
                        {'returncode': 0, 'timed_out': False, 'environment': {}})
        return argparse.Namespace(rom=rom, ipl=ipl, manifest=manifest, probe=probe,
                                  state=menu, ancestor_state=[], output=self.root / 'new-output')

    def test_all_inherited_sfc_flags_are_removed(self):
        with patch.dict(os.environ, {'SFC_POKES': 'bad', 'SFC_OBSERVER_OFF': '0',
                                     'SFC_AUTO_OPTIONS': '1', 'SFC_FUTURE_ASSIST': '1', 'OTHER': 'kept'}):
            env = regression.clean_environment()
            self.assertFalse(any(key.startswith('SFC_') for key in env))
            self.assertEqual(env['OTHER'], 'kept')
            assisted = regression.clean_environment(True, True)
            self.assertEqual({k: v for k, v in assisted.items() if k.startswith('SFC_')},
                             {'SFC_ASSIST_INVULN': '1', 'SFC_AUTO_OPTIONS': '1'})

    def test_original_and_sa1_manifest_classification(self):
        for board, expected in (('LOROM', 'original'), ('SA1-RAM', 'sa1')):
            path = self.file('manifest.bml', f'game\n  board: {board}\nboard: {board}\n'.encode())
            self.assertEqual(regression.manifest_kind(path), expected)
        with self.assertRaisesRegex(ValueError, 'manifest'):
            regression.manifest_kind(self.file('unknown.bml', b'board: UNKNOWN'))

    def test_original_audit_is_explicitly_inapplicable(self):
        result = regression.check_audit(self.root / 'no-audit-file-needed', 'original')
        self.assertTrue(result['passed'])
        self.assertFalse(result['applied'])

    def test_source_chain_reaches_exact_own_boot(self):
        args = self.source_chain()
        chain = collection.verify_state_chain(args)
        self.assertEqual([item['frames'] for item in chain], [1200, 960])
        self.assertEqual(chain[0]['parent_state_sha256'], chain[1]['state_sha256'])

    def test_wrong_rom_and_modified_ancestor_are_rejected(self):
        args = self.source_chain()
        args.rom.write_bytes(b'other ROM')
        with self.assertRaisesRegex(ValueError, 'ROM hash'):
            collection.verify_state_chain(args)
        args.rom.write_bytes(b'ROM fixture')
        (self.root / 'boot.state').write_bytes(b'foreign state')
        with self.assertRaisesRegex(ValueError, 'Ancestor state hash'):
            collection.verify_state_chain(args)

    def test_assisted_or_cheat_ancestry_is_rejected(self):
        args = self.source_chain()
        record_path = self.root / 'menu.inputs.json'
        record = json.loads(record_path.read_text())
        record['assisted_player_death_inhibition'] = True
        self.record(record_path, record)
        with self.assertRaisesRegex(ValueError, 'unassisted'):
            collection.verify_state_chain(args)
        record.pop('assisted_player_death_inhibition')
        record['frames'] = 600
        self.record(record_path, record)
        with self.assertRaisesRegex(ValueError, '1200-frame fixed-option menu'):
            collection.verify_state_chain(args)

    def test_new_output_directory_cannot_be_reused(self):
        args = self.source_chain()
        regression.prepare(args, [])
        with self.assertRaises(FileExistsError):
            regression.prepare(args, [])

    def test_driven_inputs_must_cover_each_frame(self):
        path = self.file('driven.txt', b'0 32768\n1 32896\n')
        self.assertEqual(collection.driven_inputs(path, 2), [0x8000, 0x8080])
        path.write_text('0 32768\n2 32896\n')
        with self.assertRaisesRegex(ValueError, 'frame or button mask'):
            collection.driven_inputs(path, 2)

    def test_normal_purchase_requires_meter_and_actual_button_evidence(self):
        objects = fixture_objects()
        for obj in objects[1:5]:
            obj[3] = 0
        previous = {'frame': 0, 'fields': {0xb0: 5, 0xa2: 0, 0xae: 0x80}, 'objects': objects}
        current = copy.deepcopy(previous)
        current['fields'].update({0xb0: 0, 0xa2: 0x8080})
        current['objects'][1][3] = 4
        purchases, _ = collection.observe_purchases([current], [0x8080], previous, 'fixture')
        self.assertTrue(purchases[0]['normal_meter_purchase_verified'])
        purchases, _ = collection.observe_purchases([current], [0x8000], previous, 'fixture')
        self.assertFalse(purchases[0]['normal_meter_purchase_verified'])
        previous['fields'][0xb0] = 0
        purchases, _ = collection.observe_purchases([current], [0x8080], previous, 'fixture')
        self.assertFalse(purchases[0]['normal_meter_purchase_verified'])


if __name__ == '__main__':
    unittest.main()
