#!/usr/bin/env python3
"""Pure synthetic partition tests; no emulator, private reports, or network."""
import copy
import unittest

import check_candidate_partition as c
import check_guard_trace as guard
from test_check_guard_trace import encoded, fixture as guard_fixture


def snapshot(clock):
    return {'frame': 1, 'master_clock': clock, 'cpu_master_cycles': clock - 100,
            'gdma_master_cycles': 0, 'hdma_master_cycles': 0}


def candidate(index, start, end, sequence):
    duration = None if end is None else end - start
    return {'index': index, 'start': snapshot(start), 'end': None if end is None else snapshot(end),
        'sequence_at_start': sequence, 'sequence_at_end': None if end is None else sequence,
        'configured_next_vblank_deadline': None,
        'completion_vs_configured_deadline': 'incomplete_job' if end is None else 'deadline_boundary_not_observed',
        'configured_deadline_margin_master_cycles': None,
        'result_sha256': None if end is None else '2' * 64,
        'measured_deltas': None if end is None else {'elapsed_master_cycles': duration,
            'cpu_master_cycles': duration, 'gdma_master_cycles': 0, 'hdma_master_cycles': 0,
            'accounting_residual_master_cycles': 0, 'accounting_matches': True}}


def recount(probe):
    jobs = probe['jobs']
    for index, job in enumerate(jobs):
        job['index'] = index
    incomplete = sum(job['end'] is None for job in jobs)
    missing = sum(job['configured_next_vblank_deadline'] is None for job in jobs)
    probe.update(record_count=len(jobs), completed_jobs=len(jobs) - incomplete,
        incomplete_jobs=incomplete, jobs_without_observed_deadline=missing,
        complete_job_and_deadline_observations=sum(job['end'] is not None
            and job['configured_next_vblank_deadline'] is not None for job in jobs),
        active_record_index=len(jobs) - 1 if incomplete else None,
        evidence_status='incomplete_jobs' if incomplete else 'deadline_boundaries_unobserved'
            if missing else 'complete_observations_semantics_unvalidated')


