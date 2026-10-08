#!/usr/bin/env python3
"""Private bounded movie-anchor CPU 1x/2x/1x observations (Linux, stdlib).

An exact 120-entry constant-input anchored movie and a bounded WRAM recipe
with sequence_u16_offset are required. The sequence is a case-supplied u16
counter: this checker requires one increment per complete job, including wrap.
A new private output directory holds pinned inputs and separate raw reports;
result.json is path-free. Nothing is published. All subprocesses run sequentially
on one CPU, nice +10, with 90-second wall/CPU and 2-GiB address-space ceilings.
Optional --reference-headless executes the prior ordinary 1x report path, using
an exactly derived recipe without the new optional sequence observation.

Counter alignment, projection equality and deadline recovery are observations,
not proof of whole-game equivalence, CPU causality, or SA-1 suitability.
SPDX-License-Identifier: GPL-3.0-only
"""
import argparse
import binascii
import copy
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import resource
import signal
import stat
import struct
import subprocess
import sys
import time

SOURCE_BASE = '7e9f076e33510bf09a8358504f52fa2d23bc7e24'
COLLECTOR = 'anchored-cpu-counterfactual-experimental-uncommitted'
REFERENCE_COLLECTOR = 'cpu-only-counterfactual-phase2b-experimental-uncommitted'
MODEL = 'modeled S-CPU-owned instruction/internal+bus timing intervention'
HIT = 'completed_at_or_before_configured_deadline'
MISS = 'completed_after_configured_deadline'
PARTS = ('cpu_master_cycles', 'gdma_master_cycles', 'hdma_master_cycles')
MEASURED = PARTS + ('elapsed_master_cycles', 'halted_master_cycles', 'stopped_master_cycles')
REFERENCE_KEYS = ('schema', 'schema_version', 'rom', 'settings', 'initial_state',
                  'capture', 'movie', 'frames', 'summary', 'work_probes', 'measurement_semantics')
LIMITS = {'wall_seconds_per_run': 90, 'cpu_seconds_per_run': 90,
          'address_space_bytes_per_run': 2 * 1024**3, 'cpu_count': 1,
          'nice_increment': 10, 'file_size_bytes_per_run': 64 * 1024**2,
          'parallel_runs': 1}


class CheckError(Exception):
    """Fixed labels only: never expose caller paths or raw private data."""


def require(ok, label):
    if not ok:
        raise CheckError(label)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def integer(value, lo=0, hi=2**64-1):
    require(type(value) is int and lo <= value <= hi, 'invalid_integer')
    return value


def digest(value):
    require(type(value) is str and re.fullmatch('[0-9a-f]{64}', value), 'invalid_sha256')
    return value


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, 'duplicate_json_key')
        result[key] = value
    return result


def parse_json(data):
    try:
        return json.loads(data, object_pairs_hook=unique_object,
                          parse_constant=lambda _: (_ for _ in ()).throw(CheckError('nonfinite_json')))
    except (ValueError, UnicodeError, RecursionError) as exc:
        raise CheckError('invalid_json') from exc


def parse_recipe(data, sequence_required=True):
    require(0 < len(data) <= 16384, 'recipe_size')
    obj = parse_json(data)
    required = {'schema_version', 'start_pc', 'end_pc', 'result_wram_offset',
                'result_bytes', 'max_jobs', 'loaded_rom_sha256'}
    require(type(obj) is dict and required <= obj.keys() <= required | {'sequence_u16_offset'}, 'recipe_keys')
    integer(obj['schema_version'], 1, 1)
    digest(obj['loaded_rom_sha256'])
    config = copy.deepcopy(obj)
    for key, maximum in (('start_pc', 0xffffff), ('end_pc', 0xffffff), ('result_wram_offset', 0x1ffff)):
        value = obj[key]
        require(type(value) is str and re.fullmatch(r'(?:0[xX])?[0-9a-fA-F]+', value), 'recipe_hex')
        config[key] = integer(int(value, 16), 0, maximum)
    size = integer(obj['result_bytes'], 1, 256)
    integer(obj['max_jobs'], 1, 128)
    require(config['start_pc'] != config['end_pc'], 'recipe_ambiguous_markers')
    require(config['result_wram_offset'] + size <= 0x20000, 'recipe_result_range')
    require(not sequence_required or 'sequence_u16_offset' in obj, 'recipe_sequence_required')
    if 'sequence_u16_offset' in obj:
        integer(obj['sequence_u16_offset'], 0, size - 2)
    return obj, config


