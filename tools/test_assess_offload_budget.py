#!/usr/bin/env python3
"""Focused offline tests. No emulator, build, downloads or subprocess execution.
SPDX-License-Identifier: GPL-3.0-only
"""
import contextlib
import copy
import io
import json
import os
from pathlib import Path
import tempfile
import unittest

import assess_offload_budget as budget

ARTIFACT = Path(os.environ.get('OFFLOAD_COMPARISON_FIXTURE',
    str(Path(__file__).resolve().parents[1] / 'results/2026-10-08/candidate-clock/comparison-v2.json')))
ARTIFACT_SHA = '987c53f4e52cc5e83941a46c0bbf8b334357adab76ef15941a881febbd6049b6'


def encoded(value):
    return json.dumps(value, sort_keys=True, allow_nan=False).encode()


def make_fixture():
    config = {'schema_version': 1, 'caller_pc': 33442, 'entry_pc': 36593,
              'return_pc': 33446, 'loaded_rom_sha256': 'a' * 64}
    projection = {'schema_version': 1, 'loaded_rom_sha256': 'a' * 64,
        'start_pc': 33436, 'end_pc': 33466, 'sequence_u16_offset': 8,
        'result_wram_offset': 50, 'result_bytes': 160, 'max_jobs': 128}
    controllers, runs, summaries = {}, {}, {}
    # B starts at a deliberately unrelated absolute clock. Its start/deadline
    # must never enter the fixed-A1 scenario arithmetic.
    for label, divisor, start, elapsed, candidate in (
            ('A1', 1, 1000, 100, 40), ('B2', 2, 2000, 80, 20)):
        arm = start + 20
        record = {'call_index': 1, **{k: config[k] for k in budget.PCS},
            'caller_sp': 100, 'entry_sp': 97, 'requested_divisor': divisor,
            'arm_clock': arm, 'begin_clock': arm, 'end_clock': arm + candidate + 11,
            'observed_through_clock': arm + candidate + 11,
            'candidate_cpu_master_cycles': candidate, 'interrupt_cpu_master_cycles': 5,
            'candidate_dma_master_cycles': 3, 'interrupt_dma_master_cycles': 2,
            'unattributed_master_cycles': 1, 'candidate_steps': 2, 'interrupt_steps': 2,
            'interrupt_dispatches': 1, 'matched_interrupt_returns': 1,
            'descendant_calls': 0, 'peak_depth': 2, 'complete': True,
            'partial_reason': None, 'failure': None, 'phase_at_end': 'idle',
            'depth_at_end': 0, 'interrupt_depth_at_end': 0}
        counters = {'observed_steps': 100, 'caller_hits': 1, 'validated_calls': 1,
            'entries': 1, 'completed_calls': 1, 'partial_calls': 0,
            'unarmed_entry_hits': 0, 'failures': 0, 'peak_depth': 2,
            **{k: record[k] for k in budget.STEPS}}
        controllers[label] = {'schema_version': 1, 'config': copy.deepcopy(config),
            'controller_config': {**{k: config[k] for k in budget.PCS}, 'divisor': divisor},
            'input_recipe_sha256': 'c' * 64, 'requested_inside_divisor': divisor,
            'outside_divisor': 1, 'initial_divisor_remainder': 0,
            'end_divisor_remainder': 0, 'failure': None, 'counters': counters,
            'unobserved_prefix': {'begin_pc': 37230, 'begin_clock': 0, 'end_clock': arm,
                'steps': 1, 'entry_hits': 0, 'coverage_claimed': False},
            'record_count': 1, 'records': [record]}
        end, scheduled = start + elapsed, start + elapsed - 20
        deadline = {'frame': 2, 'scheduled_master_clock': scheduled,
                    'observed_master_clock': scheduled + 1}
        measured = {'elapsed_master_cycles': elapsed, 'cpu_master_cycles': elapsed - 6,
            'gdma_master_cycles': 6, 'hdma_master_cycles': 0,
            'accounting_matches': True, 'accounting_residual_master_cycles': 0}
        job = {'index': 0, 'sequence_at_start': 1, 'sequence_at_end': 2,
            'start': {'frame': 1, 'master_clock': start, 'cpu_master_cycles': 0,
                      'gdma_master_cycles': 0, 'hdma_master_cycles': 0},
            'end': {'frame': 2, 'master_clock': end, 'cpu_master_cycles': elapsed - 6,
                    'gdma_master_cycles': 6, 'hdma_master_cycles': 0},
            'measured_deltas': measured, 'result_sha256': 'd' * 64,
            'configured_next_vblank_deadline': deadline,
            'configured_deadline_margin_master_cycles': -20,
            'completion_vs_configured_deadline': budget.MISS}
        guard = {'index': 0, 'sequence_at_start': 1, 'sequence_at_end': 2,
            'complete': True, 'start_master_clock': start, 'end_master_clock': end,
            'configured_deadline': deadline, 'configured_deadline_status': budget.MISS,
            'configured_deadline_margin_master_cycles': -20,
            'configured_deadline_missed': True,
            'configured_deadline_agrees_with_busy_observation': True,
            'actual_busy_count': 1, 'actual_busy_master_clocks': [scheduled + 1],
            'actual_busy_relative_master_clocks': [scheduled + 1 - start],
            'guard_event_counts': {'accepted': 0, 'busy_reject': 1, 'clear': 0, 'intentional_sync': 0},
            'guard_events': [{'kind': 'busy_reject', 'master_clock': scheduled + 1,
                              'relative_master_clock': scheduled + 1 - start}],
            'interval_scope': 'complete_probe_[start,end)',
            'last_supplied_watch_master_clock': end, 'observed_window_end_master_clock': end}
        runs[label] = {'job': job, 'guard': guard, 'actual_busy_count': 1}
        summaries[label] = {'common_complete_jobs': 1, 'busy_jobs': 1, 'busy_events': 1,
            'deadline_counts': {budget.HIT: 0, budget.MISS: 1, 'deadline_boundary_not_observed': 0},
            'measured_totals': {k: measured[k] for k in budget.METRICS}}
    controllers['A1_repeat'] = copy.deepcopy(controllers['A1'])
    partial = {'probe': {'completed_jobs': 1, 'record_count': 1, 'incomplete_jobs': 0},
        'guard': {}, 'unmatched_guard_jobs': [], 'outside_job_events': [], 'unmatched_jobs': []}
    return {'schema': 'yamabuki.candidate-clock-comparison', 'schema_version': 1,
        'status': 'observed', 'failed_conditions': [],
        'analysis_kind': 'candidate_only_modeled_timing_response',
        'causal_bottleneck': 'unknown', 'sa1_potential': 'unknown',
        'whole_game_equivalence': 'unknown', 'limitations': [],
        'baseline_raw_bytes_equal': True, 'projection_match': True,
        'projection_config': projection, 'controller_evidence': controllers,
        'inputs': {label: {'sha256': ('b' if label == 'B2' else 'a') * 64,
                          'size_bytes': 100} for label in
                   ('A1', 'B2', 'A1_repeat', 'guard_A1', 'guard_B2', 'guard_A1_repeat')},
        'pairs': [{'sequence_at_start': 1, 'sequence_at_end': 2,
                   'result_sha256': 'd' * 64, **runs}],
        'summary': summaries,
        'assessment': 'localized_acceleration_reduces_time_but_not_busy_job_count',
        'common_elapsed_change_B2_minus_A1': -20,
        'busy_job_change_B2_minus_A1': 0, 'busy_event_change_B2_minus_A1': 0,
        'busy_to_clear_sequences': [], 'clear_to_busy_sequences': [],
        'ordinary_reference': 'not_requested',
        'alignment': {'common_complete_sequences': [1],
            'first_measured_sequence_A_B': [1, 1], 'same_first_measured_sequence': True,
            'unmatched_complete_A': {'prefix': [], 'tail': []},
            'unmatched_complete_B': {'prefix': [], 'tail': []}},
        'partials': {label: copy.deepcopy(partial) for label in ('A1', 'B2', 'A1_repeat')}}


