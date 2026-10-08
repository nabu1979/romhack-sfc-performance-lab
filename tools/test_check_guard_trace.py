#!/usr/bin/env python3
"""Pure synthetic guard-log/parser tests; no emulator, private inputs, or network."""
import copy
import json
import unittest

import check_guard_trace as c


ROM = '1' * 64


def encoded(obj):
    return json.dumps(obj, sort_keys=True, separators=(',', ':')).encode()


def watch(pc, clock, value=1, address=0x3c):
    return f'[ww] pc={pc >> 16:02x}:{pc & 65535:04x} {address:06x} <= {value:02x} clk={clock}\n'.encode()


def fixture():
    config = {'schema_version': 1, 'start_pc': 0x829c, 'end_pc': 0x82ba,
        'result_wram_offset': 0x32, 'result_bytes': 160, 'max_jobs': 128,
        'loaded_rom_sha256': ROM, 'sequence_u16_offset': 8}
    recipe = {'schema_version': 1, 'loaded_rom_sha256': ROM,
        'expected_work_probe_config': copy.deepcopy(config), 'guard_bus_address': '00003c',
        'pc_observation_boundary': 'advanced_pc_at_write_hook',
        'max_post_capture_master_cycles': 100,
        'writers': [{'kind': kind, 'label': label, 'pc': pc, 'value': value} for kind, label, pc, value in (
            ('accepted', 'accepted_write', '008252', '01'),
            ('busy_reject', 'guard_busy_write', '00824a', '01'),
            ('clear', 'guard_clear', '0082bc', '00'),
            ('intentional_sync', 'intentional_sync_write', '0086da', '80'))]}
    def snapshot(clock):
        return {'frame': 1, 'master_clock': clock, 'cpu_master_cycles': clock - 100,
                'gdma_master_cycles': 0, 'hdma_master_cycles': 0}
    def job(index, start, end, scheduled):
        duration = end - start if end is not None else None
        return {'index': index, 'start': snapshot(start), 'end': None if end is None else snapshot(end),
            'sequence_at_start': 10 + index, 'sequence_at_end': None if end is None else 11 + index,
            'configured_next_vblank_deadline': None if scheduled is None else
                {'frame': 2, 'scheduled_master_clock': scheduled, 'observed_master_clock': scheduled + 2},
            'completion_vs_configured_deadline': 'incomplete_job' if end is None else
                ('deadline_boundary_not_observed' if scheduled is None else c.MISS if end > scheduled else c.HIT),
            'configured_deadline_margin_master_cycles': None if end is None or scheduled is None else scheduled - end,
            'result_sha256': None if end is None else '2' * 64,
            'measured_deltas': None if end is None else {'elapsed_master_cycles': duration,
                'cpu_master_cycles': duration, 'gdma_master_cycles': 0, 'hdma_master_cycles': 0,
                'accounting_residual_master_cycles': 0, 'accounting_matches': True}}
    jobs = [job(0, 200, 400, 300), job(1, 500, 700, 600), job(2, 800, None, None)]
    report = {'schema': 'yamabuki.bottleneck-evidence', 'schema_version': 1,
        'rom': {'sha256': ROM}, 'initial_state': {'master_clock': 0},
        'settings': {'nominal_full_frame_master_cycles': 1000},
        'capture': {'sample_start_master_clock': 100, 'sample_end_master_clock': 1000},
        'work_probes': {'schema_version': 1, 'recipe_sha256': '3' * 64,
            'effective_config': config, 'rom_identity_matches': True,
            'pc_observation_boundary': c.PROBE_BOUNDARY, 'failure': None, 'epoch_enabled': True,
            'epoch_initial_partial': False, 'active_record_index': 2, 'record_count': 3,
            'completed_jobs': 2, 'incomplete_jobs': 1, 'jobs_without_observed_deadline': 1,
            'complete_job_and_deadline_observations': 2, 'evidence_status': 'incomplete_jobs', 'jobs': jobs}}
    trace = b''.join((watch(0x82bc, 50, 0), watch(0x8252, 190),
        watch(0x8794, 201, 0x10, 0x3b), watch(0x8794, 209, 0x0b, 0x3a),
        watch(0x824a, 250), watch(0x824a, 350), watch(0x82bc, 410, 0),
        watch(0x86da, 450, 0x80), watch(0x8252, 490),
        watch(0x824a, 550), watch(0x824a, 650), watch(0x82bc, 710, 0),
        watch(0x8252, 790), watch(0x824a, 850)))
    return trace, report, recipe


