# Reproduce the bounded checkpoint

This is a patch-and-evidence research repository. It does not include an emulator binary, commercial ROMs, recordings, a compiler, or fetched test corpora.

## Inputs

- Upstream source: `oldmachines/yamabuki`, exact commit in [`metadata/upstream/UPSTREAM.json`](../metadata/upstream/UPSTREAM.json)
- Zig 0.16.0, obtained separately from the official Zig distribution
- Linux with Bash, Python 3, `timeout`, `nice`, `taskset` and `prlimit`
- This repository's `patches/0001-bottleneck-evidence.patch`

The original run verified the official x86_64-linux archive SHA-256 against https://ziglang.org/download/index.json. Toolchain identity/checksum is recorded in [`metadata/upstream/UPSTREAM.json`](../metadata/upstream/UPSTREAM.json). Installing a toolchain is separate from running these checks; the scripts do not download or install one.

## Source and apply

```sh
# Run outside any existing checkout. RESEARCH points to this research repository.
RESEARCH=/path/to/romhack-sfc-performance-lab
git init yamabuki
git -C yamabuki remote add upstream https://github.com/oldmachines/yamabuki.git
git -C yamabuki fetch --depth=1 upstream be4edb712f5c7c0f9c9a8688085f1dd39f6f4843
git -C yamabuki checkout --detach FETCH_HEAD
git -C yamabuki apply --check "$RESEARCH/patches/0001-bottleneck-evidence.patch"
git -C yamabuki apply "$RESEARCH/patches/0001-bottleneck-evidence.patch"
```

This fetches the pinned source tree, including its committed corpus, but none of the separate multi-gigabyte test-data repositories. Do not run `tools/fetch_test_data.sh`, shader-build scripts, or conversion generators for this checkpoint.

## Focused checks

```sh
ZIG=/path/to/zig-0.16.0/zig bash "$RESEARCH/scripts/check.sh" "$PWD/yamabuki"
```

Every command is sequential, uses one allowed CPU at nice +10, has a 90-second timeout and a 2 GiB address-space limit. `CPU` can select a different allowed CPU. Compiler caches, fixture output and the headless binary stay inside `.research-check/` in the supplied checkout. Ensure the machine has sufficient free memory before running; stop if it experiences pressure. The script does not make the test run free of CPU or memory cost.

The script runs the direct profiler suite, filtered console and frontend tests, a headless Debug build, and eight tiny synthetic CLI scenarios. Counts include Zig's imported declaration-discovery test blocks and overlapping profile tests; do not sum the counts as distinct coverage. This is not the complete upstream test matrix.

## Private game-data handoff

Use Google Drive `My Drive / Projects / romhack-sfc-performance-lab` (folder ID `1qh8GrwPNF6ABCbo09A7gbE5LU8bK2W4H`) for user-owned original ROMs and any required saves or replay inputs. Owner-only, unshared access was verified on 2026-10-07. Start with files directly in this folder; split by title only when needed. See the README's game-data handoff section for the repository/data boundary.

Keep downloaded game data in a private location outside this repository. Do not commit ROMs, saves, save states, or recordings; record input hashes and reproduction steps with the analysis results instead. Receiving an input does not establish replay synchronization or support for it: the Phase 2B movie/state/SRM restrictions in `PHASE2B_CPU_MODEL.md` still apply.

## Optional user-owned ROM smoke

```sh
# First 180 video frames only, no controller input: 60 skipped + 120 measured.
# This checks export operation, not representative gameplay or SA-1 benefit.
timeout 90s nice -n 10 taskset -c 0 prlimit --as=2147483648 -- \
  yamabuki/.research-check/yamabuki-headless /private/path/owned-original.sfc \
  --bottleneck-report --skip 60 --frames 120 > boot-only.json
```

Use an allowed CPU instead of 0 where necessary. Keep the ROM private. JSON intentionally omits local input paths, but includes ROM title and content hashes. A movie report explicitly marks synchronization unverified; unsupported per-lap, mid-frame, or ambiguous VBlank-boundary cases are refused.

## Evidence integrity

`results/2026-10-07/source-manifest.json` binds each changed source/document/test file and the final patch by SHA-256. The JSON collector identifies its upstream base but has no final repository build commit embedded; use that manifest/patch digest alongside captures. `verification.json` distinguishes static checks, focused tests, synthetic scenarios, and any boot-only real-input smoke. No SA-1 high/low outcome has been established.
