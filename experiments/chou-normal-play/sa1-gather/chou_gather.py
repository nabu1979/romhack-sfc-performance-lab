#!/usr/bin/env python3
"""Private, title-specific, bounded S-CPU OAM input descriptor gather.

No DMA and no game-memory stores occur here. Call after original CPU culling,
while the SA-1 worker is idle; consume descriptors only when carry is clear.
The caller owns context preservation, DMA, mailbox publication and fallback.
"""
from dataclasses import dataclass
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'repo/experiments/sa1-profile-runtime/tools'))
from core import Code

LIST_BASE = 0x11B1
LIST_OFFSETS = (0, 0x60, 0xC0, 0x120, 0x180, 0x1A8, 0x1D0, 0x1F8)
LIST_CAPACITIES = (48, 48, 48, 48, 20, 20, 20, 20)
COUNT_BASE = 0x13D1
RECORD_BASE, RECORD_LAST, RECORD_BYTES = 0x043C, 0x1170, 0x41
DESCRIPTORS = 0x3280
# Absolute bank-$00 S-CPU addresses. Their SA-1 I-RAM offsets are minus $3000.
SCRATCH = {
    'count': 0x3220, 'total_bytes': 0x3222, 'descriptor_bytes': 0x3224,
    'list_cursor': 0x3226, 'list_left': 0x3228, 'object_ptr': 0x322A,
    'frame_ptr': 0x322C, 'frame_bytes': 0x322E, 'alignment': 0x3230,
    'status': 0x3232,
}
ERRORS = {0: 'success', 1: 'list_count', 2: 'record_pointer',
          3: 'frame_header_pointer', 4: 'zero_frame_count',
          5: 'frame_count_budget', 6: 'frame_source_wrap',
          7: 'descriptor_budget', 8: 'byte_budget', 9: 'frame_below_minimum'}
# Includes Arthur's activity flag even when Arthur is inactive. These are input
# recommendations; the parent decides how to copy scalar data to its mapping.
FIXED_RANGES = ((0, 0x46), (0x02C3, 1), (0x0344, 2), (0x0374, 5),
                (0x043C, 1), (0x11B1, 0x240), (0x14C4, 1),
                (0x15DD, 2), (0x15E1, 2), (0xF100, 0x220))
FIXED_BYTES = sum(n for _, n in FIXED_RANGES)

@dataclass(frozen=True)
class GatherResult:
    success: bool
    descriptors: tuple
    total_bytes: int
    error: int = 0
    detail: str = ''

    @property
    def count(self):
        return len(self.descriptors)

    def packed(self):
        return b''.join(a.to_bytes(2, 'little') + n.to_bytes(2, 'little')
                        for a, n in self.descriptors)


def _limits(byte_budget, max_descriptors, reserved_bytes, minimum_frame_address):
    if not isinstance(minimum_frame_address, int) or not 0 <= minimum_frame_address <= 0xFFFF:
        raise ValueError('minimum_frame_address must be a 16-bit integer')
    if not (0 <= reserved_bytes <= byte_budget <= 0x4000):
        raise ValueError('Require 0 <= reserved_bytes <= byte_budget <= $4000')
    if not (2 <= max_descriptors <= 96):
        raise ValueError('Descriptor capacity must be 2..96')
    return byte_budget - reserved_bytes


