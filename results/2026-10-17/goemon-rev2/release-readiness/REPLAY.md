# Reproduction

Rebuild the existing `experiments/goemon-rev2/recovery` observer using its RECOVERY.md. Keep ROM and IPL private. Set `GOEMON_RECOVERY_ROOT` to that directory for the helper scripts here (the repository-relative location is the default). Materialize controller-inputs.json as individual files under its private directory. Each completed run in execution-manifest.json identifies its ROM, input, starting continuation, frame count, environment and output hashes/limits. Recreate prerequisite states by following their recorded input chains; the .state files themselves are not distributed. Paths in the ledger describe the measured workspace and need rebasing locally.

The accepted final ROM and same-layout control are rebuilt using release-v0.2/build_patch.py. Tests use the accurate pinned core. MEMSEL override is used only after shared-state loading, never on cold boot. Restore 0 for original/control and 1 for candidate.

Use matched_batch.py LABEL STATE INPUT FRAMES for new paired runs, compare_runs.py RUN_A RUN_B for AV/state fields, and inspect_apu.py RUN_A RUN_B for explicitly limited command normalization. The old full source/control/fast raw logs are intentionally private; aggregate JSON files are the retained measurements.

The standalone artifact verifier describes the observed delivery-folder layout and independently parses its IPS; adapt its local input/output paths for a new workspace. It does not fetch a ROM.

## Additional checkpoint

additional-controller-inputs.json supplements controller-inputs.json; later values take precedence if a key repeats. additional-execution-manifest.json records completed navigation and escape comparisons collected after the first checkpoint. Navigation run names are labels, not proof of reaching a castle or boss; failed attempts/deaths remain present for honest provenance. The night-recheck subdirectory has its own independent route and reproduction instructions. Private binary states, images, PCM and ROMs are intentionally excluded.

## Later incremental records

execution-after-0900/*.json contains one completed run per file added after the earlier cumulative manifests. controller-inputs-after-0900.json supplements both older input maps and takes precedence for duplicate names. final-stage-navigation-route.json records the successful ordinary-input ancestry separately from unsuccessful exploration. Do not assume that all recorded attempts are part of that successful route. Each incremental record retains the exact command, environment, hashes and bounded-execution result.
