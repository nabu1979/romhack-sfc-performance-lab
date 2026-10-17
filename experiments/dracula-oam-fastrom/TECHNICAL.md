# Japanese Dracula OAM FastROM v0.1

The ROM is the deliberately narrow v0.1 first playable release. After delivery, the owner requested broader Goemon-equivalent representative verification; see EXPANDED-VALIDATION.md for later evidence and remaining checks. Source identity matches the prior lab profile (Japan, headerless, revision 0, 1 MiB).

## Changes

- Offset 0x15 redirects the boot RDNMI read through unused 0x7fb0–0x7fbc. The stub preserves the read value, enables MEMSEL, and resumes at 0x8018. Both A and the N/Z flags visible at the original continuation are preserved.
- Offset 0x28d skips the original HDMA setup's MEMSEL clear. HDMA logic itself is unchanged.
- The single JSL at offset 0x23d changes bank 00 to bank 80, calling the same sprite/OAM preparation code at $808d9f instead of $008d9f. The original routine's bytes and its data-bank selections are unchanged; local subroutine calls use the same bank mirror. This does not relocate graphics, data tables, the main dispatcher, or idle PRNG.
- Header map mode and checksum are updated. Total differing bytes: 25. Output size remains 1 MiB.
- A slow-access control has the same layout but MEMSEL=0. The boot jump and branch have small timing overhead; the control is not claimed to be cycle-exact to the original.

## Original early-release evidence

Pinned accurate bsnes core 78474e5d39f58872dc21aca18cf9eb583b147fe7 with the lab's existing recovery observation hooks, no overclock or fast PPU/DSP. See results/summary.json and run records.

Cold boot/title: 2,400 frames per build. Original, slow control, and fast all produced identical per-frame video hashes and 1,986 OAM output hashes. OAM measured clocks: 153,675,202 original versus 131,781,712 fast (14.25% less). Normal-update and busy-NMI counts were unchanged: 1,986 and 6. This is not a 14% whole-game speedup.

Normal controller sequence reaches stage 1-1. Movement, jump and whip screenshots were inspected privately. A 300-frame shared-state run covers movement/jump/whip/pause/unpause. All 300 video/OAM output hashes match the original. OAM clocks: 13,789,372 original versus 11,804,584 fast (14.39% less). Both have 300 normal NMIs and zero busy NMIs. The paused interval has one video hash, followed by changing frames after resuming. Heavy-scene slowdown improvement is not measured.

Audio cumulative hashes differ (also in the slow control), so sample-identical audio is NOT claimed. Music/SPC assets and sound commands are not patched; no listening audit or full soundtrack validation was required. This is a finite minimum smoke test, not proof over all input states. At that initial release, later stages, bosses and ending were untested. The expanded report supersedes that scope statement; real hardware and other emulators remain untested. Private states/screenshots/raw traces/ROMs are excluded from the repository.

## Reproduction

Run `python3 -m unittest discover -s tools -p 'test_*.py'` from this directory. Two rejection tests need no ROM; the third runs when the owner's original is at private/original.sfc. Build with `python3 tools/build_patch.py ORIGINAL.sfc OUTPUT.sfc`; add `--slow-control` for the control. The builder refuses all other source hashes and existing output files.

For emulator replay, prepare the existing `experiments/goemon-rev2/recovery` pinned core with its recorded observer sources and build script. `tools/build_probe.py UPSTREAM CORE_BUILD private` reuses its 0.o–32.o and compiles this title's frontend. Provide the privately obtained 64-byte IPL at private/ipl.rom. Run the frontend as: `private/dracula-probe ROM tools/manifest.bml private/ipl.rom FRAMES OUTPUT_STEM INPUT_FILE STATE_OR_DASH`. Input rows are frame number and SNES mask in decimal. The stored run records give the exact route and chain. For shared-state original/control tests only, SFC_TEST_MEMSEL=0 restores slow accesses after loading the common fast state. `tools/summarize.py` regenerates aggregate comparisons from private outputs. Generic inherited AV columns not used in the summary are not Dracula-specific measurements.

## External reference disclosure

Before implementation, the README and first 170 lines of VitorVilela7/fastrom/super-castlevania-iv/main.asm were read at master dc799893b220e0bddb3b0f88e9528a7f4a88422d. Its README explicitly restricts the published patch to NTSC-US. That BPS and broad remap sources were not applied or executed against the Japanese ROM. The boot/MEMSEL strategy was informed by that reference, then verified against the owner-provided Japanese bytes and narrowed to one OAM call. This work is not a blind independent rediscovery. No foreign executable, assembler, or ROM was downloaded or run.

Reference: https://github.com/VitorVilela7/fastrom/tree/dc799893b220e0bddb3b0f88e9528a7f4a88422d/super-castlevania-iv
