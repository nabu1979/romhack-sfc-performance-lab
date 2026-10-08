#!/usr/bin/env python3
"""Pure synthetic predicate/parser tests. Never launches an emulator or reads ROMs."""
import copy
import struct
import unittest

import check_anchored_cpu_counterfactual as c


ROM, STATE, EFFECTIVE = '1' * 64, '2' * 64, '3' * 64
CYCLES, EPOCH, FRAME = 357368, 1000, 100


def fixture(first=10):
    recipe = c.canonical({'schema_version': 1, 'start_pc': '00829c', 'end_pc': '0082ba',
        'result_wram_offset': '0032', 'result_bytes': 160, 'max_jobs': 128,
        'loaded_rom_sha256': ROM, 'sequence_u16_offset': 8})
    _, config = c.parse_recipe(recipe)
    spec = {'config': config, 'recipe_sha256': c.sha(recipe), 'expected_state_sha256': STATE,
            'movie': {'sha256': '4' * 64, 'region': 'ntsc', 'region_tag': 0, 'rom_crc32': 12,
                      'end_frame_hash_recorded': True, 'end_audio_hash_recorded': True}}
    def report(speed, count):
        settings = {'core': 'fast', 'region': 'ntsc', 'master_clock_hz': 21477272,
                    'nominal_full_frame_master_cycles': CYCLES, 'cpu_overclock_divisor': speed,
                    'rendering': 'enabled', **{k: False for k in ('patch_requested', 'auto_patch_requested', 'auto_fastrom_requested', 'auto_fastrom_enabled')}}
        frames = []
        for i in range(119):
            frames.append({'sample_index': i, 'emulated_frame_index': FRAME + 1 + i,
                'initial_partial': False, 'interval_start_master_clock': EPOCH + i * CYCLES,
                'interval_end_master_clock': EPOCH + (i + 1) * CYCLES,
                'accounting_matches': True, 'accounting_errors': 0, 'accounting_residual_master_cycles': 0,
                'measured': {'cpu_master_cycles': CYCLES, 'gdma_master_cycles': 0, 'hdma_master_cycles': 0,
                             'elapsed_master_cycles': CYCLES, 'halted_master_cycles': 0, 'stopped_master_cycles': 0}})
        def snapshot(clock):
            return {'frame': FRAME + (clock - EPOCH) // CYCLES, 'master_clock': clock,
                    'cpu_master_cycles': clock - EPOCH, 'gdma_master_cycles': 0, 'hdma_master_cycles': 0}
        jobs = []
        for i in range(count):
            start = EPOCH + 100 + i * CYCLES * 2
            duration = CYCLES + 200 if speed == 1 else CYCLES // 2
            end = start + duration
            scheduled = EPOCH + (2 * i + 1) * CYCLES
            jobs.append({'index': i, 'sequence_at_start': (first + i) % 65536,
                'sequence_at_end': (first + i + 1) % 65536, 'start': snapshot(start), 'end': snapshot(end),
                'result_sha256': c.sha(str((first + i + 1) % 65536).encode()),
                'configured_next_vblank_deadline': {'frame': FRAME + 1 + 2 * i,
                    'scheduled_master_clock': scheduled, 'observed_master_clock': scheduled},
                'measured_deltas': {'elapsed_master_cycles': duration, 'cpu_master_cycles': duration,
                    'gdma_master_cycles': 0, 'hdma_master_cycles': 0, 'accounting_matches': True,
                    'accounting_residual_master_cycles': 0},
                'completion_vs_configured_deadline': c.HIT if end <= scheduled else c.MISS,
                'configured_deadline_margin_master_cycles': scheduled - end})
        jobs.append({'index': count, 'sequence_at_start': (first + count) % 65536,
            'sequence_at_end': None, 'start': snapshot(EPOCH + 119 * CYCLES + 100), 'end': None,
            'result_sha256': None, 'configured_next_vblank_deadline': None, 'measured_deltas': None,
            'completion_vs_configured_deadline': 'incomplete_job', 'configured_deadline_margin_master_cycles': None})
        exp = {'requested': True, 'model': c.MODEL, 'source_base_sha': c.SOURCE_BASE,
            'phase': 'after_verified_movie_anchor', 'speed_multiplier': speed, 'actual_speed_multiplier': speed,
            'initial_divisor_remainder': 0, 'constant_movie_inputs_required': True,
            'cpu_memory_access_waits_scaled': speed == 2, 'expected_pre_intervention_state_sha256': STATE,
            'pre_intervention_state_sha256': STATE, 'effective_state_sha256': STATE if speed == 1 else EFFECTIVE,
            **{k: False for k in ('gdma_hdma_bus_access_timing_scaled', 'gdma_hdma_fixed_costs_scaled', 'nominal_ppu_apu_scheduler_timing_scaled', 'cartridge_chip_timing_scaled')}}
        return {'schema': 'yamabuki.bottleneck-evidence', 'schema_version': 1,
            'source': {'collector_revision': c.COLLECTOR, 'phase2a_base_sha': c.SOURCE_BASE},
            'settings': settings, 'rom': {'sha256': ROM, 'chip': 'none', 'crc32': 12},
            'cpu_timing_experiment': exp,
            'initial_state': {'source': 'movie_anchor', 'serialized_machine_sha256': exp['effective_state_sha256'],
                'pre_intervention_serialized_machine_sha256': STATE, 'explicit_state_requested': False,
                'explicit_srm_requested': False, 'scanline': 0, 'emulated_frame_index': FRAME, 'master_clock': 100},
            'movie': {'normalized_ymv_sha256': spec['movie']['sha256'], 'input_kind': 'per_frame',
                'entries': 120, 'entries_consumed': 120, 'tail_frames': 0, 'lap_cell': 0, 'core_accuracy_tag': 0,
                'region_tag': 0, 'rom_crc32': 12, 'anchor_present': True, 'start_save_sidecar_sha256': None,
                'input_complete': True, 'tail_complete': True, 'synchronization': 'sync_unverified',
                'end_frame_hash_recorded': True, 'end_audio_hash_recorded': True},
            'capture': {'skip_frames_requested': 1, 'sample_frame_cap': 119, 'sampled_intervals': 119,
                'run_frames_completed': 120, 'frame_cap_explicit': True, 'sample_frame_cap_reached': True,
                'skip_completed': True, 'stop_reason': 'movie_eof_and_tail', 'sample_first_emulated_frame': FRAME + 1,
                'sample_last_emulated_frame': FRAME + 119, 'sample_start_master_clock': EPOCH,
                'sample_end_master_clock': EPOCH + 119 * CYCLES},
            'summary': {'measured': {k: sum(f['measured'][k] for f in frames) for k in c.MEASURED},
                'accounting_matches_observed_clock': True, 'accounting_errors': 0,
                'accounting_mismatched_intervals': 0, 'initial_partial_intervals': 0},
            'frames': frames, 'measurement_semantics': {'units': 'emulated master cycles'},
            'interpretation': {'causal_bottleneck': 'unknown', 'sa1_potential': 'unknown'},
            'work_probes': {'recipe_sha256': spec['recipe_sha256'], 'effective_config': config,
                'rom_identity_matches': True, 'probe_semantics': 'unvalidated', 'configured_deadline_semantics': 'unvalidated',
                'causal_bottleneck': 'unknown', 'sa1_potential': 'unknown', 'failure': None, 'epoch_enabled': True,
                'epoch_initial_partial': False, 'record_count': len(jobs), 'completed_jobs': count,
                'incomplete_jobs': 1, 'jobs_without_observed_deadline': 1,
                'complete_job_and_deadline_observations': count, 'active_record_index': count,
                'evidence_status': 'incomplete_jobs', 'jobs': jobs}}
    a, b = report(1, 3), report(2, 5)
    ref_recipe = c.reference_recipe(recipe)
    reference = copy.deepcopy(a)
    reference['source']['collector_revision'] = c.REFERENCE_COLLECTOR
    reference['cpu_timing_experiment'] = {'requested': False}
    reference['initial_state'].pop('pre_intervention_serialized_machine_sha256')
    reference['work_probes']['effective_config'] = c.parse_recipe(ref_recipe, False)[1]
    reference['work_probes']['recipe_sha256'] = c.sha(ref_recipe)
    for job in reference['work_probes']['jobs']:
        job.pop('sequence_at_start'); job.pop('sequence_at_end')
    return spec, [a, b, copy.deepcopy(a)], reference, recipe, ref_recipe


