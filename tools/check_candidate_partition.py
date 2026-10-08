#!/usr/bin/env python3
"""Bounded offline candidate partition of two work-probe reports.

Usage: check_candidate_partition.py --outer-report outer.json
    --inner-report candidate.json --guard-observations guard.json
    --sequence-offset 1 [--output partition.json]

The modulo-u16 offset is required; neither PCs nor an outer counter increment
are hardcoded. Guard observations must be successful check_guard_trace.py v1
output bound to the exact outer-report bytes. All three inputs are limited to
8 MiB, and each probe to 128 records. This is schedule pruning, not an offload
implementation, speedup prediction, or proof of trace provenance/completeness.
No emulator, ROM, state, subprocess, or network access is used.
SPDX-License-Identifier: GPL-3.0-only
"""
import argparse
import json
from pathlib import Path
import sys

import check_guard_trace as guard


LIMIT = 8 * 1024**2
JOB_LIMIT = 128
METRICS = ('elapsed_master_cycles', *guard.CYCLE_FIELDS)
IDENTITY_FIELDS = ('rom', 'initial_state', 'settings', 'capture', 'frames')
OPTIONAL_IDENTITY_FIELDS = ('source', 'movie', 'cpu_timing_experiment',
                            'measurement_semantics', 'summary')
CheckError = guard.CheckError
require, integer, fields = guard.require, guard.integer, guard.fields


def canonical(value):
    """Type-sensitive equality: Python's True == 1 must not hide a change."""
    try:
        return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)
    except (ValueError, TypeError, RecursionError) as exc:
        raise CheckError('invalid_json_value') from exc


def same(left, right):
    return canonical(left) == canonical(right)


def validate_frames(report):
    capture = report['capture']
    rows = report['frames']
    require(type(rows) is list and rows, 'physical_frames_missing')
    if 'sampled_intervals' in capture:
        require(integer(capture['sampled_intervals'], 'sampled_intervals') == len(rows),
                'physical_frame_count_mismatch')
    previous = capture['sample_start_master_clock']
    previous_frame = None
    for index, row in enumerate(rows):
        fields(row, ('sample_index', 'emulated_frame_index', 'interval_start_master_clock',
            'interval_end_master_clock', 'initial_partial', 'measured', 'accounting_matches',
            'accounting_errors', 'accounting_residual_master_cycles'), 'physical_frame_fields')
        integer(row['sample_index'], 'physical_frame_index', index, index)
        frame = integer(row['emulated_frame_index'], 'physical_emulated_frame')
        require(previous_frame is None or frame == previous_frame + 1, 'physical_frame_order')
        previous_frame = frame
        start = integer(row['interval_start_master_clock'], 'physical_frame_clock')
        end = integer(row['interval_end_master_clock'], 'physical_frame_clock')
        require(start == previous and start < end, 'physical_frame_clock_order')
        previous = end
        require(type(row['initial_partial']) is bool, 'physical_frame_partial')
        measured = fields(row['measured'], METRICS, 'physical_frame_measured_fields')
        for key in METRICS:
            integer(measured[key], 'physical_frame_measured_integer')
        require(measured['elapsed_master_cycles'] == end - start
                == sum(measured[k] for k in guard.CYCLE_FIELDS), 'physical_frame_accounting')
        for key in ('halted_master_cycles', 'stopped_master_cycles'):
            if key in measured:
                integer(measured[key], 'physical_frame_measured_integer', 0,
                        measured['cpu_master_cycles'])
        if 'halted_master_cycles' in measured and 'stopped_master_cycles' in measured:
            require(measured['stopped_master_cycles'] <= measured['halted_master_cycles'],
                    'physical_frame_stopped_order')
        require(row['accounting_matches'] is True, 'physical_frame_accounting_not_matched')
        integer(row['accounting_errors'], 'physical_frame_accounting_errors', 0, 0)
        integer(row['accounting_residual_master_cycles'], 'physical_frame_residual', 0, 0)
        if 'input_poll_reads' in row:
            integer(row['input_poll_reads'], 'physical_frame_input_poll_reads')
        if 'input_poll_observed' in row:
            require(type(row['input_poll_observed']) is bool, 'physical_frame_input_poll_observed')
    require(previous == capture['sample_end_master_clock'], 'physical_frame_capture_end')


