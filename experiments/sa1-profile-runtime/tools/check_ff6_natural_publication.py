#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Audit an existing FF6 JP original-title publication trace, without emulation.

Title-specific addresses are the reviewed Japanese ROM contract. Input filenames
are derived only from --prefix and optional --compare-prefix. No input is edited.
Only --out is written. Exit 0 means the stated finite-observation checks passed;
it does not establish live SA-1 or induced-preemption safety.
"""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import sys

GATE = 0x17
PALETTE = range(0x30C0, 0x30E0)
PUBLISH_PC = 0x7E718F
CLEAR_PC = 0x7E71E5
NMI_READ_PC = 0x7E71D5
DMA_PC = 0x7E72AF
RETURN_PC = 0x7E731E
ROOT_STORE_PC = 0x7E7346


def path_for(prefix, suffix):
    return Path(str(prefix) + suffix)


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda: f.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def wram_offset(address):
    bank, lo = address >> 16, address & 0xFFFF
    if bank in (0x7E, 0x7F):
        return address - 0x7E0000
    if (bank & 0x7F) < 0x40 and lo < 0x2000:
        return lo
    return None


class Checks:
    def __init__(self):
        self.count = 0
        self.examples = []

    def require(self, condition, name, detail=None):
        if not condition:
            self.count += 1
            if len(self.examples) < 40:
                self.examples.append({'check': name, 'detail': detail})


def lines(path):
    with path.open() as file:
        yield from file


def audit(prefix, compare_prefix=None):
    check = Checks()
    trace_path = path_for(prefix, '.publication.tsv')
    boundary_path = path_for(prefix, '.publication-boundaries.tsv')
    metadata_path = path_for(prefix, '.observer-summary.json')
    metadata = json.loads(metadata_path.read_text())
    boundary_jobs = []
    frame_groups = Counter()
    for line_no, line in enumerate(lines(boundary_path), 1):
        row = list(map(int, line.split()))
        if len(row) != 20:
            raise ValueError(f'Boundary row {line_no} has {len(row)} fields; expected20')
        job, frame = row[:2]
        entry, result = row[2:10], row[10:18]
        expected_pc, actual_pc = row[18:]
        boundary_jobs.append(job)
        frame_groups[frame] += 1
        check.require(expected_pc == actual_pc == RETURN_PC, 'actual_return_pc', job)
        check.require(result[3] == ((entry[3] + 2) & 0xFFFF), 'native_rts_stack_delta', job)
        check.require(entry[4] == result[4] == 0 and entry[6] == result[6] == 0x7E
                      and entry[7] == result[7] == 0, 'native_d_dbr', job)
        check.require((entry[5] & 0x3C) == (result[5] & 0x3C) == 4,
                      'm16_x16_decimal_clear_irq_masked', job)
        check.require(result[1] == 0 and result[2] == 32
                      and (result[5] & 0x82) == 2, 'root_result_register_shape', job)
    check.require(bool(boundary_jobs), 'nonempty_return_records')
    check.require(boundary_jobs == list(range(1, len(boundary_jobs) + 1)), 'contiguous_unique_root_jobs')
    check.require(metadata.get('publication_jobs') == len(boundary_jobs), 'summary_root_count')
    check.require(metadata.get('final_job_active') is False, 'no_unfinished_root_job')

    counts = Counter()
    active_jobs = set()
    watched_writes = defaultdict(list)
    publication = None
    transactions = []
    gate = None
    shadow = {}
    last_clock = -1
    gate0_nmi_frames = []
    trace_rows = 0
    for line_no, line in enumerate(lines(trace_path), 1):
        row = list(map(int, line.split()))
        if len(row) != 10:
            raise ValueError(f'Trace row {line_no} has {len(row)} fields; expected10')
        frame, pc, address, value, write, origin, depth, job, active, clock = row
        trace_rows += 1
        check.require(clock >= last_clock, 'monotone_master_clock', line_no)
        last_clock = clock
        check.require(write in (0, 1) and active in (0, 1) and origin in (0, 1, 2)
                      and 0 <= value <= 255, 'trace_field_domain', line_no)
        off = wram_offset(address)
        if off == GATE:
            if write:
                check.require(not active, 'no_gate_write_inside_root', [line_no, job])
                gate = value
                if value:
                    check.require(pc == PUBLISH_PC and value == 0x81 and not active
                                  and depth == 0 and origin == 0, 'original_publish_site', line_no)
                    check.require(publication is None or publication['cleared'],
                                  'no_publish_over_pending_publication', line_no)
                    publication = {'frame': frame, 'clock': clock, 'job': job,
                                   'cleared': False, 'dma': []}
                    transactions.append(publication)
                elif pc == CLEAR_PC:
                    counts['nmi_gate_clears'] += 1
                    check.require(depth == 1 and origin == 0, 'nmi_clear_context', line_no)
                    if publication is not None and not publication['cleared']:
                        publication['cleared'] = True
                    else:
                        counts['nmi_clears_without_pending_publish'] += 1
                else:
                    # Original initialization: WRAM-port clear and cutscene InitRAM.
                    check.require(job == 0 and pc in (0xC00545, 0x7E77BF),
                                  'known_initial_gate_clear', line_no)
            else:
                check.require(gate is not None and value == gate, 'gate_read_matches_last_write', line_no)
                if pc == NMI_READ_PC:
                    counts['nmi_gate_reads'] += 1
                    check.require(depth == 1 and origin == 0, 'nmi_gate_read_context', line_no)
                    if value == 0:
                        gate0_nmi_frames.append(frame)
                        counts['nmi_zero_gate_reads'] += 1
                    elif value == 0x81:
                        counts['nmi_ready_gate_reads'] += 1
                    else:
                        check.require(False, 'nmi_gate_value', [line_no, value])
        if active:
            active_jobs.add(job)
            counts['active_watched_events'] += 1
            check.require(gate == 0, 'gate_zero_through_root', [line_no, job, gate])
            check.require(not depth and origin == 0, 'no_original_job_interrupt_or_transfer', [line_no, job])
            if off in PALETTE and write:
                check.require(pc == ROOT_STORE_PC, 'root_palette_store_site', line_no)
                watched_writes[job].append(off)
                counts['root_selected_palette_byte_writes'] += 1
        if off in PALETTE:
            if write:
                shadow[off] = value
            if origin == 2:
                counts['selected_palette_cpu_wram_port_events'] += 1
            if origin == 1:
                counts['selected_palette_dma_bytes'] += 1
                check.require(not write and depth == 1 and not active and gate == 0x81
                              and pc == DMA_PC and publication is not None
                              and not publication['cleared'], 'palette_consumer_order', line_no)
                check.require(off in shadow and value == shadow[off], 'palette_consumer_value', line_no)
                if publication is not None:
                    publication['dma'].append((off, frame))

    check.require(active_jobs == set(boundary_jobs), 'active_jobs_match_return_records')
    for job, writes in watched_writes.items():
        check.require(sorted(writes) == list(PALETTE), 'exactly32_writes_to_selected_palette', job)
    check.require(bool(watched_writes), 'nonempty_selected_palette_updates')
    pending = []
    dma_frames = []
    for number, item in enumerate(transactions, 1):
        if item['cleared']:
            check.require(sorted(a for a, _ in item['dma']) == list(PALETTE),
                          'complete32_byte_consumption_before_clear', number)
            dma_frames.extend(frame for _, frame in item['dma'])
        else:
            pending.append({'transaction': number, 'frame': item['frame'],
                            'last_completed_job': item['job'],
                            'observed_dma_bytes': len(item['dma'])})
            check.require(number == len(transactions) and not item['dma'],
                          'only_final_unconsumed_publish_may_remain_pending', number)
    check.require(bool(transactions), 'nonempty_publication_transactions')
    check.require(metadata.get('nmi_entries') == counts['nmi_gate_reads'] == counts['nmi_gate_clears'],
                  'nmi_summary_matches_gate_observation')
    check.require(metadata.get('irq_entries') == 0 and metadata.get('nmi_during_bridge') == 0
                  and metadata.get('irq_during_bridge') == 0, 'original_run_interrupt_summary')

    captured_cases = []
    if compare_prefix is not None:
        for i in range(4):
            suffix = f'.case{i}'
            for extension in ('.json', '.input', '.output'):
                check.require(path_for(prefix, suffix + extension).read_bytes()
                              == path_for(compare_prefix, suffix + extension).read_bytes(),
                              'matching_original_capture', [i, extension])
            result = json.loads(path_for(prefix, suffix + '.json').read_text())
            before = path_for(prefix, suffix + '.input').read_bytes()
            after = path_for(prefix, suffix + '.output').read_bytes()
            check.require(len(before) == len(after) == 0x20000, 'full_wram_capture_size', i)
            if len(before) != 0x20000 or len(after) != 0x20000:
                continue
            destination = int.from_bytes(before[0xE0:0xE2], 'little')
            target = int.from_bytes(before[0xE3:0xE5], 'little')
            check.require(before[GATE] == after[GATE] == 0, 'captured_gate_entry_exit', i)
            check.require(result['return_pc'] == RETURN_PC, 'captured_actual_return', i)
            stack = result['entry'][3]
            allowed = set(range(destination, destination + 32)) | set(range(0xE7, 0xF1)) | {stack, (stack - 1) & 65535}
            check.require(all(a == b or offset in allowed
                              for offset, (a, b) in enumerate(zip(before, after))),
                          'captured_changes_confined_to_palette_scratch_helper_stack', i)
            captured_cases.append({'case': i, 'source_master_clocks': result['cycles'],
                                   'destination': f'7E:{destination:04X}', 'target': f'7E:{target:04X}',
                                   'fade_counter': int.from_bytes(before[0xF1:0xF3], 'little')})

    return {
        'passed': check.count == 0,
        'violation_count': check.count,
        'violation_examples': check.examples,
        'trace_rows': trace_rows,
        'input_sha256': {'publication_trace': digest(trace_path), 'return_boundaries': digest(boundary_path),
                         'observer_summary': digest(metadata_path)},
        'observer_summary': metadata,
        'completed_root_jobs': len(boundary_jobs),
        'frames_with_root_jobs': len(frame_groups),
        'root_jobs_per_frame_histogram': dict(Counter(frame_groups.values())),
        'selected_palette_update_jobs': len(watched_writes),
        'other_root_jobs_outside_selected_palette_watch': len(boundary_jobs) - len(watched_writes),
        'counts': dict(counts),
        'publication_count': len(transactions),
        'completed_publication_transactions': sum(x['cleared'] for x in transactions),
        'pending_final_publications': pending,
        'dma_first_last_frame': [min(dma_frames), max(dma_frames)] if dma_frames else None,
        'zero_gate_nmi_frames': gate0_nmi_frames,
        'captured_cases_compared': captured_cases,
        'scope': 'Finite natural original-ROM run. Selected32-byte palette plus gate/scratch watch. '
                 'No live SA-1 worker, induced delay, induced job preemption, or full-scene/save proof.',
        'important_limits': [
            'Root jobs and selected-destination updates are different counts.',
            'Multiple root jobs share one publication; publication also occurs without new jobs.',
            'Zero NMI inside jobs is observed absence, not delayed-worker safety evidence.',
            'A final unconsumed ready publication is reported as pending, not as completed.',
            'Origin2 is a CPU WRAM-port alias, not DMA.',
            'Optional four captures may sample one pointer pair at different fade phases.'
        ]
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--prefix', type=Path, required=True, help='Existing private capture stem')
    parser.add_argument('--out', type=Path, required=True, help='Only output: aggregate JSON path')
    parser.add_argument('--compare-prefix', type=Path, help='Optional existing stem for four source captures')
    args = parser.parse_args()
    # Prevent an accidental overwrite of any input in this analyzer's namespace.
    outputs = args.out.resolve()
    prefixes = [args.prefix] + ([args.compare_prefix] if args.compare_prefix else [])
    for prefix in prefixes:
        for input_path in prefix.parent.glob(prefix.name + '.*'):
            if input_path.resolve() == outputs:
                parser.error('--out must not overwrite an input capture file')
    try:
        result = audit(args.prefix, args.compare_prefix)
    except (OSError, ValueError, KeyError, TypeError, IndexError) as error:
        result = {'passed': False, 'input_or_schema_error': str(error),
                  'scope': 'No emulator execution; input analysis did not complete.'}
    args.out.write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps({key: result[key] for key in ('passed', 'violation_count', 'completed_root_jobs',
          'selected_palette_update_jobs', 'completed_publication_transactions',
          'pending_final_publications', 'input_or_schema_error') if key in result}))
    return 0 if result['passed'] else 1


if __name__ == '__main__':
    sys.exit(main())