def reference_recipe(data):
    obj, _ = parse_recipe(data)
    del obj['sequence_u16_offset']
    return canonical(obj) + b'\n'


def parse_movie(data, rom_crc):
    require(36 <= len(data) <= 8 * 1024**2 + 516, 'movie_size')
    magic, version, accuracy, region, crc, count, framehash, audiohash = struct.unpack_from('<4sHBBIIQQ', data)
    require((magic, version, accuracy, count) == (b'YMV1', 2, 0, 120), 'constant_120_frame_anchored_movie_required')
    require(region in (0, 1) and crc == rom_crc, 'movie_identity_mismatch')
    anchor_size = struct.unpack_from('<I', data, 32)[0]
    require(16 <= anchor_size <= 8 * 1024**2 and len(data) == 36 + anchor_size + 480, 'movie_anchor_length')
    anchor = data[36:36 + anchor_size]
    require(anchor[:4] == b'YMBK', 'movie_anchor_header')
    masks = list(struct.iter_unpack('<HH', data[36 + anchor_size:]))
    require(len(set(masks)) == 1, 'movie_inputs_not_constant')
    return {'sha256': sha(data), 'region': ('ntsc', 'pal')[region], 'region_tag': region,
            'rom_crc32': crc, 'anchor_file_sha256': sha(anchor), 'anchor_bytes': anchor_size,
            'input_masks': list(masks[0]), 'input_masks_sha256': sha(data[36 + anchor_size:]),
            'end_frame_hash_recorded': framehash != 0, 'end_audio_hash_recorded': audiohash != 0}


def frame_accounting_valid(report):
    frames, summary, capture = report['frames'], report['summary'], report['capture']
    require(type(frames) is list and len(frames) == 119, 'frame_count')
    first = report['initial_state']['emulated_frame_index'] + 1
    prior_end = capture['sample_start_master_clock']
    for index, frame in enumerate(frames):
        m = frame['measured']
        require(set(m) == set(MEASURED), 'measured_fields')
        for key in MEASURED:
            integer(m[key])
        require(frame['sample_index'] == index and frame['emulated_frame_index'] == first + index, 'frame_sequence')
        require(frame['initial_partial'] is False, 'partial_frame')
        require(frame['interval_start_master_clock'] == prior_end, 'frame_clock_gap')
        prior_end = integer(frame['interval_end_master_clock'])
        require(prior_end - frame['interval_start_master_clock'] == m['elapsed_master_cycles'] > 0, 'frame_clock_elapsed')
        require(frame['accounting_matches'] is True and frame['accounting_errors'] == 0 and
                frame['accounting_residual_master_cycles'] == 0, 'frame_accounting_flags')
        require(sum(m[key] for key in PARTS) == m['elapsed_master_cycles'], 'frame_exclusive_conservation')
        require(0 <= m['stopped_master_cycles'] <= m['halted_master_cycles'] <= m['cpu_master_cycles'], 'frame_halted_subsets')
    require(capture['sample_end_master_clock'] == prior_end, 'capture_end_clock')
    require(summary['accounting_matches_observed_clock'] is True and summary['accounting_errors'] ==
            summary['accounting_mismatched_intervals'] == summary['initial_partial_intervals'] == 0, 'summary_accounting_flags')
    require(set(summary['measured']) == set(MEASURED) and all(
        integer(summary['measured'][key]) == sum(f['measured'][key] for f in frames) for key in MEASURED), 'summary_totals')
    require(summary['measured']['elapsed_master_cycles'] == prior_end - capture['sample_start_master_clock'], 'summary_observed_clock')
    return True