def parse_inputs(outer_bytes, inner_bytes, guard_bytes):
    outer, inner, observed = (guard.parse_json(data) for data in
                              (outer_bytes, inner_bytes, guard_bytes))
    canonical(observed)  # Reject overflowed float literals even in copied partial metadata.
    for report in (outer, inner):
        fields(report, (*IDENTITY_FIELDS, 'work_probes'), 'report_identity_fields')
    for key in IDENTITY_FIELDS:
        require(same(outer[key], inner[key]), key + '_mismatch')
    for key in OPTIONAL_IDENTITY_FIELDS:
        require((key in outer) == (key in inner), key + '_presence_mismatch')
        if key in outer:
            require(same(outer[key], inner[key]), key + '_mismatch')
    fields(outer['initial_state'], ('serialized_machine_sha256',), 'initial_state_identity_missing')
    guard.digest(outer['initial_state']['serialized_machine_sha256'], 'initial_state_sha256')
    fields(outer['capture'], ('sample_start_master_clock', 'sample_end_master_clock'), 'capture_fields')
    fields(observed, ('schema', 'schema_version', 'status', 'failed_conditions', 'inputs',
        'source_binding', 'jobs', 'partials', 'outside_job_events'), 'guard_output_fields')
    require(observed['schema'] == 'yamabuki.guard-trace-observations', 'guard_schema')
    integer(observed['schema_version'], 'guard_schema_version', 1, 1)
    require(observed['status'] == 'observed' and observed['failed_conditions'] == [],
            'guard_output_not_successful')
    fields(observed['inputs'], ('report',), 'guard_input_fields')
    report_input = fields(observed['inputs']['report'], ('sha256', 'size_bytes'), 'guard_report_input')
    require(guard.digest(report_input['sha256'], 'guard_report_sha256') == guard.sha(outer_bytes),
            'guard_outer_report_fingerprint_mismatch')
    require(integer(report_input['size_bytes'], 'guard_report_size', 1, LIMIT) == len(outer_bytes),
            'guard_outer_report_size_mismatch')
    binding = fields(observed['source_binding'], ('loaded_rom_sha256', 'expected_work_probe_config',
        'report_probe_recipe_sha256', 'report_rom_and_config_match', 'declared_time_envelope',
        'watch_pc_observation_boundary', 'probe_pc_observation_boundary', 'guard_bus_address', 'writers'),
        'guard_binding_fields')
    require(binding['watch_pc_observation_boundary'] == 'advanced_pc_at_write_hook'
            and binding['probe_pc_observation_boundary'] == guard.PROBE_BOUNDARY,
            'guard_observation_boundary_mismatch')
    fields(outer['rom'], ('sha256',), 'outer_rom_fields')
    rom = guard.digest(outer['rom']['sha256'], 'outer_rom_sha256')
    require(binding['loaded_rom_sha256'] == rom and binding['report_rom_and_config_match'] is True,
            'guard_rom_binding_mismatch')
    for report in (outer, inner):
        fields(report['work_probes'], ('effective_config', 'recipe_sha256'), 'probe_binding_fields')
    require(same(binding['expected_work_probe_config'], outer['work_probes']['effective_config']),
            'guard_probe_config_mismatch')
    require(binding['report_probe_recipe_sha256'] == outer['work_probes']['recipe_sha256'],
            'guard_probe_recipe_mismatch')
    envelope = fields(binding['declared_time_envelope'], ('start_master_clock',
        'sample_end_master_clock', 'max_post_capture_master_cycles', 'end_master_clock_inclusive',
        'actual_execution_end_master_clock'), 'guard_time_envelope_fields')
    for key in ('start_master_clock', 'sample_end_master_clock', 'max_post_capture_master_cycles',
                'end_master_clock_inclusive'):
        integer(envelope[key], 'guard_time_envelope_integer')
    require(envelope['start_master_clock'] == outer['initial_state'].get('master_clock')
            and envelope['sample_end_master_clock'] == outer['capture'].get('sample_end_master_clock')
            and envelope['end_master_clock_inclusive'] == envelope['sample_end_master_clock']
                + envelope['max_post_capture_master_cycles']
            and envelope['actual_execution_end_master_clock'] is None, 'guard_time_envelope_mismatch')
    # Reuse strict bounded probe/snapshot/count validation. This does not assume
    # a counter increment or validate caller-supplied PC/game semantics.
    reports = []
    for data, report in ((outer_bytes, outer), (inner_bytes, inner)):
        reports.append(guard.parse_report(data, {'loaded_rom_sha256': rom,
            'expected_work_probe_config': report['work_probes']['effective_config'],
            'max_post_capture_master_cycles': envelope['max_post_capture_master_cycles']}))
    outer, inner = reports
    _, address, writers = guard.parse_recipe(canonical({'schema_version': 1,
        'loaded_rom_sha256': rom, 'expected_work_probe_config': binding['expected_work_probe_config'],
        'guard_bus_address': binding['guard_bus_address'],
        'pc_observation_boundary': binding['watch_pc_observation_boundary'],
        'max_post_capture_master_cycles': envelope['max_post_capture_master_cycles'],
        'writers': binding['writers']}).encode())
    a, b = (r['work_probes']['effective_config'] for r in reports)
    require(a['result_wram_offset'] + a['sequence_u16_offset']
            == b['result_wram_offset'] + b['sequence_u16_offset'], 'sequence_storage_mismatch')
    validate_frames(outer)
    return outer, inner, observed, address, writers


