#!/usr/bin/env bash
# Focused Linux checks; no downloads, installs, commercial ROMs, or full corpus.
# SPDX-License-Identifier: GPL-3.0-only
set -euo pipefail
cd "${1:?Pass the path to the patched Yamabuki checkout}"
ZIG="${ZIG:-zig}"
[[ "$("$ZIG" version)" == 0.16.0 ]] || { echo 'Zig 0.16.0 is required.' >&2; exit 2; }
for tool in timeout nice taskset prlimit python3; do command -v "$tool" >/dev/null; done
CPU="${CPU:-$(python3 -c 'import os; print(min(os.sched_getaffinity(0)))')}"
mkdir -p .research-check/local .research-check/global
printf 'pub const enabled = false;\npub const diagnostics = true;\n' > .research-check/perf_options.zig
run() { timeout --kill-after=5s 90s nice -n 10 taskset -c "$CPU" prlimit --as=2147483648 -- "$@"; }
cache=(--cache-dir .research-check/local --global-cache-dir .research-check/global)
core=(--dep perf_options --dep patch_registry.zon --dep fastrom_compat.zon)
config=(-Mperf_options=.research-check/perf_options.zig -Mpatch_registry.zon=patches/registry.zon -Mfastrom_compat.zon=patches/fastrom-compat.zon)
frontend=(--dep snes_core --dep util -Mroot=src/frontends/headless/main.zig "${core[@]}" -Msnes_core=src/core/core.zig --dep snes_core -Mutil=src/frontends/util.zig "${config[@]}")
run "$ZIG" test src/core/profile.zig -O Debug "${cache[@]}"
run "$ZIG" test -O Debug --test-filter evidence "${cache[@]}" "${core[@]}" -Mroot=src/core/console.zig "${config[@]}"
run "$ZIG" test -O Debug --test-filter evidence --test-filter bottleneck --test-filter capture --test-filter boundary "${cache[@]}" "${frontend[@]}"
run "$ZIG" build-exe -O Debug -femit-bin=.research-check/yamabuki-headless "${cache[@]}" "${frontend[@]}"
run python3 tools/check_bottleneck_evidence.py .research-check/yamabuki-headless --example .research-check/synthetic-example.json