def probe_jobs(report):
    p = report['work_probes']
    require(p['failure'] is None and p['epoch_enabled'] is True and p['epoch_initial_partial'] is False, 'observer_epoch_or_failure')
    jobs = p['jobs']
    require(type(jobs) is list and 1 <= len(jobs) <= p['effective_config']['max_jobs'], 'observer_job_count')
    require(p['record_count'] == len(jobs), 'observer_record_count')
    complete, partial, seen = [], [], set()
    previous_end = None
    previous_snapshot = None
    deadlines = {f['emulated_frame_index']: f for f in report['frames']}
    epoch = report['capture']['sample_start_master_clock']
    for index, job in enumerate(jobs):
        # index is checked for report integrity only, NEVER used for A/B pairing.
        require(job['index'] == index, 'observer_index_integrity')
        start_seq = integer(job['sequence_at_start'], 0, 65535)
        require(start_seq not in seen, 'duplicate_sequence')
        seen.add(start_seq)
        require(previous_end is None or start_seq == previous_end, 'gapped_sequence')
        for snapshot in (job['start'], job['end']):
            if snapshot is None:
                continue
            for key in ('frame', 'master_clock') + PARTS:
                integer(snapshot[key])
            require(snapshot['master_clock'] - epoch == sum(snapshot[k] for k in PARTS), 'snapshot_epoch_conservation')
            if previous_snapshot is not None:
                require(all(snapshot[k] >= previous_snapshot[k] for k in ('master_clock',) + PARTS), 'nonmonotonic_job_clock')
            previous_snapshot = snapshot
        deadline = job['configured_next_vblank_deadline']
        first_after = next((f for f in report['frames'] if f['interval_end_master_clock'] > job['start']['master_clock']), None)
        if deadline is not None:
            frame = deadlines[deadline['frame']]
            scheduled, observed = deadline['scheduled_master_clock'], deadline['observed_master_clock']
            integer(scheduled); integer(observed)
            require(frame['interval_start_master_clock'] < scheduled <= observed == frame['interval_end_master_clock'], 'deadline_observed_clock')
            require(job['start']['master_clock'] < observed, 'deadline_not_after_start')
            require(first_after is frame, 'deadline_not_next_vblank')
        else:
            require(first_after is None, 'missing_observed_deadline')
        if job['end'] is None:
            require(index == len(jobs) - 1, 'nontrailing_incomplete_job')
            require(all(job[k] is None for k in ('sequence_at_end', 'result_sha256', 'measured_deltas', 'configured_deadline_margin_master_cycles')), 'incomplete_job_claims_result')
            require(job['completion_vs_configured_deadline'] == 'incomplete_job', 'incomplete_job_status')
            partial.append(job)
            continue
        end_seq = integer(job['sequence_at_end'], 0, 65535)
        require(end_seq == (start_seq + 1) % 65536, 'nonunit_sequence')
        previous_end = end_seq
        digest(job['result_sha256'])
        require(deadline is not None, 'complete_job_deadline_missing')
        start, end, delta = job['start'], job['end'], job['measured_deltas']
        elapsed = end['master_clock'] - start['master_clock']
        require(elapsed > 0 and delta['elapsed_master_cycles'] == elapsed, 'job_elapsed_clock')
        require(delta['accounting_matches'] is True and delta['accounting_residual_master_cycles'] == 0, 'job_accounting_flags')
        require(all(integer(delta[k]) == end[k] - start[k] for k in PARTS) and sum(delta[k] for k in PARTS) == elapsed, 'job_exclusive_conservation')
        margin = deadline['scheduled_master_clock'] - end['master_clock']
        require(job['configured_deadline_margin_master_cycles'] == margin and job['completion_vs_configured_deadline'] == (HIT if margin >= 0 else MISS), 'job_deadline_result')
        complete.append(job)
    require(complete, 'no_complete_jobs')
    require(p['completed_jobs'] == len(complete) and p['incomplete_jobs'] == len(partial) and
            p['jobs_without_observed_deadline'] == sum(j['configured_next_vblank_deadline'] is None for j in jobs) and
            p['complete_job_and_deadline_observations'] == len(complete), 'observer_summary_count')
    require(p['active_record_index'] == (len(jobs) - 1 if partial else None), 'observer_active_record')
    require(p['evidence_status'] == ('incomplete_jobs' if partial else 'complete_observations_semantics_unvalidated'), 'observer_evidence_status')
    return complete, partial


