# Original next-NMI boundary contract

Read-only trace analysis. No emulator was run. No source ROM or byte payload was
published. All generated work is confined to this directory.

## Integrity result

All 47,610 recorded WRAM reads match the initial full WRAM dump plus all recorded
CPU WRAM writes, across 71,823 steps and 80,721 CPU byte events. Instruction and
operand fetches were not recorded and are not counted as verified reads. The
anchor dump clock and all nine logged CPU register fields match trace entry.
All 17 observed GDMA transfers are forward WRAM-to-PPU; no HDMA activation and
no CPU/GDMA access to the WRAM data port were observed.

## Execution inputs (private)

- `private/first-wide-entry-wram.bin`: 131,072 bytes immediately before step 10520
- `private/after-oam-return-wram.bin`: 131,072 bytes immediately before step 32544
- `private/before-accepted-nmi-wram.bin`: 131,072 bytes immediately before step 34589
- `private/boundary-contract.json`: exact entry/exit registers, initial stack
  above SP $1df2, ordered instruction paths, original CPU byte events, and MMIO
  reads, organized into six contiguous sections
- `private/accepted-nmi-step34784-trigger-wram.bin` and
  `private/accepted-nmi-step34813-trigger-wram.bin`: full WRAM at exact DMA triggers
- `private/accepted-nmi-step34784-ch0.bin`: 544 bytes, source $7e3c00, PPU $2104
- `private/accepted-nmi-step34784-ch1.bin`: 512 bytes, source $7e2200, PPU $2122
- `private/accepted-nmi-step34813-ch0.bin`: 56 bytes, source $7e2c00,
  alternating PPU $2118/$2119

Each expected DMA payload includes byte-indexed last-writer provenance in the
private JSON. Provenance phase labels refer to timeline intervals, not CPU
ownership assertions. Source movie input values were supplied by the parent;
they were not independently decoded in this analysis.

## Original CPU sections

1. Post-OAM through busy clear: steps [32544, 32722), 178 instructions, 4,800 CPU MC
2. Restore and RTI: [32722, 32730), 8 instructions, 268 CPU MC
3. Main work until accepted NMI: [32730, 34589), 1,859 instructions, 58,136 CPU MC
4. Accepted NMI dispatch: [34589, 34590), 60 CPU MC
5. Accepted NMI prelude before next wide caller: [34590, 34924), 334 instructions,
   9,880 CPU MC plus 8,936 DMA MC
6. Next wide caller JSL: [34924, 34925), 1 instruction, 62 CPU MC

The first RTI resumes at $0081c7; accepted NMI handler starts at $008223; the next
wide caller is $00829e. None of the 83 relocated instruction sites or 2 arithmetic
patch sites overlaps any opcode PC in the entire continuation.

The private register image after section 5 is immediately before the caller JSL.
The image after section 6 is immediately before the next wide entry. These are
distinct endpoints. The original intervening main work is real CPU execution;
omitting it would not be the original ordered continuation.

## Reproduction and reports

Run `extract_boundary_contract.py`, then `verify_boundary_contract.py`, through
the parent's `run_bounded.py` with new resource record names. Each run is bounded
to one CPU core, nice 10, 90 seconds wall/CPU time, and 2 GiB address space.

`evidence/boundary-contract-summary.json` contains count, address, clock, and hash
aggregates. `evidence/verification-summary.json` checks artifact hashes and the
earlier independently extracted sparse first-job contract against full snapshots.
`resources/extract-v3.json` records the final extraction run. The schema-inspection
log contains raw registers and remains under `private/`.

This establishes trace-consistent RAM versions and an observed consumer contract.
It does not establish independent CPU, peripheral, interrupt, or timing equivalence.
