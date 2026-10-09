#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-only
set -euo pipefail
: "${SFC_RESIDENT_WORK:?set to a fresh private work directory}"
cd "$SFC_RESIDENT_WORK/yamabuki"
mkdir -p .research-check
printf 'pub const enabled = false;\npub const diagnostics = true;\n' > .research-check/perf_options.zig
python3 ../run_bounded.py --record "../resources/build-yamabuki-${SFC_RUN_TAG:-run}.json" -- ../toolchain/zig-x86_64-linux-0.16.0/zig build-exe -O Debug -femit-bin=.research-check/yamabuki-headless --cache-dir .research-check/local --global-cache-dir .research-check/global --dep snes_core --dep util -Mroot=src/frontends/headless/main.zig --dep perf_options --dep patch_registry.zon --dep fastrom_compat.zon -Msnes_core=src/core/core.zig --dep snes_core -Mutil=src/frontends/util.zig -Mperf_options=.research-check/perf_options.zig -Mpatch_registry.zon=patches/registry.zon -Mfastrom_compat.zon=patches/fastrom-compat.zon
