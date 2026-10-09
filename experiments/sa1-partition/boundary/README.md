# Gradius III: actual retained-tail and next-NMI consumer closure

This bounded, private-ROM replay closes the sampled CPU/SA1 interface through
original retained S-CPU work and the next real PPU-triggered NMI/DMA consumer.
It is not an uninterrupted full-game conversion, visual comparison, or hardware
measurement. The source is original Gradius III JP with the parent's 83 relocation
sites and arithmetic adapter, plus self-authored bootstrap/interface code.

## Final result

`evidence/final-verified.json` passes observer A/off/A with identical full RAM and
serialized emulator states. Official bsnes and all CPU/SA1 settings are pinned by
the parent experiment. Every process is limited to one CPU core, nice 10, 90 seconds,
2 GiB address space, and no runtime network. No limit was reached.

The launch deliberately waits for a cold PPU Vblank rise and fall. The polling
prefix exits at master cycle 357,416, vertical counter 0 / horizontal counter 48.
After 364 MC of setup, the timed interface starts at 357,780, v=0 / h=412.
These counters use bsnes master-clock units, not screen pixel coordinates.

- Actual sparse input/output copies, dynamic registers, SA1 computation, mailbox,
  DMA-register restoration and caller RTL: **298,276 MC**.
- SA1 wide + OAM computation including intervening JSL: **206,948 MC**.
- Interface completion: 656,056; trampoline to original tail: 32 MC.
- Original busy clear: **661,048**; retained work from original tail entry: 4,960 MC
  (4,800 original trace CPU MC plus 160 MC modeled refresh).
- Next accepted NMI handler entry: **664,348**; **3,300 MC after busy clear**.
- Next original wide-caller location: 683,740, before executing that next job.

The 3,300 MC is a clear-to-handler interval in this explicit controlled phase.
It is not an exact NMI-edge slack measurement, the earlier frozen 326,350-MC
budget margin, or a guarantee for all launch phases.

## Equivalence and ownership checks

The original 186-instruction retained tail/restore/RTI and the subsequently
executed 92-instruction main-loop prefix match their source PCs and every logged
architectural register. The next NMI occurs earlier within the ordinary main loop
than in the historical slow trace. Its interrupted stack depth and saved flags
therefore legitimately differ; the next caller's stack is five bytes deeper.
Do not claim identical historical interrupt entry or full-machine trajectory.

The original next-NMI prelude executes all 334 expected opcode PCs. Its resulting
work registers match the source caller ABI, with the phase-dependent stack delta
explicitly recorded. All **1,112 actual forward DMA writes** match source address,
PPU target and data byte: OAM 544, palette 512, tile 56. Palette comparison includes
unchanged bytes, reconstructed from the full trace-consistent WRAM snapshot.

Full S-CPU WRAM is checked against the initial snapshot, selected consumer exports,
and source writes actually executed in the tail/main-prefix/NMI prelude. The only
excluded CPU stack bytes are $1de6-$1dff. All BW-RAM is checked. IRAM is checked
except the SA1 private stack $01d5-$01ef. The 7,071-byte private helper occupies
$7f8000-$7f9b9e only; no whole-bank padding is installed. This is disjoint from
all sampled original CPU/DMA uses. Original source stack above SP $1df2 is retained.
Cold reset's three stack writes are restored before measurement.

`evidence/final-busy-negative.json` replaces only the original two-byte busy-clear
instruction with NOPs. Computation/interface still finish with correct BW-RAM,
but subsequent NMIs observe busy, emit none of the expected DMA, and never reach
the next wide caller within the four-frame bounded observation. This verifies
that the positive consumer outcome depends on the actual busy-clear boundary.
Exit code 6 is the expected negative-test outcome, not a resource timeout.

## Reproduction and source

Run `build.py <fresh-tag>` once (or `<fresh-tag> harness` to rebuild only frontend),
then `check_boundary.py <fresh-tag>`. Use `negative` as a final argument for the
busy-clear negative. Each compiler/linker/emulator invocation calls the parent's
`run_bounded.py`. Fresh tags avoid overwriting resource records.

`source/passive-boundary-dma.patch` is incremental to the parent's partition
upstream. It adds only a nullable static callback after an already-executed
forward DMA write, with no extra emulated access. The frontend records raw private
trace details; only aggregate checks and hashes are eligible for publication.
`contract/` contains the independently extracted source-contract verifier.

Private ROMs, snapshots, register logs, raw DMA payloads, executables and object
files must not be published. `publication-allowlist.json` is the exact allowed
boundary source/aggregate/resource list. No broader full-game or hardware claim
is supported: PPU state starts cold/forced blank, the SPC executes the harness
stub, WRAM-port ownership is explicit, and official bsnes arithmetic latency
and arbitration limits remain those documented in the parent experiment.
