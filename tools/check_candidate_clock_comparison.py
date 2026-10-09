#!/usr/bin/env python3
"""Offline A1/B2/A1 candidate-window comparison; no emulator or private-input staging.

Reports and successful guard observations are bounded to 8 MiB each. Counters
must implement the explicitly supported contiguous modulo-u16 +1 protocol.
The optional reference is the earlier anchored global-1x report, not global 2x.
SPDX-License-Identifier: GPL-3.0-only
"""
import argparse
import copy
import json
from pathlib import Path
import sys

import check_guard_trace as guard
import check_candidate_partition as partition
import check_anchored_cpu_counterfactual as anchored

LIMIT = partition.LIMIT
LABELS = ('A1', 'B2', 'A1_repeat')
require, integer, fields = guard.require, guard.integer, guard.fields
same = partition.same
CYCLES = ('candidate_cpu_master_cycles', 'interrupt_cpu_master_cycles',
          'candidate_dma_master_cycles', 'interrupt_dma_master_cycles', 'unattributed_master_cycles')
COUNTERS = ('observed_steps', 'caller_hits', 'validated_calls', 'entries', 'completed_calls',
            'partial_calls', 'unarmed_entry_hits', 'candidate_steps', 'interrupt_steps',
            'interrupt_dispatches', 'matched_interrupt_returns', 'failures', 'peak_depth')
STEPS = ('candidate_steps', 'interrupt_steps', 'interrupt_dispatches', 'matched_interrupt_returns')
PCS = ('caller_pc', 'entry_pc', 'return_pc')
LOCAL_MODEL = 'modeled candidate-window S-CPU-owned instruction/internal+bus timing intervention'