def validate_report(report, spec, speed):
    require(report['schema'] == 'yamabuki.bottleneck-evidence' and report['schema_version'] == 1, 'report_schema')
    settings, initial, capture, movie, probe, exp = (report[k] for k in ('settings', 'initial_state', 'capture', 'movie', 'work_probes', 'cpu_timing_experiment'))
    region = spec['movie']['region']
    hz, cycles = (21477272, 262 * 1364) if region == 'ntsc' else (21281370, 312 * 1364)
    require(settings['core'] == 'fast' and settings['region'] == region and settings['master_clock_hz'] == hz and settings['nominal_full_frame_master_cycles'] == cycles, 'nominal_timing_model')
    require(settings['cpu_overclock_divisor'] == speed and settings['rendering'] == 'enabled', 'cpu_speed_or_rendering')
    require(all(settings[k] is False for k in ('patch_requested', 'auto_patch_requested', 'auto_fastrom_requested', 'auto_fastrom_enabled')), 'patch_or_fastrom_requested')
    require(report['rom']['sha256'] == spec['config']['loaded_rom_sha256'] and report['rom']['chip'] == 'none' and report['rom']['crc32'] == spec['movie']['rom_crc32'], 'rom_identity')
    expected = spec['expected_state_sha256']
    require(initial['source'] == 'movie_anchor' and initial['explicit_state_requested'] is False and initial['explicit_srm_requested'] is False and initial['scanline'] == 0, 'initial_state_source')
    require(initial['pre_intervention_serialized_machine_sha256'] == expected == exp['expected_pre_intervention_state_sha256'] == exp['pre_intervention_state_sha256'], 'pre_intervention_state_identity')
    digest(initial['serialized_machine_sha256'])
    require(exp['effective_state_sha256'] == initial['serialized_machine_sha256'], 'effective_state_identity')
    require((initial['serialized_machine_sha256'] == expected) == (speed == 1), 'effective_speed_state_identity')
    require(report['source']['collector_revision'] == COLLECTOR and report['source']['phase2a_base_sha'] == exp['source_base_sha'] == SOURCE_BASE, 'source_model_identity')
    require(exp['requested'] is True and exp['model'] == MODEL and exp['phase'] == 'after_verified_movie_anchor' and exp['speed_multiplier'] == exp['actual_speed_multiplier'] == speed and exp['initial_divisor_remainder'] == 0, 'anchored_model_declaration')
    require(exp['constant_movie_inputs_required'] is True and exp['cpu_memory_access_waits_scaled'] is (speed == 2), 'cpu_memory_timing_declaration')
    require(all(exp[k] is False for k in ('gdma_hdma_bus_access_timing_scaled', 'gdma_hdma_fixed_costs_scaled', 'nominal_ppu_apu_scheduler_timing_scaled', 'cartridge_chip_timing_scaled')), 'noncpu_timing_scaled')
    require(movie['normalized_ymv_sha256'] == spec['movie']['sha256'] and movie['input_kind'] == 'per_frame' and movie['entries'] == movie['entries_consumed'] == 120 and movie['tail_frames'] == movie['lap_cell'] == movie['core_accuracy_tag'] == 0 and movie['region_tag'] == spec['movie']['region_tag'] and movie['rom_crc32'] == spec['movie']['rom_crc32'], 'movie_identity_or_bounds')
    require(movie['anchor_present'] is True and movie['start_save_sidecar_sha256'] is None and movie['input_complete'] is True and movie['tail_complete'] is True, 'movie_anchor_or_completion')
    require(all(movie[k] == spec['movie'][k] for k in ('end_frame_hash_recorded', 'end_audio_hash_recorded')), 'movie_end_hash_metadata')
    require(movie['synchronization'] == 'sync_unverified', 'movie_sync_overclaim')
    require(capture['skip_frames_requested'] == 1 and capture['sample_frame_cap'] == capture['sampled_intervals'] == 119 and capture['run_frames_completed'] == 120 and capture['frame_cap_explicit'] is True and capture['sample_frame_cap_reached'] is True and capture['skip_completed'] is True and capture['stop_reason'] == 'movie_eof_and_tail', 'capture_bounds')
    require(capture['sample_first_emulated_frame'] == initial['emulated_frame_index'] + 1 and capture['sample_last_emulated_frame'] == initial['emulated_frame_index'] + 119 and capture['sample_start_master_clock'] > initial['master_clock'], 'capture_frame_origin')
    require(probe['recipe_sha256'] == spec['recipe_sha256'] and probe['effective_config'] == spec['config'] and probe['rom_identity_matches'] is True, 'probe_recipe_identity')
    require(probe['probe_semantics'] == probe['configured_deadline_semantics'] == 'unvalidated' and all(report[k]['causal_bottleneck'] == report[k]['sa1_potential'] == 'unknown' for k in ('interpretation', 'work_probes')), 'causal_or_semantic_overclaim')
    frame_accounting_valid(report)
    return probe_jobs(report)