def reference_gather(wram, *, byte_budget=4000, max_descriptors=64,
                     reserved_bytes=0, minimum_frame_address=0):
    """Read an OAM-entry image (CPU culling already applied).

    Lengths/counts are words except the eight list counts and Arthur activity.
    No semantic object rejection is reproduced: unused malformed frames cause
    conservative fallback. A rejected result exposes no valid descriptors.
    total_bytes counts dynamic transfers only; reserved_bytes is charged first.
    Set minimum_frame_address=$2000 when worker-adjusted low-BW-RAM fields
    could otherwise alias sprite-frame bytes. This is checked before header read.
    """
    budget = _limits(byte_budget, max_descriptors, reserved_bytes, minimum_frame_address)
    if len(wram) < 0x10000:
        raise ValueError('Need at least bank $7E (65536 bytes)')
    u16 = lambda a: int.from_bytes(wram[a:a+2], 'little')
    descriptors, total = [], 0
    class Reject(Exception):
        pass
    def reject(code, detail):
        raise Reject(code, detail)
    def record(ptr):
        nonlocal total
        if not RECORD_BASE <= ptr <= RECORD_LAST or (ptr-RECORD_BASE) % RECORD_BYTES:
            reject(2, f'record ${ptr:04X}')
        frame = (u16(ptr + 0x0A) + u16(ptr + 0x0C)) & 0xFFFF
        if frame < minimum_frame_address:
            reject(9, f'frame ${frame:04X} below ${minimum_frame_address:04X}')
        if frame == 0xFFFF:
            reject(3, f'header ${frame:04X}')
        n = u16(frame)
        if not n:
            reject(4, f'frame ${frame:04X}')
        if n > max(0, (budget - 2) // 8):
            reject(5, f'frame ${frame:04X}, count {n}')
        length = 2 + 8*n
        if frame + length > 0x10000:
            reject(6, f'frame ${frame:04X}, bytes {length}')
        if len(descriptors) + 2 > max_descriptors:
            reject(7, f'descriptors {len(descriptors)+2}')
        if total + RECORD_BYTES + length > budget:
            reject(8, f'dynamic bytes {total+RECORD_BYTES+length}')
        descriptors.extend(((ptr, RECORD_BYTES), (frame, length)))
        total += RECORD_BYTES + length
    try:
        if wram[RECORD_BASE]:
            record(RECORD_BASE)
        for group, (off, capacity) in enumerate(zip(LIST_OFFSETS, LIST_CAPACITIES)):
            count = wram[COUNT_BASE + 2*group]
            if count > capacity:
                reject(1, f'group {group}, count {count}, capacity {capacity}')
            for j in range(count):
                record(u16(LIST_BASE + off + 2*j))
    except Reject as e:
        return GatherResult(False, (), 0, e.args[0], e.args[1])
    return GatherResult(True, tuple(descriptors), total)


def oam_input_from_capture(before, after):
    """Reconstruct gather inputs only, not a complete post-cull CPU snapshot.

    Original input supplies objects/frames; output supplies post-cull list data.
    Culling's modified object flags do not enter gather address calculation.
    """
    result = bytearray(before)
    result[0x11B1:0x13F1] = after[0x11B1:0x13F1]
    return result


def emit_gather(c, *, prefix='chou_gather', byte_budget=4000,
                max_descriptors=64, reserved_bytes=0, return_opcode=0x60,
                minimum_frame_address=0):
    """Append callable 65816 code to an existing core.Code object.

    Set c.base to the ROM bank-local origin before calling c.finish(). Internal
    absolute JSR/JMP operands stay in that bank. Entry E=0, D=0, DBR=0; M/X may
    be either width. Exit M16/X16, decimal clear, D/DBR unchanged; A/X/Y/P may
    be clobbered. C=0 means descriptors valid, C=1 means run original OAM.

    Scratch $3220..$3233, descriptors $3280..$33FF, plus ordinary balanced
    S-CPU return-stack traffic. No low-WRAM scratch or hardware register writes.
    On rejection count, total_bytes and descriptor_bytes become zero. Earlier
    private descriptor bytes may remain but must never be consumed on C=1.
    Optional minimum_frame_address rejects lower frames before header reads or
    either descriptor write. Default zero preserves the original emitter bytes.
    """
    budget = _limits(byte_budget, max_descriptors, reserved_bytes, minimum_frame_address)
    if return_opcode not in (0x60, 0x6B):
        raise ValueError('Return must be RTS or RTL')
    s = SCRATCH
    start = len(c.b)
    serial = 0
    def label(n):
        return prefix + '_' + n
    def jsr(n):
        c.absolute_fix.append((len(c.b)+1, label(n)))
        c.emit(0x20, 0, 0)
    def far_branch(op, target):
        nonlocal serial
        serial += 1
        skip = label('skip_' + str(serial))
        c.branch(op ^ 0x20, skip).jump(label(target)).label(skip)
    def reject_unless(op, code):
        # op is the branch that accepts a condition; skip the error trampoline.
        nonlocal serial
        serial += 1
        ok = label('guard_' + str(serial))
        c.branch(op, ok).imm(0xA9, code, 2).jump(label('record_fail')).label(ok)

    c.label(label('entry')).emit(0xC2, 0x30, 0xD8)
    for key in ('count', 'total_bytes', 'descriptor_bytes', 'status'):
        c.addr(0x9C, s[key])
    c.addr(0xAF, 0x7E043C, 3).imm(0x29, 0x00FF, 2)
    c.branch(0xF0, label('no_arthur')).imm(0xA9, RECORD_BASE, 2)
    jsr('record')
    far_branch(0xB0, 'failure')
    c.label(label('no_arthur'))
    for group, (off, capacity) in enumerate(zip(LIST_OFFSETS, LIST_CAPACITIES)):
        c.addr(0xAF, 0x7E0000 + COUNT_BASE + 2*group, 3).imm(0x29, 0x00FF, 2)
        c.imm(0xC9, capacity+1, 2)
        serial += 1
        ok = label('count_ok_' + str(serial))
        c.branch(0x90, ok).imm(0xA9, 1, 2).addr(0x8D, s['status']).jump(label('failure')).label(ok)
        c.addr(0x8D, s['list_left']).imm(0xC9, 0, 2)
        c.branch(0xF0, label(f'group_{group}_done'))
        c.imm(0xA9, LIST_BASE+off, 2).addr(0x8D, s['list_cursor'])
        c.label(label(f'group_{group}_loop')).addr(0xAE, s['list_cursor'])
        c.addr(0xBF, 0x7E0000, 3)
        jsr('record')
        far_branch(0xB0, 'failure')
        c.addr(0xEE, s['list_cursor']).addr(0xEE, s['list_cursor'])
        c.addr(0xCE, s['list_left']).branch(0xD0, label(f'group_{group}_loop'))
        c.label(label(f'group_{group}_done'))
    c.emit(0x18, return_opcode)
    c.label(label('failure'))
    for key in ('count', 'total_bytes', 'descriptor_bytes'):
        c.addr(0x9C, s[key])
    c.emit(0x38, return_opcode)

    c.label(label('record')).addr(0x8D, s['object_ptr'])
    c.imm(0xC9, RECORD_BASE, 2); reject_unless(0xB0, 2)
    c.imm(0xC9, RECORD_LAST+1, 2); reject_unless(0x90, 2)
    # For 0 <= delta <= 52*65, delta is a multiple of 65 iff
    # (delta & 63) == (delta >> 6). Avoid hardware division or O(n) subtraction.
    c.emit(0x38).imm(0xE9, RECORD_BASE, 2).addr(0x8D, s['alignment'])
    c.imm(0x29, 0x003F, 2).addr(0x8D, s['frame_bytes'])
    c.addr(0xAD, s['alignment']).emit(*([0x4A]*6)).addr(0xCD, s['frame_bytes'])
    reject_unless(0xF0, 2)
    c.addr(0xAE, s['object_ptr']).addr(0xBF, 0x7E000A, 3)
    c.emit(0x18).addr(0x7F, 0x7E000C, 3).addr(0x8D, s['frame_ptr'])
    if minimum_frame_address:
        c.imm(0xC9, minimum_frame_address, 2); reject_unless(0xB0, 9)
    c.imm(0xC9, 0xFFFF, 2); reject_unless(0xD0, 3)
    c.emit(0xAA).addr(0xBF, 0x7E0000, 3)
    reject_unless(0xD0, 4)
    c.imm(0xC9, max(0, (budget-2)//8)+1, 2); reject_unless(0x90, 5)
    c.emit(0x0A, 0x0A, 0x0A, 0x18).imm(0x69, 2, 2).addr(0x8D, s['frame_bytes'])
    c.emit(0x3A, 0x18).addr(0x6D, s['frame_ptr'])
    reject_unless(0x90, 6)
    c.addr(0xAD, s['count']).imm(0xC9, max_descriptors-1, 2)
    reject_unless(0x90, 7)
    c.addr(0xAD, s['total_bytes']).emit(0x18).addr(0x6D, s['frame_bytes'])
    c.imm(0x69, RECORD_BYTES, 2).imm(0xC9, budget+1, 2)
    reject_unless(0x90, 8)
    c.addr(0x8D, s['total_bytes']).addr(0xAE, s['descriptor_bytes'])
    c.addr(0xAD, s['object_ptr']).addr(0x9D, DESCRIPTORS)
    c.imm(0xA9, RECORD_BYTES, 2).addr(0x9D, DESCRIPTORS+2)
    c.addr(0xAD, s['frame_ptr']).addr(0x9D, DESCRIPTORS+4)
    c.addr(0xAD, s['frame_bytes']).addr(0x9D, DESCRIPTORS+6)
    c.emit(0x8A, 0x18).imm(0x69, 8, 2).addr(0x8D, s['descriptor_bytes'])
    c.addr(0xEE, s['count']).addr(0xEE, s['count']).emit(0x18, 0x60)
    c.label(label('record_fail')).addr(0x8D, s['status']).emit(0x38, 0x60)
    return {'entry_offset': start, 'bytes': len(c.b)-start,
            'scratch_cpu': [0x3220, 0x3234], 'descriptors_cpu': [0x3280, 0x3400],
            'max_descriptors': max_descriptors, 'byte_budget': byte_budget,
            'reserved_bytes': reserved_bytes, 'dynamic_byte_budget': budget,
            'scratch': dict(SCRATCH), 'errors': dict(ERRORS),
            'return_opcode': return_opcode, 'minimum_frame_address': minimum_frame_address}


def build_gather(*, base=0x9000, **kwargs):
    c = Code(); c.base = base
    metadata = emit_gather(c, **kwargs)
    data = bytes(c.finish())
    if base + len(data) > 0x10000:
        raise ValueError('Gather routine crosses its ROM program bank')
    metadata['labels'] = dict(c.labels)
    return data, metadata
