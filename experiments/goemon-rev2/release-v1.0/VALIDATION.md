# v1.0 gate status after final-boss and ending navigation

Released as v1.0 from the unchanged v0.2 candidate, SHA256 `5c43f5fd5a11d3610a6a2b251de1537f989f52e379f8a1f2e372b6c35831f069`. No ROM edits were made during this validation. Criteria are in [RELEASE_GATE.md](RELEASE_GATE.md); detailed limitations and evidence are in [RELEASE_READINESS.md](RELEASE_READINESS.md).

1. **Artifact integrity: passed.** Builder output, independent IPS application, final ROM and archive CRC/hash checks agree. Only the expected eight bytes differ from the supplied Rev2 source, including checksum bytes. See artifact-recheck.json.
2. **Basic operation: sampled checks complete.** Cold boot, normal start, one/two-player controls, pause/resume, game-over/restart have returned results. Cold boot itself is not video-identical: the historical exact 1,200-frame claim applies to the later Start sequence. See the detailed record rather than treating every startup frame as an exact match.
3. **Late-game coverage: materially extended.** Ordinary password UI reaches stages 7/8/9; later controller navigation clears the final castle guards, lantern boss, four Otafuku forms, both final-boss phases, roof dialogue and staff roll to the 「おわり」 picture. The successful input ancestry is recorded. Stage 7/8 boss clears and a continuous full-game run remain untested. No earlier-stage clear is inferred from password access.
4. **Semantic regression: scoped comparisons complete through the recorded checkpoints.** Many matched-state windows are video/DMA/state-identical. Where avoided busy NMIs shift play, the first divergences are diagnosed rather than called frame-identical. Existing time-dependent PRNG behavior explains selected object/effect-position differences. This does not prove every later trajectory equivalent. The earlier escape/upload APU history remains qualified separately from final RAM convergence.
5. **Rendering: objective localization and owner sampled perceptual review complete.** Known pause/night differences occupy bounded decorative left-edge scanlines and do not cover actors, geometry or essential text in inspected images. The night difference is 16 native pixels by one native scanline. The owner reported no distracting areas in the two presented normal-speed clips; see OWNER_VISUAL_REVIEW.md. This does not extend to unviewed scenes.
6. **Audio: sampled objective checks and owner listening review complete.** Command/value diagnostics, waveform diagnostics and selected final APURAM comparisons are recorded. Raw retries, output timing and some later event-phase sequences differ. The owner listened to four short matched WAV clips and reported no issue; see OWNER_AUDIO_REVIEW.md. This is limited to those clips, not a whole-game audio guarantee. The assistant did not listen; command equality or RAM convergence alone is not an audible-quality pass.
7. **Performance: passed within the demonstrated scope.** Stage 6 valley: original 297 updates/3 busy versus candidate 299/1 over 300 frames from the same state/input. Additional boss windows show avoided ordinary-play overrun. No whole-game speedup or zero-slowdown claim is made.
8. **Reproduction/disclosure: recorded.** Exact inputs, ROM/probe hashes, limits and completed-run records are ROM-free. Emulator states, screenshots and audio remain private. Hardware and alternate-emulator tests remain unperformed.

**Decision:** designate the unchanged tested ROM as v1.0. The planned sampled acceptance gates are complete, including owner listening and normal-speed visual review. This is not a guarantee of untested paths, all APU event histories or hardware compatibility. Any future patch change requires rebuilding and re-running affected tests.

# Owner normal-speed visual review

The owner reviewed the two approximately five-second original/v0.2 side-by-side clips (night temple and pause decoration), and replied 「気になる箇所はないよ」 on 2026-10-17 (Slack C0C6NK8RBH7, thread 1792197642.456569, message 1792236009.847199). This is an owner-reported no-issue result for these presented scenes only. Capture, frame timing, input/state matching and encoding qualifications are in video-review/. The assistant does not claim independent real-time viewing.

Together with the previously accepted four audio clips, this closes the planned perceptual review gates for the sampled release scope. No ROM code changes were required. v1.0 is the release designation of the identical v0.2 ROM, not a claim of complete-game, all-boss, hardware or all-emulator coverage.

# Owner listening review: two short matched windows

On 2026-10-17 the owner listened to the four delivered WAV clips: original/v0.2 lake-to-pause and original/v0.2 wall-breaking/secret-passage, each approximately five seconds. After the comparison was offered, the owner replied 「聞くよ」, received the clips, and then reported 「問題ないので進めてね」 (Slack thread 1792197642.456569, owner response 1792234079.719889).

This closes the requested perceptual listening check **for those presented clips** as an owner-reported no-issue result. It does not establish every scene's audible identity, correctness of all accepted APU transfers, hardware behavior, or a full-game audio guarantee. The assistant did not listen and does not claim independent hearing capability. Objective timing/transfer qualifications in earlier audits remain unchanged.

The original PCM conversion, matching state/input conditions, WAV hashes and durations are recorded in audio-review/. No volume normalization or time alignment was applied. At the time of this audio review, the ROM remained v0.2 and visual review was open. The subsequent OWNER_VISUAL_REVIEW.md records the completed visual review and unchanged-ROM v1.0 designation.

Historical evidence snapshot: https://github.com/nabu1979/romhack-sfc-performance-lab/tree/be224a2d5e69155082e20b35ad217d6b8c2d1c7c/results/2026-10-17/goemon-rev2/release-readiness