class CandidatePartitionTests(unittest.TestCase):
    def setUp(self):
        self.trace, self.outer, self.recipe = guard_fixture()
        self.outer['initial_state']['serialized_machine_sha256'] = '4' * 64
        self.outer.update(source={'collector_revision': 'synthetic'},
            movie={'normalized_ymv_sha256': '5' * 64}, cpu_timing_experiment={'requested': False},
            measurement_semantics={'units': 'master cycles'})
        self.outer['capture']['sampled_intervals'] = 1
        self.outer['frames'] = [{'sample_index': 0, 'emulated_frame_index': 1,
            'interval_start_master_clock': 100, 'interval_end_master_clock': 1000,
            'initial_partial': False, 'measured': {'elapsed_master_cycles': 900,
                'cpu_master_cycles': 900, 'gdma_master_cycles': 0, 'hdma_master_cycles': 0,
                'halted_master_cycles': 0, 'stopped_master_cycles': 0},
            'accounting_matches': True, 'accounting_errors': 0, 'accounting_residual_master_cycles': 0}]
        self.inner = copy.deepcopy(self.outer)
        self.inner['work_probes']['recipe_sha256'] = '6' * 64
        self.inner['work_probes']['effective_config'].update(start_pc=0x8ef1, end_pc=0x82a6)
        self.inner['work_probes']['jobs'] = [candidate(0, 300, 350, 11), candidate(1, 600, 650, 12)]
        recount(self.inner['work_probes'])

    def evaluate(self, offset=1, observed=None):
        if observed is None:
            observed = guard.evaluate(self.trace, encoded(self.outer), encoded(self.recipe))
        return c.evaluate(encoded(self.outer), encoded(self.inner), encoded(observed), offset)

    def accepted(self, **kwargs):
        result = self.evaluate(**kwargs)
        self.assertEqual(result['failed_conditions'], [])
        self.assertEqual(result['status'], 'observed')
        self.assertEqual(result['causal_bottleneck'], 'unknown')
        self.assertEqual(result['sa1_potential'], 'unknown')
        self.assertIsNone(result['predicted_speedup'])
        return result

    def rejected(self, label=None, **kwargs):
        result = self.evaluate(**kwargs)
        self.assertEqual(result['status'], 'rejected')
        self.assertTrue(result['failed_conditions'])
        self.assertNotIn('pairs', result)
        if label is not None:
            self.assertIn(label, result['failed_conditions'])
        return result

    def test_pair_totals_and_rejections_use_guard_clocks(self):
        result = self.accepted()
        self.assertEqual(result['summary']['paired_complete_jobs'], 2)
        self.assertEqual(result['summary']['measured_totals']['outer']['elapsed_master_cycles'], 400)
        self.assertEqual(result['summary']['measured_totals']['inner']['elapsed_master_cycles'], 100)
        self.assertEqual(result['summary']['candidate_elapsed_share_of_outer'], 0.25)
        self.assertEqual(result['summary']['busy_rejects_strictly_before_candidate_start'], 2)
        self.assertEqual(result['summary']['jobs_where_first_busy_reject_precedes_candidate'], 2)
        self.assertEqual(result['pairs'][0]['actual_busy_reject_master_clocks'], [250, 350])
        self.assertEqual(result['pairs'][0]['inner']['measured_deltas']['gdma_master_cycles'], 0)

    def test_sequence_wrap_is_modulo_u16(self):
        for i, sequence in enumerate((65535, 0)):
            outer = self.outer['work_probes']['jobs'][i]
            outer['sequence_at_start'], outer['sequence_at_end'] = sequence, (sequence + 1) % 65536
            inner = self.inner['work_probes']['jobs'][i]
            inner['sequence_at_start'] = inner['sequence_at_end'] = (sequence + 1) % 65536
        self.accepted()

    def test_zero_and_non_one_offsets_are_explicit(self):
        for offset in (0, 9, 65535):
            with self.subTest(offset=offset):
                for a, b in zip(self.outer['work_probes']['jobs'], self.inner['work_probes']['jobs']):
                    b['sequence_at_start'] = b['sequence_at_end'] = (a['sequence_at_start'] + offset) % 65536
                self.accepted(offset=offset)

    def test_outer_end_does_not_impose_hardcoded_increment(self):
        self.outer['work_probes']['jobs'][0]['sequence_at_end'] = 42
        result = self.accepted()
        self.assertEqual(result['pairs'][0]['outer']['sequence_at_end'], 42)

    def test_wrong_offset_and_changed_inner_counter_fail(self):
        self.rejected('candidate_sequence_offset_mismatch', offset=2)
        self.inner['work_probes']['jobs'][0]['sequence_at_end'] = 12
        self.rejected('candidate_sequence_offset_mismatch')

    def test_reject_at_candidate_start_is_not_before(self):
        self.inner['work_probes']['jobs'][0] = candidate(0, 250, 350, 11)
        result = self.accepted()
        self.assertEqual(result['pairs'][0]['busy_rejects_strictly_before_candidate_start'], 0)
        self.assertIs(result['pairs'][0]['first_busy_reject_precedes_candidate'], False)
        self.assertEqual(result['summary']['jobs_where_first_busy_reject_precedes_candidate'], 1)

    def test_none_and_all_rejections_before(self):
        for start1, start2, expected in ((200, 500, 0), (375, 675, 4)):
            with self.subTest(expected=expected):
                self.inner['work_probes']['jobs'] = [candidate(0, start1, 390, 11),
                                                     candidate(1, start2, 690, 12)]
                result = self.accepted()
                self.assertEqual(result['summary']['busy_rejects_strictly_before_candidate_start'], expected)

    def test_no_busy_observation_remains_none(self):
        self.trace = b''.join(line for line in self.trace.splitlines(keepends=True) if b'pc=00:824a' not in line)
        result = self.accepted()
        self.assertEqual(result['summary']['paired_jobs_without_busy_reject'], 2)
        self.assertIsNone(result['pairs'][0]['first_busy_reject_precedes_candidate'])

    def test_initial_and_final_partial_counts_retained(self):
        self.outer['work_probes']['epoch_initial_partial'] = True
        self.inner['work_probes']['epoch_initial_partial'] = True
        self.inner['work_probes']['jobs'].insert(0, candidate(0, 120, 180, 10))
        self.inner['work_probes']['jobs'].append(candidate(3, 850, None, 13))
        recount(self.inner['work_probes'])
        result = self.accepted()
        self.assertEqual(result['summary']['paired_complete_jobs'], 2)
        self.assertEqual(result['summary']['unpaired_inner_complete_jobs'], 1)
        self.assertEqual(result['summary']['unpaired_inner_incomplete_jobs'], 1)
        self.assertIsNone(result['partials']['outer']['initial_partial_job_count'])
        self.assertEqual(result['partials']['outer']['incomplete_jobs'], 1)
        self.assertEqual(result['partials']['inner']['record_count'], 4)
        self.assertEqual([r['reason'] for r in result['partials']['unpaired_inner_jobs']],
            ['inside_unobserved_initial_outer_partial', 'inside_final_incomplete_outer_job'])

    def test_complete_candidate_in_final_partial_not_counted_as_pair(self):
        self.inner['work_probes']['jobs'].append(candidate(2, 850, 950, 13))
        recount(self.inner['work_probes'])
        result = self.accepted()
        self.assertEqual(result['summary']['paired_complete_jobs'], 2)
        self.assertEqual(result['summary']['unpaired_inner_complete_jobs'], 1)
        self.assertEqual(result['summary']['measured_totals']['inner']['elapsed_master_cycles'], 100)

    def test_unmarked_initial_or_middle_extra_candidate_rejected(self):
        for start, end in ((120, 180), (410, 490)):
            with self.subTest(start=start):
                self.inner['work_probes']['jobs'] = sorted(
                    [candidate(0, 300, 350, 11), candidate(1, 600, 650, 12), candidate(2, start, end, 10)],
                    key=lambda job: job['start']['master_clock'])
                recount(self.inner['work_probes'])
                self.rejected('unmatched_candidate_outside_partial_regions')

    def test_missing_and_multiple_matches_rejected(self):
        saved = copy.deepcopy(self.inner)
        self.inner['work_probes']['jobs'].pop(0)
        recount(self.inner['work_probes'])
        self.rejected('missing_or_multiple_candidate_jobs')
        self.inner = saved
        self.inner['work_probes']['jobs'].insert(1, candidate(1, 360, 380, 11))
        recount(self.inner['work_probes'])
        self.rejected('missing_or_multiple_candidate_jobs')

    def test_overlap_duplicate_and_crossing_boundaries_rejected(self):
        saved = copy.deepcopy(self.inner)
        for extra in (candidate(1, 325, 375, 11), copy.deepcopy(self.inner['work_probes']['jobs'][0])):
            self.inner = copy.deepcopy(saved)
            self.inner['work_probes']['jobs'].insert(1, extra)
            recount(self.inner['work_probes'])
            self.rejected('nonmonotonic_job_snapshot')
        self.inner = saved
        self.inner['work_probes']['jobs'][0] = candidate(0, 190, 250, 11)
        self.rejected('candidate_crosses_outer_boundary')

    def test_physical_frame_and_provenance_changes_rejected(self):
        saved = copy.deepcopy(self.inner)
        changes = [('frames', lambda r: r['frames'][0].update(interval_end_master_clock=999)),
            ('initial_state', lambda r: r['initial_state'].update(serialized_machine_sha256='7' * 64)),
            ('rom', lambda r: r['rom'].update(sha256='8' * 64)),
            ('settings', lambda r: r['settings'].update(nominal_full_frame_master_cycles=1001)),
            ('capture', lambda r: r['capture'].update(sample_end_master_clock=999)),
            ('source', lambda r: r['source'].update(collector_revision='other')),
            ('movie', lambda r: r['movie'].update(normalized_ymv_sha256='8' * 64))]
        for field, change in changes:
            with self.subTest(field=field):
                self.inner = copy.deepcopy(saved)
                change(self.inner)
                self.rejected(field + '_mismatch')

    def test_guard_failure_and_fingerprints_rejected(self):
        observed = guard.evaluate(self.trace, encoded(self.outer), encoded(self.recipe))
        changes = [('guard_output_not_successful', lambda g: g.update(failed_conditions=['fixture_failure'])),
            ('guard_outer_report_fingerprint_mismatch', lambda g: g['inputs']['report'].update(sha256='0' * 64)),
            ('guard_rom_binding_mismatch', lambda g: g['source_binding'].update(loaded_rom_sha256='0' * 64)),
            ('guard_job_identity_mismatch', lambda g: g['jobs'][0].update(start_master_clock=201)),
            ('guard_event_writer_mismatch', lambda g: g['jobs'][0]['guard_events'][0].update(kind='clear'))]
        for label, change in changes:
            with self.subTest(label=label):
                changed = copy.deepcopy(observed)
                change(changed)
                self.rejected(label, observed=changed)

    def test_guard_boundaries_and_writer_identity_rejected(self):
        observed = guard.evaluate(self.trace, encoded(self.outer), encoded(self.recipe))
        for key in ('watch_pc_observation_boundary', 'probe_pc_observation_boundary'):
            changed = copy.deepcopy(observed)
            changed['source_binding'][key] = 'after_execution'
            self.rejected('guard_observation_boundary_mismatch', observed=changed)
        for key, value in (('pc', '008252'), ('value', '00'), ('bus_address', '00003d')):
            changed = copy.deepcopy(observed)
            changed['jobs'][0]['guard_events'][0][key] = value
            self.rejected('guard_event_writer_mismatch', observed=changed)

    def test_nonfinite_partial_metadata_fails_closed(self):
        observed = guard.evaluate(self.trace, encoded(self.outer), encoded(self.recipe))
        observed['partials']['unused_extra'] = float('inf')
        raw = encoded(observed).replace(b'Infinity', b'1e999')
        result = c.evaluate(encoded(self.outer), encoded(self.inner), raw, 1)
        self.assertEqual(result['failed_conditions'], ['invalid_json_value'])
        self.assertNotIn('partials', result)

    def test_equal_numeric_bool_does_not_hide_identity_change(self):
        self.inner['frames'][0]['sample_index'] = False
        self.rejected('frames_mismatch')

    def test_sequence_storage_must_be_same_physical_counter(self):
        self.inner['work_probes']['effective_config']['sequence_u16_offset'] += 1
        self.rejected('sequence_storage_mismatch')

    def test_invalid_offsets_integer_bounds_and_caps(self):
        for offset in (-1, 65536, True, 1.0):
            self.rejected('sequence_offset_u16', offset=offset)
        saved = copy.deepcopy(self.inner)
        for invalid in (-1, 65536, True, 1.0):
            self.inner = copy.deepcopy(saved)
            self.inner['work_probes']['jobs'][0]['sequence_at_start'] = invalid
            self.rejected('job_sequence_start')
        self.inner = saved
        self.inner['work_probes']['jobs'][0]['start']['master_clock'] = 2**64
        self.rejected('job_snapshot_integer')
        self.inner['work_probes']['jobs'] = [candidate(i, 200, 250, 11) for i in range(129)]
        recount(self.inner['work_probes'])
        self.rejected('report_job_count')
        result = c.evaluate(b' ' * (c.LIMIT + 1), b'{}', b'{}', 1)
        self.assertEqual(result['failed_conditions'], ['outer_report_size_limit'])

    def test_duplicate_json_keys_and_nonfinite_values_rejected(self):
        for raw in (b'{"a":1,"a":2}', b'{"a":NaN}'):
            result = c.evaluate(raw, b'{}', b'{}', 1)
            self.assertEqual(result['status'], 'rejected')
        self.inner['frames'][0]['measured']['elapsed_master_cycles'] = float('inf')
        # An overflowed numeric literal also becomes infinity in Python's parser.
        raw = encoded(self.inner).replace(b'Infinity', b'1e999')
        result = c.evaluate(encoded(self.outer), raw, b'{}', 1)
        self.assertEqual(result['failed_conditions'], ['invalid_json_value'])


if __name__ == '__main__':
    unittest.main()