def validate_controller(report, speed, envelope):
    exp = fields(report['candidate_timing_experiment'], ('schema_version', 'config',
        'controller_config', 'input_recipe_sha256', 'requested_inside_divisor', 'outside_divisor',
        'initial_divisor_remainder', 'end_divisor_remainder', 'failure', 'counters',
        'unobserved_prefix', 'record_count', 'records'), 'candidate_fields')
    integer(exp['schema_version'], 'candidate_version', 1, 1)
    for key, expected in (('requested_inside_divisor', speed), ('outside_divisor', 1),
                          ('initial_divisor_remainder', 0)):
        integer(exp[key], 'candidate_' + key, expected, expected)
    integer(exp['end_divisor_remainder'], 'candidate_end_remainder', 0, speed - 1)
    require(exp['failure'] is None, 'candidate_window_failure')
    guard.digest(exp['input_recipe_sha256'], 'candidate_recipe_sha256')
    config = fields(exp['config'], ('schema_version', *PCS, 'loaded_rom_sha256'), 'candidate_config', exact=True)
    integer(config['schema_version'], 'candidate_config_version', 1, 1)
    for key in PCS:
        integer(config[key], 'candidate_pc', 0, 0xffffff)
    require(config['loaded_rom_sha256'] == report['rom']['sha256'], 'candidate_rom_binding')
    require((config['caller_pc'] & 65535) <= 0xfffb and config['return_pc'] == config['caller_pc'] + 4
            and config['entry_pc'] not in (config['caller_pc'], config['return_pc']), 'candidate_pc_relation')
    require(same(exp['controller_config'], {**{k: config[k] for k in PCS}, 'divisor': speed}), 'candidate_controller_config')
    counters = fields(exp['counters'], COUNTERS, 'candidate_counters', exact=True)
    for value in counters.values():
        integer(value, 'candidate_counter_integer')
    records = exp['records']
    require(type(records) is list and 1 <= len(records) <= 128, 'candidate_record_bounds')
    integer(exp['record_count'], 'candidate_record_count', len(records), len(records))
    previous = report['initial_state']['master_clock']
    for index, row in enumerate(records):
        fields(row, ('call_index', *PCS, 'caller_sp', 'entry_sp', 'requested_divisor', 'arm_clock',
            'begin_clock', 'end_clock', 'observed_through_clock', *CYCLES, *STEPS, 'descendant_calls',
            'peak_depth', 'complete', 'partial_reason', 'failure', 'phase_at_end', 'depth_at_end',
            'interrupt_depth_at_end'), 'candidate_record_fields', exact=True)
        integer(row['call_index'], 'candidate_call_index', index + 1, index + 1)
        require(all(same(row[k], config[k]) for k in PCS), 'candidate_record_pc')
        integer(row['requested_divisor'], 'candidate_record_divisor', speed, speed)
        for key in (*CYCLES, *STEPS, 'descendant_calls'):
            integer(row[key], 'candidate_record_integer')
        for key in ('caller_sp', 'entry_sp'):
            integer(row[key], 'candidate_stack', 0, 65535)
        require(row['entry_sp'] == (row['caller_sp'] - 3) % 65536, 'candidate_entry_stack')
        arm = integer(row['arm_clock'], 'candidate_arm_clock', previous, envelope)
        through = integer(row['observed_through_clock'], 'candidate_through_clock', arm, envelope)
        require(sum(row[k] for k in CYCLES) == through - arm, 'candidate_record_accounting')
        if row['begin_clock'] is not None:
            integer(row['begin_clock'], 'candidate_begin_clock', arm, through)
        require(type(row['complete']) is bool and row['failure'] is None, 'candidate_record_failure')
        peak = integer(row['peak_depth'], 'candidate_peak_depth', 1, 32)
        depth = integer(row['depth_at_end'], 'candidate_depth', 0, peak)
        interrupts = integer(row['interrupt_depth_at_end'], 'candidate_interrupt_depth', 0, max(0, depth - 1))
        require(row['interrupt_dispatches'] - row['matched_interrupt_returns'] == interrupts
                and row['interrupt_steps'] >= row['interrupt_dispatches'] + row['matched_interrupt_returns'],
                'candidate_interrupt_accounting')
        require((row['begin_clock'] is not None) == (row['candidate_steps'] > 0), 'candidate_entry_steps')
        if row['complete']:
            integer(row['end_clock'], 'candidate_end_clock', arm + 1, through)
            require(row['end_clock'] == through and row['begin_clock'] is not None
                    and row['partial_reason'] is None and row['phase_at_end'] == 'idle'
                    and depth == interrupts == 0, 'candidate_invalid_completion')
        else:
            reason = 'capture_ended_interrupt' if interrupts else 'capture_ended_armed' if row['begin_clock'] is None else 'capture_ended_active'
            require(index == len(records) - 1 and row['end_clock'] is None and depth >= 1
                    and row['partial_reason'] == reason
                    and row['phase_at_end'] == ('armed' if row['begin_clock'] is None else 'active'), 'candidate_invalid_partial')
        previous = through
    expected = {'caller_hits': len(records), 'validated_calls': len(records), 'failures': 0,
        'entries': sum(r['begin_clock'] is not None for r in records),
        'completed_calls': sum(r['complete'] for r in records),
        'partial_calls': sum(not r['complete'] for r in records),
        'peak_depth': max(r['peak_depth'] for r in records),
        **{k: sum(r[k] for r in records) for k in STEPS}}
    require(all(counters[k] == value for k, value in expected.items()), 'candidate_counter_totals')
    require(counters['completed_calls'] > 0 and counters['observed_steps'] >= len(records)
            + counters['candidate_steps'] + counters['interrupt_steps'] + counters['unarmed_entry_hits'], 'candidate_observed_steps')
    prefix = fields(exp['unobserved_prefix'], ('begin_pc', 'begin_clock', 'end_clock', 'steps',
        'entry_hits', 'coverage_claimed'), 'candidate_prefix', exact=True)
    integer(prefix['begin_pc'], 'candidate_prefix_pc', 0, 0xffffff)
    integer(prefix['begin_clock'], 'candidate_prefix_clock', report['initial_state']['master_clock'], records[0]['arm_clock'])
    require(prefix['end_clock'] == records[0]['arm_clock'] and prefix['coverage_claimed'] is False, 'candidate_prefix_boundary')
    integer(prefix['steps'], 'candidate_prefix_steps', 1, counters['observed_steps'])
    integer(prefix['entry_hits'], 'candidate_prefix_entries', 0, min(prefix['steps'], counters['unarmed_entry_hits']))
    return exp


