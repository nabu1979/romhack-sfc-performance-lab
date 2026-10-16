# Private Chou OAM input gather

This module builds and validates an input transfer manifest after the original
S-CPU culling routine and before the SA-1 OAM job is published. It contains no
original game instructions, ROM patches, DMA, worker publication, or copyback.
The local fixture test independently builds a private owner-ROM test image.

## Integration

Import `emit_gather` from `chou_gather.py`, append it to the parent's `core.Code`
object, and call its entry by same-bank JSR (default RTS). `return_opcode=0x6B`
selects RTL for an external JSL entry. Set `Code.base` normally; internal JSR/JMP
fixups resolve through the existing `absolute_fix` list. The current code is
753 bytes by default, or 764 bytes with a nonzero frame lower bound,
excluding the parent's caller or DMA loop.

Entry: native mode, D=$0000, DBR=$00, worker idle. M/X may be either width.
Exit: M16/X16, decimal clear; D/DBR unchanged; A/X/Y/P may be clobbered. A balanced
ordinary S-CPU return stack is used. The parent preserves the original caller.

- Carry clear: descriptors are valid and can be DMA-copied from WRAM bank $7E
  to the same offsets in BW-RAM bank $40.
- Carry set: run the original OAM path. Do not consume partial descriptors.
  No DMA, game-memory change, or game publication has occurred in the gather.

The routine uses absolute S-CPU I-RAM aliases only:

| CPU alias | I-RAM offset | Size | Meaning |
|---|---|---|---|
| $3220 | $0220 | word | Dynamic descriptor count |
| $3222 | $0222 | word | Dynamic transfer byte count |
| $3224 | $0224 | word | Descriptor storage bytes, count times four |
| $3226..$3231 | $0226..$0231 | 12 bytes | Private gather temporaries |
| $3232 | $0232 | word | Status: zero success, otherwise error code |
| $3280..$33FF | $0280..$03FF | 384 bytes | Four-byte addr/length descriptors |

Scratch is valid only for this invocation. The parent must not overwrite the
count or descriptor storage before finishing its transfer loop. On rejection,
count, byte count, and descriptor storage byte count are zeroed. Stale private
descriptor contents are intentionally not erased. The status code remains.

`emit_gather(c, byte_budget=4000, max_descriptors=64, reserved_bytes=0,
minimum_frame_address=0)` defaults
to 4,000 decimal dynamic bytes and 64 descriptors. To cap **all** inputs at
4,000 bytes, pass `reserved_bytes=1204` when using the exact fixed ranges below.
The output byte count always reports only dynamic transfers. The maximum
configurable storage capacity is 96 descriptors. Limits are construction-time
constants, not untrusted WRAM inputs.

The live OAM adapter should set `minimum_frame_address=0x2000` when it biases
active BW-RAM list pointers by $6000. This excludes sprite-frame aliases of
worker-mutated low-BW-RAM inputs. The optional bound is checked before reading
the frame header or writing either descriptor. Default zero keeps the original
753-byte emitter unchanged. A too-low frame rejects with status 9. All 30
natural captures also pass with the $2000 bound.

## Input selection and rejection

All eight original count bytes $13D1+2*g are visited, with list starts
$11B1+[0,$60,$C0,$120,$180,$1A8,$1D0,$1F8]. Group capacities are
[48,48,48,48,20,20,20,20], bounded by the next group's start or $13D1.
Arthur's full $41-byte record is selected if byte $043C is nonzero.

Every selected pointer must be in $043C..$1170 and exactly on a $41-byte record
boundary from $043C. This admits Arthur in a list as well, while still proving
all record reads fit below $11B1. Alignment is checked without division: for
this bounded delta, `(delta & 63) == (delta >> 6)` iff delta is a multiple of 65.

The frame pointer is the original 16-bit wrapped sum of object words +$0A and
+$0C. Its **word** header count n is used, and the frame descriptor length is
2+8*n. Zero n is rejected because the original OAM decrement loop would wrap.
A header at $FFFF, oversized count, frame span crossing bank $7E, descriptor
capacity overflow, or total-byte overflow rejects the whole manifest. A frame
ending exactly at $10000 is admitted. Frame-pointer addition itself may wrap,
matching the original arithmetic; the resulting frame span may not wrap.

No object visibility, phase, flag, remaining-OAM-capacity, or rendering logic is
reimplemented. Extra records/frames may be copied. An invalid frame that the
original OAM code would have skipped still causes conservative fallback.
Records and frames are not deduplicated.