def selected_reference(report):
    """Remove ONLY validated additive fields from full measurement objects."""
    selected = copy.deepcopy({key: report[key] for key in REFERENCE_KEYS})
    selected['initial_state'].pop('pre_intervention_serialized_machine_sha256', None)
    probe = selected['work_probes']
    probe.pop('recipe_sha256')
    probe['effective_config'].pop('sequence_u16_offset', None)
    for job in probe['jobs']:
        job.pop('sequence_at_start', None)
        job.pop('sequence_at_end', None)
    return selected


def validate_reference(baseline, reference, spec, recipe_bytes, reference_bytes):
    _, config = parse_recipe(recipe_bytes)
    _, ref_config = parse_recipe(reference_bytes, sequence_required=False)
    require(sha(recipe_bytes) == spec['recipe_sha256'] and config == spec['config'], 'known_recipe_identity')
    require(reference_bytes == reference_recipe(recipe_bytes), 'reference_recipe_not_exact_derivation')
    expected = {k: v for k, v in config.items() if k != 'sequence_u16_offset'}
    require(ref_config == expected, 'reference_recipe_semantics')
    require(reference['work_probes']['recipe_sha256'] == sha(reference_bytes) and reference['work_probes']['effective_config'] == ref_config, 'reference_report_recipe_identity')
    require(reference['source']['collector_revision'] == REFERENCE_COLLECTOR and reference['source']['phase2a_base_sha'] == SOURCE_BASE, 'reference_source_identity')
    require(reference['cpu_timing_experiment']['requested'] is False and reference['settings']['cpu_overclock_divisor'] == 1, 'reference_requires_ordinary_report')
    require('pre_intervention_serialized_machine_sha256' not in reference['initial_state'] and all('sequence_at_start' not in j and 'sequence_at_end' not in j for j in reference['work_probes']['jobs']), 'unexpected_reference_additive_fields')
    require(selected_reference(baseline) == selected_reference(reference), 'reference_physical_measurements_differ')
    return True


def align_jobs(a, b):
    by_a = {j['sequence_at_start']: j for j in a}
    by_b = {j['sequence_at_start']: j for j in b}
    common = [key for key in by_a if key in by_b]
    first_a, first_b = a[0]['sequence_at_start'], b[0]['sequence_at_start']
    def unmatched(jobs):
        if not common:
            return {'prefix': [j['sequence_at_start'] for j in jobs], 'tail': []}
        keys = [j['sequence_at_start'] for j in jobs]
        start, end = keys.index(common[0]), keys.index(common[-1])
        return {'prefix': keys[:start], 'tail': keys[end + 1:]}
    return common, by_a, by_b, {'first_measured_sequence_A_B': [first_a, first_b],
        'same_first_measured_sequence': first_a == first_b, 'common_complete_sequences': common,
        'unmatched_complete_A': unmatched(a), 'unmatched_complete_B': unmatched(b)}