def validate_run(raw, observed_raw, speed):
    report, _, observed, address, writers = partition.parse_inputs(raw, raw, observed_raw)
    rows = partition.validate_guard_rows(observed, report, address, writers)
    exp, initial, capture, movie, settings = (report[k] for k in ('cpu_timing_experiment', 'initial_state', 'capture', 'movie', 'settings'))
    state = guard.digest(initial['serialized_machine_sha256'], 'initial_state_sha256')
    require(initial['source'] == 'movie_anchor' and initial['explicit_state_requested'] is False
            and initial['explicit_srm_requested'] is False and initial['scanline'] == 0, 'initial_state_origin')
    integer(initial['scanline'], 'initial_scanline', 0, 0)
    integer(initial['emulated_frame_index'], 'initial_frame')
    require(initial['pre_intervention_serialized_machine_sha256'] == state
            == exp['expected_pre_intervention_state_sha256'] == exp['pre_intervention_state_sha256']
            == exp['effective_state_sha256'], 'candidate_initial_state_identity')
    require(exp['requested'] is True and exp['requested_mode'] == 'candidate_window'
            and exp['model'] == LOCAL_MODEL and exp['phase'] == 'after_verified_movie_anchor'
            and exp['constant_movie_inputs_required'] is True, 'candidate_model')
    source = fields(report['source'], ('collector_revision', 'phase2a_base_sha'), 'source_revision_fields')
    require(source['collector_revision'] == 'candidate-window-counterfactual-experimental-uncommitted'
            and source['phase2a_base_sha'] == exp['source_base_sha']
            and type(source['phase2a_base_sha']) is str and len(source['phase2a_base_sha']) == 40
            and all(ch in '0123456789abcdef' for ch in source['phase2a_base_sha']), 'source_model_identity')
    for key, value in (('speed_multiplier', speed), ('requested_inside_divisor', speed),
        ('actual_speed_multiplier', 1), ('initial_bus_divisor', 1), ('outside_divisor', 1), ('initial_divisor_remainder', 0)):
        integer(exp[key], 'candidate_cpu_' + key, value, value)
    require(exp['cpu_memory_access_waits_scaled'] is (speed == 2), 'candidate_memory_timing')
    require(all(exp[k] is False for k in ('gdma_hdma_bus_access_timing_scaled', 'gdma_hdma_fixed_costs_scaled',
        'nominal_ppu_apu_scheduler_timing_scaled', 'cartridge_chip_timing_scaled')), 'candidate_peripheral_timing')
    require(settings['cpu_overclock_divisor'] == 1 and settings['core'] == 'fast'
            and settings['rendering'] == 'enabled' and report['rom']['chip'] == 'none', 'candidate_baseline_settings')
    integer(settings['cpu_overclock_divisor'], 'candidate_bus_divisor', 1, 1)
    require(settings['region'] in ('ntsc', 'pal'), 'nominal_region')
    hz, cycles, tag = (21477272, 262 * 1364, 0) if settings['region'] == 'ntsc' else (21281370, 312 * 1364, 1)
    require(settings['master_clock_hz'] == hz and settings['nominal_full_frame_master_cycles'] == cycles
            and movie['region_tag'] == tag and movie['rom_crc32'] == report['rom']['crc32'], 'nominal_timing_or_movie_identity')
    require(all(settings[k] is False for k in ('patch_requested', 'auto_patch_requested', 'auto_fastrom_requested', 'auto_fastrom_enabled')), 'candidate_patching')
    guard.digest(movie['normalized_ymv_sha256'], 'movie_sha256')
    for key, value in (('entries', 120), ('entries_consumed', 120), ('tail_frames', 0), ('lap_cell', 0), ('core_accuracy_tag', 0)):
        integer(movie[key], 'movie_' + key, value, value)
    require(movie['input_kind'] == 'per_frame' and movie['anchor_present'] is True
            and movie['input_complete'] is True and movie['tail_complete'] is True
            and movie['start_save_sidecar_sha256'] is None and movie['synchronization'] == 'sync_unverified', 'movie_bounds')
    for key, value in (('skip_frames_requested', 1), ('sample_frame_cap', 119), ('sampled_intervals', 119), ('run_frames_completed', 120)):
        integer(capture[key], 'capture_' + key, value, value)
    require(all(capture[k] is True for k in ('frame_cap_explicit', 'sample_frame_cap_reached', 'skip_completed'))
            and capture['stop_reason'] == 'movie_eof_and_tail', 'capture_bounds')
    require(capture['sample_first_emulated_frame'] == initial['emulated_frame_index'] + 1
            and capture['sample_last_emulated_frame'] == initial['emulated_frame_index'] + 119, 'capture_frame_origin')
    anchored.frame_accounting_valid(report)
    probe = report['work_probes']
    require(probe['effective_config']['result_bytes'] == 160, 'configured_projection_requires_160_bytes')
    seen, previous = set(), None
    for job in probe['jobs']:
        deadline = job['configured_next_vblank_deadline']
        first_after = next((f for f in report['frames']
            if f['interval_end_master_clock'] > job['start']['master_clock']), None)
        if deadline is None:
            require(first_after is None, 'missing_observed_deadline')
        else:
            require(first_after is not None and deadline['frame'] == first_after['emulated_frame_index'],
                    'deadline_not_next_vblank')
            require(first_after['interval_start_master_clock'] < deadline['scheduled_master_clock']
                    <= deadline['observed_master_clock'] == first_after['interval_end_master_clock'],
                    'deadline_observed_clock')
        sequence = job['sequence_at_start']
        require(sequence not in seen and (previous is None or sequence == previous), 'unsupported_noncontiguous_u16_protocol')
        seen.add(sequence)
        if job['end'] is not None:
            require(job['sequence_at_end'] == (sequence + 1) % 65536, 'unsupported_nonunit_u16_protocol')
            previous = job['sequence_at_end']
    controller = validate_controller(report, speed, observed['source_binding']['declared_time_envelope']['end_master_clock_inclusive'])
    return report, rows, observed, controller