class PredicateTests(unittest.TestCase):
    def setUp(self):
        self.spec, self.reports, self.reference, self.recipe, self.ref_recipe = fixture()

    def evaluate(self, **kwargs):
        opts = {'raw_reports': [c.canonical(r) for r in self.reports], 'reference': self.reference,
                'recipe_bytes': self.recipe, 'reference_recipe_bytes': self.ref_recipe}
        opts.update(kwargs)
        return c.evaluate_pair(self.spec, self.reports, **opts)

    def unknown(self):
        result = self.evaluate()
        self.assertEqual(result['projection_match'], 'unknown')
        self.assertEqual(result['deadline_recovered_for_matching_projection'], 'unknown')
        self.assertEqual(result['causal_bottleneck'], 'unknown')
        self.assertEqual(result['sa1_potential'], 'unknown')
        self.assertTrue(result['failed_conditions'])
        return result

    def test_valid_extra_updates_and_trailing_partial_are_explicit(self):
        result = self.evaluate()
        self.assertEqual(result['failed_conditions'], [])
        self.assertIs(result['projection_match'], True)
        self.assertIs(result['deadline_recovered_for_matching_projection'], True)
        self.assertEqual(result['observations']['common_complete_sequences'], [10, 11, 12])
        self.assertEqual(result['observations']['unmatched_complete_B'], {'prefix': [], 'tail': [13, 14]})
        self.assertEqual(result['observations']['trailing_incomplete_sequences_A_B_A'], [[13], [15], [13]])
        self.assertEqual(result['whole_game_equivalence'], 'unknown')

    def test_misaligned_warmup_despite_same_reset_indices_is_unknown(self):
        for job in self.reports[1]['work_probes']['jobs']:
            job['sequence_at_start'] += 1
            if job['sequence_at_end'] is not None:
                job['sequence_at_end'] += 1
                job['result_sha256'] = c.sha(str(job['sequence_at_end']).encode())
        result = self.unknown()
        self.assertEqual(result['observations']['unmatched_complete_A']['prefix'], [10])
        self.assertEqual(result['observations']['common_complete_sequences'], [11, 12])

    def test_missing_overlap_is_unknown(self):
        for job in self.reports[1]['work_probes']['jobs']:
            job['sequence_at_start'] += 100
            if job['sequence_at_end'] is not None:
                job['sequence_at_end'] += 100
        self.assertFalse(self.unknown()['conditions']['common_complete_sequence_exists'])

    def test_projection_mismatch_blocks_recovery_claim(self):
        self.reports[1]['work_probes']['jobs'][1]['result_sha256'] = 'a' * 64
        result = self.evaluate()
        self.assertIs(result['projection_match'], False)
        self.assertEqual(result['deadline_recovered_for_matching_projection'], 'unknown')

    def test_baseline_repeat_structural_difference(self):
        self.reports[2]['frames'][0]['measured']['cpu_master_cycles'] -= 1
        self.assertFalse(self.unknown()['conditions']['baseline_reports_equal'])

    def test_baseline_equal_json_but_different_raw_bytes(self):
        raw = [c.canonical(r) for r in self.reports]
        raw[2] += b'\n'
        result = self.evaluate(raw_reports=raw)
        self.assertFalse(result['conditions']['baseline_report_bytes_equal'])
        self.assertEqual(result['projection_match'], 'unknown')

    def test_raw_report_object_substitution_rejected(self):
        raw = [c.canonical(r) for r in self.reports]
        raw[1] = raw[0]
        self.assertFalse(self.evaluate(raw_reports=raw)['conditions']['baseline_report_bytes_equal'])

    def test_frame_accounting_and_clock_failures(self):
        for mutation in (lambda r: r['frames'][2]['measured'].update(cpu_master_cycles=1),
                         lambda r: r['frames'][2].update(interval_start_master_clock=0),
                         lambda r: r['summary']['measured'].update(elapsed_master_cycles=1),
                         lambda r: r['frames'][2]['measured'].update(stopped_master_cycles=1)):
            with self.subTest(mutation=mutation):
                self.setUp(); mutation(self.reports[1]); self.unknown()

    def test_job_accounting_and_clock_failures(self):
        for mutation in (lambda j: j['measured_deltas'].update(cpu_master_cycles=1),
                         lambda j: j['end'].update(master_clock=0),
                         lambda j: j['start'].update(cpu_master_cycles=0),
                         lambda j: j['configured_next_vblank_deadline'].update(observed_master_clock=0),
                         lambda j: j.update(configured_deadline_margin_master_cycles=999)):
            with self.subTest(mutation=mutation):
                self.setUp(); mutation(self.reports[1]['work_probes']['jobs'][0]); self.unknown()

    def test_duplicate_gapped_nonunit_and_out_of_range_counters(self):
        for key, value in (('sequence_at_start', 10), ('sequence_at_start', 13),
                           ('sequence_at_end', 14), ('sequence_at_end', 65536), ('sequence_at_start', True)):
            with self.subTest(key=key, value=value):
                self.setUp(); self.reports[1]['work_probes']['jobs'][1][key] = value; self.unknown()

    def test_valid_u16_wrap_is_contiguous(self):
        self.spec, self.reports, self.reference, self.recipe, self.ref_recipe = fixture(65534)
        result = self.evaluate()
        self.assertIs(result['projection_match'], True)
        self.assertEqual(result['observations']['common_complete_sequences'], [65534, 65535, 0])

    def test_missing_partial_and_partial_fabrication(self):
        for mutation in (lambda p: p['jobs'].pop(),
                         lambda p: p['jobs'][-1].update(sequence_at_end=16),
                         lambda p: p.update(incomplete_jobs=0),
                         lambda p: p.update(active_record_index=None),
                         lambda p: p['jobs'][1].update(end=None)):
            with self.subTest(mutation=mutation):
                self.setUp(); mutation(self.reports[1]['work_probes']); self.unknown()

    def test_missing_complete_deadline_fails(self):
        self.reports[1]['work_probes']['jobs'][0]['configured_next_vblank_deadline'] = None
        self.unknown()

    def test_model_state_and_nominal_clock_failures(self):
        for obj, key, value in (('cpu_timing_experiment', 'gdma_hdma_fixed_costs_scaled', True),
                               ('cpu_timing_experiment', 'actual_speed_multiplier', 1),
                               ('cpu_timing_experiment', 'pre_intervention_state_sha256', '0' * 64),
                               ('settings', 'nominal_full_frame_master_cycles', 1),
                               ('settings', 'region', 'pal'),
                               ('initial_state', 'master_clock', 101)):
            with self.subTest(key=key):
                self.setUp(); self.reports[1][obj][key] = value; self.unknown()

    def test_reference_never_normalizes_clocks_machine_hash_or_projection(self):
        for mutation in (lambda r: r['initial_state'].update(serialized_machine_sha256='0' * 64),
                         lambda r: r['frames'][0].update(interval_end_master_clock=1),
                         lambda r: r['work_probes']['jobs'][0].update(result_sha256='0' * 64)):
            with self.subTest(mutation=mutation):
                self.setUp(); mutation(self.reference); self.unknown()

    def test_reference_recipe_identity_and_semantics_are_checked(self):
        self.reference['work_probes']['recipe_sha256'] = '0' * 64
        self.unknown()
        self.setUp()
        bad = c.parse_json(self.ref_recipe); bad['end_pc'] = '0082bc'
        result = self.evaluate(reference_recipe_bytes=c.canonical(bad) + b'\n')
        self.assertFalse(result['conditions']['ordinary_reference_physical_data_match'])

    def test_entire_capture_dma_can_change_without_being_a_condition(self):
        # Real paired jobs still contain zero DMA. Put one transfer in a later
        # frame after all complete jobs, update cumulative trailing snapshot.
        r = self.reports[1]
        r['frames'][100]['measured']['gdma_master_cycles'] += 8
        r['frames'][100]['measured']['cpu_master_cycles'] -= 8
        r['summary']['measured']['gdma_master_cycles'] += 8
        r['summary']['measured']['cpu_master_cycles'] -= 8
        r['work_probes']['jobs'][-1]['start']['gdma_master_cycles'] += 8
        r['work_probes']['jobs'][-1]['start']['cpu_master_cycles'] -= 8
        result = self.evaluate()
        self.assertIs(result['projection_match'], True)
        self.assertNotEqual(result['observations']['full_capture_dma_A_B_A'][0], result['observations']['full_capture_dma_A_B_A'][1])

    def test_malformed_report_fails_closed(self):
        self.reports[1]['work_probes'] = None
        self.unknown()


