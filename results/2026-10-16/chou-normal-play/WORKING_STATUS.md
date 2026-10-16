# Final selection: normal-play FastROM v5

Completed 2026-10-16 UTC (2026-10-17 JST). See [final report](FINAL_FASTROM_REPORT.md), [validation](final-fastrom-validation.json), and [continuous confirmation](continuous-validation.json). Final ROM SHA-256: `be1abb3b6e80610bc871757d24853fcc42df9f94f569a41ff1a1a09cb016eff6`. The selected personal build is FastROM, not SA-1. The previously open blank-transition transfer difference is masked before display enable in both control and final ROM; ordinary death/revival and uninterrupted verification are complete within the documented finite scope.

## Historical investigation checkpoints (superseded by the final report)

# Chou Makai-Mura normal-play performance work (in progress)

Owner-supplied Japanese source ROM: SHA-256 514cfb608ef9107739795623973f18ff3aea48eb6c7509e63f957edd10e52378 (1 MiB, no copier header). No external ROM was used.

The older SA-1 results in the canonical repository are bounded initialization/publication experiments, not a completed normal-play ROM. The small initialization job has poor transfer amortization, and its early clearing of the shared NMI gate must not be moved after delayed work. The current route therefore tests original-code FastROM mirrors while preserving the scheduler, NMI, DMA publication, hardware timing settings, object state, and game algorithms. This is not an SA-1 port.

Candidate v4 is experimental, not released. It enables hardware MEMSEL at reset, mirrors three statically closed kernels, the task-zero near-call state machine, the object dispatcher/post-yield continuation, and fifteen observed calls to the statically audited collision lookup cluster. Original long handler targets and object resume pointers retain their original meanings; a high-bank resume address can appear where execution entered the equivalent mirror. No timer, frame wait, motion, spawn, difficulty, or audiovisual content edits are intended.

Validation separates:
- cold boot/attract and ordinary controller input;
- diagnostic original-state continuation (explicit MEMSEL write, never claimed as cold boot);
- original ROM and a same-layout MEMSEL-disabled control;
- per-frame video hashes, complete cumulative audio sample hashes, DMA address/value streams, per-update OAM/object hashes, kernel elapsed master clocks, and math-register access timing.

The source is pinned to canonical main fa5eca4143cbf204cc2c60cf37a016e80f254d86 for the initial investigation. Emulator observer base files were checked against the repository's eight-file provenance manifest. Compiler optimization was first checked by matching original O0/O2 ROM state, WRAM and screenshot at frame 600. Later probes use Strict serialization and explicitly record whether serialization produced more audio samples. Finite evidence is not a whole-game guarantee.

Early result: the three closed kernels reduced measured elapsed costs in the diagnostic stage-one run (cull 17,859 to 15,037; initialization 1,974 to 1,646; OAM 61,295 to 52,805 mean master clocks). That run had unchanged update count, so these are kernel savings, not a claimed gameplay FPS improvement. Subsequent candidates and longer attract/controller tests remain in progress.

## 14,400-frame attract result and current limits

Original/candidate v4 completed two distinct automatic demo sequences and returned to repeat the first. Logical update counts were identical: 1,012 / 2,332 / 1,012. First/repeated demos had no missing update frames in either image. In the second sequence, the interval from its first to last logical update contained 25 non-update frames in the original and 4 in v4 (2,357 versus 2,336 displayed-frame intervals). This is an 84% reduction of observed update gaps in that finite sequence, not an 84% average-speed gain. Maximum inter-update spacing was two frames in both.

All normalized object-record hashes match by logical update across these three sequences. First/repeated demo OAM hashes also match throughout. Second-demo OAM differs at 50 logical updates, with camera-Y differing at 45; these require audiovisual/timing interpretation rather than an assertion of bit-identical frame timing. A cold same-layout SlowROM control and normal play/pause/death checks are in progress. Different captured states or bank-normalized pointer values are not called identical raw state.