def compare_reference(baseline, reference):
    require('candidate_timing_experiment' not in reference, 'reference_is_candidate_report')
    exp = reference['cpu_timing_experiment']
    require(exp['requested'] is True and exp['model'] == anchored.MODEL
            and exp['speed_multiplier'] == exp['actual_speed_multiplier'] == 1
            and reference['source']['collector_revision'] == anchored.COLLECTOR, 'reference_requires_anchored_global_1x')
    copies = [copy.deepcopy(r) for r in (baseline, reference)]
    copies[0].pop('candidate_timing_experiment')
    for key in ('requested_mode', 'requested_inside_divisor', 'outside_divisor', 'initial_bus_divisor', 'actual_speed_multiplier_scope'):
        copies[0]['cpu_timing_experiment'].pop(key)
    for report in copies:
        report['source'].pop('collector_revision')
        for key in ('model', 'applied_at', 'scope'):
            report['cpu_timing_experiment'].pop(key)
    require(same(*copies), 'reference_physical_or_shared_metadata_mismatch')
    return {'physical_and_shared_metadata_equal': True, 'reference_mode': 'anchored_global_1x',
        'ignored_fields': ['candidate_timing_experiment', 'source.collector_revision',
            'cpu_timing_experiment candidate-only mode/divisor/scope fields', 'cpu_timing_experiment.model/applied_at/scope'],
        'interpretation': 'All remaining fields, including complete frames, work probes, state, movie and settings, compare exactly.'}