def validate_guard_rows(observed, outer, address, writers):
    jobs = outer['work_probes']['jobs']
    rows = observed['jobs']
    require(type(rows) is list and len(rows) == len(jobs) <= JOB_LIMIT, 'guard_job_count_mismatch')
    total_events = 0
    lines = set()
    envelope = observed['source_binding']['declared_time_envelope']

    def validate_event(event, unique=True):
        fields(event, ('line', 'pc', 'bus_address', 'value', 'master_clock', 'kind', 'label'),
               'guard_event_identity_fields')
        line = integer(event['line'], 'guard_event_line', 1)
        if unique:
            require(line not in lines, 'guard_duplicate_event_line')
            lines.add(line)
        pc = guard.hex_value(event['pc'], 6, 'guard_event_pc')
        bus = guard.hex_value(event['bus_address'], 6, 'guard_event_address')
        value = guard.hex_value(event['value'], 2, 'guard_event_value')
        writer = writers.get((pc, value))
        require(bus == address and writer is not None
                and event['kind'] == writer['kind'] and event['label'] == writer['label'],
                'guard_event_writer_mismatch')
        integer(event['master_clock'], 'guard_event_clock', envelope['start_master_clock'],
                envelope['end_master_clock_inclusive'])

    for job, row in zip(jobs, rows):
        fields(row, ('index', 'sequence_at_start', 'sequence_at_end', 'complete', 'start_master_clock',
            'end_master_clock', 'actual_busy_count', 'actual_busy_master_clocks',
            'actual_busy_relative_master_clocks', 'guard_events', 'guard_event_counts'), 'guard_job_fields')
        integer(row['index'], 'guard_job_index', job['index'], job['index'])
        integer(row['sequence_at_start'], 'guard_job_sequence_start', 0, 65535)
        if row['sequence_at_end'] is not None:
            integer(row['sequence_at_end'], 'guard_job_sequence_end', 0, 65535)
        start = job['start']['master_clock']
        end = None if job['end'] is None else job['end']['master_clock']
        require(row['complete'] is (end is not None), 'guard_job_complete_mismatch')
        integer(row['start_master_clock'], 'guard_job_clock')
        if end is not None:
            integer(row['end_master_clock'], 'guard_job_clock')
        require(row['start_master_clock'] == start and row['end_master_clock'] == end
                and row['sequence_at_start'] == job['sequence_at_start']
                and row['sequence_at_end'] == job['sequence_at_end'], 'guard_job_identity_mismatch')
        busy, events = row['actual_busy_master_clocks'], row['guard_events']
        require(type(busy) is list and type(events) is list, 'guard_job_event_lists')
        total_events += len(events)
        require(total_events < guard.EVENT_LIMIT, 'guard_event_limit')
        require(integer(row['actual_busy_count'], 'guard_busy_count', 0, guard.EVENT_LIMIT)
                == len(busy), 'guard_busy_count_mismatch')
        previous = start
        for clock in busy:
            integer(clock, 'guard_busy_clock')
            require(previous <= clock and start <= clock and (end is None or clock < end),
                    'guard_busy_clock_outside_or_unsorted')
            previous = clock
        require(same(row['actual_busy_relative_master_clocks'], [clock - start for clock in busy]),
                'guard_busy_relative_mismatch')
        event_busy = []
        event_counts = {kind: 0 for kind in guard.KINDS}
        previous = start
        for event in events:
            validate_event(event)
            fields(event, ('kind', 'master_clock', 'relative_master_clock'), 'guard_event_fields')
            require(type(event['kind']) is str and event['kind'] in guard.KINDS, 'guard_event_kind')
            clock = integer(event['master_clock'], 'guard_event_clock')
            relative = integer(event['relative_master_clock'], 'guard_event_relative')
            require(previous <= clock and (end is None or clock < end) and relative == clock - start,
                    'guard_event_clock_mismatch')
            previous = clock
            event_counts[event['kind']] += 1
            if event['kind'] == 'busy_reject':
                event_busy.append(clock)
        require(same(event_busy, busy) and same(event_counts, row['guard_event_counts']),
                'guard_busy_events_mismatch')
    partials = fields(observed['partials'], ('epoch_initial_partial_reported',
        'initial_unassigned_events', 'final_incomplete_job_indices', 'final_unassigned_events'),
        'guard_partials_fields')
    require(partials['epoch_initial_partial_reported'] is outer['work_probes']['epoch_initial_partial']
            and same(partials['final_incomplete_job_indices'],
                     [j['index'] for j in jobs if j['end'] is None]), 'guard_partials_mismatch')
    for events in (partials['initial_unassigned_events'], partials['final_unassigned_events'],
                   observed['outside_job_events']):
        require(type(events) is list and len(events) < guard.EVENT_LIMIT, 'guard_outside_events')
    require(total_events + len(observed['outside_job_events']) < guard.EVENT_LIMIT, 'guard_event_limit')
    for event in observed['outside_job_events']:
        validate_event(event)
        clock = event['master_clock']
        require(not any(job['start']['master_clock'] <= clock and
                        (job['end'] is None or clock < job['end']['master_clock']) for job in jobs),
                'guard_outside_event_inside_job')
        expected_region = ('before_first_job' if clock < jobs[0]['start']['master_clock']
            else 'after_last_job_window' if jobs[-1]['end'] is not None
                and clock >= jobs[-1]['end']['master_clock'] else 'between_job_windows')
        require(event.get('region') == expected_region, 'guard_outside_region_mismatch')
    require(same(partials['initial_unassigned_events'],
                 [e for e in observed['outside_job_events'] if e['region'] == 'before_first_job'])
            and same(partials['final_unassigned_events'],
                     [e for e in observed['outside_job_events'] if e['region'] == 'after_last_job_window']),
            'guard_partial_events_mismatch')
    return rows