The isolated SA-1 combined job passes 30 natural input cases: all 544 OAM bytes, all non-stack WRAM after reversing only written list-pointer aliases, and A/X/Y/P/DBR outputs agree with the original. Mean original cost is 80,204.2 master clocks; isolated SA-1 cost is 25,470.13. Inputs were host-seeded; this excludes transfer, descriptor, and interrupt costs and is not a playable SA-1 ROM.

Live SA-1 work is considering OAM-only to avoid transferring all 53 object records for culling. An important newly checked constraint is that gate $0379=0 does NOT reserve DMA0: later unconditional NMI helper calls can still program it. A live bridge must not assume otherwise. All channels have some HDMA use in the original game, so a safe borrowed-channel admission and restoration contract is required. No NMI masking or shortened intentional waits have been adopted.

No final ROM is released by this checkpoint. No ROM, raw WRAM, trace payload, or private owner upload is included in GitHub.

## Live bridge and stronger controls (second checkpoint, still not a release)

The v4 same-layout MEMSEL-disabled control completed 9,600 frames. Its complete frame video and audio hashes, audio counts, and all 3,344 logical-update normalized object/OAM/camera/slot values match the original. DMA event counts match, but 51 cumulative frame hashes differ in one transition window. A targeted independent trace identified six changed bus events sourced from a saved bank byte on the stack; two reach BG3 registers while the picture is blank. Whether subsequent initialization fully masks those register differences is being audited. The control must not be described as byte-identical DMA.

Observer-enabled and observer-disabled v4 cold boot states, full WRAM, and screenshot are identical at frame 600. Controller tests reached ordinary stage-one play; pause/unpause produced the expected 300 updates over a 600-frame test. Death transitions were observed; recovery continuation is still being extended and is not yet claimed complete.

A live OAM-only SA-1 bridge now copies bounded live object/frame inputs, runs the original OAM kernel with explicit RAM-address adaptation, copies the original output closure back, and retains S-CPU publication. An independently reviewed guard borrows DMA6 only when neither its monotonic ever-enabled HDMA latch nor the next mask has bit6 set. The first current-mask shadow design had an interrupt race and was replaced before final-candidate testing. NMI and IRQ remain enabled. Channel state is restored with an NMI-epoch repair of the specific fields NMI can change.

The descriptor gather routine passed 30 natural and 21 synthetic actual-bsnes tests. Seven additional lower-bound tests prove rejection of sprite frames below $2000 before header reads or descriptor writes; the guarded natural reference passes 30/30. This avoids aliasing sprite data with the list pointers translated for the SA-1 BW-RAM window. The descriptor/transfer budget is 4,000 bytes including 1,204 fixed input bytes.

In the initial 600-frame live test, all 97 OAM jobs completed; video/audio match the equivalent non-offload SA-1 control. Total OAM bridge cost averaged 72,988 master clocks versus 67,806 for the S-CPU path, so offloading is not assumed beneficial. Maximum observed cost fell from 108,488 to 98,400. Longer guarded-v3 cold attract testing is running to determine whether heavier sections amortize transfers. This is research evidence, not a release ROM or an overall speed claim.

An independent finite graph audit also found additional original FastROM helper closures and three small scheduler roots. Experimental v5 adds 138 exact bank-byte changes and is undergoing cold attract and normal-controller tests. A clean standalone source-hash-guarded builder reproduces v5 and its diagnostic slow control exactly, and rejects invalid inputs even with Python optimization enabled. Neither v5 nor the SA-1 prototype is declared final by this checkpoint.

Several parallel 600-frame measurement attempts hit the existing 90-second wall limit under shared host load. Those incomplete runs are retained as failed resource records, not counted as game failures or passes. Subsequent measurements use 150-frame strict-serialization chunks and immutable versioned probe binaries/source. Emulated clock measurements remain distinct from host execution time.