class ParserTests(unittest.TestCase):
    def test_recipe_rejects_duplicates_boolean_sequence_and_unbounded_slice(self):
        _, _, _, recipe, _ = fixture()
        for data in (recipe[:-1] + b',"schema_version":1}',
                     recipe.replace(b'"sequence_u16_offset":8', b'"sequence_u16_offset":true'),
                     recipe.replace(b'"sequence_u16_offset":8', b'"sequence_u16_offset":159')):
            with self.subTest(data=data):
                with self.assertRaises(c.CheckError): c.parse_recipe(data)

    def test_movie_constant_both_ports_exact_bound_and_no_extra_data(self):
        anchor = b'YMBK' + b'\0' * 12
        movie = struct.pack('<4sHBBIIQQI', b'YMV1', 2, 0, 0, 12, 120, 0, 0, len(anchor)) + anchor + struct.pack('<HH', 128, 2) * 120
        self.assertEqual(c.parse_movie(movie, 12)['input_masks'], [128, 2])
        for bad in (movie + b'\0', movie[:-1], movie[:-2] + b'\0\0', movie[:12] + struct.pack('<I', 119) + movie[16:]):
            with self.subTest(length=len(bad)):
                with self.assertRaises(c.CheckError): c.parse_movie(bad, 12)


if __name__ == '__main__':
    unittest.main()
