# Private local source/FastROM audio comparisons

Four clips, two matched windows, 300 video frames each (approximately 4.99 seconds). Files are private local review material. Do not upload PCM, WAV, game state, screenshots, ROM, or IPL to GitHub. This evidence directory contains metadata and scripts only; the private sibling holds audio and emulator output. No listening was performed and no perceptual pass is claimed. The available tools did not expose an audio-listening/transcription capability during this task.

## Matched windows

- lake-pause: both variants load the same stage7enterlake.state and pauseonce.txt input. This starts ordinary lake play and enters pause, permitting BGM comparison with stopped ordinary simulation. The existing lake-pausemenu.state was candidate-derived, so it was not substituted as an original-specific state. This shared checkpoint is the one used by the previous three-way lake comparison; it is not asserted here to have original-ROM provenance.
- stage9-escape: both variants load stage9-walltarget.state and breakwall.txt, reproducing the wall-breaking/secret-passage transition and APU upload interval in a short window.

The source ROM uses MEMSEL=0, the candidate MEMSEL=1; both are otherwise configured by the same existing probe. Exact argv, shared-state/input hashes, executable/ROM/manifest/IPL hashes, and environment are in each inputs.json. Runs were strictly sequential after coordination with the parent; run_bounded.py pins one core, nice10, address space2GiB, CPU90 seconds and wall90 seconds. Run records contain measured duration, RSS and exit status. No emulator/core or ROM was edited.

## Audio format evidence

The existing probe opens SFC_AUDIO_RAW as binary and writes n*sizeof(double) from each audioFrame callback. The host is x86_64 little-endian; Python verifies 8-byte native double. Callback values are interleaved float64 little-endian stereo. The probe's samples counter counts individual channel values, not stereo sample frames.

DSP::load creates a two-channel stream with input frequency system.apuFrequency()/768.0. This roughly32kHz DSP input is not the saved callback rate. Emulator::Audio defaults _frequency to48000.0 (audio.hpp), createStream passes that output rate to Stream::reset, and Stream::setFrequency configures the resampler. Audio::process mixes/clamps output and passes two values to platform->audioFrame. The standalone probe does not call Audio::setFrequency, so captured output is48000 stereo sample frames per second.

WAV conversion preserves48000Hz and stereo, rounds clamped float x32767 to signed16-bit PCM, and applies no level normalization or time alignment. This introduces normal PCM16 quantization; raw float64 files remain private. Duration is raw_value_count /2 /48000. WAV hashes, sample-frame counts and durations are in audio-manifest.json. Format-related source hashes are in format-source-hashes.json.

Comparing waveforms or hashes is not listening. Timing, song upload, restart and subsequent event phase can differ; these clips are review material rather than proof of audible equality or defect.

## Subsequent owner review

The owner listened to the four delivered clips and reported no issue on 2026-10-17. See ../OWNER_AUDIO_REVIEW.md for the source and bounded interpretation. The assistant still does not claim to have listened, and the objective transfer/timing qualifications above remain.
