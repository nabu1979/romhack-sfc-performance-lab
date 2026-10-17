# Lantern encounter: read-only APU audit

Existing180-frame source/Fast traces and final states only; no replay, emulator, observer, or ROM changes.

Raw APU writes103418/104912 normalize to933/932 operations. The net count differs by1, but this is not a single edit: alignment finds11 insertion/deletion/replacement regions during frames60–77. Every edited operation is a$2142/$2143 pair. The$2140/$2141 value sequences are identical. After source index101 / Fast index100, all remaining832 normalized values match. This is consistent with transfer-boundary/repetition differences but does not prove accepted-write timing or history.

Final APURAM is identical across all65536 bytes, not just an upper range. Final DSP register128-byte contents are also identical. Results include range hashes and source fingerprints without any ROM/APURAM payload. Selected video/DMA/game-state comparison counts are independently recomputed in results.json.

The APURAM offset is205044 (0x320F4): state length287612 minus final DSP payload82568 (65536 APURAM +16384 samplebuffer +8 clock +640 internal-state storage). Header validates synchronized serializer115.1 and normalPPU. The fixed plain-LOROM layout has no coprocessors and empty controller/expansion serializers; synchronized states omit thread stacks. Source hashes are recorded.

Identical final memory is strong checkpoint evidence, not an accepted-upload-history or audible-equivalence test. No listening occurred and no overall release pass is asserted.

Reproduce: python analyze.py /workspace/scratch/879b949cdddc/goemon-release-validation
