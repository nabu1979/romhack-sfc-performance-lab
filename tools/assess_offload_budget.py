#!/usr/bin/env python3
"""Bounded, offline conditional replacement budgets in modeled master cycles.

Input is the phase6 candidate-clock-comparison (not raw emulator evidence).
An expected SHA binds bytes, not provenance. Scenario references are annotations,
not authentication. There is no emulation, replay, overlap credit, or SA-1 model.

CLI: assess_offload_budget.py --comparison FILE --expected-comparison-sha256 HEX
     [--recipe FILE] [--output NEW_FILE]
Exit 0: a conditional assessment (possibly unknown); 2: refused input/output.
SPDX-License-Identifier: GPL-3.0-only
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys

COMPARISON_LIMIT = 16 * 1024 * 1024
RECIPE_LIMIT = 16 * 1024
MAX_ROWS = 128
MAX_INT = (1 << 63) - 1
TERMS = ('launch', 'copy_in', 'candidate_compute', 'copy_out', 'synchronization')
PARTITIONS = ('candidate_cpu_master_cycles', 'interrupt_cpu_master_cycles',
              'candidate_dma_master_cycles', 'interrupt_dma_master_cycles',
              'unattributed_master_cycles')
STEPS = ('candidate_steps', 'interrupt_steps', 'interrupt_dispatches',
         'matched_interrupt_returns')
PCS = ('caller_pc', 'entry_pc', 'return_pc')
METRICS = ('elapsed_master_cycles', 'cpu_master_cycles', 'gdma_master_cycles',
           'hdma_master_cycles')
COUNTERS = ('observed_steps', 'caller_hits', 'validated_calls', 'entries',
            'completed_calls', 'partial_calls', 'unarmed_entry_hits', *STEPS,
            'failures', 'peak_depth')
HIT = 'completed_at_or_before_configured_deadline'
MISS = 'completed_after_configured_deadline'
ACCOUNTING = 'serial_non_overlapping_additive_no_overlap_credit'
COST_SCOPE = 'replacement_only_excludes_retained_A1_work'
SYNC_SCOPE = 'protocol_handshake_only_excludes_compute_and_copies'


class Refusal(Exception):
    pass


def require(condition, code):
    if not condition:
        raise Refusal(code)


def integer(value, code, low=0, high=MAX_INT):
    require(type(value) is int and low <= value <= high, code)
    return value


def fields(obj, required, code, optional=()):
    require(type(obj) is dict and set(required) <= set(obj)
            and set(obj) <= set(required) | set(optional), code)
    return obj


def same(left, right):
    # JSON equality keeps booleans distinct from integers.
    return json.dumps(left, sort_keys=True, allow_nan=False) == json.dumps(
        right, sort_keys=True, allow_nan=False)


def digest(value, code):
    require(type(value) is str and re.fullmatch('[0-9a-f]{64}', value), code)
    return value


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def parse(raw, limit, label):
    require(type(raw) is bytes and 0 < len(raw) <= limit, label + '_size_limit')

    def unique(items):
        result = {}
        for key, value in items:
            require(key not in result, label + '_duplicate_key')
            result[key] = value
        return result

    def invalid_number(_):
        raise Refusal(label + '_noninteger_or_nonfinite_number')

    value = json.loads(raw, object_pairs_hook=unique, parse_float=invalid_number,
                       parse_constant=invalid_number)

    def bounded(node, depth=0):
        require(depth <= 64, label + '_nesting_limit')
        if type(node) is int:
            integer(node, label + '_integer_limit', -MAX_INT)
        elif type(node) is dict:
            for child in node.values():
                bounded(child, depth + 1)
        elif type(node) is list:
            require(len(node) <= 4096, label + '_array_limit')
            for child in node:
                bounded(child, depth + 1)
    bounded(value)
    return value


def row_list(value, code, minimum=0):
    require(type(value) is list and minimum <= len(value) <= MAX_ROWS, code)
    return value


def validate_projection(config):
    fields(config, ('schema_version', 'loaded_rom_sha256', 'start_pc', 'end_pc',
                   'sequence_u16_offset', 'result_wram_offset', 'result_bytes',
                   'max_jobs'), 'projection_fields')
    integer(config['schema_version'], 'projection_version', 1, 1)
    digest(config['loaded_rom_sha256'], 'projection_rom')
    for key in ('start_pc', 'end_pc'):
        integer(config[key], 'projection_pc', 0, 0xffffff)
    integer(config['result_wram_offset'], 'projection_result_offset', 0, 131071)
    integer(config['result_bytes'], 'projection_160_bytes', 160, 160)
    integer(config['sequence_u16_offset'], 'projection_sequence_offset', 0,
            config['result_bytes'] - 2)
    require(config['result_wram_offset'] + 160 <= 131072, 'projection_wram_bounds')
    integer(config['max_jobs'], 'projection_job_cap', 1, MAX_ROWS)
    require(config['start_pc'] != config['end_pc'], 'projection_pc_relation')


def validate_controller(exp, divisor, rom):
    fields(exp, ('schema_version', 'config', 'controller_config',
        'input_recipe_sha256', 'requested_inside_divisor', 'outside_divisor',
        'initial_divisor_remainder', 'end_divisor_remainder', 'failure',
        'counters', 'unobserved_prefix', 'record_count', 'records'),
        'controller_fields', ('capture_scope', 'fixed_peripherals',
        'interpretation', 'interrupts', 'remainder_semantics', 'window_semantics'))
    integer(exp['schema_version'], 'controller_version', 1, 1)
    digest(exp['input_recipe_sha256'], 'controller_recipe_sha256')
    require(exp['failure'] is None, 'controller_failure')
    integer(exp['requested_inside_divisor'], 'controller_divisor', divisor, divisor)
    integer(exp['outside_divisor'], 'controller_outside_divisor', 1, 1)
    integer(exp['initial_divisor_remainder'], 'controller_initial_remainder', 0, 0)
    integer(exp['end_divisor_remainder'], 'controller_end_remainder', 0, divisor - 1)
    config = fields(exp['config'], ('schema_version', *PCS, 'loaded_rom_sha256'),
                    'controller_config_fields')
    integer(config['schema_version'], 'controller_config_version', 1, 1)
    require(config['loaded_rom_sha256'] == rom, 'controller_rom_mismatch')
    for key in PCS:
        integer(config[key], 'controller_pc', 0, 0xffffff)
    require((config['caller_pc'] & 65535) <= 0xfffb
            and config['return_pc'] == config['caller_pc'] + 4
            and config['entry_pc'] not in (config['caller_pc'], config['return_pc']),
            'controller_pc_relation')
    require(same(exp['controller_config'], {**{k: config[k] for k in PCS},
                 'divisor': divisor}), 'controller_configuration_mismatch')
    records = row_list(exp['records'], 'controller_record_limit', 1)
    integer(exp['record_count'], 'controller_record_count', len(records), len(records))
    previous = 0
    for index, row in enumerate(records):
        fields(row, ('call_index', *PCS, 'caller_sp', 'entry_sp', 'requested_divisor',
            'arm_clock', 'begin_clock', 'end_clock', 'observed_through_clock',
            *PARTITIONS, *STEPS, 'descendant_calls', 'peak_depth', 'complete',
            'partial_reason', 'failure', 'phase_at_end', 'depth_at_end',
            'interrupt_depth_at_end'), 'controller_record_fields')
        integer(row['call_index'], 'controller_call_index', index + 1, index + 1)
        require(all(same(row[k], config[k]) for k in PCS), 'controller_record_window')
        integer(row['requested_divisor'], 'controller_record_divisor', divisor, divisor)
        for key in (*PARTITIONS, *STEPS, 'descendant_calls'):
            integer(row[key], 'controller_record_nonnegative_integer')
        for key in ('caller_sp', 'entry_sp'):
            integer(row[key], 'controller_stack', 0, 65535)
        require(row['entry_sp'] == (row['caller_sp'] - 3) % 65536,
                'controller_entry_stack')
        arm = integer(row['arm_clock'], 'controller_arm_clock', previous)
        through = integer(row['observed_through_clock'], 'controller_through_clock', arm)
        require(sum(row[k] for k in PARTITIONS) == through - arm,
                'controller_partition_conservation')
        require(type(row['complete']) is bool and row['failure'] is None,
                'controller_record_failure')
        if row['begin_clock'] is not None:
            integer(row['begin_clock'], 'controller_begin_clock', arm, through)
        require((row['begin_clock'] is not None) == (row['candidate_steps'] > 0),
                'controller_entry_steps')
        peak = integer(row['peak_depth'], 'controller_peak_depth', 1, 32)
        depth = integer(row['depth_at_end'], 'controller_depth', 0, peak)
        interrupt_depth = integer(row['interrupt_depth_at_end'],
                                  'controller_interrupt_depth', 0, max(0, depth - 1))
        require(row['interrupt_dispatches'] - row['matched_interrupt_returns']
                == interrupt_depth and row['interrupt_steps']
                >= row['interrupt_dispatches'] + row['matched_interrupt_returns'],
                'controller_interrupt_accounting')
        if row['complete']:
            integer(row['end_clock'], 'controller_end_clock', arm + 1, through)
            require(row['end_clock'] == through and row['begin_clock'] is not None
                    and row['partial_reason'] is None and row['phase_at_end'] == 'idle'
                    and depth == interrupt_depth == 0, 'controller_invalid_completion')
        else:
            reason = ('capture_ended_interrupt' if interrupt_depth else
                      'capture_ended_armed' if row['begin_clock'] is None else
                      'capture_ended_active')
            require(index == len(records) - 1 and row['end_clock'] is None
                    and depth >= 1 and row['partial_reason'] == reason
                    and row['phase_at_end'] == ('armed' if row['begin_clock'] is None
                                               else 'active'), 'controller_invalid_partial')
        previous = through
    counters = fields(exp['counters'], COUNTERS, 'controller_counter_fields')
    for value in counters.values():
        integer(value, 'controller_counter_integer')
    expected = {'caller_hits': len(records), 'validated_calls': len(records),
        'failures': 0, 'entries': sum(r['begin_clock'] is not None for r in records),
        'completed_calls': sum(r['complete'] for r in records),
        'partial_calls': sum(not r['complete'] for r in records),
        'peak_depth': max(r['peak_depth'] for r in records),
        **{k: sum(r[k] for r in records) for k in STEPS}}
    require(all(counters[k] == v for k, v in expected.items()),
            'controller_counter_totals')
    require(counters['completed_calls'] > 0 and counters['observed_steps']
            >= len(records) + counters['candidate_steps'] + counters['interrupt_steps']
            + counters['unarmed_entry_hits'], 'controller_observed_steps')
    prefix = fields(exp['unobserved_prefix'], ('begin_pc', 'begin_clock',
                    'end_clock', 'steps', 'entry_hits', 'coverage_claimed'),
                    'controller_prefix_fields')
    integer(prefix['begin_pc'], 'controller_prefix_pc', 0, 0xffffff)
    integer(prefix['begin_clock'], 'controller_prefix_clock', 0, records[0]['arm_clock'])
    require(same(prefix['end_clock'], records[0]['arm_clock'])
            and prefix['coverage_claimed'] is False, 'controller_prefix_boundary')
    integer(prefix['steps'], 'controller_prefix_steps', 1, counters['observed_steps'])
    integer(prefix['entry_hits'], 'controller_prefix_entries', 0,
            min(prefix['steps'], counters['unarmed_entry_hits']))
    return records


def validate_job(job, allow_incomplete=False):
    fields(job, ('index', 'sequence_at_start', 'sequence_at_end', 'start', 'end',
        'measured_deltas', 'result_sha256', 'configured_next_vblank_deadline',
        'configured_deadline_margin_master_cycles', 'completion_vs_configured_deadline'),
        'job_fields')
    integer(job['index'], 'job_index', 0, MAX_ROWS - 1)
    seq = integer(job['sequence_at_start'], 'job_sequence', 0, 65535)
    for endpoint in (job['start'], job['end']):
        if endpoint is None:
            continue
        fields(endpoint, ('frame', 'master_clock', *METRICS[1:]), 'job_endpoint_fields')
        for value in endpoint.values():
            integer(value, 'job_endpoint_integer')
    require(job['start'] is not None, 'job_missing_start')
    if job['end'] is None:
        require(allow_incomplete and job['sequence_at_end'] is None
                and job['measured_deltas'] is None and job['result_sha256'] is None
                and job['configured_deadline_margin_master_cycles'] is None
                and job['completion_vs_configured_deadline'] == 'incomplete_job',
                'incomplete_common_job')
        return
    integer(job['sequence_at_end'], 'job_sequence_end', (seq + 1) % 65536,
            (seq + 1) % 65536)
    digest(job['result_sha256'], 'job_projection_sha256')
    elapsed = job['end']['master_clock'] - job['start']['master_clock']
    integer(elapsed, 'job_elapsed', 1)
    measured = fields(job['measured_deltas'], (*METRICS, 'accounting_matches',
                      'accounting_residual_master_cycles'), 'job_measured_fields')
    for key in METRICS:
        integer(measured[key], 'job_measured_integer')
    require(measured['accounting_matches'] is True
            and same(measured['accounting_residual_master_cycles'], 0)
            and measured['elapsed_master_cycles'] == elapsed
            and sum(measured[k] for k in METRICS[1:]) == elapsed,
            'job_partition_conservation')
    require(all(job['end'][k] - job['start'][k] == measured[k] for k in METRICS[1:]),
            'job_counter_delta_mismatch')
    deadline = fields(job['configured_next_vblank_deadline'], ('frame',
                      'scheduled_master_clock', 'observed_master_clock'), 'job_deadline_fields')
    integer(deadline['frame'], 'deadline_frame')
    scheduled = integer(deadline['scheduled_master_clock'], 'deadline_scheduled_clock',
                        job['start']['master_clock'] + 1)
    integer(deadline['observed_master_clock'], 'deadline_observed_clock', scheduled)
    margin = scheduled - job['end']['master_clock']
    require(same(job['configured_deadline_margin_master_cycles'], margin)
            and job['completion_vs_configured_deadline'] == (HIT if margin >= 0 else MISS),
            'job_deadline_summary_mismatch')


def validate_guard(wrapped):
    fields(wrapped, ('job', 'guard', 'actual_busy_count'), 'paired_run_fields')
    job, guard = wrapped['job'], wrapped['guard']
    validate_job(job)
    fields(guard, ('index', 'sequence_at_start', 'sequence_at_end', 'complete',
        'start_master_clock', 'end_master_clock', 'configured_deadline',
        'configured_deadline_status', 'configured_deadline_margin_master_cycles',
        'configured_deadline_missed', 'configured_deadline_agrees_with_busy_observation',
        'actual_busy_count', 'actual_busy_master_clocks', 'actual_busy_relative_master_clocks',
        'guard_event_counts', 'guard_events', 'interval_scope',
        'last_supplied_watch_master_clock', 'observed_window_end_master_clock'), 'guard_fields')
    require(guard['complete'] is True and guard['interval_scope'] == 'complete_probe_[start,end)',
            'guard_incomplete')
    for key in ('index', 'sequence_at_start', 'sequence_at_end'):
        require(same(guard[key], job[key]), 'guard_job_identity')
    start, end = job['start']['master_clock'], job['end']['master_clock']
    require(same(guard['start_master_clock'], start) and same(guard['end_master_clock'], end)
            and same(guard['observed_window_end_master_clock'], end), 'guard_job_clock_mismatch')
    integer(guard['last_supplied_watch_master_clock'], 'guard_observed_through', end)
    require(same(guard['configured_deadline'], job['configured_next_vblank_deadline'])
            and same(guard['configured_deadline_margin_master_cycles'],
                     job['configured_deadline_margin_master_cycles'])
            and guard['configured_deadline_status'] == job['completion_vs_configured_deadline'],
            'guard_deadline_mismatch')
    count = integer(wrapped['actual_busy_count'], 'busy_count', 0, 4096)
    require(same(guard['actual_busy_count'], count), 'guard_busy_count_mismatch')
    clocks, relative = guard['actual_busy_master_clocks'], guard['actual_busy_relative_master_clocks']
    require(type(clocks) is list and type(relative) is list and len(clocks) == count
            and len(relative) == count, 'guard_busy_clock_count')
    for clock in clocks:
        integer(clock, 'guard_busy_clock', start, end - 1)
    require(clocks == sorted(set(clocks)) and same(relative, [c - start for c in clocks]),
            'guard_busy_clock_mismatch')
    missed = job['configured_deadline_margin_master_cycles'] < 0
    require(guard['configured_deadline_missed'] is missed
            and guard['configured_deadline_agrees_with_busy_observation'] is ((count > 0) == missed),
            'guard_deadline_boolean_mismatch')
    counts = fields(guard['guard_event_counts'], ('accepted', 'busy_reject', 'clear',
                    'intentional_sync'), 'guard_event_count_fields')
    events = guard['guard_events']
    require(type(events) is list and len(events) <= 4096, 'guard_event_limit')
    for value in counts.values():
        integer(value, 'guard_event_count_integer', 0, 4096)
    for event in events:
        require(type(event) is dict and event.get('kind') in counts, 'guard_event_kind')
        integer(event.get('master_clock'), 'guard_event_clock', start, end - 1)
        require(same(event.get('relative_master_clock'), event['master_clock'] - start),
                'guard_event_relative_clock')
    require(same(counts, {k: sum(e['kind'] == k for e in events) for k in counts})
            and same(clocks, [e['master_clock'] for e in events if e['kind'] == 'busy_reject']),
            'guard_event_summary_mismatch')


def validate_comparison(data):
    fields(data, ('schema', 'schema_version', 'status', 'failed_conditions', 'inputs',
        'analysis_kind', 'causal_bottleneck', 'sa1_potential', 'whole_game_equivalence',
        'limitations', 'baseline_raw_bytes_equal', 'projection_match', 'projection_config',
        'alignment', 'pairs', 'summary', 'assessment', 'common_elapsed_change_B2_minus_A1',
        'busy_to_clear_sequences', 'clear_to_busy_sequences', 'ordinary_reference',
        'controller_evidence', 'partials', 'busy_event_change_B2_minus_A1',
        'busy_job_change_B2_minus_A1'), 'comparison_fields')
    require(data['schema'] == 'yamabuki.candidate-clock-comparison'
            and same(data['schema_version'], 1), 'comparison_schema')
    require(data['status'] == 'observed' and data['failed_conditions'] == []
            and data['baseline_raw_bytes_equal'] is True and data['projection_match'] is True,
            'comparison_not_successful')
    require(data['analysis_kind'] == 'candidate_only_modeled_timing_response'
            and all(data[k] == 'unknown' for k in ('causal_bottleneck', 'sa1_potential',
                                                'whole_game_equivalence')), 'comparison_scope')
    inputs = fields(data['inputs'], ('A1', 'B2', 'A1_repeat', 'guard_A1', 'guard_B2',
                    'guard_A1_repeat'), 'comparison_inputs', ('ordinary_reference',))
    for entry in inputs.values():
        fields(entry, ('sha256', 'size_bytes'), 'comparison_input_fields')
        digest(entry['sha256'], 'comparison_input_sha256')
        integer(entry['size_bytes'], 'comparison_input_size', 1, 8 * 1024 * 1024)
    require(same(inputs['A1'], inputs['A1_repeat']), 'baseline_input_identity_mismatch')
    validate_projection(data['projection_config'])
    controllers = fields(data['controller_evidence'], ('A1', 'B2', 'A1_repeat'),
                         'comparison_controllers')
    records = {label: validate_controller(controllers[label], speed,
        data['projection_config']['loaded_rom_sha256']) for label, speed in
        (('A1', 1), ('B2', 2), ('A1_repeat', 1))}
    require(same(controllers['A1'], controllers['A1_repeat']), 'baseline_controller_mismatch')
    require(same(controllers['A1']['config'], controllers['B2']['config'])
            and controllers['A1']['input_recipe_sha256'] == controllers['B2']['input_recipe_sha256'],
            'comparison_candidate_window_mismatch')
    pairs = row_list(data['pairs'], 'common_job_limit', 1)
    sequences, summaries = [], {}
    for pair in pairs:
        fields(pair, ('sequence_at_start', 'sequence_at_end', 'result_sha256', 'A1', 'B2'),
               'pair_fields')
        sequence = integer(pair['sequence_at_start'], 'pair_sequence', 0, 65535)
        require(sequence not in sequences, 'duplicate_common_sequence')
        sequences.append(sequence)
        for label in ('A1', 'B2'):
            validate_guard(pair[label])
            require(all(same(pair[k], pair[label]['job'][k]) for k in
                ('sequence_at_start', 'sequence_at_end', 'result_sha256')),
                'pair_projection_or_sequence_mismatch')
    for label in ('A1', 'B2'):
        summaries[label] = {'common_complete_jobs': len(pairs),
            'busy_jobs': sum(p[label]['actual_busy_count'] > 0 for p in pairs),
            'busy_events': sum(p[label]['actual_busy_count'] for p in pairs),
            'deadline_counts': {s: sum(p[label]['job']['completion_vs_configured_deadline'] == s
                for p in pairs) for s in (HIT, MISS, 'deadline_boundary_not_observed')},
            'measured_totals': {k: sum(p[label]['job']['measured_deltas'][k] for p in pairs)
                                for k in METRICS}}
    require(same(data['summary'], summaries), 'comparison_summary_tampering')
    changes = {'common_elapsed_change_B2_minus_A1':
        summaries['B2']['measured_totals']['elapsed_master_cycles']
        - summaries['A1']['measured_totals']['elapsed_master_cycles'],
        **{f'{key}_change_B2_minus_A1': summaries['B2'][plural] - summaries['A1'][plural]
           for key, plural in (('busy_job', 'busy_jobs'), ('busy_event', 'busy_events'))},
        'busy_to_clear_sequences': [p['sequence_at_start'] for p in pairs
            if p['A1']['actual_busy_count'] and not p['B2']['actual_busy_count']],
        'clear_to_busy_sequences': [p['sequence_at_start'] for p in pairs
            if not p['A1']['actual_busy_count'] and p['B2']['actual_busy_count']]}
    require(all(same(data[k], v) for k, v in changes.items()), 'comparison_change_tampering')
    elapsed_change, busy_change = changes['common_elapsed_change_B2_minus_A1'], changes['busy_job_change_B2_minus_A1']
    assessment = ('localized_acceleration_reduces_time_but_not_busy_job_count'
        if elapsed_change < 0 and busy_change == 0 else
        'localized_timing_response_with_busy_job_reduction' if busy_change < 0 else
        'localized_timing_response_with_busy_job_increase' if busy_change > 0 else
        'no_busy_job_count_change_in_common_projection_matched_jobs')
    require(data['assessment'] == assessment, 'comparison_assessment_tampering')
    partials = fields(data['partials'], ('A1', 'B2', 'A1_repeat'), 'comparison_partials')
    require(same(partials['A1'], partials['A1_repeat']), 'baseline_partials_mismatch')
    complete_sequences = {}
    for label in ('A1', 'B2'):
        partial = fields(partials[label], ('probe', 'guard', 'unmatched_guard_jobs',
                         'outside_job_events', 'unmatched_jobs'), 'partial_fields')
        unmatched = row_list(partial['unmatched_jobs'], 'unmatched_job_limit')
        row_list(partial['unmatched_guard_jobs'], 'unmatched_guard_job_limit')
        jobs = [p[label]['job'] for p in pairs] + unmatched
        row_list(jobs, 'total_job_limit', 1)
        require(len(jobs) <= data['projection_config']['max_jobs'], 'configured_job_cap')
        jobs.sort(key=lambda job: integer(job.get('index'), 'all_job_index', 0, MAX_ROWS - 1))
        previous_end, seen = 0, set()
        for index, job in enumerate(jobs):
            validate_job(job, allow_incomplete=True)
            require(job['index'] == index and job['sequence_at_start'] not in seen,
                    'all_job_identity')
            require(job['start']['master_clock'] >= previous_end, 'overlapping_jobs')
            if index:
                require(job['sequence_at_start'] == jobs[index - 1]['sequence_at_end'],
                        'noncontiguous_job_sequences')
            if job['end'] is None:
                require(index == len(jobs) - 1, 'nonfinal_incomplete_job')
            previous_end = job['end']['master_clock'] if job['end'] else MAX_INT
            seen.add(job['sequence_at_start'])
        require(all(j['sequence_at_start'] not in sequences for j in unmatched),
                'unmatched_job_is_common')
        probe = partial['probe']
        require(type(probe) is dict, 'probe_summary_fields')
        complete = [j for j in jobs if j['end'] is not None]
        require(same(probe.get('completed_jobs'), len(complete))
                and same(probe.get('record_count'), len(jobs))
                and same(probe.get('incomplete_jobs'), len(jobs) - len(complete)),
                'probe_summary_tampering')
        complete_sequences[label] = [j['sequence_at_start'] for j in complete]
    common = [s for s in complete_sequences['A1'] if s in complete_sequences['B2']]
    require(common == sequences and common == [s for s in complete_sequences['B2']
            if s in complete_sequences['A1']], 'alignment_common_sequence_mismatch')
    alignment = {'common_complete_sequences': common,
        'first_measured_sequence_A_B': [complete_sequences[label][0] for label in ('A1', 'B2')],
        'same_first_measured_sequence': complete_sequences['A1'][0] == complete_sequences['B2'][0]}
    for label, suffix in (('A1', 'A'), ('B2', 'B')):
        keys = complete_sequences[label]
        alignment['unmatched_complete_' + suffix] = {
            'prefix': keys[:keys.index(common[0])], 'tail': keys[keys.index(common[-1]) + 1:]}
    require(same(data['alignment'], alignment), 'alignment_summary_tampering')
    matched, used = [], set()
    for pair in pairs:
        job = pair['A1']['job']
        start, end = job['start']['master_clock'], job['end']['master_clock']
        matches = [r for r in records['A1'] if r['complete']
                   and start <= r['arm_clock'] < r['end_clock'] <= end]
        intersections = [r for r in records['A1'] if r['arm_clock'] < end
                         and r['observed_through_clock'] > start]
        require(len(matches) == 1 and len(intersections) == 1,
                'candidate_containment_missing_or_ambiguous')
        record = matches[0]
        require(record['call_index'] not in used, 'candidate_record_reused')
        used.add(record['call_index'])
        require(record['candidate_cpu_master_cycles'] <= job['measured_deltas']['cpu_master_cycles']
                and sum(record[k] for k in ('candidate_cpu_master_cycles', 'interrupt_cpu_master_cycles'))
                <= job['measured_deltas']['cpu_master_cycles']
                and record['candidate_dma_master_cycles'] + record['interrupt_dma_master_cycles']
                <= job['measured_deltas']['gdma_master_cycles'] + job['measured_deltas']['hdma_master_cycles'],
                'candidate_partition_exceeds_job')
        matched.append((pair, record))
    return matched, summaries


def unknown_terms():
    return {key: {'basis': 'unknown'} for key in TERMS}


def validate_recipe(recipe, comparison, comparison_sha):
    fields(recipe, ('schema', 'schema_version', 'comparison_sha256', 'loaded_rom_sha256',
        'candidate_config', 'projection_config', 'basis', 'applies_to', 'accounting',
        'cost_scope', 'synchronization_scope', 'cost_terms'), 'recipe_fields')
    require(recipe['schema'] == 'yamabuki.offload-cost-recipe'
            and same(recipe['schema_version'], 1), 'recipe_schema')
    require(digest(recipe['comparison_sha256'], 'recipe_comparison_sha256') == comparison_sha,
            'recipe_comparison_sha256_mismatch')
    require(recipe['loaded_rom_sha256'] == comparison['projection_config']['loaded_rom_sha256'],
            'recipe_rom_mismatch')
    require(same(recipe['candidate_config'], comparison['controller_evidence']['A1']['config']),
            'recipe_candidate_window_mismatch')
    require(same(recipe['projection_config'], comparison['projection_config']),
            'recipe_projection_mismatch')
    require(recipe['applies_to'] == 'each_common_A1_job' and recipe['accounting'] == ACCOUNTING
            and recipe['cost_scope'] == COST_SCOPE and recipe['synchronization_scope'] == SYNC_SCOPE,
            'recipe_overlap_or_double_count_specification')
    require(recipe['basis'] in ('scenario_assumption', 'unknown'), 'recipe_basis')
    terms = fields(recipe['cost_terms'], TERMS, 'recipe_cost_term_fields')
    for term in terms.values():
        require(type(term) is dict and term.get('basis') in ('scenario_assumption', 'unknown'),
                'cost_term_basis')
        fields(term, ('basis',) if term['basis'] == 'unknown' else
               ('basis', 'lower_master_cycles', 'upper_master_cycles'),
               'cost_term_fields', ('source_references',))
        if term['basis'] == 'scenario_assumption':
            lower = integer(term['lower_master_cycles'], 'cost_lower_bound')
            integer(term['upper_master_cycles'], 'cost_upper_bound', lower)
        refs = term.get('source_references', [])
        require(type(refs) is list and len(refs) <= 8, 'cost_source_reference_limit')
        for ref in refs:
            fields(ref, ('reference',), 'cost_source_reference_fields', ('sha256',))
            require(type(ref['reference']) is str and 0 < len(ref['reference']) <= 512,
                    'cost_source_reference')
            if 'sha256' in ref:
                digest(ref['sha256'], 'cost_source_sha256')
    require(recipe['basis'] == ('unknown' if all(t['basis'] == 'unknown' for t in terms.values())
                                else 'scenario_assumption'), 'recipe_basis_mismatch')
    return terms


def refused(code):
    return {'schema': 'yamabuki.conditional-offload-budget', 'schema_version': 1,
            'status': 'refused', 'failed_conditions': [code],
            'conditional_budget': 'unknown', 'sa1_potential': 'unknown',
            'whole_game_equivalence': 'unknown', 'actual_busy_reject_prediction': 'unknown'}


def assess(comparison_raw, *, expected_comparison_sha256, recipe_raw=None):
    """Pure evaluator. No caller-supplied provenance flag can grant a real verdict."""
    try:
        expected = digest(expected_comparison_sha256, 'expected_comparison_sha256_required')
        comparison = parse(comparison_raw, COMPARISON_LIMIT, 'comparison')
        comparison_sha = sha(comparison_raw)
        require(comparison_sha == expected, 'comparison_sha256_mismatch')
        matched, observed = validate_comparison(comparison)
        recipe = None if recipe_raw is None else parse(recipe_raw, RECIPE_LIMIT, 'recipe')
        terms = unknown_terms() if recipe is None else validate_recipe(recipe, comparison, comparison_sha)
        missing = [key for key in TERMS if terms[key]['basis'] == 'unknown']
        cost = None if missing else {bound: sum(terms[k][bound + '_master_cycles'] for k in TERMS)
                                   for bound in ('lower', 'upper')}
        if cost is not None:
            integer(cost['upper'], 'total_cost_bound')
        jobs = []
        for pair, record in matched:
            job = pair['A1']['job']
            start = job['start']['master_clock']
            elapsed = job['measured_deltas']['elapsed_master_cycles']
            cpu = record['candidate_cpu_master_cycles']
            retained = elapsed - cpu
            deadline = job['configured_next_vblank_deadline']['scheduled_master_clock']
            available = deadline - start
            budget = available - retained
            duration = None if cost is None else {k: retained + v for k, v in cost.items()}
            if duration is not None:
                integer(start + duration['upper'], 'conditional_end_clock_bound')
            classification = ('unknown_missing_costs' if cost is None else
                'within_configured_deadline_at_frozen_A1_start' if cost['upper'] <= budget else
                'exceeds_configured_deadline_at_frozen_A1_start' if cost['lower'] > budget else
                'straddles_configured_deadline_at_frozen_A1_start')
            jobs.append({'sequence_at_start': pair['sequence_at_start'],
                'A1_job_index': job['index'], 'candidate_call_index': record['call_index'],
                'frozen_A1_start_master_clock': start,
                'configured_deadline_scheduled_master_clock': deadline,
                'available_duration_until_configured_deadline_master_cycles': available,
                'observed_A1_elapsed_master_cycles': elapsed,
                'removed_A1_candidate_cpu_master_cycles': cpu,
                'retained_A1_elapsed_master_cycles': retained,
                'retained_controller_terms_master_cycles': {k: record[k] for k in PARTITIONS[1:]},
                'replacement_budget_master_cycles': budget,
                'optimistic_zero_replacement_duration_master_cycles': retained,
                'optimistic_zero_replacement_at_or_before_configured_deadline': retained <= available,
                'conditional_replacement_cost_master_cycles': cost,
                'conditional_duration_master_cycles': duration,
                'conditional_end_master_clock': None if duration is None else
                    {k: start + v for k, v in duration.items()},
                'conditional_configured_deadline_classification': classification,
                'missing_cost_terms': missing[:]})
        saved = observed['A1']['measured_totals']['elapsed_master_cycles'] - observed['B2']['measured_totals']['elapsed_master_cycles']
        return {'schema': 'yamabuki.conditional-offload-budget', 'schema_version': 1,
            'status': 'assessed', 'failed_conditions': [],
            'analysis_kind': 'conditional_fixed_A1_schedule_replacement_budget',
            'conditional_budget': 'unknown_missing_costs' if missing else 'scenario_assumption',
            'sa1_potential': 'unknown', 'whole_game_equivalence': 'unknown',
            'actual_busy_reject_prediction': 'unknown',
            'comparison_sha256': comparison_sha,
            'recipe_sha256': None if recipe_raw is None else sha(recipe_raw),
            'cost_terms': terms, 'missing_cost_terms': missing,
            'observed_candidate2x_ABA': {'scope': 'observed_modeled_candidate2x_common_jobs',
                'baseline_repeat_bytes_equal_in_comparison': True, 'summary': observed,
                'common_job_elapsed_savings_A1_minus_B2_master_cycles': saved,
                'busy_job_change_B2_minus_A1': comparison['busy_job_change_B2_minus_A1'],
                'busy_event_change_B2_minus_A1': comparison['busy_event_change_B2_minus_A1']},
            'optimistic_fixed_schedule': {
                'assumption': 'candidate_compute_and_all_replacement_overheads_are_zero',
                'total_duration_lower_bound_master_cycles': sum(j['retained_A1_elapsed_master_cycles'] for j in jobs),
                'at_or_before_configured_deadline_jobs': sum(j['optimistic_zero_replacement_at_or_before_configured_deadline'] for j in jobs),
                'after_configured_deadline_jobs': sum(not j['optimistic_zero_replacement_at_or_before_configured_deadline'] for j in jobs)},
            'conditional_classification_counts': {key: sum(j['conditional_configured_deadline_classification'] == key for j in jobs)
                for key in sorted({j['conditional_configured_deadline_classification'] for j in jobs})},
            'jobs': jobs,
            'limitations': [
                'Conditional duration = A1 elapsed - A1 candidate CPU + serial non-overlapping replacement costs.',
                'A1 activation starts, noncandidate work, interrupt time, DMA and unattributed elapsed remain frozen.',
                'These frozen amounts need not remain physically schedulable or occur identically after a real offload; real interference and scheduling can change.',
                'Each job budget is independent: a large replacement may extend beyond the next frozen A1 start, so these ranges do not establish a feasible serial schedule.',
                'Synchronization means protocol/handshake overhead only; compute and copies cannot also be charged there. Inseparable costs must remain unknown.',
                'The optimistic floor assumes zero compute AND zero launch/copy/synchronization costs; unknown scenario costs are never substituted with zero.',
                'Configured deadline budget uses scheduled absolute clock minus each A1 start; it is not a nominal full-frame duration.',
                'This is not a rescheduled replay or a global optimized-replay residual; no new busy-reject count is predicted.',
                'The comparison hash binds the supplied artifact, not authenticity; source references and scenario declarations do not authenticate measurements.',
                'Upstream comparison evidence is checked for internal consistency; raw reports and the next-vblank schedule are not independently reconstructed here.',
                'Only phase6 schema version 1 with its configured 160-byte WRAM projection and common complete A1 jobs is supported. Actual SA-1 potential and whole-game equivalence remain unknown.']}
    except Refusal as exc:
        return refused(str(exc))
    except (KeyError, TypeError, ValueError, IndexError, AttributeError, RecursionError):
        return refused('malformed_input')


def read_bounded(path, cap):
    # Nonblocking open prevents a FIFO/device path from hanging before fstat.
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NONBLOCK), 'rb') as stream:
        require(stat.S_ISREG(os.fstat(stream.fileno()).st_mode), 'input_not_regular_file')
        raw = stream.read(cap + 1)
    require(0 < len(raw) <= cap, 'input_size_limit')
    return raw


class Parser(argparse.ArgumentParser):
    def error(self, message):
        raise Refusal('cli_arguments_invalid')


def main(argv=None):
    try:
        parser = Parser(description=__doc__)
        parser.add_argument('--comparison', type=Path, required=True)
        parser.add_argument('--expected-comparison-sha256', required=True)
        parser.add_argument('--recipe', type=Path)
        parser.add_argument('--output', type=Path)
        args = parser.parse_args(argv)
        result = assess(read_bounded(args.comparison, COMPARISON_LIMIT),
            expected_comparison_sha256=args.expected_comparison_sha256,
            recipe_raw=None if args.recipe is None else read_bounded(args.recipe, RECIPE_LIMIT))
        output = json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + '\n'
        if args.output is not None:
            require(all(args.output.resolve() != p.resolve() for p in (args.comparison, args.recipe)
                        if p is not None), 'output_overwrites_input')
            with args.output.open('x', encoding='utf-8') as stream:
                stream.write(output)
        else:
            sys.stdout.write(output)
        return 0 if result['status'] == 'assessed' else 2
    except Refusal as exc:
        sys.stdout.write(json.dumps(refused(str(exc))) + '\n')
        return 2
    except (OSError, ValueError):
        sys.stdout.write(json.dumps(refused('input_or_output_unavailable_no_overwrite')) + '\n')
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
