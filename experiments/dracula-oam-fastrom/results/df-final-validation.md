# Final battle and ending validation

## Completed

- The original Japanese SFC build was played through the final boss, normal crystal pickup, ending scene, full credits montage, and the `PRESENTED BY KONAMI` end card using ordinary controls and save/reload only. No game RAM, serialized state contents, or ROM contents were changed for progression.
- The successful combat-to-ending route is recorded in `df-success-route.json` (38 segments, 7,149 frames from `final-clean-hit` to `df-ending-enter`). Two normal meat pickups recovered HP 9→14 and 13→16. Final combat damage triggered scripted defeat with residual internal boss HP 80; the subsequent bat phase progresses without additional hits, as verified by `df-bat-idle-proof`.
- Original, relocation control (MEMSEL=0), and FastROM (MEMSEL=1) were compared from representative shared checkpoints. This is not three independent full-game clears.

## Representative comparisons

| Sample | Frames | Observed progression | FastROM OAM clock reduction |
|---|---:|---|---:|
| `df-meat-pickup-compare` | 65 | All recover HP 9→14 at frame 42; next boss appears at 43 | 14.319% |
| `df-lightning-cycle-compare` | 240 | All retain HP16, boss704→560; matching hit, warning, despawn and disappearance frames | 14.254% |
| `df-final-blow-compare` | 120 | All take final hit at frame3 and enter scripted defeat at4; video/OAM output identical | 14.320% |
| `df-orb-ending-compare` | 1200 | All collect crystal at39 and enter ending at678 | 14.274% |

Timing-sensitive positions are not identical: FastROM lightning columns shift 5 pixels; meat-pickup sample changes the next boss spawn x70→96. The ending introduction's final-frame difference is confined to the whip-tip region (14×32 pixels in a 512×448 image). The cause of that animation difference is not established by the sample. Control matches original in these four representative samples.

## Full credits and terminal

- `df-ending-credits-probe` is a normally reached original ending checkpoint, 3,600 idle frames after `df-ending-enter`.
- Each ROM then continued from that shared checkpoint for 15,600 frames, plus 300 idle frames to verify the end card. Inputs, source states, hashes and successful bounded-run results are in `df-ending-continuation.json` and `df-ending-terminal-proof.json`.
- All three reached `PRESENTED BY KONAMI`. Its completed stable image begins at frame14,515 original, 14,516 control and 14,462 FastROM relative to the shared checkpoint. All three remained on the same image for the final 300-frame check, with normal NMI300/busy0 and advancing frame counters.
- Final screenshots are byte-identical (SHA256 `7f14069116d9db6133b049fb2bd23c3e918c20ddfa8e87952fdd722a11abcc3f`). Final states/screenshots are `private/df-ending-terminal-{original,control,fast}.state/.ppm`.
- Credits montage demos diverge in positions and timing. Exact video/OAM identity through the montage is not claimed. Across the 15,600-frame continuation, busy NMI counts are 433 original, 434 control and 380 FastROM. This establishes end-to-end credits progression, not an equal-workload timing benchmark.
- The full 3,600-frame FastROM credits attempt hit the runner's 90-second wall bound under concurrent CPU load. That incomplete run is excluded. Three successful 1,200-frame resumed runs replace it. Cumulative audio hashes are not compared across resumed chunks.

## Audio evidence and limits

- `df-ending-audio` captures 1,200 frames from before crystal pickup. Original/control PCM is identical. FastROM correlation is 0.994095, energy ratio0.999741, and best per-second lag0–3 samples. No nonfinite samples or zero runs of at least10ms were observed. FastROM PCM is not bit-identical.
- `df-final-blow-audio` preserves approximately two-second original/control/FastROM WAV files. PCM differs: original/control correlation0.950397; original/FastROM unaligned correlation0.065857 and best-lag aligned correlation0.558993 at −2,502 samples. Raw sample counts/channel are95,750 /95,749 /95,764. These are objective differences, not a claim of identical sound.
- The final-blow command-value order and separately normalized517 transfer-pair payloads match. The `$2140=0xA0` command occurs at frame31 in original/control and frame28 in FastROM, explaining a roughly three-frame onset shift. The command's semantic meaning and remaining waveform/noise differences are unconfirmed; subjective listening was not assessed. Details: `df-final-blow-audio-timing.json`.
- Zero observed APU writes in the credits sample are explicitly `null` / `zero_writes_no_audio_conclusion`, not an audio match. The invalid normalization output generated after the timed-out full run is excluded.

## Main evidence

- `df-final-validation-summary.json`: consolidated structured results and limitations.
- `df-success-route.json`: ordinary-input final-boss route and checkpoints.
- `df-ending-continuation.json`, `df-ending-terminal-proof.json`: successful credits chain and terminal stability.
- `df-ending-credits-stitched-comparison.json`: completed original/control versus segmented FastROM credits comparison.
- `df-ending-audio-pcm-statistics.json`, `df-final-blow-audio-timing.json`: limited audio findings and retained samples.
