# Measurement reconstruction, 2026-10-17 03:07 UTC
The previous workspace disappeared after an execution-server disconnect. The exact private source was downloaded again from the owner's existing Drive file and both source/ZIP hashes matched the earlier intake. The saved builder regenerated fast2 and slow control with the checkpoint's exact hashes; all three builder tests passed again.

The observer source has now been reconstructed from the pinned official bsnes commit 78474e5d39f58872dc21aca18cf9eb583b147fe7. All 561 available original source files were checked against their pinned Git blob IDs. The complete observer delta touches ten files (230 patch lines), including the read-only FastROM getter. This patch incorporates the repository's earlier passive CPU/SA-1 observers; no SA-1 cartridge is used for Goemon. The new frontend has no synthetic-save or absolute include dependency.

The frontend compile and link succeeded against recovered core objects. Reused unchanged units came from the earlier October 9 build; seven observed/optimized units came from the separately reconstructed normal-play measurement build. A clean rebuild of every unit using the included portable build script has not yet been run. New gameplay runs were pending the other authorized measurement batch; no fresh gameplay result is asserted by this source checkpoint.

## Rebuild
Use an isolated copy of official bsnes at the pinned commit, retaining its license. Apply source/observer.patch with patch -p1 from that copy. Then run python3 build_probe.py /path/to/patched-bsnes /private/build. The script validates every changed source file before compiling. It does not fetch code, a commercial ROM, or an IPL image. A valid privately supplied 64-byte IPL is required at runtime.

Frontend arguments: ROM manifest IPL frame-count output-stem controller-input-file state-file-or-dash. Input files contain decimal frame and SNES button mask pairs; absent frames have no buttons. Start=4096, Up=2048, Down=1024, Left=512, Right=256, B=32768, Y=16384.

Optional observers: SFC_PROFILE, SFC_UNIQUE, SFC_CAPTURE_OAM, SFC_PPU_TRACE, SFC_BLOCK_HASHES. SFC_OBSERVER_OFF disables CPU instruction/transfer callbacks. SFC_TEST_MEMSEL=0/1 is solely a matched-state measurement override and is forbidden by the frontend on a cold boot. Normal cold boot tests must use the ROM's real initialization.

The frontend serializes private continuation states, logs frame metrics and optional eight-output-pixel by two-row block hashes, and writes private screenshots. None of those private outputs belongs in GitHub.

## Counter correction
Static disassembly establishes that $003A increments at $008454 before mode/pause dispatch. It is not itself simulation FPS. Pause flag $006A and phase $006C are handled by $00B4FA-$00B584, and $0085B0 skips the game-update section when $006A is nonzero. The reconstructed observer separately counts:
- NMI entry $0080D4
- Normal frame-processing entry $008115
- Busy/reentered NMI branch $0080F3
- Unpaused gameplay dispatch $0085B4

These new counters still require runtime cross-checking. Engine transitions and deliberate pauses must be excluded from slowdown claims. Historical source/checkpoint findings remain in ../../../results/2026-10-17/goemon-rev2/CHECKPOINT.md.

## Counter refinement and subsequent execution
Further static audit established that busy NMI includes explicit waits with $003C=$0080. $1E2A!=0 bypasses both normal and busy observation points. The frontend now records pre-change branch context and $ADD8 state-dispatch / $B0D1 ordinary-state entries separately; auxiliary dispatch $85B4 is not simulation FPS. The NMI timing log follows nested IRQ stack entries and records completion rather than assuming every started NMI completed within its video frame.

The reconstructed frontend compiled, linked, and ran the cold-boot/start, movement and pause comparisons described in the [second checkpoint](../../../results/2026-10-17/goemon-rev2/RECOVERY_RESULTS.md). At a later connection failure the recovery directory was no longer visible from the reconnected workspace. Its raw evidence is presently unavailable; this report preserves collected aggregates, not recovered raw files.
