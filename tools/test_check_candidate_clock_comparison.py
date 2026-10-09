#!/usr/bin/env python3
"""Synthetic offline comparison tests; no emulator, private inputs or network."""
import copy
import unittest

import check_candidate_clock_comparison as c
import check_guard_trace as guard
import check_anchored_cpu_counterfactual as anchored
from test_check_anchored_cpu_counterfactual import fixture as anchored_fixture, STATE, CYCLES
from test_check_guard_trace import encoded, fixture as guard_fixture, watch


def fixture():
    _, reports, _, _, _ = anchored_fixture()
    _, _, recipe = guard_fixture()
    recipe['max_post_capture_master_cycles'] = CYCLES
    for report, speed in zip(reports, (1, 2, 1)):
        report['settings']['cpu_overclock_divisor'] = 1
        report['source']['collector_revision'] = 'candidate-window-counterfactual-experimental-uncommitted'
        report['initial_state']['serialized_machine_sha256'] = STATE
        report['work_probes'].update(schema_version=1, pc_observation_boundary=guard.PROBE_BOUNDARY)
        report['cpu_timing_experiment'].update(model=c.LOCAL_MODEL, actual_speed_multiplier=1,
            effective_state_sha256=STATE, requested_mode='candidate_window', requested_inside_divisor=speed,
            outside_divisor=1, initial_bus_divisor=1, actual_speed_multiplier_scope='baseline bus',
            applied_at='candidate hook', scope='candidate only')
        config = {'schema_version': 1, 'caller_pc': 0x82a2, 'entry_pc': 0x8ef1,
                  'return_pc': 0x82a6, 'loaded_rom_sha256': report['rom']['sha256']}
        records = []
        for i, job in enumerate(report['work_probes']['jobs']):
            arm = job['start']['master_clock'] + 100
            complete = job['end'] is not None
            duration = job['measured_deltas']['elapsed_master_cycles'] // 2 if complete else 10
            records.append({'call_index': i + 1, **{k: config[k] for k in c.PCS},
                'caller_sp': 0x1ff0, 'entry_sp': 0x1fed, 'requested_divisor': speed,
                'arm_clock': arm, 'begin_clock': arm, 'end_clock': arm + duration if complete else None,
                'observed_through_clock': arm + duration, **{k: 0 for k in c.CYCLES},
                'candidate_cpu_master_cycles': duration, 'candidate_steps': 2 if complete else 1,
                'interrupt_steps': 0, 'descendant_calls': 0, 'interrupt_dispatches': 0,
                'matched_interrupt_returns': 0, 'peak_depth': 1, 'complete': complete,
                'partial_reason': None if complete else 'capture_ended_active', 'failure': None,
                'phase_at_end': 'idle' if complete else 'active', 'depth_at_end': 0 if complete else 1,
                'interrupt_depth_at_end': 0})
        counters = {k: 0 for k in c.COUNTERS}
        counters.update(observed_steps=1000, caller_hits=len(records), validated_calls=len(records),
            entries=len(records), completed_calls=len(records) - 1, partial_calls=1,
            candidate_steps=sum(r['candidate_steps'] for r in records), peak_depth=1)
        report['candidate_timing_experiment'] = {'schema_version': 1, 'config': config,
            'controller_config': {**{k: config[k] for k in c.PCS}, 'divisor': speed},
            'input_recipe_sha256': '7' * 64, 'requested_inside_divisor': speed, 'outside_divisor': 1,
            'initial_divisor_remainder': 0, 'end_divisor_remainder': speed - 1, 'failure': None,
            'counters': counters, 'unobserved_prefix': {'begin_pc': 0x8000,
                'begin_clock': report['initial_state']['master_clock'], 'end_clock': records[0]['arm_clock'],
                'steps': 10, 'entry_hits': 0, 'coverage_claimed': False},
            'record_count': len(records), 'records': records}
    reference = copy.deepcopy(reports[0])
    reference.pop('candidate_timing_experiment')
    reference['source']['collector_revision'] = anchored.COLLECTOR
    exp = reference['cpu_timing_experiment']
    for key in ('requested_mode', 'requested_inside_divisor', 'outside_divisor', 'initial_bus_divisor', 'actual_speed_multiplier_scope'):
        exp.pop(key)
    exp.update(model=anchored.MODEL, applied_at='global anchor', scope='global cpu')
    return reports, recipe, reference