Status codes: 1 list count, 2 record pointer, 3 frame-header pointer, 4 zero frame
count, 5 frame count exceeds byte-budget bound, 6 frame source span wraps,
7 descriptor capacity, 8 cumulative bytes, 9 frame below configured minimum.
All nonzero status paths return carry set.

## Capacity proof

Each successful object appends exactly two four-byte descriptors after all
object-level checks. Before append, count+2 must be at most the chosen capacity
(up to 96). Therefore storage is at most 96*4=384 bytes in $0280..$03FF; the
default 64 uses at most 256 bytes. The count is never used as an unchecked
address. Rejected list counts are checked before fetching their pointers.

For each accepted object, record+frame byte cost is charged before either
private descriptor is stored. Total never exceeds byte_budget-reserved_bytes.
The maximum configured budget is $4000, so both the accumulated total and the
next frame length fit the 16-bit arithmetic without addition overflow. Every
record and frame source span fits wholly within the same 64-KiB WRAM bank.
Maximum list iteration and descriptor/byte budgets bound runtime even when
WRAM is corrupt. The lists contain at most 272 entries by span capacity, but a
manifest needing more than the chosen descriptor capacity falls back early.

## Recommended separate fixed inputs

`FIXED_RANGES` exports `(offset,length)` pairs, all source offsets in bank $7E:

- $0000, $0046 bytes (through $0045)
- $02C3, 1 byte
- $0344, 2 bytes
- $0374, 5 bytes (through $0378)
- $043C, 1 byte, even when Arthur is inactive
- $11B1, $0240 bytes (lists, counts, list cursors through $13F0)
- $14C4, 1 byte
- $15DD, 2 bytes and $15E1, 2 bytes
- $F100, $0220 bytes (full old 544-byte OAM)

Total is 1,204 bytes. The parent's relocation decides the device mapping for
scalar inputs; this module does not assume scalar I-RAM versus BW-RAM policy.
Copying $043C when inactive is essential to clear stale Arthur activity in
BW-RAM. Copies of active Arthur also appear among dynamic record transfers.

## Tests and interpretation

`python test_gather.py` runs Python-reference cases and original observed-read
coverage. `python test_gather.py --bsnes` also runs the emitted routine on the
existing, unmodified private bsnes probe. Every run uses a new local `runs_*`
directory; no shared ROM, builder, emulator, or probe is edited.

The 30 natural captures were taken at the combined cull+OAM entry. The test
uses original input objects/frames and the corresponding output's culled lists
and counts. This reconstructs gather's relevant inputs, **not** a complete
post-cull CPU snapshot. The selected +$0A/+$0C pointer words are verified to be
unchanged through those combined jobs. Trace coverage verifies that every
observed nonstack OAM WRAM read is covered by the gathered/fixed inputs.

The real-emulator gather fixture leaves the SA-1 held in reset, tests the S-CPU
machine code and descriptor results, poisons all I-RAM, and verifies only the
allocated I-RAM regions changed. It verifies game-memory preservation except
ordinary caller return-stack traffic. Its timings are gather overhead only;
they do not include transfer, worker, publication, or copyback and do not prove
live-game correctness or performance.

Private source SHA-256:
`514cfb608ef9107739795623973f18ff3aea48eb6c7509e63f957edd10e52378`.
No external ROM or prior human port was used.

## Optional lower-bound regression cases

The suite retains the initial 30 natural and 21 synthetic tests, and adds seven
synthetic lower-bound cases plus all 30 natural captures using the $2000 guard.
Boundary cases include $1FFF rejection, exact $2000 acceptance, $2001
acceptance, a $13E1 list-metadata alias, default-zero compatibility, a custom
$2001 minimum, and rejection after an earlier valid private descriptor pair.
Invalid generator parameters outside 0..$FFFF or noninteger values are rejected.

Current lower-bound validation: all seven new boundary cases passed actual
bsnes, and all 30 natural cases passed the guarded Python reference. The full
guarded-natural emulator repeat was deferred at the parent's request to avoid
contention with broader emulator runs. The original 30+21 full emulator suite
remains valid for the bit-identical default emitter. See
`minimum-guard-summary.json` and `minimum-boundary-bsnes-results.json`.

Use `python test_gather.py --bsnes --guard-boundaries-only` for only seven
new emulator cases, or `--guarded-natural-only` for only the guarded natural
cases when the parent has scheduled that work.