class GuardTraceTests(unittest.TestCase):
    def setUp(self):
        self.trace, self.report, self.recipe = fixture()

    def evaluate(self, trace=None):
        return c.evaluate(self.trace if trace is None else trace, encoded(self.report), encoded(self.recipe))

    def observed(self, trace=None):
        result = self.evaluate(trace)
        self.assertEqual(result['status'], 'observed', result['failed_conditions'])
        self.assertEqual(result['failed_conditions'], [])
        self.assertEqual(result['causal_bottleneck'], 'unknown')
        self.assertEqual(result['sa1_potential'], 'unknown')
        return result

    def rejected(self, label, trace=None):
        result = self.evaluate(trace)
        self.assertEqual(result['status'], 'rejected')
        self.assertIn(label, result['failed_conditions'])
        self.assertNotIn('jobs', result)
        return result

    def test_two_busy_events_per_complete_job_with_relative_clocks(self):
        result = self.observed()
        self.assertEqual([r['actual_busy_count'] for r in result['jobs']], [2, 2, 1])
        self.assertEqual(result['jobs'][0]['actual_busy_relative_master_clocks'], [50, 150])
        self.assertEqual(result['summary']['busy_events_in_complete_jobs'], 4)
        self.assertEqual(result['summary']['configured_deadline_agreements'], 2)
        self.assertEqual(result['disagreements'], [])
        self.assertEqual(result['jobs'][0]['sequence_at_start'], 10)

    def test_busy_events_elsewhere_do_not_satisfy_same_job(self):
        trace = self.trace.replace(watch(0x824a, 550), b'').replace(watch(0x824a, 650), b'')
        result = self.observed(trace)
        self.assertEqual(result['jobs'][1]['actual_busy_count'], 0)
        self.assertEqual(result['disagreements'], [{'index': 1, 'sequence_at_start': 11,
            'configured_deadline_missed': True, 'actual_busy_count': 0}])

    def test_intentional_80_inside_job_is_counted_separately(self):
        trace = self.trace.replace(watch(0x824a, 250), watch(0x86da, 250, 0x80)).replace(watch(0x824a, 350), b'')
        result = self.observed(trace)
        row = result['jobs'][0]
        self.assertEqual(row['actual_busy_count'], 0)
        self.assertEqual(row['guard_event_counts']['intentional_sync'], 1)
        self.assertFalse(row['configured_deadline_agrees_with_busy_observation'])

    def test_deadline_false_and_actual_busy_true_disagreement_is_retained(self):
        job = self.report['work_probes']['jobs'][0]
        job['configured_next_vblank_deadline'].update(scheduled_master_clock=420, observed_master_clock=422)
        job['completion_vs_configured_deadline'] = c.HIT
        job['configured_deadline_margin_master_cycles'] = 20
        result = self.observed()
        self.assertFalse(result['jobs'][0]['configured_deadline_missed'])
        self.assertFalse(result['jobs'][0]['configured_deadline_agrees_with_busy_observation'])
        self.assertEqual(result['disagreements'][0]['actual_busy_count'], 2)

    def test_no_busy_and_deadline_false_agree(self):
        job = self.report['work_probes']['jobs'][0]
        job['configured_next_vblank_deadline'].update(scheduled_master_clock=420, observed_master_clock=422)
        job['completion_vs_configured_deadline'] = c.HIT
        job['configured_deadline_margin_master_cycles'] = 20
        trace = self.trace.replace(watch(0x824a, 250), b'').replace(watch(0x824a, 350), b'')
        result = self.observed(trace)
        self.assertTrue(result['jobs'][0]['configured_deadline_agrees_with_busy_observation'])

    def test_half_open_intervals_and_outside_events(self):
        trace = b''.join((watch(0x82bc, 50, 0), watch(0x8252, 190), watch(0x824a, 200),
            watch(0x824a, 400), watch(0x824a, 500), watch(0x82bc, 700, 0),
            watch(0x824a, 800), watch(0x82bc, 1000, 0)))
        result = self.observed(trace)
        self.assertEqual([r['actual_busy_count'] for r in result['jobs']], [1, 1, 1])
        self.assertEqual([r['actual_busy_relative_master_clocks'] for r in result['jobs']], [[0], [0], [0]])
        self.assertEqual([e['master_clock'] for e in result['outside_job_events']], [50, 190, 400, 700])
        self.assertEqual(result['jobs'][2]['guard_event_counts']['clear'], 1)
        self.assertEqual(result['summary']['post_capture_guard_events'], 1)

    def test_reject_between_probe_end_and_guard_clear_is_outside(self):
        trace = self.trace.replace(watch(0x82bc, 410, 0), watch(0x824a, 405) + watch(0x82bc, 410, 0))
        result = self.observed(trace)
        self.assertEqual(result['jobs'][0]['actual_busy_count'], 2)
        outside = [e for e in result['outside_job_events'] if e['kind'] == 'busy_reject']
        self.assertEqual([e['master_clock'] for e in outside], [405])
        self.assertEqual(outside[0]['region'], 'between_job_windows')

    def test_initial_and_final_partials_remain_explicit(self):
        self.report['work_probes']['epoch_initial_partial'] = True
        result = self.observed()
        self.assertTrue(result['partials']['epoch_initial_partial_reported'])
        self.assertEqual(len(result['partials']['initial_unassigned_events']), 2)
        self.assertEqual(result['partials']['final_incomplete_job_indices'], [2])
        self.assertEqual(result['summary']['busy_events_in_incomplete_jobs'], 1)
        self.assertIsNone(result['jobs'][2]['configured_deadline_missed'])
        self.assertIsNone(result['jobs'][2]['configured_deadline_agrees_with_busy_observation'])

    def test_post_capture_report_job_and_trace_are_retained_with_unknown_end(self):
        self.report['work_probes']['jobs'][2]['start'].update(master_clock=1040, cpu_master_cycles=940)
        trace = self.trace.replace(watch(0x8252, 790), b'').replace(watch(0x824a, 850), b'')
        trace += watch(0x8252, 1010) + watch(0x8794, 1060, 0x0d, 0x3a) + watch(0x824a, 1070)
        result = self.observed(trace)
        self.assertEqual(result['jobs'][2]['actual_busy_count'], 1)
        self.assertIsNone(result['jobs'][2]['observed_window_end_master_clock'])
        self.assertEqual(result['jobs'][2]['guard_events'][0]['capture_region'], 'post_capture')
        self.assertEqual(result['summary']['post_capture_guard_events'], 2)
        self.assertEqual(result['outside_job_events'][-1]['master_clock'], 1010)
        self.rejected('watch_clock_outside_declared_envelope', trace + watch(0x8794, 1101, 0, 0x3a))

    def test_declared_tail_bound_cannot_exceed_a_nominal_frame(self):
        self.recipe['max_post_capture_master_cycles'] = 1001
        self.rejected('post_capture_envelope_exceeds_nominal_frame')

    def test_printable_labels_with_spaces_are_allowed(self):
        self.recipe['writers'][0]['label'] = 'Accepted guard write ($01)'
        result = self.observed()
        self.assertEqual(result['source_binding']['writers'][0]['label'], 'Accepted guard write ($01)')

    def test_adjacent_sequence_and_high_bytes_ignored_only_after_strict_parse(self):
        result = self.observed()
        self.assertEqual(result['summary']['other_address_watch_events'], 2)
        # A known guard writer PC writing another byte is still outside guard scope.
        result = self.observed(watch(0x8252, 1, 0xff, 0x3b) + self.trace)
        self.assertEqual(result['summary']['other_address_watch_events'], 3)
        self.rejected('malformed_or_truncated_watch_line', self.trace.replace(b'00003b <= 10', b'00003b <= xx'))

    def test_corruption_truncation_and_embedded_prefix_fail_closed(self):
        for bad in (b'[ww]\n', b'[ww] pc=00:824a 00003c <= 01 clk=',
                    b'[w', b'prefix' + watch(0x824a, 900),
                    watch(0x824a, 900).rstrip(b'\n'),
                    b'[ww] pc=00:8{\"schema\":42}24a 00003c <= 01 clk=900\n',
                    watch(0x824a, 900).rstrip(b'\n') + b' junk\n'):
            with self.subTest(bad=bad):
                self.rejected('malformed_or_truncated_watch_line', self.trace + bad)

    def test_nonwatch_stderr_and_crlf_are_supported(self):
        result = self.observed(b'Loading movie\n' + self.trace.replace(b'\n', b'\r\n') + b'Finished.\n')
        self.assertEqual(result['summary']['ignored_nonwatch_lines'], 2)

    def test_all_watch_clocks_are_checked_including_other_addresses(self):
        self.rejected('nonmonotonic_watch_clock', self.trace + watch(0x8794, 100, 1, 0x3a))
        self.rejected('watch_clock_range', self.trace + b'[ww] pc=00:824a 00003c <= 01 clk=18446744073709551616\n')

    def test_4096_watch_events_is_rejected_even_for_other_addresses(self):
        trace = watch(0x82bc, 100, 0) + watch(0x8794, 200, 0, 0x3a) * 4094
        self.observed(trace)
        self.rejected('watch_event_cap_reached', trace + watch(0x8794, 200, 0, 0x3a))

    def test_unknown_guard_writer_or_value_is_rejected(self):
        self.rejected('unknown_guard_writer_or_value', self.trace + watch(0x9999, 900))
        self.rejected('unknown_guard_writer_or_value', self.trace + watch(0x824a, 900, 0x80))

    def test_empty_wrong_address_and_no_guard_anchor_rejected(self):
        self.rejected('trace_size_limit', b'')
        self.rejected('no_guard_events_for_configured_address', b'Loaded.\n')
        self.rejected('no_guard_events_for_configured_address', watch(0x824a, 200, 1, 0x3b))
        self.rejected('no_accepted_or_clear_guard_event', watch(0x824a, 250))
        self.recipe['guard_bus_address'] = '00003d'
        self.rejected('no_guard_events_for_configured_address')

    def test_rom_and_every_probe_config_field_are_bound(self):
        self.report['rom']['sha256'] = '4' * 64
        self.rejected('rom_binding_mismatch')
        for key in ('start_pc', 'end_pc', 'sequence_u16_offset', 'result_bytes', 'result_wram_offset'):
            with self.subTest(key=key):
                self.setUp()
                self.report['work_probes']['effective_config'][key] += 1
                self.rejected('probe_binding_mismatch')
        self.setUp()
        self.report['work_probes']['effective_config']['max_jobs'] = 127
        self.rejected('probe_binding_mismatch')

    def test_required_records_summary_and_order_are_checked(self):
        for mutation, label in (
            (lambda p: p['jobs'][0].pop('sequence_at_start'), 'job_fields'),
            (lambda p: p.update(record_count=2), 'report_record_count_mismatch'),
            (lambda p: p.update(completed_jobs=3), 'report_job_summary_mismatch'),
            (lambda p: p.update(active_record_index=1), 'report_active_index'),
            (lambda p: p.update(failure='record_limit'), 'report_probe_failure_or_disabled'),
            (lambda p: p['jobs'][0].update(index=True), 'job_index'),
            (lambda p: p['jobs'][0]['end'].update(master_clock=199), 'job_snapshot_accounting'),
            (lambda p: p['jobs'][0].update(completion_vs_configured_deadline=c.HIT), 'job_deadline_status_mismatch'),
            (lambda p: p['jobs'][0].update(configured_deadline_margin_master_cycles=1), 'job_deadline_margin_mismatch')):
            with self.subTest(label=label):
                self.setUp()
                mutation(self.report['work_probes'])
                self.rejected(label)

    def test_report_job_cap_and_input_caps(self):
        self.report['work_probes']['jobs'] *= 43
        self.rejected('report_job_count')
        # Exercise the same hard cap branches without allocating 64 MiB in tests.
        for name, attr in (('trace', 'TRACE_LIMIT'), ('report', 'REPORT_LIMIT'), ('recipe', 'RECIPE_LIMIT')):
            self.setUp()
            old = getattr(c, attr)
            try:
                setattr(c, attr, 1)
                self.rejected(name + '_size_limit')
            finally:
                setattr(c, attr, old)

    def test_duplicate_json_keys_and_nonfinite_numbers_rejected(self):
        result = c.evaluate(self.trace, encoded(self.report), b'{"schema_version":1,"schema_version":1}')
        self.assertEqual(result['failed_conditions'], ['duplicate_json_key'])
        result = c.evaluate(self.trace, b'{"bad": NaN}', encoded(self.recipe))
        self.assertEqual(result['failed_conditions'], ['nonfinite_json'])

    def test_recipe_cannot_claim_semantics_or_ambiguous_writers(self):
        self.recipe['semantics_validated'] = True
        self.rejected('recipe_fields')
        self.setUp()
        self.recipe['writers'][1].update(pc='008252', value='01')
        self.rejected('recipe_ambiguous_writer')
        self.setUp()
        self.recipe['pc_observation_boundary'] = 'post_instruction'
        self.rejected('recipe_pc_boundary')

    def test_no_assumed_unit_counter_progression(self):
        self.report['work_probes']['jobs'][0].update(sequence_at_start=65535, sequence_at_end=3)
        result = self.observed()
        self.assertEqual(result['jobs'][0]['sequence_at_end'], 3)

    def test_completed_job_without_deadline_stays_unresolved(self):
        probe = self.report['work_probes']
        probe['jobs'][1].update(configured_next_vblank_deadline=None,
            completion_vs_configured_deadline='deadline_boundary_not_observed',
            configured_deadline_margin_master_cycles=None)
        probe.update(jobs_without_observed_deadline=2, complete_job_and_deadline_observations=1)
        result = self.observed()
        self.assertIsNone(result['jobs'][1]['configured_deadline_missed'])
        self.assertIsNone(result['jobs'][1]['configured_deadline_agrees_with_busy_observation'])
        self.assertEqual(result['summary']['comparable_jobs'], 1)

    def test_fingerprints_and_completeness_limitations_are_explicit(self):
        result = self.observed()
        self.assertEqual(result['inputs']['trace'], {'sha256': c.sha(self.trace), 'size_bytes': len(self.trace)})
        self.assertEqual(result['inputs']['report']['sha256'], c.sha(encoded(self.report)))
        self.assertEqual(result['inputs']['recipe']['sha256'], c.sha(encoded(self.recipe)))
        self.assertEqual(result['trace_completeness'], 'unknown')
        self.assertEqual(result['trace_report_same_run'], 'not_proven_from_plain_logs')
        self.assertEqual(result['source_binding']['watch_pc_observation_boundary'], 'advanced_pc_at_write_hook')
        self.assertGreaterEqual(len(result['limitations']), 4)


if __name__ == '__main__':
    unittest.main()