def observations(report, recipe, include_busy=None):
    events = []
    for job in report['work_probes']['jobs']:
        start = job['start']['master_clock']
        events.append(watch(0x8252, start - 1))
        if include_busy is True or (include_busy is None and report['cpu_timing_experiment']['requested_inside_divisor'] == 1):
            events.append(watch(0x824a, start + 20))
        if job['end'] is not None:
            events.append(watch(0x82bc, job['end']['master_clock'] + 1, 0))
    return guard.evaluate(b''.join(events), encoded(report), encoded(recipe))


class CandidateClockComparisonTests(unittest.TestCase):
    def setUp(self):
        self.reports, self.recipe, self.reference = fixture()

    def evaluate(self, guards=None, raw=None, reference=False):
        if guards is None:
            guards = [observations(r, self.recipe) for r in self.reports]
        return c.evaluate(*(raw if raw is not None else [encoded(r) for r in self.reports]),
            *[encoded(g) for g in guards], encoded(self.reference) if reference else None)

    def rejected(self, expected=None, **kwargs):
        result = self.evaluate(**kwargs)
        self.assertEqual(result['status'], 'rejected', result)
        self.assertTrue(result['failed_conditions'])
        self.assertNotIn('pairs', result)
        if expected:
            self.assertIn(expected, result['failed_conditions'])
        return result

    def test_common_counts_and_unmatched_tails_are_retained(self):
        result = self.evaluate(reference=True)
        self.assertEqual(result['failed_conditions'], [])
        self.assertEqual(result['status'], 'observed')
        self.assertEqual(result['summary']['A1']['busy_jobs'], 3)
        self.assertEqual(result['summary']['B2']['busy_events'], 0)
        self.assertEqual(result['busy_event_change_B2_minus_A1'], -3)
        self.assertEqual(result['summary']['A1']['deadline_counts'][guard.MISS], 3)
        self.assertEqual(result['summary']['B2']['deadline_counts'][guard.HIT], 3)
        self.assertEqual(result['alignment']['unmatched_complete_B']['tail'], [13, 14])
        self.assertEqual([j['sequence_at_start'] for j in result['partials']['B2']['unmatched_jobs']], [13, 14, 15])
        self.assertEqual(result['controller_evidence']['B2']['counters']['partial_calls'], 1)
        self.assertEqual(result['whole_game_equivalence'], 'unknown')
        self.assertEqual(result['causal_bottleneck'], 'unknown')
        self.assertEqual(result['sa1_potential'], 'unknown')
        self.assertTrue(result['ordinary_reference']['physical_and_shared_metadata_equal'])

    def test_identity_mismatches_fail(self):
        for key in ('source', 'movie', 'settings', 'rom'):
            with self.subTest(key=key):
                self.setUp()
                self.reports[1][key]['unexpected'] = 1
                self.rejected(key + '_mismatch')
        self.setUp()
        self.reports[1]['initial_state']['serialized_machine_sha256'] = '8' * 64
        self.rejected('candidate_initial_state_identity')

    def test_faster_jobs_with_unchanged_busy_job_count_get_factual_assessment(self):
        guards = [observations(r, self.recipe, include_busy=True) for r in self.reports]
        result = self.evaluate(guards=guards)
        self.assertEqual(result['failed_conditions'], [])
        self.assertEqual(result['assessment'], 'localized_acceleration_reduces_time_but_not_busy_job_count')
        self.assertEqual(result['busy_job_change_B2_minus_A1'], 0)
        self.assertLess(result['common_elapsed_change_B2_minus_A1'], 0)
        self.assertEqual(result['busy_to_clear_sequences'], [])

    def test_baseline_bytes_must_repeat_exactly(self):
        raw = [encoded(r) for r in self.reports]
        raw[2] += b'\n'
        self.rejected('baseline_raw_bytes_differ', raw=raw)

    def test_guard_sha_and_writer_changes_fail(self):
        for mutation, label in ((lambda g: g['inputs']['report'].update(sha256='0' * 64),
                'guard_outer_report_fingerprint_mismatch'),
            (lambda g: g['jobs'][0]['guard_events'][0].update(pc='008252'), 'guard_event_writer_mismatch')):
            with self.subTest(label=label):
                guards = [observations(r, self.recipe) for r in self.reports]
                mutation(guards[0])
                self.rejected(label, guards=guards)

    def test_candidate_failure_accounting_counts_and_completion_fail(self):
        for mutation, label in (
            (lambda e: e.update(failure='context_escape'), 'candidate_window_failure'),
            (lambda e: e['records'][0].update(candidate_cpu_master_cycles=0), 'candidate_record_accounting'),
            (lambda e: e['counters'].update(candidate_steps=999), 'candidate_counter_totals'),
            (lambda e: e['records'][0].update(end_clock=None), 'candidate_end_clock'),
            (lambda e: e['records'][-1].update(partial_reason=None), 'candidate_invalid_partial'),
            (lambda e: e.update(end_divisor_remainder=2), 'candidate_end_remainder')):
            with self.subTest(label=label):
                self.setUp()
                mutation(self.reports[1]['candidate_timing_experiment'])
                self.rejected(label)

    def test_projection_mismatch_fails(self):
        self.reports[1]['work_probes']['jobs'][0]['result_sha256'] = '8' * 64
        self.rejected('configured_projection_mismatch')

    def test_candidate_only_divisors_are_not_normalized_as_global_2x(self):
        for key in ('actual_speed_multiplier', 'initial_bus_divisor', 'outside_divisor'):
            with self.subTest(key=key):
                self.setUp()
                self.reports[1]['cpu_timing_experiment'][key] = 2
                self.rejected('candidate_cpu_' + key)
        self.setUp()
        self.reports[1]['candidate_timing_experiment']['requested_inside_divisor'] = 1
        self.rejected('candidate_requested_inside_divisor')

    def test_unsupported_counter_protocol_fails_explicitly(self):
        self.reports[1]['work_probes']['jobs'][0]['sequence_at_end'] += 1
        self.rejected('unsupported_nonunit_u16_protocol')

    def test_self_consistent_deadline_tampering_fails_physical_binding(self):
        for shift, frame_shift, label in ((CYCLES, 1, 'deadline_not_next_vblank'),
                                          (-1, 0, 'deadline_observed_clock')):
            with self.subTest(label=label):
                self.setUp()
                job = self.reports[1]['work_probes']['jobs'][0]
                deadline = job['configured_next_vblank_deadline']
                deadline['frame'] += frame_shift
                deadline['scheduled_master_clock'] += shift
                deadline['observed_master_clock'] += shift
                margin = deadline['scheduled_master_clock'] - job['end']['master_clock']
                job['configured_deadline_margin_master_cycles'] = margin
                job['completion_vs_configured_deadline'] = guard.HIT if margin >= 0 else guard.MISS
                self.rejected(label)

    def test_wrapped_caller_return_is_rejected_like_frontend(self):
        exp = self.reports[1]['candidate_timing_experiment']
        for config in (exp['config'], exp['controller_config'], *exp['records']):
            config.update(caller_pc=0x00fffc, return_pc=0x000000)
        self.rejected('candidate_pc_relation')

    def test_physical_accounting_and_capture_bounds_fail(self):
        self.reports[1]['frames'][0]['measured']['cpu_master_cycles'] -= 1
        self.rejected('physical_frame_accounting')
        self.setUp()
        self.reports[1]['capture']['run_frames_completed'] = 121
        self.rejected('capture_run_frames_completed')

    def test_reference_does_not_ignore_physical_or_shared_model_changes(self):
        self.reference['frames'][0]['measured']['cpu_master_cycles'] -= 1
        self.rejected('reference_physical_or_shared_metadata_mismatch', reference=True)
        self.setUp()
        self.reference['cpu_timing_experiment']['constant_movie_inputs_required'] = False
        self.rejected('reference_physical_or_shared_metadata_mismatch', reference=True)

    def test_json_duplicate_and_overflow_rejected(self):
        for bad in (b'{"a":1,"a":2}', b'{"a":1e999}'):
            result = c.evaluate(bad, b'{}', bad, b'{}', b'{}', b'{}')
            self.assertEqual(result['status'], 'rejected')


if __name__ == '__main__':
    unittest.main()
