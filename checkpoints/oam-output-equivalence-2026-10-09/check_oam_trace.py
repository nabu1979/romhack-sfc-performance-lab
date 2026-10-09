"""Bounded checker for an existing passive watch; no emulator/state changes."""
import hashlib
import json
import re
from pathlib import Path

CAP = 4096
LOW, HIGH = 0x7E3C00, 0x7E3E1F
LINE = re.compile(r'\[ww\] pc=([0-9a-f]{2}):([0-9a-f]{4}) ([0-9a-f]{6}) <= ([0-9a-f]{2}) clk=(\d+)')


def require(condition, message):
    if not condition:
        raise ValueError(message)


def normalized_watch_offset(address):
    bank, off = address >> 16, address & 0xFFFF
    if bank in (0x7E, 0x40):
        return off
    if (bank & 0x7F) < 0x40:
        if off < 0x2000:
            return off
        if 0x6000 <= off < 0x8000:
            return off - 0x6000
        if 0x2100 <= off < 0x4400:
            return off
    return None


def parse_trace(text):
    require(len(text.encode()) <= 1024 * 1024, 'trace exceeds byte bound')
    require(not text or text.endswith('\n'), 'truncated final line')
    lines = text.splitlines()
    require(len(lines) < CAP, 'watch record cap reached; refuse reconstruction')
    records = []
    last = -1
    for line in lines:
        match = LINE.fullmatch(line)
        require(match is not None, 'malformed or unexpected trace line')
        address, value, clock = int(match[3], 16), int(match[4], 16), int(match[5])
        offset = normalized_watch_offset(address)
        require(offset is not None and 0x2180 <= offset <= 0x3E1F, 'record outside configured watch range')
        require(clock >= last, 'nonmonotonic trace clock')
        last = clock
        records.append((address, value, clock))
    return records


def qualify_job(job, records):
    require(job['end'] is not None, 'incomplete job')
    start, end = job['start']['master_clock'], job['end']['master_clock']
    require(start < end, 'invalid job clock range')
    require(job['sequence_at_end'] == ((job['sequence_at_start'] + 1) & 0xFFFF), 'unexpected sequence advance')
    delta = job['measured_deltas']
    require(delta['accounting_matches'] and delta['accounting_residual_master_cycles'] == 0, 'cycle accounting failed')
    require(delta['elapsed_master_cycles'] == end - start, 'elapsed cycle conservation failed')
    require(sum(delta[k] for k in ('cpu_master_cycles', 'gdma_master_cycles', 'hdma_master_cycles')) == end - start, 'component cycle conservation failed')
    inside = [record for record in records if start <= record[2] < end]
    ports = [r for r in inside if ((r[0] >> 16) & 0x7F) < 0x40 and (r[0] & 0xFFFF) == 0x2180]
    oam = [r for r in inside if LOW <= r[0] <= HIGH]
    final = {address: value for address, value, clock in oam}
    missing = [address for address in range(LOW, HIGH + 1) if address not in final]
    reasons = []
    if delta['gdma_master_cycles'] or delta['hdma_master_cycles']:
        reasons.append('DMA_or_HDMA_inside_job')
    if ports:
        reasons.append('WRAM_data_port_write_inside_job')
    if missing:
        reasons.append('incomplete_per_job_byte_coverage')
    result = {'index': job['index'], 'sequence_start': job['sequence_at_start'], 'sequence_end': job['sequence_at_end'], 'start': job['start'], 'end': job['end'], 'management_sha256': job['result_sha256'], 'oam_writes': len(oam), 'distinct_oam_bytes': len(final), 'missing_addresses': [f'{a:06x}' for a in missing], 'port_writes': len(ports), 'gdma_delta': delta['gdma_master_cycles'], 'hdma_delta': delta['hdma_master_cycles'], 'qualified': not reasons, 'rejection_reasons': reasons, 'oam_sha256': None}
    output = None
    if not reasons:
        output = bytes(final[address] for address in range(LOW, HIGH + 1))
        require(len(output) == 544, 'output length mismatch')
        result['oam_sha256'] = hashlib.sha256(output).hexdigest()
    return result, output


def load_capture(directory):
    directory = Path(directory)
    report_raw = (directory / 'report.json').read_bytes()
    require(len(report_raw) <= 2 * 1024 * 1024, 'report exceeds byte bound')
    report = json.loads(report_raw)
    require(report['work_probes']['failure'] is None, 'probe failed')
    require(report['settings']['core'] == 'fast' and report['settings']['region'] == 'ntsc', 'unexpected machine configuration')
    require(report['summary']['accounting_matches_observed_clock'], 'capture cycle accounting failed')
    records = parse_trace((directory / 'stderr.log').read_text())
    require(not records or records[0][2] >= report['initial_state']['master_clock'], 'pre-anchor write record')
    rows, outputs = [], {}
    for job in report['work_probes']['jobs']:
        if job['end'] is None:
            continue
        row, output = qualify_job(job, records)
        key = (row['sequence_start'], row['sequence_end'])
        require(key not in outputs, 'duplicate sequence pair')
        rows.append(row)
        outputs[key] = output
    return report, records, rows, outputs


def compare_outputs(a, b):
    require(a is not None and b is not None and len(a) == len(b) == 544, 'comparison requires two qualified full buffers')
    return [f'{LOW + index:06x}' for index in range(544) if a[index] != b[index]]