def evaluate_pair(spec, reports, *, raw_reports=None, reference=None, recipe_bytes=None, reference_recipe_bytes=None):
    """Pure fail-closed analysis. Raw bytes are required for repeat certification."""
    result = {'causal_bottleneck': 'unknown', 'sa1_potential': 'unknown',
              'whole_game_equivalence': 'unknown', 'projection_match': 'unknown',
              'deadline_recovered_for_matching_projection': 'unknown',
              'alignment_status': 'unknown', 'conditions': {}, 'observations': {},
              'scope': 'Only the configured bounded WRAM projection and modeled timing response. Even an exact 160-byte projection match cannot prove whole-game equivalence.'}
    conditions, observations = result['conditions'], result['observations']
    try:
        require(len(reports) == 3, 'aba_report_count')
        a, b, again = reports
        conditions['baseline_reports_equal'] = a == again
        conditions['baseline_report_bytes_equal'] = (raw_reports is not None and len(raw_reports) == 3 and raw_reports[0] == raw_reports[2] and all(parse_json(raw) == report for raw, report in zip(raw_reports, reports)))
        parsed = []
        for label, report, speed in zip(('A1', 'B2', 'A1_repeat'), reports, (1, 2, 1)):
            try:
                parsed.append(validate_report(report, spec, speed))
                conditions[label + '_report_valid'] = True
            except (CheckError, KeyError, TypeError, ValueError, IndexError, AttributeError) as exc:
                conditions[label + '_report_valid'] = False
                observations[label + '_validation_error'] = str(exc) if isinstance(exc, CheckError) else 'malformed_report'
                parsed.append(None)
        conditions['settings_only_cpu_divisor_differs'] = all({k: v for k, v in r['settings'].items() if k != 'cpu_overclock_divisor'} == {k: v for k, v in a['settings'].items() if k != 'cpu_overclock_divisor'} for r in reports)
        conditions['initial_clock_and_frame_unchanged'] = all(all(r['initial_state'][k] == a['initial_state'][k] for k in ('master_clock', 'emulated_frame_index', 'scanline')) for r in reports)
        conditions['movie_and_measurement_semantics_unchanged'] = all(r['movie'] == a['movie'] and r['measurement_semantics'] == a['measurement_semantics'] for r in reports)
        if reference is not None:
            try:
                validate_reference(a, reference, spec, recipe_bytes, reference_recipe_bytes)
                conditions['ordinary_reference_physical_data_match'] = True
            except (CheckError, KeyError, TypeError, ValueError, IndexError, AttributeError) as exc:
                conditions['ordinary_reference_physical_data_match'] = False
                observations['reference_validation_error'] = str(exc) if isinstance(exc, CheckError) else 'malformed_reference'
        else:
            observations['ordinary_reference_check'] = 'not_requested'
        if all(item is not None for item in parsed):
            aj, ap = parsed[0]; bj, bp = parsed[1]
            common, by_a, by_b, aligned = align_jobs(aj, bj)
            observations.update(aligned)
            observations['complete_jobs_A_B_A'] = [len(item[0]) for item in parsed]
            observations['trailing_incomplete_sequences_A_B_A'] = [[j['sequence_at_start'] for j in item[1]] for item in parsed]
            observations['full_capture_dma_A_B_A'] = [{k: r['summary']['measured'][k] for k in PARTS[1:]} for r in reports]
            observations['paired_jobs'] = [{'sequence_at_start': key,
                'result_sha256_A_B': [by_a[key]['result_sha256'], by_b[key]['result_sha256']],
                'projection_equal': by_a[key]['result_sha256'] == by_b[key]['result_sha256'],
                'deadline_status_A_B': [by_a[key]['completion_vs_configured_deadline'], by_b[key]['completion_vs_configured_deadline']],
                'deadline_margin_master_cycles_A_B': [by_a[key]['configured_deadline_margin_master_cycles'], by_b[key]['configured_deadline_margin_master_cycles']],
                'measured_deltas_A_B': [by_a[key]['measured_deltas'], by_b[key]['measured_deltas']]}
                for key in common]
            conditions['common_complete_sequence_exists'] = bool(common)
            conditions['same_first_measured_counter'] = aligned['same_first_measured_sequence']
            conditions['common_job_dma_zero'] = all(by[key]['measured_deltas'][k] == 0 for key in common for by in (by_a, by_b) for k in PARTS[1:])
            observations['job_dma_interpretation'] = ('zero_in_common_logic_jobs' if conditions['common_job_dma_zero'] else 'unknown_nonzero_job_dma_documented_in_paired_jobs')
            if all(conditions.values()):
                result['alignment_status'] = 'same_first_counter_and_contiguous_common_complete_jobs'
                result['projection_match'] = all(by_a[k]['result_sha256'] == by_b[k]['result_sha256'] for k in common)
                recovered = [k for k in common if by_a[k]['completion_vs_configured_deadline'] == MISS and by_b[k]['completion_vs_configured_deadline'] == HIT]
                observations['miss_to_hit_sequences'] = recovered
                observations['hit_to_miss_sequences'] = [k for k in common if by_a[k]['completion_vs_configured_deadline'] == HIT and by_b[k]['completion_vs_configured_deadline'] == MISS]
                if result['projection_match']:
                    result['deadline_recovered_for_matching_projection'] = bool(recovered)
        result['report_shape_valid'] = True
    except (CheckError, KeyError, TypeError, ValueError, IndexError, AttributeError):
        result['report_shape_valid'] = False
        conditions['report_shape_valid'] = False
    result['failed_conditions'] = [key for key, value in conditions.items() if not value]
    return result


