#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Read-only audit of the finite FF6 job-6 native-NMI phase challenge.

All inputs remain private. The aggregate contains booleans, counts, timing,
and SHA-256 only, never ROM bytes, WRAM bytes, raw registers, or bus payloads.
This supports the explicit 30,000-NOP job-6 experiment, not a general adapter.
Only --out is written. No emulator, compiler, or external service is invoked.
"""
import argparse
import hashlib
import json
from pathlib import Path

STORE = 0x7E7346
ENTRY = 0x7E7334
RETURN = 0x7E731E
NMI = 0x7E71BF
RTI = 0x7E71EF
GATE_READ = 0x7E71D5
GATE_CLEAR = 0x7E71E5
PUBLISH = 0x7E718F
KERNEL = slice(0x7334, 0x73D1)
PALETTE = slice(0x3000, 0x3200)
SELECTED = slice(0x30C0, 0x30E0)
NOP_COUNT = 30000


def sha(data):
    return hashlib.sha256(data).hexdigest()


class Inputs:
    def __init__(self, prefix):
        self.prefix = str(prefix)
        self.hashes = {}

    def raw(self, suffix):
        data = Path(self.prefix + suffix).read_bytes()
        self.hashes[suffix] = sha(data)
        return data

    def js(self, suffix):
        return json.loads(self.raw(suffix))

    def rows(self, suffix, width):
        rows = [list(map(int, line.split())) for line in self.raw(suffix).splitlines()]
        if any(len(row) != width for row in rows):
            raise ValueError('Unexpected row width')
        return rows


class Checks:
    def __init__(self):
        self.checks = {}

    def add(self, key, condition):
        self.checks[key] = bool(condition)

    def report(self):
        return {'passed': all(self.checks.values()), 'checks': self.checks,
                'failed_checks': [key for key, value in self.checks.items() if not value]}


def save_audit(src, control, checks):
    variants = ['loaded', 'entry', 'exit', 'final', 'file', 'reloaded']
    data = {suffix: src.raw('.save-' + suffix) for suffix in variants}
    checks.add('save_extent_8192', all(len(value) == 8192 for value in data.values()))
    checks.add('save_snapshots_match_control', all(
        data[suffix] == control.raw('.save-' + suffix) for suffix in variants))
    checks.add('save_file_final_reloaded_equal', data['file'] == data['final'] == data['reloaded'])
    summary = src.js('.save-summary.json')
    checks.add('save_vfs_no_overflow_or_unexpected_open', summary['overflow'] == 0
               and summary['unexpected_open_requests'] == 0)
    checks.add('save_bus_no_reads_or_writes', summary['bus_reads'] == 0
               and summary['bus_writes'] == 0)
    # Cold boot may initialize synthetic save data. Do not compare it to a seed
    # pattern or interpret the generic all-DMA counter as save-specific access.


def audit_one(src, control, fault):
    q = Checks()
    cmeta = control.js('.case5.json')
    cin = control.raw('.case5.input')
    cout = control.raw('.case5.output')
    cbus = control.rows('.case5.bus.tsv', 4)
    meta = src.js('.case5.json')
    before = src.raw('.case5.input')
    after = src.raw('.case5.output')
    start = src.raw('.phase-start.wram')
    end = src.raw('.phase-end.wram')
    summary = src.js('.phase-summary.json')
    phase_regs = src.js('.phase-registers.json')
    bus = src.rows('.case5.bus.tsv', 4)
    publication = src.rows('.publication.tsv', 10)
    transfers = src.rows('.job-transfer.tsv', 7)
    boundaries = src.rows('.publication-boundaries.tsv', 20)
    observer = src.js('.observer-summary.json')
    q.add('all_wram_extents', all(len(value) == 0x20000 for value in
                                [cin, cout, before, after, start, end]))
    q.add('exact_challenge_parameters', summary['job'] == 6
          and summary['instruction_pc'] == STORE and summary['visit'] == 9
          and summary['requested_nops'] == NOP_COUNT
          and summary['expected_opcode'] == 0x91 and summary['gate_offset'] == 0x17
          and summary['forced_gate_value'] == (0x81 if fault else 256))
    q.add('challenge_completed_unpatched', summary['enabled']
          and summary['started'] and summary['finished']
          and not summary['byte_left_patched'] and summary['final_interrupt_depth'] == 0
          and summary['executed_nops'] == NOP_COUNT and summary['entry_gate'] == 0)
    q.add('one_nmi_during_delay', summary['nmi_during_delay'] == 1)
    q.add('delay_spans_native_frame_boundary', summary['end_frame'] > summary['start_frame']
          and summary['end_clock'] > summary['start_clock'])
    q.add('delay_registers_preserved', len(phase_regs['entry']) == 8
          and phase_regs['entry'] == phase_regs['exit']
          and phase_regs['return_pc'] == STORE
          and phase_regs['cycles'] == summary['end_clock'] - summary['start_clock'])
    regs = phase_regs['entry']
    q.add('delay_native_context', regs[1] == 8 and regs[2] == 16 and regs[4] == 0
          and regs[6] == 0x7E and regs[7] == 0 and (regs[5] & 0x3C) == 4)
    q.add('entry_input_matches_control', before == cin and meta['entry'] == cmeta['entry'])
    q.add('exit_context_matches_control', meta['exit'] == cmeta['exit']
          and meta['return_pc'] == cmeta['return_pc'] == RETURN)
    q.add('kernel_unchanged_all_snapshots', all(value[KERNEL] == cin[KERNEL]
          for value in [cout, before, after, start, end]))
    q.add('palette_correct_after_return', after[SELECTED] == cout[SELECTED])
    q.add('exact_partial_prefix_and_suffix', start[0x30C0:0x30D0] == cout[0x30C0:0x30D0]
          and start[0x30D0:0x30E0] == cin[0x30D0:0x30E0])
    prefix_changed = sum(a != b for a, b in zip(start[0x30C0:0x30D0], cin[0x30C0:0x30D0]))
    suffix_stale = sum(a != b for a, b in zip(start[0x30D0:0x30E0], cout[0x30D0:0x30E0]))
    q.add('partial_has_changed_prefix_and_stale_suffix', prefix_changed > 0 and suffix_stale > 0)
    q.add('palette_unchanged_during_delay', start[PALETTE] == end[PALETTE])
    q.add('gate_zero_at_delay_boundaries', start[0x17] == end[0x17] == 0)

    trace = meta['trace']
    q.add('single_native_handler_and_rti', trace.count(NMI) == trace.count(RTI) == 1)
    nmi_idx = trace.index(NMI)
    rti_idx = trace.index(RTI)
    q.add('native_vector_trampoline_and_return_trace', nmi_idx >= 3
          and trace[nmi_idx - 3:nmi_idx] == [STORE, 0xFF10, 0x1500]
          and nmi_idx < rti_idx and trace[rti_idx + 1] == STORE)
    q.add('only_one_contiguous_interrupt_excursion', all(ENTRY <= pc <= 0x7E73D0
          for i, pc in enumerate(trace) if not nmi_idx - 2 <= i <= rti_idx))
    cleaned = []
    store_visits = removed = 0
    for pc in trace:
        if not ENTRY <= pc <= 0x7E73D0:
            continue
        if pc == STORE:
            store_visits += 1
            if 9 <= store_visits < 9 + NOP_COUNT:
                removed += 1
                continue
        cleaned.append(pc)
    q.add('original_kernel_trace_after_removing_injection', removed == NOP_COUNT
          and store_visits == NOP_COUNT + 16 and cleaned == cmeta['trace'])
    ea_reads = sum(row == [STORE, STORE, 0xEA, 0] for row in bus)
    q.add('actual_nop_opcode_fetch_count', ea_reads == NOP_COUNT)
    vector_indices = [i for i, row in enumerate(bus) if row[1] == 0xFFEA and row[3] == 0]
    q.add('single_native_vector_read', len(vector_indices) == 1
          and sum(row[1] == 0xFFEB and row[3] == 0 for row in bus) == 1)
    vi = vector_indices[0]
    q.add('native_vector_points_to_executed_trampoline', bus[vi:vi + 2]
          == [[STORE, 0xFFEA, 0x10, 0], [STORE, 0xFFEB, 0xFF, 0]])
    stack = regs[3]
    pushed = [(STORE >> 16) & 255, (STORE >> 8) & 255, STORE & 255, regs[5]]
    q.add('native_interrupt_four_byte_stack_frame', bus[vi - 4:vi]
          == [[STORE, (stack - i) & 65535, value, 1] for i, value in enumerate(pushed)])
    expected_rti = [[RTI, RTI, 0x40, 0]] + [[RTI, (stack - 3 + i) & 65535, value, 0]
          for i, value in enumerate([regs[5], STORE & 255, (STORE >> 8) & 255, (STORE >> 16) & 255])]
    q.add('actual_rti_restores_status_and_return_address', [row for row in bus if row[0] == RTI]
          == expected_rti)
    # Native interrupt entry performs one extra read of the restored opcode.
    q.add('original_opcode_restored_before_native_interrupt',
          sum(row == [STORE, STORE, 0x91, 0] for row in bus) == 17)
    is_store = lambda row: row[0] == STORE and row[3] == 1 and 0x7E30C0 <= row[1] < 0x7E30E0
    stores = [row for row in bus if is_store(row)]
    q.add('exact_original_store_order_and_values', stores == [row for row in cbus if is_store(row)]
          and len(stores) == 32)
    q.add('eight_words_stored_before_interrupt', sum(is_store(row) for row in bus[:vi]) == 16
          and sum(is_store(row) for row in bus[vi:]) == 16)

    root_rows = [row for row in publication if row[7] == 6 and row[8] == 1]
    gate_rows = [row for row in root_rows if row[2] == 0x17]
    q.add('exact_native_gate_read_and_clear', len(gate_rows) == 2
          and gate_rows[0][1:7] == [GATE_READ, 0x17, 0x81 if fault else 0, 0, 0, 1]
          and gate_rows[1][1:7] == [GATE_CLEAR, 0x17, 0, 1, 0, 1]
          and all(summary['start_clock'] < row[9] < summary['end_clock'] for row in gate_rows))
    q.add('no_foreground_gate_write_during_root', not any(row[2] == 0x17 and row[4]
          and row[6] == 0 for row in root_rows))
    interrupt_palette = [row for row in root_rows if row[6] and not row[4]
                         and 0x7E3000 <= row[2] < 0x7E3200]
    job_transfers = [row for row in transfers if row[0] == 6]
    palette_sources = [(i, row) for i, row in enumerate(job_transfers)
                       if row[5] == 0 and 0x7E3000 <= row[3] < 0x7E3200]
    cgram = [row for row in job_transfers if row[5] == 1 and row[3] == 0x2122]
    if fault:
        q.add('negative_observes_full_partial_palette_consumption', len(interrupt_palette) == 512
              and len(palette_sources) == 512 and len(cgram) == 512)
        q.add('negative_dma_source_sequential_exact_extent', [row[3] for _, row in palette_sources]
              == list(range(0x7E3000, 0x7E3200)))
        q.add('negative_dma_source_and_destination_equal_partial_snapshot',
              bytes(row[4] for _, row in palette_sources) == start[PALETTE]
              and bytes(row[4] for row in cgram) == start[PALETTE])
        q.add('negative_dma_each_source_paired_with_cgram_write', all(i + 1 < len(job_transfers)
              and job_transfers[i + 1][3:6] == [0x2122, row[4], 1] for i, row in palette_sources))
        q.add('negative_dma_occurs_inside_delay', all(summary['start_clock'] < row[6]
              < summary['end_clock'] for row in job_transfers))
    else:
        q.add('valid_excludes_partial_palette_consumer', not interrupt_palette and not job_transfers)

    later_gate = [row for row in publication if row[1] == GATE_READ and row[2] == 0x17
                  and not row[4] and row[9] > summary['end_clock']]
    next_gate = later_gate[0]
    q.add('next_nmi_only_after_five_jobs_complete', next_gate[3] == 0x81 and next_gate[6] == 1
          and next_gate[7] == 10 and next_gate[8] == 0)
    publications = [row for row in publication if row[1] == PUBLISH and row[2] == 0x17
                    and row[3] == 0x81 and row[4] == 1 and row[6] == 0 and row[7] == 10
                    and row[8] == 0 and summary['end_clock'] < row[9] < next_gate[9]]
    q.add('original_caller_publishes_after_all_jobs', len(publications) == 1)
    target_boundaries = [row for row in boundaries if row[0] == 6]
    q.add('target_root_return_record', len(target_boundaries) == 1
          and target_boundaries[0][2:10] == cmeta['entry']
          and target_boundaries[0][10:18] == cmeta['exit']
          and target_boundaries[0][18:] == [RETURN, RETURN])
    q.add('no_open_job_or_other_interrupt', observer['final_job_active'] is False
          and observer['irq_entries'] == observer['irq_during_bridge'] == 0
          and observer['nmi_during_bridge'] == 1)
    save_audit(src, control, q)
    result = q.report()
    result['counts'] = {'inserted_nop_fetches': ea_reads, 'original_output_byte_stores': len(stores),
        'native_nmis_during_delay': summary['nmi_during_delay'],
        'partial_prefix_changed_bytes': prefix_changed, 'partial_suffix_stale_bytes': suffix_stale,
        'interrupt_palette_read_bytes': len(interrupt_palette), 'cgram_write_bytes': len(cgram),
        'total_active_job_transfer_events': len(job_transfers),
        'delay_master_clocks': summary['end_clock'] - summary['start_clock']}
    result['artifact_sha256'] = src.hashes
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ['control', 'valid', 'early', 'out']:
        parser.add_argument('--' + name, required=True)
    args = parser.parse_args()
    control, valid, early = (Inputs(getattr(args, name)) for name in ['control', 'valid', 'early'])
    report = {'schema': 'ff6-finite-native-nmi-phase-audit-v1', 'scope':
        'One natural job with bounded test-injected latency and explicit early-publication fault; '
        'not live SA-1 integration, timing prediction, or exhaustive phase coverage.'}
    try:
        report['valid'] = audit_one(valid, control, False)
        report['early'] = audit_one(early, control, True)
        q = Checks()
        q.add('matched_partial_start_snapshot', valid.raw('.phase-start.wram') == early.raw('.phase-start.wram'))
        vs, es = valid.js('.phase-summary.json'), early.js('.phase-summary.json')
        q.add('matched_start_clock_and_requested_delay', vs['start_clock'] == es['start_clock']
              and vs['start_frame'] == es['start_frame'] and vs['requested_nops'] == es['requested_nops'])
        report['paired_controls'] = q.report()
        report['control_artifact_sha256'] = control.hashes
        report['passed'] = all(report[key]['passed'] for key in ['valid', 'early', 'paired_controls'])
    except (OSError, ValueError, KeyError, IndexError, TypeError) as exc:
        # Avoid leaking filenames, raw parser content, or payload values.
        report['passed'] = False
        report['input_error_type'] = type(exc).__name__
        report['input_error'] = 'Required evidence missing, incomplete, or malformed.'
    out = Path(args.out)
    out.write_text(json.dumps(report, indent=2, sort_keys=True) + '\n')
    print(json.dumps({'passed': report['passed'], 'input_error_type': report.get('input_error_type')}))
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