def evaluate(a1, b2, a1_repeat, guard_a1, guard_b2, guard_a1_repeat, ordinary_reference=None):
    result = {'schema': 'yamabuki.candidate-clock-comparison', 'schema_version': 1,
        'status': 'rejected', 'failed_conditions': [], 'inputs': {}, 'causal_bottleneck': 'unknown',
        'sa1_potential': 'unknown', 'whole_game_equivalence': 'unknown',
        'analysis_kind': 'candidate_only_modeled_timing_response',
        'limitations': ['Only configured 160-byte WRAM hashes are compared; equal hashes do not establish whole-game equivalence.',
            'Guard writer meanings are caller supplied. Plain logs do not prove completeness or same-run provenance.',
            'Movie constancy and source labels are reported runtime checks, not independently authenticated from these JSON inputs.',
            'Controller records include skipped frames and explicit partials. Common outer jobs alone enter paired totals.',
            'No heuristic high/low threshold, CPU-cause verdict, or SA-1 performance prediction is used.']}
    try:
        raw_reports, raw_guards = (a1, b2, a1_repeat), (guard_a1, guard_b2, guard_a1_repeat)
        inputs = list(zip(LABELS, raw_reports)) + list(zip(('guard_' + k for k in LABELS), raw_guards))
        if ordinary_reference is not None:
            inputs.append(('ordinary_reference', ordinary_reference))
        for label, data in inputs:
            require(type(data) is bytes and 0 < len(data) <= LIMIT, 'input_size_limit')
            partition.canonical(guard.parse_json(data))
            result['inputs'][label] = {'sha256': guard.sha(data), 'size_bytes': len(data)}
        require(a1 == a1_repeat, 'baseline_raw_bytes_differ')
        runs = [validate_run(raw, obs, speed) for raw, obs, speed in zip(raw_reports, raw_guards, (1, 2, 1))]
        reports = [r[0] for r in runs]
        a, b, _ = reports
        for key in ('rom', 'initial_state', 'settings', 'source', 'movie', 'measurement_semantics'):
            require(all(same(a[key], r[key]) for r in reports), key + '_mismatch')
        for key in ('effective_config', 'recipe_sha256'):
            require(all(same(a['work_probes'][key], r['work_probes'][key]) for r in reports), 'work_probe_' + key + '_mismatch')
        for key in ('config', 'input_recipe_sha256'):
            require(all(same(runs[0][3][key], r[3][key]) for r in runs), 'candidate_' + key + '_mismatch')
        varying = ('speed_multiplier', 'requested_inside_divisor', 'cpu_memory_access_waits_scaled')
        require(all(same({k: v for k, v in a['cpu_timing_experiment'].items() if k not in varying},
            {k: v for k, v in r['cpu_timing_experiment'].items() if k not in varying}) for r in reports), 'candidate_shared_model_metadata_mismatch')
        for key in ('writers', 'guard_bus_address', 'watch_pc_observation_boundary', 'probe_pc_observation_boundary'):
            require(all(same(runs[0][2]['source_binding'][key], r[2]['source_binding'][key]) for r in runs), 'guard_' + key + '_mismatch')
        require(same(runs[0][1], runs[2][1]) and same(runs[0][2]['outside_job_events'], runs[2][2]['outside_job_events']), 'baseline_guard_observations_differ')
        complete = [[j for j in r['work_probes']['jobs'] if j['end'] is not None] for r in reports]
        common, by_a, by_b, alignment = anchored.align_jobs(complete[0], complete[1])
        require(common, 'no_common_complete_sequence')
        require(common == [j['sequence_at_start'] for j in complete[1] if j['sequence_at_start'] in by_a], 'common_sequence_order_mismatch')
        require(all(by_a[k]['result_sha256'] == by_b[k]['result_sha256'] for k in common), 'configured_projection_mismatch')
        pairs = [{'sequence_at_start': k, 'sequence_at_end': by_a[k]['sequence_at_end'],
            'result_sha256': by_a[k]['result_sha256'], **{label: {'job': job,
                'guard': runs[i][1][job['index']],
                'actual_busy_count': runs[i][1][job['index']]['actual_busy_count']}
                for i, (label, job) in enumerate((('A1', by_a[k]), ('B2', by_b[k])))}} for k in common]
        summary = {label: {'common_complete_jobs': len(common),
            'busy_jobs': sum(p[label]['actual_busy_count'] > 0 for p in pairs),
            'busy_events': sum(p[label]['actual_busy_count'] for p in pairs),
            'deadline_counts': {status: sum(p[label]['job']['completion_vs_configured_deadline'] == status for p in pairs)
                for status in (guard.HIT, guard.MISS, 'deadline_boundary_not_observed')},
            'measured_totals': {key: sum(p[label]['job']['measured_deltas'][key] for p in pairs) for key in partition.METRICS}}
            for label in ('A1', 'B2')}
        elapsed_change = summary['B2']['measured_totals']['elapsed_master_cycles'] - summary['A1']['measured_totals']['elapsed_master_cycles']
        busy_change = summary['B2']['busy_jobs'] - summary['A1']['busy_jobs']
        assessment = ('localized_acceleration_reduces_time_but_not_busy_job_count' if elapsed_change < 0 and busy_change == 0
            else 'localized_timing_response_with_busy_job_reduction' if busy_change < 0
            else 'localized_timing_response_with_busy_job_increase' if busy_change > 0
            else 'no_busy_job_count_change_in_common_projection_matched_jobs')
        reference = compare_reference(a, guard.parse_json(ordinary_reference)) if ordinary_reference is not None else 'not_requested'
        result.update(status='observed', baseline_raw_bytes_equal=True, projection_match=True,
            projection_config=a['work_probes']['effective_config'], alignment=alignment, pairs=pairs, summary=summary,
            assessment=assessment, common_elapsed_change_B2_minus_A1=elapsed_change,
            busy_to_clear_sequences=[p['sequence_at_start'] for p in pairs if p['A1']['actual_busy_count'] and not p['B2']['actual_busy_count']],
            clear_to_busy_sequences=[p['sequence_at_start'] for p in pairs if not p['A1']['actual_busy_count'] and p['B2']['actual_busy_count']],
            ordinary_reference=reference, controller_evidence={label: run[3] for label, run in zip(LABELS, runs)},
            partials={label: {'probe': partition.partials(r[0]['work_probes']), 'guard': r[2]['partials'],
                'unmatched_guard_jobs': [row for row in r[1] if not row['complete'] or row['sequence_at_start'] not in common],
                'outside_job_events': r[2]['outside_job_events'], 'unmatched_jobs': [j for j in r[0]['work_probes']['jobs']
                    if j['end'] is None or j['sequence_at_start'] not in common]} for label, r in zip(LABELS, runs)},
            busy_event_change_B2_minus_A1=summary['B2']['busy_events'] - summary['A1']['busy_events'],
            busy_job_change_B2_minus_A1=summary['B2']['busy_jobs'] - summary['A1']['busy_jobs'])
    except (guard.CheckError, anchored.CheckError) as exc:
        result['failed_conditions'].append(str(exc))
    except (KeyError, TypeError, ValueError, IndexError, AttributeError, RecursionError):
        result['failed_conditions'].append('malformed_report_or_guard')
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    names = ('a1', 'b2', 'a1-repeat', 'guard-a1', 'guard-b2', 'guard-a1-repeat')
    for name in names:
        parser.add_argument('--' + name, type=Path, required=True)
    parser.add_argument('--ordinary-reference', type=Path)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args(argv)
    paths = [getattr(args, name.replace('-', '_')) for name in names]
    if args.ordinary_reference is not None:
        paths.append(args.ordinary_reference)
    try:
        result = evaluate(*(guard.read_bounded(path, LIMIT) for path in paths))
        output = json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + '\n'
        if args.output:
            require(all(args.output.resolve() != p.resolve() for p in paths), 'output_overwrites_input')
            with args.output.open('x', encoding='utf-8') as stream:
                stream.write(output)
        else:
            sys.stdout.write(output)
        return 0 if result['status'] == 'observed' else 2
    except (OSError, guard.CheckError):
        print('candidate comparison: input/output unavailable; existing files are not overwritten', file=sys.stderr)
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