def job_window(job):
    return {'index': job['index'], 'sequence_at_start': job['sequence_at_start'],
        'sequence_at_end': job['sequence_at_end'], 'start_master_clock': job['start']['master_clock'],
        'end_master_clock': None if job['end'] is None else job['end']['master_clock'],
        'complete': job['end'] is not None}


def partials(probe):
    return {'epoch_initial_partial_reported': probe['epoch_initial_partial'],
        'initial_partial_job_count': None if probe['epoch_initial_partial'] else 0,
        'record_count': probe['record_count'], 'completed_jobs': probe['completed_jobs'],
        'incomplete_jobs': probe['incomplete_jobs'],
        'final_incomplete_jobs': [job_window(j) for j in probe['jobs'] if j['end'] is None],
        'final_partial_duration_master_cycles': None}


def partition(outer, inner, guard_rows, offset):
    outer_jobs, inner_jobs = (r['work_probes']['jobs'] for r in (outer, inner))
    complete = [job for job in outer_jobs if job['end'] is not None]
    paired, used = [], set()
    for job in complete:
        start, end = job['start']['master_clock'], job['end']['master_clock']
        matches = []
        for candidate in inner_jobs:
            a = candidate['start']['master_clock']
            b = None if candidate['end'] is None else candidate['end']['master_clock']
            if a < end and (b is None or b > start):
                require(b is not None and start <= a < b <= end, 'candidate_crosses_outer_boundary')
                matches.append(candidate)
        require(len(matches) == 1, 'missing_or_multiple_candidate_jobs')
        candidate = matches[0]
        require(candidate['index'] not in used, 'candidate_paired_multiple_times')
        used.add(candidate['index'])
        expected = (job['sequence_at_start'] + offset) % 65536
        require(candidate['sequence_at_start'] == candidate['sequence_at_end'] == expected,
                'candidate_sequence_offset_mismatch')
        for key in guard.SNAPSHOT_FIELDS:
            require(job['start'][key] <= candidate['start'][key]
                    <= candidate['end'][key] <= job['end'][key], 'candidate_snapshot_not_contained')
        busy = guard_rows[job['index']]['actual_busy_master_clocks']
        before = [clock for clock in busy if clock < candidate['start']['master_clock']]
        outer_deltas = {key: job['measured_deltas'][key] for key in METRICS}
        inner_deltas = {key: candidate['measured_deltas'][key] for key in METRICS}
        paired.append({'outer': {**job_window(job), 'measured_deltas': outer_deltas},
            'inner': {**job_window(candidate), 'measured_deltas': inner_deltas},
            'candidate_elapsed_share_of_outer': inner_deltas['elapsed_master_cycles']
                / outer_deltas['elapsed_master_cycles'],
            'actual_busy_reject_master_clocks': list(busy),
            'busy_rejects_strictly_before_candidate_start': len(before),
            'busy_reject_master_clocks_strictly_before_candidate_start': before,
            'first_busy_reject_precedes_candidate': busy[0] < candidate['start']['master_clock']
                if busy else None})
    # An unpaired observed candidate is allowed only in an explicitly partial
    # outer region. Never silently drop a middle job or count a partial as paired.
    unpaired = []
    final = outer_jobs[-1] if outer_jobs[-1]['end'] is None else None
    for candidate in inner_jobs:
        if candidate['index'] in used:
            continue
        window = job_window(candidate)
        if (outer['work_probes']['epoch_initial_partial'] and window['end_master_clock'] is not None
                and window['end_master_clock'] <= outer_jobs[0]['start']['master_clock']):
            reason = 'inside_unobserved_initial_outer_partial'
        elif final is not None and window['start_master_clock'] >= final['start']['master_clock']:
            expected = (final['sequence_at_start'] + offset) % 65536
            require(candidate['sequence_at_start'] == expected and
                    (candidate['sequence_at_end'] is None or candidate['sequence_at_end'] == expected),
                    'partial_candidate_sequence_offset_mismatch')
            reason = 'inside_final_incomplete_outer_job'
        else:
            raise CheckError('unmatched_candidate_outside_partial_regions')
        unpaired.append({**window, 'reason': reason})
    require(sum(r['reason'] == 'inside_final_incomplete_outer_job' for r in unpaired) <= 1,
            'multiple_candidates_in_final_outer_partial')
    totals = {name: {key: sum(row[name]['measured_deltas'][key] for row in paired) for key in METRICS}
              for name in ('outer', 'inner')}
    summary = {'paired_complete_jobs': len(paired), 'measured_totals': totals,
        'candidate_elapsed_share_of_outer': totals['inner']['elapsed_master_cycles']
            / totals['outer']['elapsed_master_cycles'],
        'actual_busy_rejects_in_paired_jobs': sum(len(r['actual_busy_reject_master_clocks']) for r in paired),
        'busy_rejects_strictly_before_candidate_start': sum(r['busy_rejects_strictly_before_candidate_start']
                                                         for r in paired),
        'jobs_where_first_busy_reject_precedes_candidate': sum(r['first_busy_reject_precedes_candidate'] is True
                                                             for r in paired),
        'paired_jobs_without_busy_reject': sum(r['first_busy_reject_precedes_candidate'] is None for r in paired),
        'unpaired_inner_complete_jobs': sum(r['complete'] for r in unpaired),
        'unpaired_inner_incomplete_jobs': sum(not r['complete'] for r in unpaired)}
    return paired, unpaired, summary