def read_regular(path, ceiling, expected=None):
    with open(path, 'rb') as handle:
        info = os.fstat(handle.fileno())
        require(stat.S_ISREG(info.st_mode) and 0 < info.st_size <= ceiling, 'file_size_or_type')
        data = handle.read(ceiling + 1)
        require(len(data) == info.st_size, 'file_changed_or_truncated')
    require(expected is None or sha(data) == expected, 'pinned_artifact_changed')
    return data


def run_headless(binary, inputs, run_dir, speed, expected, cpu, reference=False):
    run_dir.mkdir(mode=0o700)
    command = [str(binary), str(inputs / 'rom.sfc'), '--movie', str(inputs / 'scene.ymv'),
               '--work-probe', str(inputs / ('reference-probe.json' if reference else 'probe.json')),
               '--bottleneck-report', '--skip', '1', '--frames', '119']
    if not reference:
        command += ['--experimental-anchored-cpu-speed', str(speed), '--experimental-anchor-state-sha256', expected]
    def controls():
        os.sched_setaffinity(0, {cpu})
        require(os.sched_getaffinity(0) == {cpu}, 'affinity_not_applied')
        require(os.nice(10) >= 10, 'nice_not_applied')
        for key, bound in ((resource.RLIMIT_AS, 2 * 1024**3), (resource.RLIMIT_CPU, 90),
                           (resource.RLIMIT_FSIZE, 64 * 1024**2), (resource.RLIMIT_CORE, 0)):
            resource.setrlimit(key, (bound, bound))
            require(resource.getrlimit(key) == (bound, bound), 'resource_limit_not_applied')
    start = time.monotonic()
    with (run_dir / 'report.json').open('xb') as out, (run_dir / 'stderr.log').open('xb') as err:
        process = subprocess.Popen(command, cwd=run_dir, stdin=subprocess.DEVNULL, stdout=out, stderr=err,
            close_fds=True, start_new_session=True, preexec_fn=controls,
            env={'PATH': '/usr/bin:/bin', 'LANG': 'C', 'LC_ALL': 'C', 'OMP_NUM_THREADS': '1', 'OPENBLAS_NUM_THREADS': '1'})
        try:
            status = process.wait(timeout=90)
        except BaseException as exc:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            process.wait()
            if isinstance(exc, subprocess.TimeoutExpired):
                raise CheckError('headless_wall_timeout') from exc
            raise
    require(status == 0, 'headless_nonzero_exit')
    raw = read_regular(run_dir / 'report.json', 16 * 1024**2)
    return parse_json(raw), raw, {'returncode': status, 'wall_milliseconds': round((time.monotonic() - start) * 1000), 'report_sha256': sha(raw)}


