# FF6 finite native-NMI phase challenge: independent read-only review

Historical review of completed v02/v03 runs. Final v04 includes an across-delay register invariant, rejects nonzero final interrupt depth in the executable, and corrects the unfinished-run NMI counter. The final fresh reproduction passes the same independent checker (see phase-challenge.json).

## Verdict

The specific job 6 / before ninth store at `7E7346` / 30,000-NOP challenge is credible and its recorded positive and negative controls establish the intended finite publication result. No blocking implementation defect was found for this exact configuration. This review ran no emulator or build and changed no repository files; it inspected the source and completed artifacts.

The valid run shows a real native NMI occurring while eight of sixteen palette words are complete, with gate 0 excluding the partial palette from the consumer. The early-publication fault shows the same NMI copying the demonstrably mixed palette to CGRAM after the explicit gate 81 injection. This is evidence for the original publication protocol under this added-latency challenge, not evidence of a live SA-1 adapter, SA-1 interrupt behavior, a measured SA-1 speedup, or exhaustive phase safety.

## Why the execution ordering works

- Pinned `cpu.cpp` lines 50–80 call before/instruction/after only on the ordinary-instruction branch. Native interrupt servicing is a separate branch on a later `CPU::main` call.
- `phaseAfter` therefore restores opcode 91 and rewinds PC to `7E7346` before native interrupt entry reads and pushes the return PC.
- The NOP uses the original instruction implementation and timing/last-cycle interrupt pipeline. It does not synthesize an interrupt or directly advance/reset PPU state.
- The implementation counts one selected visit and has a one-shot started/finished lifecycle. Version 03 also compares each pre-NOP register state to the initially suspended state, requires identical start/end register arrays, and rejects nonzero final interrupt depth. It restores only the temporary opcode byte and PC, not the register state across NMI.
- A normal NOP is not an identity operation on bus/timing internals: instruction fetch changes memory-data/address latches, and NMI can add a dummy read. Those effects must remain real, not be reset to baseline.

## Evidence independently checked

Paths below are relative to `sfc-ff6-publication-20261011`.

1. `private/phase-control`: all ten `.input`, `.output`, `.json`, `.bus.tsv`, and `.frames.json` captures match the prior `ff6-all-palette-520` natural captures byte-for-byte.
2. Valid and early runs both report exactly 30,000 requested/executed NOPs, finished true, patched false, final interrupt depth 0, one NMI during the delay, and frame 371 to 372. Their CPU bus logs independently contain exactly 30,000 EA reads at the selected opcode.
3. Both have actual vector reads at `00FFEA/B` yielding `FF10`; native stack pushes preserve the interrupted `7E7346` address. The executed RTI is `7E71EF` (opcode 40), pulling P=06, PCL=46, PCH=73, PBR=7E from `15E3..15E6`. The next instruction callback is at `7E7346`.
4. Removing the 30,000 inserted store-site steps and the native interrupt/trampoline PCs reproduces the original case 5 kernel PC trace exactly. There are exactly 32 original output-byte stores, with original order and correct final palette. Entry/exit register arrays and return PC `7E731E` match the control.
5. Both runs retain the original 157-byte kernel at capture input, phase start, phase end, and root output. Their case 5 input snapshots equal the control.
6. At phase start, words 0–7 equal completed output and words 8–15 equal original input. This is a real value-level mixture: word 1 is newly `0001`, while word 15 is still `0001` and must eventually become `0002`. The palette remains unchanged throughout the delay.
7. Valid: the NMI reads gate 0 at `7E71D5`, writes 0 at `7E71E5`, and produces no palette reads or transfers while job 6 is active. The next NMI observes gate 81 only after job 10 has returned and the caller has published.
8. Early: the NMI reads gate 81, performs 512 sequential DMA source reads at `7E3000..7E31FF`, and pairs every source read immediately with a same-value write to `2122`. All 512 bytes equal the phase-start partial snapshot. Gate is then cleared naturally. The job 6 transfer trace contains 2,112 total A/B events because the gate also enables other frame-data transfers.
9. Final selected palette equals the control in both variants. Whole-WRAM equality is neither expected nor falsely required: valid differs in 11 interrupt-stack residue bytes; early additionally advances the original NMI's timer/counter and has different stack residue.
10. Synthetic save loaded/final/file/reloaded bytes match the control for both runs; save bus reads and writes are zero and there are no unexpected VFS opens. The existing global `unsafe_transfer_or_vbr_accesses` metric counts ordinary DMA triggers even in HiROM mode; its nonzero value here is not evidence of save access.

