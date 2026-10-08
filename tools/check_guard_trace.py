#!/usr/bin/env python3
"""Bounded offline observations from Yamabuki --watch stderr and work probes.

Usage: check_guard_trace.py --trace run.stderr --report report.json
                           --recipe guard-recipe.json [--output observations.json]

Recipe v1 has exactly: schema_version=1, loaded_rom_sha256,
expected_work_probe_config (the full numeric effective_config from the report,
including sequence_u16_offset), guard_bus_address (six hex digits),
pc_observation_boundary="advanced_pc_at_write_hook", max_post_capture_master_cycles
(a declared envelope, at most one nominal report frame), and writers. Each writer contains
kind, label, pc (six hex digits), value (two hex digits). The four required kinds
are accepted, busy_reject, clear, intentional_sync; multiple writers may share a
kind. Labels and kinds are caller-supplied interpretations, never game validation.

No ROM, emulator, subprocess, network, or game-name-specific logic is used.
Plain logs do not establish trace completeness or same-run provenance. A valid
result describes observed writes, not CPU causality or SA-1 suitability.
SPDX-License-Identifier: GPL-3.0-only
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys


TRACE_LIMIT = 64 * 1024**2
REPORT_LIMIT = 8 * 1024**2
RECIPE_LIMIT = 16 * 1024
EVENT_LIMIT = 4096
JOB_LIMIT = 128
KINDS = ('accepted', 'busy_reject', 'clear', 'intentional_sync')
SNAPSHOT_FIELDS = ('frame', 'master_clock', 'cpu_master_cycles',
                   'gdma_master_cycles', 'hdma_master_cycles')
CYCLE_FIELDS = SNAPSHOT_FIELDS[2:]
HIT = 'completed_at_or_before_configured_deadline'
MISS = 'completed_after_configured_deadline'
PROBE_BOUNDARY = 'before instruction execution; end PC denotes arrival, not execution of that instruction'
WATCH = re.compile(rb'\[ww\] pc=([0-9a-fA-F]{2}):([0-9a-fA-F]{4}) '
                   rb'([0-9a-fA-F]{6}) <= ([0-9a-fA-F]{2}) clk=([0-9]+)\r?\n')


class CheckError(Exception):
    """Fixed error labels only; do not expose private lines or input paths."""


def require(condition, label):
    if not condition:
        raise CheckError(label)


def integer(value, label, low=0, high=2**64 - 1):
    require(type(value) is int and low <= value <= high, label)
    return value


def fields(value, required, label, exact=False):
    require(type(value) is dict and set(required) <= value.keys(), label)
    if exact:
        require(set(value) == set(required), label)
    return value


def digest(value, label):
    require(type(value) is str and re.fullmatch('[0-9a-f]{64}', value), label)
    return value


def sha(data):
    return hashlib.sha256(data).hexdigest()


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, 'duplicate_json_key')
        result[key] = value
    return result


def parse_json(data):
    def reject_constant(_):
        raise CheckError('nonfinite_json')
    try:
        return json.loads(data, object_pairs_hook=unique_object,
                          parse_constant=reject_constant)
    except (ValueError, UnicodeError, RecursionError) as exc:
        raise CheckError('invalid_json') from exc


def hex_value(value, digits, label):
    require(type(value) is str and re.fullmatch('[0-9a-fA-F]{%d}' % digits, value), label)
    return int(value, 16)


def probe_config(value):
    keys = ('schema_version', 'start_pc', 'end_pc', 'result_wram_offset',
            'result_bytes', 'max_jobs', 'loaded_rom_sha256', 'sequence_u16_offset')
    fields(value, keys, 'probe_config_fields', exact=True)
    integer(value['schema_version'], 'probe_config_version', 1, 1)
    for key in ('start_pc', 'end_pc'):
        integer(value[key], 'probe_config_pc', 0, 0xffffff)
    require(value['start_pc'] != value['end_pc'], 'probe_config_ambiguous_pc')
    offset = integer(value['result_wram_offset'], 'probe_config_result_offset', 0, 0x1ffff)
    size = integer(value['result_bytes'], 'probe_config_result_size', 2, 256)
    require(offset + size <= 0x20000, 'probe_config_result_range')
    integer(value['max_jobs'], 'probe_config_max_jobs', 1, JOB_LIMIT)
    integer(value['sequence_u16_offset'], 'probe_config_sequence_offset', 0, size - 2)
    digest(value['loaded_rom_sha256'], 'probe_config_rom_sha256')
    return value


def parse_recipe(data):
    require(0 < len(data) <= RECIPE_LIMIT, 'recipe_size_limit')
    recipe = fields(parse_json(data), ('schema_version', 'loaded_rom_sha256',
        'expected_work_probe_config', 'guard_bus_address', 'pc_observation_boundary',
        'max_post_capture_master_cycles', 'writers'), 'recipe_fields', exact=True)
    integer(recipe['schema_version'], 'recipe_version', 1, 1)
    rom = digest(recipe['loaded_rom_sha256'], 'recipe_rom_sha256')
    config = probe_config(recipe['expected_work_probe_config'])
    require(config['loaded_rom_sha256'] == rom, 'recipe_rom_binding_mismatch')
    address = hex_value(recipe['guard_bus_address'], 6, 'recipe_guard_address')
    require(recipe['pc_observation_boundary'] == 'advanced_pc_at_write_hook', 'recipe_pc_boundary')
    integer(recipe['max_post_capture_master_cycles'], 'recipe_post_capture_limit', 0, 1000000)
    writers = recipe['writers']
    require(type(writers) is list and 4 <= len(writers) <= 32, 'recipe_writers')
    lookup, labels, kinds = {}, set(), set()
    for writer in writers:
        fields(writer, ('kind', 'label', 'pc', 'value'), 'recipe_writer_fields', exact=True)
        kind, label = writer['kind'], writer['label']
        require(type(kind) is str and kind in KINDS, 'recipe_writer_kind')
        require(type(label) is str and 1 <= len(label) <= 96 and label.isprintable()
                and label.strip() == label, 'recipe_writer_label')
        require(label not in labels, 'recipe_duplicate_label')
        pc = hex_value(writer['pc'], 6, 'recipe_writer_pc')
        value = hex_value(writer['value'], 2, 'recipe_writer_value')
        require((pc, value) not in lookup, 'recipe_ambiguous_writer')
        lookup[pc, value] = {'kind': kind, 'label': label}
        labels.add(label)
        kinds.add(kind)
    require(kinds == set(KINDS), 'recipe_missing_writer_kind')
    return recipe, address, lookup


def parse_trace(data, address, lookup):
    require(0 < len(data) <= TRACE_LIMIT, 'trace_size_limit')
    events, watch_count, ignored_lines, first_clock, last_clock = [], 0, 0, None, None
    # Splitting on LF preserves CRLF and detects a missing final watch newline.
    # Inspect embedded prefixes too: merged stdout/stderr must never be ignored.
    lines = data.split(b'\n')
    for line_number, content in enumerate(lines, 1):
        line = content + b'\n' if line_number < len(lines) else content
        if not line:
            continue
        if b'[ww' not in line and not line.lstrip().startswith(b'[w'):
            ignored_lines += 1
            continue
        match = WATCH.fullmatch(line)
        require(match is not None, 'malformed_or_truncated_watch_line')
        watch_count += 1
        require(watch_count < EVENT_LIMIT, 'watch_event_cap_reached')
        bank, offset, bus, value, clock_text = match.groups()
        require(len(clock_text) <= 20, 'watch_clock_range')
        clock = integer(int(clock_text), 'watch_clock_range')
        require(last_clock is None or clock >= last_clock, 'nonmonotonic_watch_clock')
        if first_clock is None:
            first_clock = clock
        last_clock = clock
        pc, bus, value = int(bank + offset, 16), int(bus, 16), int(value, 16)
        # Validate every watch line first. Adjacent sequence/high-byte writes
        # (including at the same PC) are outside this recipe's guard address.
        if bus != address:
            continue
        writer = lookup.get((pc, value))
        require(writer is not None, 'unknown_guard_writer_or_value')
        events.append({'line': line_number, 'pc': f'{pc:06x}',
            'bus_address': f'{bus:06x}', 'value': f'{value:02x}',
            'master_clock': clock, **writer})
    require(events, 'no_guard_events_for_configured_address')
    require(any(e['kind'] in ('accepted', 'clear') for e in events), 'no_accepted_or_clear_guard_event')
    return events, {'watch_events': watch_count, 'other_address_watch_events': watch_count - len(events),
                    'ignored_nonwatch_lines': ignored_lines,
                    'first_watch_master_clock': first_clock, 'last_watch_master_clock': last_clock}


def snapshot(value):
    fields(value, SNAPSHOT_FIELDS, 'job_snapshot_fields', exact=True)
    for key in SNAPSHOT_FIELDS:
        integer(value[key], 'job_snapshot_integer')
    return value


def parse_report(data, recipe):
    require(0 < len(data) <= REPORT_LIMIT, 'report_size_limit')
    report = fields(parse_json(data), ('schema', 'schema_version', 'rom', 'capture',
        'initial_state', 'settings', 'work_probes'), 'report_fields')
    require(report['schema'] == 'yamabuki.bottleneck-evidence', 'report_schema')
    integer(report['schema_version'], 'report_schema_version', 1, 1)
    rom = fields(report['rom'], ('sha256',), 'report_rom_fields')
    require(digest(rom['sha256'], 'report_rom_sha256') == recipe['loaded_rom_sha256'], 'rom_binding_mismatch')
    initial = fields(report['initial_state'], ('master_clock',), 'report_initial_state')
    initial_clock = integer(initial['master_clock'], 'report_initial_clock')
    capture = fields(report['capture'], ('sample_start_master_clock', 'sample_end_master_clock'), 'report_capture')
    epoch = integer(capture['sample_start_master_clock'], 'report_capture_clock')
    limit = integer(capture['sample_end_master_clock'], 'report_capture_clock')
    require(initial_clock <= epoch < limit, 'report_capture_clock_order')
    settings = fields(report['settings'], ('nominal_full_frame_master_cycles',), 'report_settings')
    nominal = integer(settings['nominal_full_frame_master_cycles'], 'report_nominal_frame_cycles', 1, 1000000)
    tail = recipe['max_post_capture_master_cycles']
    require(tail <= nominal, 'post_capture_envelope_exceeds_nominal_frame')
    envelope_end = integer(limit + tail, 'report_time_envelope_overflow')
    probe = fields(report['work_probes'], ('schema_version', 'effective_config', 'recipe_sha256',
        'rom_identity_matches', 'pc_observation_boundary', 'failure', 'epoch_enabled',
        'epoch_initial_partial', 'active_record_index', 'record_count', 'completed_jobs',
        'incomplete_jobs', 'jobs_without_observed_deadline', 'complete_job_and_deadline_observations',
        'evidence_status', 'jobs'), 'report_probe_fields')
    integer(probe['schema_version'], 'report_probe_version', 1, 1)
    config = probe_config(probe['effective_config'])
    require(config == recipe['expected_work_probe_config'], 'probe_binding_mismatch')
    digest(probe['recipe_sha256'], 'report_probe_recipe_sha256')
    require(probe['rom_identity_matches'] is True, 'report_rom_identity_not_matched')
    require(probe['pc_observation_boundary'] == PROBE_BOUNDARY, 'report_probe_pc_boundary')
    require(probe['failure'] is None and probe['epoch_enabled'] is True, 'report_probe_failure_or_disabled')
    require(type(probe['epoch_initial_partial']) is bool, 'report_epoch_initial_partial')
    jobs = probe['jobs']
    require(type(jobs) is list and 1 <= len(jobs) <= min(JOB_LIMIT, config['max_jobs']), 'report_job_count')
    integer(probe['record_count'], 'report_record_count', 1, JOB_LIMIT)
    require(probe['record_count'] == len(jobs), 'report_record_count_mismatch')
    completed, incomplete, missing_deadline, comparable = 0, 0, 0, 0
    previous = None
    for index, job in enumerate(jobs):
        fields(job, ('index', 'start', 'end', 'sequence_at_start', 'sequence_at_end',
            'configured_next_vblank_deadline', 'completion_vs_configured_deadline',
            'configured_deadline_margin_master_cycles', 'result_sha256', 'measured_deltas'), 'job_fields')
        integer(job['index'], 'job_index', index, index)
        integer(job['sequence_at_start'], 'job_sequence_start', 0, 65535)
        start, end = snapshot(job['start']), job['end']
        for point in (start, end):
            if point is None:
                continue
            snapshot(point)
            require(epoch <= point['master_clock'] <= envelope_end, 'job_outside_declared_envelope')
            require(point['master_clock'] - epoch == sum(point[k] for k in CYCLE_FIELDS), 'job_snapshot_accounting')
            if previous is not None:
                require(all(point[k] >= previous[k] for k in SNAPSHOT_FIELDS), 'nonmonotonic_job_snapshot')
            previous = point
        deadline = job['configured_next_vblank_deadline']
        if deadline is None:
            missing_deadline += 1
        else:
            fields(deadline, ('frame', 'scheduled_master_clock', 'observed_master_clock'), 'job_deadline_fields', exact=True)
            for key in deadline:
                integer(deadline[key], 'job_deadline_integer')
            require(deadline['scheduled_master_clock'] <= deadline['observed_master_clock'] <= envelope_end
                    and start['master_clock'] < deadline['observed_master_clock'], 'job_deadline_clock_order')
        if end is None:
            incomplete += 1
            require(index == len(jobs) - 1, 'nonfinal_incomplete_job')
            require(job['sequence_at_end'] is None and job['result_sha256'] is None
                    and job['measured_deltas'] is None, 'incomplete_job_result_fields')
            expected_state, margin = 'incomplete_job', None
        else:
            completed += 1
            require(start['master_clock'] < end['master_clock'], 'job_empty_or_reversed_interval')
            integer(job['sequence_at_end'], 'job_sequence_end', 0, 65535)
            digest(job['result_sha256'], 'job_result_sha256')
            measured = fields(job['measured_deltas'], (*CYCLE_FIELDS, 'elapsed_master_cycles',
                'accounting_residual_master_cycles', 'accounting_matches'), 'job_measured_fields', exact=True)
            duration = end['master_clock'] - start['master_clock']
            for key in CYCLE_FIELDS:
                require(integer(measured[key], 'job_measured_integer') == end[key] - start[key], 'job_measured_delta')
            require(integer(measured['elapsed_master_cycles'], 'job_elapsed') == duration
                    == sum(measured[k] for k in CYCLE_FIELDS), 'job_elapsed_accounting')
            integer(measured['accounting_residual_master_cycles'], 'job_accounting_residual', 0, 0)
            require(measured['accounting_matches'] is True, 'job_accounting_not_matched')
            margin = None if deadline is None else deadline['scheduled_master_clock'] - end['master_clock']
            expected_state = 'deadline_boundary_not_observed' if margin is None else (HIT if margin >= 0 else MISS)
            comparable += deadline is not None
        require(job['completion_vs_configured_deadline'] == expected_state, 'job_deadline_status_mismatch')
        if margin is not None:
            integer(job['configured_deadline_margin_master_cycles'], 'job_deadline_margin', -(2**64 - 1), 2**64 - 1)
        require(job['configured_deadline_margin_master_cycles'] == margin, 'job_deadline_margin_mismatch')
    counts = {'completed_jobs': completed, 'incomplete_jobs': incomplete,
              'jobs_without_observed_deadline': missing_deadline,
              'complete_job_and_deadline_observations': comparable}
    for key, value in counts.items():
        require(integer(probe[key], 'report_job_summary_integer', 0, JOB_LIMIT) == value, 'report_job_summary_mismatch')
    active = len(jobs) - 1 if incomplete else None
    if active is not None:
        integer(probe['active_record_index'], 'report_active_index', active, active)
    require(probe['active_record_index'] == active, 'report_active_index_mismatch')
    status = ('incomplete_jobs' if incomplete else 'deadline_boundaries_unobserved' if missing_deadline
              else 'complete_observations_semantics_unvalidated')
    require(probe['evidence_status'] == status, 'report_probe_status_mismatch')
    require(completed > 0, 'no_complete_probe_jobs')
    return report


def counts(events):
    return {kind: sum(e['kind'] == kind for e in events) for kind in KINDS}


def observe(events, report, recipe, trace_summary):
    probe, capture = report['work_probes'], report['capture']
    epoch, limit = capture['sample_start_master_clock'], capture['sample_end_master_clock']
    envelope_end = limit + recipe['max_post_capture_master_cycles']
    require(report['initial_state']['master_clock'] <= trace_summary['first_watch_master_clock']
            <= trace_summary['last_watch_master_clock'] <= envelope_end, 'watch_clock_outside_declared_envelope')
    events = [{**event, 'capture_region': 'pre_capture' if event['master_clock'] < epoch
               else 'post_capture' if event['master_clock'] >= limit else 'inside_sample_capture'}
              for event in events]
    rows, outside, disagreement = [], [], []
    assigned = set()
    for job in probe['jobs']:
        start = job['start']['master_clock']
        complete = job['end'] is not None
        end = job['end']['master_clock'] if complete else None
        inside = []
        for event in events:
            if start <= event['master_clock'] and (end is None or event['master_clock'] < end):
                assigned.add(event['line'])
                inside.append({**event, 'relative_master_clock': event['master_clock'] - start})
        busy = [e for e in inside if e['kind'] == 'busy_reject']
        state = job['completion_vs_configured_deadline']
        missed = state == MISS if state in (HIT, MISS) else None
        agrees = (missed == bool(busy)) if missed is not None else None
        row = {'index': job['index'], 'sequence_at_start': job['sequence_at_start'],
            'sequence_at_end': job['sequence_at_end'], 'complete': complete,
            'start_master_clock': start, 'end_master_clock': job['end']['master_clock'] if complete else None,
            'observed_window_end_master_clock': end,
            'interval_scope': 'complete_probe_[start,end)' if complete else 'incomplete_probe_start_through_supplied_trace',
            'last_supplied_watch_master_clock': trace_summary['last_watch_master_clock'],
            'configured_deadline': job['configured_next_vblank_deadline'],
            'configured_deadline_status': state, 'configured_deadline_missed': missed,
            'configured_deadline_margin_master_cycles': job['configured_deadline_margin_master_cycles'],
            'actual_busy_count': len(busy), 'actual_busy_master_clocks': [e['master_clock'] for e in busy],
            'actual_busy_relative_master_clocks': [e['relative_master_clock'] for e in busy],
            'guard_event_counts': counts(inside), 'guard_events': inside,
            'configured_deadline_agrees_with_busy_observation': agrees}
        rows.append(row)
        if agrees is False:
            disagreement.append({'index': row['index'], 'sequence_at_start': row['sequence_at_start'],
                                 'configured_deadline_missed': missed, 'actual_busy_count': len(busy)})
    first_start = rows[0]['start_master_clock']
    last_end = rows[-1]['observed_window_end_master_clock']
    for event in events:
        if event['line'] not in assigned:
            region = ('before_first_job' if event['master_clock'] < first_start
                      else 'after_last_job_window' if last_end is not None and event['master_clock'] >= last_end
                      else 'between_job_windows')
            outside.append({**event, 'region': region, 'relative_to_capture_start': event['master_clock'] - epoch})
    complete_rows = [row for row in rows if row['complete']]
    return {'jobs': rows, 'outside_job_events': outside,
        'partials': {'epoch_initial_partial_reported': probe['epoch_initial_partial'],
            'initial_unassigned_events': [e for e in outside if e['region'] == 'before_first_job'],
            'initial_guard_state': 'unknown',
            'final_incomplete_job_indices': [r['index'] for r in rows if not r['complete']],
            'final_unassigned_events': [e for e in outside if e['region'] == 'after_last_job_window'],
            'final_guard_state': 'unknown'},
        'summary': {'guard_events': len(events), 'guard_event_counts': counts(events),
            'complete_jobs': len(complete_rows), 'incomplete_jobs': len(rows) - len(complete_rows),
            'complete_jobs_with_observed_busy': sum(r['actual_busy_count'] > 0 for r in complete_rows),
            'busy_events_in_complete_jobs': sum(r['actual_busy_count'] for r in complete_rows),
            'busy_events_in_incomplete_jobs': sum(r['actual_busy_count'] for r in rows if not r['complete']),
            'outside_job_events': len(outside), 'outside_job_event_counts': counts(outside),
            'post_capture_guard_events': sum(e['capture_region'] == 'post_capture' for e in events),
            'comparable_jobs': sum(r['configured_deadline_missed'] is not None for r in rows),
            'configured_deadline_agreements': sum(r['configured_deadline_agrees_with_busy_observation'] is True for r in rows),
            'configured_deadline_disagreements': len(disagreement)},
        'disagreements': disagreement}


def evaluate(trace_bytes, report_bytes, recipe_bytes):
    """Pure entry point: return observations or a fail-closed rejection object."""
    result = {'schema': 'yamabuki.guard-trace-observations', 'schema_version': 1,
        'status': 'rejected', 'failed_conditions': [], 'inputs': {},
        'causal_bottleneck': 'unknown', 'sa1_potential': 'unknown',
        'guard_semantics': 'recipe_supplied_not_independently_validated',
        'trace_completeness': 'unknown', 'trace_report_same_run': 'not_proven_from_plain_logs',
        'limitations': [
            'Plain watch logs cannot prove completeness: missing whole lines, uncaptured writes, and a cleanly cut log may be undetectable.',
            'Input hashes identify supplied bytes; ROM/config agreement and clock ranges do not authenticate the trace or prove the trace and report came from one run.',
            'Writer kinds/labels are supplied by the recipe. Busy-reject observations and configured deadlines do not establish game semantics, CPU causality, or SA-1 suitability.',
            'Watch PC is the advanced register PC at the write hook, not proof of completed instruction execution; the clock is sampled before this byte write completes.',
            'Only complete probe intervals [start,end) enter deadline comparisons; this is not the full accepted-write-to-clear interval. Pre-start, post-end, and final partial observations remain explicit.',
            'A reject at or after the end marker, including before a later guard clear, is excluded from that job actual_busy_count and retained outside its interval.',
            'The guard address matches the exact raw CPU bus address. Mirrored aliases and adjacent high/sequence bytes are outside this one-byte recipe scope, after strict watch-line parsing.',
            'Report sample_end is the last sampled VBlank boundary, not the execution endpoint. The recipe bounds permitted later clocks; the actual endpoint and final partial duration remain unknown.'
        ]}
    try:
        for name, data, cap in (('trace', trace_bytes, TRACE_LIMIT), ('report', report_bytes, REPORT_LIMIT),
                                ('recipe', recipe_bytes, RECIPE_LIMIT)):
            require(type(data) is bytes and 0 < len(data) <= cap, name + '_size_limit')
            result['inputs'][name] = {'sha256': sha(data), 'size_bytes': len(data)}
        recipe, address, lookup = parse_recipe(recipe_bytes)
        report = parse_report(report_bytes, recipe)
        events, trace_summary = parse_trace(trace_bytes, address, lookup)
        observations = observe(events, report, recipe, trace_summary)
        result.update(observations)
        result['summary'].update(trace_summary)
        result['source_binding'] = {'loaded_rom_sha256': recipe['loaded_rom_sha256'],
            'expected_work_probe_config': recipe['expected_work_probe_config'],
            'report_probe_recipe_sha256': report['work_probes']['recipe_sha256'],
            'guard_bus_address': recipe['guard_bus_address'].lower(),
            'watch_pc_observation_boundary': recipe['pc_observation_boundary'],
            'probe_pc_observation_boundary': report['work_probes']['pc_observation_boundary'],
            'writers': recipe['writers'], 'report_rom_and_config_match': True,
            'declared_time_envelope': {
                'start_master_clock': report['initial_state']['master_clock'],
                'sample_end_master_clock': report['capture']['sample_end_master_clock'],
                'max_post_capture_master_cycles': recipe['max_post_capture_master_cycles'],
                'end_master_clock_inclusive': report['capture']['sample_end_master_clock'] + recipe['max_post_capture_master_cycles'],
                'actual_execution_end_master_clock': None},
            'binding_scope': 'recipe-to-report; trace has no embedded ROM/run identity'}
        result['status'] = 'observed'
    except CheckError as exc:
        result['failed_conditions'].append(str(exc))
    return result


def read_bounded(path, limit):
    with path.open('rb') as stream:
        data = stream.read(limit + 1)
    require(len(data) <= limit, 'input_size_limit')
    return data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--trace', type=Path, required=True)
    parser.add_argument('--report', type=Path, required=True)
    parser.add_argument('--recipe', type=Path, required=True)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    try:
        result = evaluate(read_bounded(args.trace, TRACE_LIMIT), read_bounded(args.report, REPORT_LIMIT),
                          read_bounded(args.recipe, RECIPE_LIMIT))
    except (OSError, CheckError) as exc:
        label = str(exc) if isinstance(exc, CheckError) else 'input_read_failure'
        result = {'schema': 'yamabuki.guard-trace-observations', 'schema_version': 1,
                  'status': 'rejected', 'failed_conditions': [label],
                  'causal_bottleneck': 'unknown', 'sa1_potential': 'unknown'}
    text = json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + '\n'
    if args.output:
        try:
            # Refuse replacing any input, including through a symlink alias.
            require(all(args.output.resolve() != path.resolve() for path in
                        (args.trace, args.report, args.recipe)), 'output_overwrites_input')
            with args.output.open('x', encoding='utf-8') as stream:
                stream.write(text)
        except (OSError, CheckError):
            print('guard-trace checker: output unavailable (existing files are not overwritten)', file=sys.stderr)
            return 2
    else:
        sys.stdout.write(text)
    return 0 if result['status'] == 'observed' else 2


if __name__ == '__main__':
    raise SystemExit(main())