def execute(args, result):
    require(sys.platform.startswith('linux'), 'linux_required')
    digest(args.expected_state_sha256)
    recipe_bytes = read_regular(args.probe, 16384)
    _, config = parse_recipe(recipe_bytes)
    rom = read_regular(args.rom, 16 * 1024**2 + 512)
    stripped = rom[512:] if len(rom) % 1024 == 512 else rom
    # Mirror padding is deliberately excluded from this narrow runner: bind an
    # exact power-of-two source image without silently changing file identity.
    require(len(stripped) >= 0x8000 and len(stripped) & (len(stripped) - 1) == 0, 'power_of_two_rom_required')
    require(sha(stripped) == config['loaded_rom_sha256'], 'rom_recipe_identity')
    movie_bytes = read_regular(args.movie, 8 * 1024**2 + 516)
    movie = parse_movie(movie_bytes, binascii.crc32(stripped))
    sidecars = [args.rom.with_suffix('.srm'), args.movie.with_suffix('.start.srm')]
    require(not any(p.exists() for p in sidecars), 'input_sidecar_refused')
    inputs = args.output_dir.resolve() / 'private-inputs'
    inputs.mkdir(mode=0o700)
    blobs = {'rom.sfc': rom, 'scene.ymv': movie_bytes, 'probe.json': recipe_bytes,
             'checker.py': Path(__file__).read_bytes()}
    for key, binary_path in (('headless', args.headless), ('reference-headless', args.reference_headless)):
        if binary_path is not None:
            binary = read_regular(binary_path, 512 * 1024**2)
            require(binary[:6] == b'\x7fELF\x02\x01' and os.access(binary_path, os.X_OK), 'executable_elf_required')
            blobs[key] = binary
    ref_recipe = reference_recipe(recipe_bytes)
    if args.reference_headless:
        blobs['reference-probe.json'] = ref_recipe
    for name, blob in blobs.items():
        path = inputs / name
        path.write_bytes(blob)
        path.chmod(0o500 if name in ('headless', 'reference-headless') else 0o400)
    identities = {key: {'sha256': sha(value), 'bytes': len(value)} for key, value in blobs.items()}
    spec = {'config': config, 'recipe_sha256': sha(recipe_bytes), 'movie': movie,
            'expected_state_sha256': args.expected_state_sha256}
    cpu = min(os.sched_getaffinity(0))
    result.update({'inputs': identities, 'configuration': spec, 'pinned_cpu': cpu, 'processes': [],
                   'source_binary_build_link_independently_verified': False})
    reports, raw_reports = [], []
    for label, speed in (('A1', 1), ('B2', 2), ('A1-repeat', 1)):
        report, raw, info = run_headless(inputs / 'headless', inputs, args.output_dir.resolve() / label, speed, args.expected_state_sha256, cpu)
        reports.append(report); raw_reports.append(raw)
        result['processes'].append({'run': label, **info})
    reference = None
    if args.reference_headless:
        reference, _, info = run_headless(inputs / 'reference-headless', inputs, args.output_dir.resolve() / 'ordinary-reference', 1, args.expected_state_sha256, cpu, reference=True)
        result['processes'].append({'run': 'ordinary-reference', **info})
    for name, identity in identities.items():
        read_regular(inputs / name, 512 * 1024**2, identity['sha256'])
    require(not list(inputs.glob('*.srm')), 'unexpected_staged_sidecar')
    result['comparison'] = evaluate_pair(spec, reports, raw_reports=raw_reports, reference=reference,
        recipe_bytes=recipe_bytes, reference_recipe_bytes=ref_recipe)
    result['status'] = 'pass' if not result['comparison']['failed_conditions'] else 'unknown'


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for key in ('headless', 'rom', 'movie', 'probe', 'output-dir'):
        parser.add_argument('--' + key, type=Path, required=True)
    parser.add_argument('--reference-headless', type=Path)
    parser.add_argument('--expected-state-sha256', required=True)
    args = parser.parse_args(argv)
    os.umask(0o077)
    result = {'schema_version': 1, 'status': 'fail', 'limits': LIMITS,
              'causal_bottleneck': 'unknown', 'sa1_potential': 'unknown'}
    created = False
    lock = None
    def interrupted(_signum, _frame):
        raise CheckError('checker_interrupted')
    prior_signals = {sig: signal.signal(sig, interrupted) for sig in (signal.SIGINT, signal.SIGTERM)}
    try:
        # Share the existing scene-runner lock; concurrent scene/checker runs by
        # this UID cannot silently violate the sequential low-load contract.
        lock = os.open(f'/tmp/yamabuki-scene-replay-{os.getuid()}.lock', os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        args.output_dir.mkdir(mode=0o700, parents=False, exist_ok=False)
        created = True
        execute(args, result)
    except (CheckError, OSError, ValueError, UnicodeError, subprocess.SubprocessError) as exc:
        result['error'] = str(exc) if isinstance(exc, CheckError) else type(exc).__name__
    finally:
        if created:
            (args.output_dir / 'result.json').write_text(json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + '\n')
        if lock is not None:
            os.close(lock)
        for sig, prior in prior_signals.items():
            signal.signal(sig, prior)
    print(json.dumps(result, sort_keys=True, allow_nan=False))
    return 0 if result['status'] == 'pass' else 1


if __name__ == '__main__':
    sys.exit(main())
