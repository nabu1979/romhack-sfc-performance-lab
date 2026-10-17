# Stage 4-1 giant-head validation

The giant head was defeated using normal controller inputs. All three ROM builds also defeated the head and survived the post-defeat sequence from a shared pre-defeat state. No direct game RAM or save-state byte edits were used.

## Successful controller route

The complete verified input/state chain and hashes are in `h4-stage4-boss-route-catalog.json` (72 segments, 20,064 emulated frames from the existing title/password entry route to room 21). The final segments are:

1. `m46-stage4-safehead9`: entered the boss encounter with HP 9 and the normally collected chain-whip upgrade.
2. `h4-hp9upcamp`, 850 frames: move left for 20 frames, then upward whip for 10 frames followed by 2 frames released, repeatedly. End: HP 3, boss HUD 6, actual boss HP 200.
3. `h4-lastdodgewide`, 650 frames: attack for 24 frames; move right during frames 24–81; wait through frame 99; move left during frames 100–117; resume the upward-whip cycle at frame 118. End: HP 1, boss HUD 2, actual HP 80.
4. `h4-widefinish`, 400 frames: continue upward-whip cycles. End: HP 1, boss defeated, post-defeat automatic movement in progress.
5. `h4-exitstairs`, 220 frames: jump/right and up/right to the exit. End: room 21, HP 1, transition to 4-2. This state was handed to the room-rotation validation worker.

An alternative final branch, `h4-widestrong`, releases Y while keeping Up, then holds Up+Y during frames 20–35 and 52–67. The head reaches zero HP at frame 63. This branch supplies both comparisons below.

## 420-frame pre-defeat comparison

Source: `h4-lastdodgewide`; input: `tools/h4-widestrong.inputs.txt`.

- Original/control: pixel hashes, OAM output hashes and raw APU writes are identical.
- All builds: player remains HP 1; boss reaches zero HP and its active entity clears; normal post-defeat scene is reached.
- Boss zero-HP frame: original/control 63; FastROM 64.
- Busy NMI: 15 → 12, a 20% reduction.
- OAM clocks: 31,702,152 → 27,915,942, 11.94% lower total and 12.59% lower per call (405 → 408 calls).
- FastROM differs in 385/420 video hashes and 393 indexed OAM output hashes. The call counts differ, so indexed output mismatch is not a corruption diagnosis.
- Normalized APU transfer payloads: all 3,684 pairs match. FastROM adds command value 0x15 at frame 64; the meaning of that command was not identified. Apart from this addition, ordered command values match.

## 360-frame fatal-hit comparison

Source: `h4-fatalready`, created by replaying the first 60 frames of the alternative final branch. Input: `tools/h4-fatalhit.inputs.txt`.

- All builds: boss HP becomes zero at frame 3, active entity clears at frame 4, player stays HP 1, and final room/position is identical (room 20, x939/y149).
- Original/control are pixel/OAM/raw-APU identical.
- All builds have identical normalized APU command and transfer streams, with 3,684 transfer payload pairs. Different raw APU write counts are repeated handshake transfers, not different payloads in this normalization.
- OAM clocks: 22,876,476 → 19,777,088 with 359 calls in both builds; 13.55% lower total/per call.
- Busy NMI is 1 for both builds.
- FastROM still differs in 184/360 video hashes and 354 indexed OAM output hashes. Pixel-identical death effects and raw audio timing are not claimed.

## Files and scope

- `h4-boss-validation-summary.json`: machine-readable metrics and semantic checkpoints.
- `h4-bosskill-compare-comparison.json`, `h4-bosskill-compare-apu-normalized.json`: wider pre-defeat comparison.
- `h4-fatalhit-compare-comparison.json`, `h4-fatalhit-compare-apu-normalized.json`: narrow fatal-hit comparison.
- ROMs, save states, RAM dumps and trace payloads remain local in the existing private directory. No GitHub or Drive writes were made.
