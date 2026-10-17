# Goemon Japanese Rev 2: intake and verification blocker

Status at 2026-10-17 00:43 UTC: **input identified; no performance modification or playable output yet**.

## Scope
Reduce processing slowdown while preserving the original Japanese game's content, graphics, sound, controls and intended logic. FastROM and SA-1 remain candidates, not predetermined solutions. Existing completed Gradius III Fix2 and Chou Makai-Mura builds are unchanged.

## Verified input
The owner's project Drive folder was enumerated, then its game-images child was enumerated. The supplied ZIP was fetched through the connected Drive reader; no commercial ROM was acquired from a public site.

- ZIP: Ganbare Goemon - Yuki Hime Kyuushutsu Emaki (Japan) (Rev 2).zip
- ZIP bytes: 857198
- ZIP SHA-256: 25eb8a49ee3c51e3bafcb61d632e0bbd53845c4be00db050d6e67aa6de9f41ca
- One ZIP member: Ganbare Goemon - Yuki Hime Kyuushutsu Emaki (Japan) (Rev 2).sfc
- Member bytes: 1048576 (headerless)
- Computed CRC32: 6cd62399, matching the ZIP directory
- Computed SHA-256: 9fc2d2da1d1153a7d54db066f81ee43347228458792bd1f042cab065a35c02d8
- Header: LoROM/SlowROM mode 0x20, revision 2, no SRAM.
- Stored checksum 0x077a equals the calculated byte sum; complement 0xf885 is consistent.

ZIP parsing, DEFLATE expansion, CRC32 and SHA-256 were computed using self-authored JavaScript in the available orchestration runtime because no shell workspace was ready. SHA-256 was checked against the standard abc vector. Reconfirm with Python hashlib/zipfile before building. These static computations are not emulator execution.

## Prior-work research
The [author's post index](https://www.patreon.com/Kandowontu/sitemap) lists [The Legend of the Mystical Ninja - Fastrom](https://www.patreon.com/Kandowontu/posts/legend-of-ninja-80118238). The individual post was not retrievable with the available reader. This establishes a prior-work lead, **not Japanese Rev 2 compatibility or measured effectiveness**. No external patch was applied or executed, and no external patch source was copied.

The [Japanese translation project's own page](https://www.translated.games/snes/goemon1) independently identifies its Japanese V1.2 input as 1048576 bytes / CRC32 6CD62399. Its translation and optional SRAM changes are outside this task's content-preserving scope.

## Repository and measurement basis
Main was inspected and rechecked at bf7ce18c46cd1bafb4a437223c7d7281fd06640d. README and independence/scope guidance were read. Root AGENTS.md returns 404, and the complete recursive tree contains no AGENTS.md.

The existing [bsnes foundation](../../experiments/bsnes-sa1/README.md) pins upstream 78474e5d39f58872dc21aca18cf9eb583b147fe7. The [Chou investigation](../../experiments/chou-normal-play/README.md) documents the normal-game harness and staged dependencies; these are research scripts rather than a clean-install emulator package. Reuse the pinned accurate core and bounded execution practice, but create separate Goemon observation hooks and scripts.

## Current blocker and unexecuted work
Shell execution failed with: No usable execution environment is available. File materialization failed with: download_file requires a ready execution workspace. Consequently no bsnes build, baseline gameplay run, hot-path profiling, candidate ROM generation, regression run, repository Python test, or release packaging has run for Goemon. No speedup or compatibility claim is justified.

After execution becomes available:
1. Re-fetch owner input and independently verify both hashes.
2. Acquire/reconstruct the pinned core and passive observers, preserving licenses and resource limits.
3. Establish normal boot, repeated demo cycles, normal controls, pause/unpause, death/recovery and naturally heavy scenes in the original ROM.
4. Identify real game-update boundaries and missed updates separately from video frames; profile the expensive work before selecting changes.
5. Audit interrupt/data-bank/mirror dependencies, DMA and sound timing. Compare candidate against original and same-layout slow controls where appropriate. Do not infer safety from changing the header alone.
6. Validate final exact bytes, report local cost versus whole-game update rates separately, and package a private normal-play ROM only after evidence supports it.

This is an intake checkpoint, not task completion or a released patch. No ROM, raw trace, state, screenshot, executable or private Drive URL is committed.
