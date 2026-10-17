# Chandelier crossing audio comparison

The 740-frame observer-off sample contains 591,028 stereo samples in the original and 591,027 in control/FastROM (48 kHz, approximately 12.31 seconds). All values are finite; no all-zero run of 10 ms or longer occurs. Raw PCM is not identical.

The observed APU transfer payload and command-value sequence match after consecutive repeated transfer-pair normalization. The full normalized interleaved stream also matches. The music-start command 160 occurs at frame 14 in original/control but frame 12 in FastROM. Its master-clock timestamp is 722,484 clocks earlier. Subsequent sound effects occur at the same video frames (149, 323, 497, 528, 671, 694), with submillisecond timestamp shifts.

Consequently, the mixed output has an earlier music track and approximately same-time sound effects. A single global PCM alignment cannot align both components. Best music-dominated window offsets cluster around 1,529–1,540 samples (31.85–32.08 ms earlier), without evidence of large accumulating tempo drift over this short sample. Aligned spectral similarity varies with the effect mix; it does not prove perceptual equivalence. No listening pass is claimed. The control also differs slightly in waveform, despite near-identical command times.

Evidence: chandelier-cross-audio-statistics.json, chandelier-cross-audio-pcm-statistics.json, chandelier-cross-audio-spectral-statistics.json and m46b-chandelier-cross-apu-normalized.json. Private WAV files are available locally. The separate same-input gear sample is exactly PCM-identical across all three builds and remains the clearest unambiguous audio control.
