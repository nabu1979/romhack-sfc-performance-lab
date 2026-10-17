# Stage 9 escape: final APU memory audit

Read-only static analysis of the existing 600-frame source, same-layout SlowROM control, and FastROM final states. No emulator was run and no ROM or repository was modified. Artifacts contain no ROM or APURAM payload bytes.

## Result

Source and control final states are byte-identical. Source versus FastROM APURAM differs at 25 addresses, all within $0010–$035C. The entire range $035D–$FFFF is byte-identical. Exact addresses and range SHA-256 hashes are in stage9-escape-memory-audit.json. DSP registers differ at 13 addresses.

These observations support preservation of the upper APURAM content at the final checkpoint. They do not establish identical accepted upload histories, all payload identity, audible equality, or harmlessness of all differences. The low-address roles remain unidentified. DSP differences may involve playback phase and game-event timing, which this static analysis does not resolve.

## Offset derivation

Pinned bsnes state identifies serializer version 115.1, length 287612 bytes, synchronized=true at byte 536, fastPPU=false at byte 537. Header length is 538 bytes (4+4+16+512+1+1).

System::serializeAll serializes CPU, SMP, PPU, then DSP. This manifest is plain LOROM without coprocessors. Controller and expansion serializers are empty, and synchronized saves omit thread stacks. DSP therefore occupies the final 82568 bytes:

- APURAM: uint8[65536] = 65536 bytes
- samplebuffer: int16[8192] = 16384 bytes
- clock: int64 = 8 bytes
- SPC_DSP state: 640 bytes

APURAM starts at 287612 - 82568 = 205044 = 0x320F4; its exclusive end is 270580. The tail sum reaches exactly 287612. DSP internal-state storage starts at 286972 and its first 128 bytes are DSP registers per SPC_DSP::copy_state.

Source SHA-256 fingerprints for the serializer files and manifest are included in stage9-escape-memory-audit.json. This is a layout-specific static derivation, not a universal state parser; re-audit if the build or cartridge changes.

## Reproduce

Run: python audit_stage9_memory.py /workspace/scratch/879b949cdddc/goemon-release-validation

The script only reads existing sources and state files and emits JSON to stdout. It does not launch bsnes or modify its inputs.

## Existing trace audit

audit_stage9_trace.py reproduces the NMI, branch, state, video alignment, and normalized APU comparisons; stage9-escape-trace-audit.json contains counts, indices, source hashes, and only the first/last small protocol examples, not the transfer payload.

The NMI started at f219 finishes at f222 in source (1,077,658 master clocks) versus f221 in Fast (1,070,464). The f222 normal/busy difference occurs in transition state8, with ordinary gameplay dispatch still at42. All busy branches use flag $003C=1, in states17/7/8; none use explicit-wait flag $0080 or ordinary state10. State9 starts at source f231 versus Fast f230; state10 at f264 versus f263; ordinary dispatch resumes at f265 versus f264. Fast f232–263 video matches source f233–264 exactly (32/32). Both end in mode6/state10/scene_kind3, with play dispatch377 versus378. This supports a transition timing saving, not demonstrated active-gameplay slowdown relief.

APU normalized sequences contain2433/2434 operations. Sequence alignment identifies7 single-operation insertion/deletion sites in f117–149, all involving $2142/$2143 pairs. $2140/$2141 value sequences match, and the final2201 normalized operation values match after alignment. These early differences precede f222; later input timing is insufficient to explain them. CPU-side write repetition or transfer-boundary behavior is plausible but unproven without accepted-write/ACK evidence. The static APURAM finding above adds evidence at the final checkpoint but does not close that gap.

Reproduce trace summary: python audit_stage9_trace.py /workspace/scratch/879b949cdddc/goemon-release-validation