## Important checker requirements and non-blocking hardening

- Derive the native NMI/RTI proof from vector/stack/trace evidence. A configured handler-PC counter or final depth alone is insufficient.
- Allow the native NMI's gate-zero clear inside the active job. The old natural-run checker deliberately rejects any interrupt or gate write there and cannot be reused unchanged.
- The forced gate write is direct test instrumentation, so it is absent from ordinary CPU-write events. Treat the explicit summary/config/start-clock evidence as an injected state transition, or add a dedicated challenge-event record. Do not misrepresent it as a game instruction write.
- A naive count of original 91 reads at `7E7346` is 17, although only 16 original stores execute: native interrupt entry performs one additional dummy read of the restored opcode. Use instruction/bus grouping and exact output stores to distinguish it.
- `final_interrupt_depth` was only recorded in version 02. This was corrected in version 03, and the independent checker enforces zero depth along with target-root completion, restored code, actual ninth-store resumption, and no unfinished challenge.
- A frame boundary can make `core.run()` return during an instruction (`timing.cpp` lines 133–139), leaving the temporary EA present until the matching after callback. Never accept a truncated run's final snapshot merely because the frame budget elapsed. The completed runs reviewed here are not truncated.
- Hash the challenge configuration, binary, source, start/end snapshots, and logs separately from passive captures. Do not silently filter intervention events out of the sole authoritative trace.
- Gate 81 publishes more than palette data. This negative control demonstrates the existing consumer can ingest incomplete frame data; it does not establish correctness of other frame buffers under the fault.

## Minimal alternatives

A bounded naturally selected job nearer VBlank avoids artificial code mutation but may not produce overlap. A finite NOP trampoline in verified-unused WRAM can avoid repeatedly replacing the kernel byte, but introduces extra code storage and a different NMI return address; it is not clearly simpler. Directly setting NMI flags, manually invoking the handler, WAI substitution, or stepping PPU time while suppressing the CPU would provide weaker or different evidence. The present bounded real-instruction perturbation is reasonable when explicitly labeled as a test intervention.

## Reusable checker and version 03 validation

- `../../../experiments/sa1-profile-runtime/tools/check_ff6_phase_challenge.py`: `--control`, `--valid`, `--early`, `--out`; requires explicit version 03 register evidence. All four arguments are required. The JSON aggregate emits only booleans, counts/timing, and artifact SHA-256, never raw payload bytes or register arrays.
- `independent-review/v03-checks.json`: both positive and negative traces passed all independent checks.
- `../../../experiments/sa1-profile-runtime/tools/check_ff6_phase_artifact_faults.py`: same four arguments; all four artifact mutants were rejected: wrong NOP count, unfinished/patched summary, one missing CGRAM write, one altered partial-snapshot byte. Original artifacts were untouched.
- `independent-review/v03-artifact-rejections.json`: passing rejection-test aggregate.
- Save validation compares loaded/entry/exit/final/file/reloaded snapshots to the control and requires file=final=reloaded, without claiming that cold boot preserves the initial synthetic seed.

## Selected version 02 evidence hashes

- Probe executable used by all three runs: `a1b4e89d62ff42e235786691431a33571d3d12853b42ac4786f2cff9e2be4d31`
- Valid case 5 bus: `b80d7a9806d9308bb635ccfa08334c3862730cb1339390ac4e3994f4a9d0fae8`
- Valid phase summary: `da4fe4a625a99c1417e675c9cbec29630556895c65fb1162b904292b8317f7e4`
- Early case 5 bus: `4dd713f1c4c4d7b7a2fd40f27ceea908531fe401e330ac885ae7f45d229e47bb`
- Early job transfers: `8c3c609b567e13020ba87f00651d93fd5b6e75aaa5e1990d0862e5414f2e1149`
- Early phase summary: `4ef367d8e070b2e4ba5647fc346cc35b4c4fdd81cd25bae48dd64729f46d0ae2`