def evaluate(outer_bytes, inner_bytes, guard_bytes, sequence_offset):
    """Pure bytes-to-observations entry point; rejects without partial results."""
    result = {'schema': 'yamabuki.candidate-partition-observations', 'schema_version': 1,
        'status': 'rejected', 'failed_conditions': [], 'inputs': {},
        'causal_bottleneck': 'unknown', 'sa1_potential': 'unknown',
        'analysis_kind': 'schedule_pruning_not_offload_implementation',
        'trace_completeness': 'unknown', 'trace_report_same_run': 'not_proven_from_plain_logs',
        'predicted_speedup': None,
        'unmeasured': ['candidate_offload_cost', 'memory_access_cost', 'MMIO_transfer_cost',
                       'data_transfer_cost', 'synchronization_cost'],
        'interpretation': 'For each observed activation, holding its start time, preceding execution '
                          'schedule, work and call order fixed, speeding this candidate alone cannot '
                          'undo a busy rejection that already occurred before its start.',
        'limitations': [
            'Strictly before means reject_clock < candidate_start; equality is not a preceding rejection.',
            'Equal supplied identities and physical frames support alignment, not authenticated same-run provenance.',
            'Guard labels and probe meanings remain recipe supplied. Missing whole watch lines may be undetectable.',
            'No rejection prevention, predicted speedup, CPU bottleneck, or SA-1 suitability follows from these counts.',
            'This is per-observed-activation schedule pruning, not a lower bound on skips in an optimized rerun; '
            'earlier changes may alter later activation start times, NMI acceptance and scheduling.',
            'Intervals use the configured entry/end-PC observations exactly; end denotes arrival before execution.',
            'CPU master cycles are inclusive accounting within each interval; nested interrupts may contribute. '
            'They are not exclusive routine CPU cycles.',
            'Offload execution, memory/MMIO access, transfer and synchronization costs are unmeasured.',
            'Initial partial job count and final partial duration may be unknown; only complete pairs enter totals.'
        ]}
    try:
        integer(sequence_offset, 'sequence_offset_u16', 0, 65535)
        for name, data in (('outer_report', outer_bytes), ('inner_report', inner_bytes),
                           ('guard_observations', guard_bytes)):
            require(type(data) is bytes and 0 < len(data) <= LIMIT, name + '_size_limit')
            result['inputs'][name] = {'sha256': guard.sha(data), 'size_bytes': len(data)}
        outer, inner, observed, address, writers = parse_inputs(outer_bytes, inner_bytes, guard_bytes)
        guard_rows = validate_guard_rows(observed, outer, address, writers)
        pairs, unpaired, summary = partition(outer, inner, guard_rows, sequence_offset)
        result.update({'status': 'observed', 'sequence_offset_u16': sequence_offset,
            'sequence_relation': 'inner.start == inner.end == (outer.start + offset) modulo 65536',
            'source_binding': {'loaded_rom_sha256': outer['rom']['sha256'],
                'outer_probe_config': outer['work_probes']['effective_config'],
                'inner_probe_config': inner['work_probes']['effective_config'],
                'probe_pc_observation_boundary': guard.PROBE_BOUNDARY,
                'identity_and_physical_frames_equal': True},
            'pairs': pairs, 'summary': summary,
            'partials': {'outer': partials(outer['work_probes']), 'inner': partials(inner['work_probes']),
                'unpaired_inner_jobs': unpaired, 'guard': observed['partials'],
                'guard_incomplete_outer_jobs': [
                    {'index': row['index'], 'start_master_clock': row['start_master_clock'],
                     'end_master_clock': None, 'actual_busy_count': row['actual_busy_count'],
                     'actual_busy_master_clocks': row['actual_busy_master_clocks']}
                    for row in guard_rows if not row['complete']],
                'guard_outside_job_event_count': len(observed['outside_job_events'])}})
    except CheckError as exc:
        result['failed_conditions'].append(str(exc))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--outer-report', type=Path, required=True)
    parser.add_argument('--inner-report', type=Path, required=True)
    parser.add_argument('--guard-observations', type=Path, required=True)
    parser.add_argument('--sequence-offset', type=int, required=True)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    paths = (args.outer_report, args.inner_report, args.guard_observations)
    try:
        result = evaluate(*(guard.read_bounded(path, LIMIT) for path in paths), args.sequence_offset)
    except (OSError, CheckError) as exc:
        result = {'schema': 'yamabuki.candidate-partition-observations', 'schema_version': 1,
            'status': 'rejected', 'failed_conditions': [str(exc) if isinstance(exc, CheckError)
                                                       else 'input_read_failure'],
            'causal_bottleneck': 'unknown', 'sa1_potential': 'unknown'}
    output = json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + '\n'
    if args.output:
        try:
            require(all(args.output.resolve() != path.resolve() for path in paths), 'output_overwrites_input')
            with args.output.open('x', encoding='utf-8') as stream:
                stream.write(output)
        except (OSError, CheckError):
            print('candidate checker: output unavailable (existing files are not overwritten)', file=sys.stderr)
            return 2
    else:
        sys.stdout.write(output)
    return 0 if result['status'] == 'observed' else 2


if __name__ == '__main__':
    raise SystemExit(main())