def make_recipe(data, lower=None, upper=None):
    terms = budget.unknown_terms() if lower is None else {
        key: {'basis': 'scenario_assumption',
              'lower_master_cycles': lower if key == 'candidate_compute' else 0,
              'upper_master_cycles': (lower if upper is None else upper) if key == 'candidate_compute' else 0}
        for key in budget.TERMS}
    return {'schema': 'yamabuki.offload-cost-recipe', 'schema_version': 1,
        'comparison_sha256': budget.sha(encoded(data)),
        'loaded_rom_sha256': data['projection_config']['loaded_rom_sha256'],
        'candidate_config': copy.deepcopy(data['controller_evidence']['A1']['config']),
        'projection_config': copy.deepcopy(data['projection_config']),
        'basis': 'unknown' if lower is None else 'scenario_assumption',
        'applies_to': 'each_common_A1_job', 'accounting': budget.ACCOUNTING,
        'cost_scope': budget.COST_SCOPE, 'synchronization_scope': budget.SYNC_SCOPE,
        'cost_terms': terms}


class ConditionalBudgetTests(unittest.TestCase):
    def setUp(self):
        self.data = make_fixture()

    def assess(self, recipe=None, data=None):
        raw = encoded(self.data if data is None else data)
        return budget.assess(raw, expected_comparison_sha256=budget.sha(raw),
                             recipe_raw=None if recipe is None else encoded(recipe))

    def assert_refused(self, result, reason=None):
        self.assertEqual(result['status'], 'refused', result)
        self.assertEqual(result['conditional_budget'], 'unknown')
        self.assertEqual(result['sa1_potential'], 'unknown')
        if reason:
            self.assertIn(reason, result['failed_conditions'])

    def sync_repeat(self):
        self.data['controller_evidence']['A1_repeat'] = copy.deepcopy(self.data['controller_evidence']['A1'])

    def test_absent_and_all_unknown_recipe_never_zero(self):
        for recipe in (None, make_recipe(self.data)):
            with self.subTest(recipe=recipe is not None):
                result = self.assess(recipe)
                self.assertEqual(result['status'], 'assessed', result)
                self.assertEqual(result['missing_cost_terms'], list(budget.TERMS))
                row = result['jobs'][0]
                self.assertIsNone(row['conditional_duration_master_cycles'])
                self.assertIsNone(row['conditional_replacement_cost_master_cycles'])
                self.assertEqual(row['conditional_configured_deadline_classification'], 'unknown_missing_costs')

    def test_zero_cost_optimistic_floor_retains_interrupts_dma_and_unattributed(self):
        result = self.assess(make_recipe(self.data, 0))
        self.assertEqual(result['status'], 'assessed', result)
        row = result['jobs'][0]
        self.assertEqual(row['retained_A1_elapsed_master_cycles'], 60)
        self.assertEqual(row['retained_controller_terms_master_cycles'], {
            'interrupt_cpu_master_cycles': 5, 'candidate_dma_master_cycles': 3,
            'interrupt_dma_master_cycles': 2, 'unattributed_master_cycles': 1})
        self.assertEqual(row['conditional_duration_master_cycles'], {'lower': 60, 'upper': 60})
        self.assertEqual(row['optimistic_zero_replacement_duration_master_cycles'], 60)
        self.assertEqual(result['actual_busy_reject_prediction'], 'unknown')

    def test_exact_budget_one_over_and_straddling(self):
        for lower, upper, classification in ((20, 20, 'within'), (21, 21, 'exceeds'),
                                             (19, 21, 'straddles'), (19, 20, 'within')):
            with self.subTest(lower=lower, upper=upper):
                result = self.assess(make_recipe(self.data, lower, upper))
                self.assertEqual(result['status'], 'assessed', result)
                row = result['jobs'][0]
                self.assertEqual(row['replacement_budget_master_cycles'], 20)
                self.assertEqual(row['conditional_configured_deadline_classification'],
                                 classification + '_configured_deadline_at_frozen_A1_start')

    def test_deadline_uses_A1_absolute_clock_minus_A1_start(self):
        result = self.assess(make_recipe(self.data, 20))
        self.assertEqual(result['status'], 'assessed', result)
        row = result['jobs'][0]
        self.assertEqual(row['frozen_A1_start_master_clock'], 1000)
        self.assertEqual(row['available_duration_until_configured_deadline_master_cycles'], 80)
        self.assertEqual(row['conditional_end_master_clock'], {'lower': 1080, 'upper': 1080})
        self.assertEqual(result['observed_candidate2x_ABA']['common_job_elapsed_savings_A1_minus_B2_master_cycles'], 20)

    def test_one_unknown_term_propagates(self):
        recipe = make_recipe(self.data, 20)
        recipe['cost_terms']['copy_out'] = {'basis': 'unknown'}
        result = self.assess(recipe)
        self.assertEqual(result['status'], 'assessed', result)
        self.assertEqual(result['missing_cost_terms'], ['copy_out'])
        self.assertIsNone(result['jobs'][0]['conditional_duration_master_cycles'])

    def test_source_claims_cannot_create_actual_verdict(self):
        recipe = make_recipe(self.data, 0)
        recipe['cost_terms']['candidate_compute']['source_references'] = [
            {'reference': 'Unverified caller label: measured on hardware', 'sha256': 'f' * 64}]
        result = self.assess(recipe)
        self.assertEqual(result['status'], 'assessed', result)
        self.assertEqual(result['sa1_potential'], 'unknown')
        self.assertEqual(result['whole_game_equivalence'], 'unknown')
        for target, key, value in ((recipe, 'verified', True),
             (recipe['cost_terms']['candidate_compute'], 'measured', True)):
            target[key] = value
            self.assert_refused(self.assess(recipe))
            del target[key]

    def test_negative_bool_float_reversed_and_extra_costs(self):
        for value in (-1, True, 1.5, (1 << 63)):
            recipe = make_recipe(self.data, 20)
            recipe['cost_terms']['launch']['lower_master_cycles'] = value
            with self.subTest(value=value):
                self.assert_refused(self.assess(recipe))
        recipe = make_recipe(self.data, 21, 20)
        self.assert_refused(self.assess(recipe), 'cost_upper_bound')
        recipe = make_recipe(self.data, 0)
        recipe['cost_terms']['total_transfer'] = {'basis': 'unknown'}
        self.assert_refused(self.assess(recipe), 'recipe_cost_term_fields')

    def test_unknown_terms_cannot_smuggle_bounds(self):
        recipe = make_recipe(self.data)
        recipe['cost_terms']['candidate_compute']['lower_master_cycles'] = 0
        self.assert_refused(self.assess(recipe), 'cost_term_fields')

    def test_double_count_and_overlap_specifications_rejected(self):
        for key, value in (('accounting', 'overlapping'),
                           ('cost_scope', 'includes_retained_interrupts'),
                           ('synchronization_scope', 'wait_includes_compute')):
            recipe = make_recipe(self.data, 0)
            recipe[key] = value
            self.assert_refused(self.assess(recipe), 'recipe_overlap_or_double_count_specification')

    def test_recipe_comparison_rom_window_projection_binding(self):
        for field in ('comparison_sha256', 'loaded_rom_sha256', 'candidate_config', 'projection_config'):
            recipe = make_recipe(self.data, 0)
            if field in ('comparison_sha256', 'loaded_rom_sha256'):
                recipe[field] = 'f' * 64
            elif field == 'candidate_config':
                recipe[field]['entry_pc'] += 1
            else:
                recipe[field]['result_wram_offset'] += 1
            with self.subTest(field=field):
                self.assert_refused(self.assess(recipe))

    def test_comparison_sha_required_and_mismatch(self):
        raw = encoded(self.data)
        for expected in (None, 'wrong', 'f' * 64):
            self.assert_refused(budget.assess(raw, expected_comparison_sha256=expected))

    def test_failed_status_and_failed_conditions(self):
        for key, value in (('status', 'rejected'), ('failed_conditions', ['x']),
                           ('projection_match', False), ('baseline_raw_bytes_equal', False)):
            data = copy.deepcopy(self.data)
            data[key] = value
            self.assert_refused(self.assess(data=data), 'comparison_not_successful')

    def test_controller_partition_conservation_and_failures(self):
        controller = self.data['controller_evidence']['A1']
        controller['records'][0]['candidate_cpu_master_cycles'] += 1
        self.sync_repeat()
        self.assert_refused(self.assess(), 'controller_partition_conservation')
        for target, key, value in (('controller', 'failure', 'bad return'),
                                  ('record', 'failure', 'bad return'),
                                  ('record', 'complete', False)):
            self.data = make_fixture()
            ctrl = self.data['controller_evidence']['A1']
            (ctrl if target == 'controller' else ctrl['records'][0])[key] = value
            self.sync_repeat()
            self.assert_refused(self.assess())

    def test_duplicate_and_missing_containment(self):
        ctrl = self.data['controller_evidence']['A1']
        row = ctrl['records'][0]
        # Two sequential complete records fit one job, without overlapping.
        row['candidate_cpu_master_cycles'] = 10
        row['end_clock'] = row['observed_through_clock'] = row['arm_clock'] + 21
        other = copy.deepcopy(row)
        other['call_index'] = 2
        for key in ('arm_clock', 'begin_clock', 'end_clock', 'observed_through_clock'):
            other[key] += 30
        ctrl['records'].append(other)
        ctrl['record_count'] = 2
        for key in ('caller_hits', 'validated_calls', 'entries', 'completed_calls', *budget.STEPS):
            ctrl['counters'][key] *= 2
        self.sync_repeat()
        self.assert_refused(self.assess(), 'candidate_containment_missing_or_ambiguous')
        self.data = make_fixture()
        ctrl = self.data['controller_evidence']['A1']
        for key in ('arm_clock', 'begin_clock', 'end_clock', 'observed_through_clock'):
            ctrl['records'][0][key] += 500
        ctrl['unobserved_prefix']['end_clock'] += 500
        self.sync_repeat()
        self.assert_refused(self.assess(), 'candidate_containment_missing_or_ambiguous')

    def test_partial_containment_and_begin_end_do_not_replace_arm(self):
        row = self.data['controller_evidence']['A1']['records'][0]
        row['arm_clock'] = 990
        row['candidate_cpu_master_cycles'] += 30
        self.data['controller_evidence']['A1']['unobserved_prefix']['end_clock'] = 990
        self.sync_repeat()
        self.assert_refused(self.assess(), 'candidate_containment_missing_or_ambiguous')

    def test_summary_tampering_and_bool_is_not_integer(self):
        for path, value in ((('summary', 'A1', 'busy_jobs'), 0),
                            (('summary', 'A1', 'common_complete_jobs'), True),
                            (('common_elapsed_change_B2_minus_A1',), -21),
                            (('alignment', 'common_complete_sequences'), [2])):
            data = copy.deepcopy(self.data)
            node = data
            for key in path[:-1]:
                node = node[key]
            node[path[-1]] = value
            self.assert_refused(self.assess(data=data))

    def test_projection_hash_and_job_conservation(self):
        self.data['pairs'][0]['B2']['job']['result_sha256'] = 'e' * 64
        self.assert_refused(self.assess(), 'pair_projection_or_sequence_mismatch')
        self.data = make_fixture()
        self.data['pairs'][0]['A1']['job']['measured_deltas']['cpu_master_cycles'] += 1
        self.assert_refused(self.assess(), 'job_partition_conservation')

    def test_duplicate_json_keys_nonfinite_and_size_caps(self):
        for raw in (b'{"x": 1, "x": 2}', b'{"x": NaN}', b'{"x": Infinity}', b'{',
                    b' ' * (budget.COMPARISON_LIMIT + 1)):
            self.assert_refused(budget.assess(raw, expected_comparison_sha256=budget.sha(raw)))
        raw = encoded(self.data)
        self.assert_refused(budget.assess(raw, expected_comparison_sha256=budget.sha(raw),
                                          recipe_raw=b' ' * (budget.RECIPE_LIMIT + 1)))

    def test_job_and_record_caps(self):
        self.data['pairs'] *= 129
        self.assert_refused(self.assess(), 'common_job_limit')
        self.data = make_fixture()
        self.data['controller_evidence']['A1']['records'] *= 129
        self.sync_repeat()
        self.assert_refused(self.assess(), 'controller_record_limit')

    def test_sequence_offset_must_fit_projection(self):
        self.data['projection_config']['sequence_u16_offset'] = 159
        self.assert_refused(self.assess(), 'projection_sequence_offset')

    def test_total_cost_and_output_clock_bounds(self):
        recipe = make_recipe(self.data, budget.MAX_INT)
        self.assert_refused(self.assess(recipe), 'conditional_end_clock_bound')
        recipe['cost_terms']['launch']['upper_master_cycles'] = 1
        self.assert_refused(self.assess(recipe), 'total_cost_bound')

    def test_cli_failures_are_json_and_do_not_overwrite(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(budget.main([]), 2)
        self.assertEqual(json.loads(out.getvalue())['status'], 'refused')
        with tempfile.TemporaryDirectory() as temp:
            source = Path(temp) / 'comparison.json'
            raw = encoded(self.data)
            source.write_bytes(raw)
            args = ['--comparison', str(source), '--expected-comparison-sha256',
                    budget.sha(raw), '--output', str(source)]
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertEqual(budget.main(args), 2)
            self.assertEqual(source.read_bytes(), raw)
            self.assertEqual(json.loads(out.getvalue())['failed_conditions'], ['output_overwrites_input'])


class ValidatedArtifactRegression(unittest.TestCase):
    def test_bound_example_recipes(self):
        raw = budget.read_bounded(ARTIFACT, budget.COMPARISON_LIMIT)
        recipes = Path(__file__).resolve().parents[1] / 'recipes'
        for name in ('gradius3-jp-offload-costs-unknown', 'gradius3-jp-offload-zero-scenario', 'gradius3-jp-offload-illustrative-range'):
            with self.subTest(recipe=name):
                result = budget.assess(raw, expected_comparison_sha256=ARTIFACT_SHA,
                    recipe_raw=budget.read_bounded(recipes / (name + '.json'), budget.RECIPE_LIMIT))
                self.assertEqual(result['status'], 'assessed', result)
                self.assertEqual(result['sa1_potential'], 'unknown')
                if name == 'gradius3-jp-offload-costs-unknown':
                    self.assertEqual(result['conditional_classification_counts'], {'unknown_missing_costs': 58})
                if name == 'gradius3-jp-offload-zero-scenario':
                    self.assertEqual(result['conditional_classification_counts'], {
                        'within_configured_deadline_at_frozen_A1_start': 30,
                        'exceeds_configured_deadline_at_frozen_A1_start': 28})
                if name == 'gradius3-jp-offload-illustrative-range':
                    self.assertNotIn('within_configured_deadline_at_frozen_A1_start',
                                     result['conditional_classification_counts'])

    def test_declared_job_cap_is_enforced(self):
        raw = budget.read_bounded(ARTIFACT, budget.COMPARISON_LIMIT)
        data = json.loads(raw)
        data['projection_config']['max_jobs'] = 1
        raw = encoded(data)
        result = budget.assess(raw, expected_comparison_sha256=budget.sha(raw))
        self.assertEqual(result['failed_conditions'], ['configured_job_cap'])

    def test_actual_validated_artifact(self):
        self.assertTrue(ARTIFACT.is_file(), str(ARTIFACT))
        raw = budget.read_bounded(ARTIFACT, budget.COMPARISON_LIMIT)
        result = budget.assess(raw, expected_comparison_sha256=ARTIFACT_SHA)
        self.assertEqual(result['status'], 'assessed', result)
        jobs = result['jobs']
        self.assertEqual(len(jobs), 58)
        self.assertEqual(sum(j['removed_A1_candidate_cpu_master_cycles'] for j in jobs), 12867408)
        self.assertEqual(sum(j['retained_A1_elapsed_master_cycles'] for j in jobs), 19751610)
        self.assertEqual(min(j['replacement_budget_master_cycles'] for j in jobs), -167760)
        self.assertEqual(max(j['replacement_budget_master_cycles'] for j in jobs), 103198)
        self.assertEqual(result['optimistic_fixed_schedule']['at_or_before_configured_deadline_jobs'], 30)
        self.assertEqual(result['optimistic_fixed_schedule']['after_configured_deadline_jobs'], 28)
        observed = result['observed_candidate2x_ABA']
        self.assertEqual(observed['common_job_elapsed_savings_A1_minus_B2_master_cycles'], 6436488)
        self.assertEqual(observed['summary']['A1']['busy_jobs'], 58)
        self.assertEqual(observed['summary']['B2']['busy_jobs'], 58)
        self.assertEqual(observed['summary']['A1']['busy_events'], 61)
        self.assertEqual(observed['summary']['B2']['busy_events'], 58)
        self.assertTrue(all(j['conditional_duration_master_cycles'] is None for j in jobs))


if __name__ == '__main__':
    unittest.main()
