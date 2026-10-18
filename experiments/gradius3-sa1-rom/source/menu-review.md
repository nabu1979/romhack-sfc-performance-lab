# Weapon-menu relocation review

Original Japanese ROM SHA-256: `47ddf3204dc99421f6029eaaed4eaa1a6660b5ddf2f07a5c2cd5879c70ca9043`.

Static review found **83 missing low-absolute RAM accesses, 1 missing scratch-indirect jump, and 22 missing clone long-call entries**. `menu-reviewed-sites.json` records missing sites only, plus each instruction's exact original opcode/operand bytes, replacement bytes, addressing mode and transform scope. No ROM or existing inventory was modified by this review. Runtime verification remains separate.

## Instruction boundaries

Native M16/X16 menu code spans, with end addresses exclusive:

- `$00:C209..C21C`
- `$00:C222..C364`
- `$00:C36A..C415`
- `$00:C41F..C609`
- `$00:C60F..C91D`

Embedded dispatch tables `$C21C..C221`, `$C364..C369`, `$C415..C41E`, `$C609..C60E` are excluded. Relative-word branches at C5CA and C801 are three-byte instructions. Root C209 dispatches to C222/C325/C33F; C354 dispatches through C364 to C405/C5E8/C36A; C405 dispatches through C415; C5F9 dispatches through C609. This reaches direction branches, screen transition, individual edits, confirmation, cancellation and final loadout conversion, rather than only the previous confirm-default route.

## Evidence and repair

- Preset cursor: C48D/C499/C4A0 and C4B9/C4C5/C4CC access `$1504`; input bits 0800/0400 select the corresponding decrement/increment paths.
- Enter edit: C46D `STZ $1516`; C473 `STA $1500`. Transition C36A accesses `$1280/$12C0` scroll values and `$1516/$1500` state.
- Edit dispatch: C606 `JMP ($0000)` must use `$6000`, matching the already relocated DP scratch store C604.
- Individual edits: C631..C6CA accesses `$1508` and `$150A,Y`; these are mutable RAM, unlike nearby `$A35D,Y` descriptors.
- Cursor placement: C7AA reads `$150A,Y`; C7C1 reads `$1508`.
- Commit edits: C845..C85F loops over `$150A,X` and writes selected weapon data at `$00BA,X`.

Add +6000 to the reviewed low-absolute operands and scratch JMP. Add +200000 to the 22 genuine JSL targets only in the SA-1 clone. Menu dispatch normally stays on SCPU, so missing long-call clone entries are completeness work rather than the primary SCPU menu fault. Preserve existing resident transform conventions.

## Exclusions and outside-helper review

- `$A2xx/$A3xx` indexed reads are ROM tables; do not relocate. Logical object X/Y values (0200, 02C0, 0380, etc.) feed DP-indexed object access and should not be shifted.
- Menu text calls 96C1/96B2 use X=A3CB/A3CF. Their shared reader 96CF stores X, then 96D7/96EC uses `$0000,X` as ROM descriptor reads. There is no low-RAM X descriptor constructor at these menu call sites. C5F2 `LDA #$6000` supplies text/tile attributes via 96B2 `STA $04`, not an address.
- 9D6B sets X=1200, but 9D5A clears its object record using DP-indexed STZ; X must remain logical. Caller C262 supplies Y=8BA0, consumed as ROM descriptor at 9D72. Existing builder changes the connected 9DDF MVN destination bank to 40.
- 9995 constructs Y=1F00 then PHY/PLD. Existing resident constructor map already changes this to 7F00. Its menu caller C332/C337 brackets the helper with PHD/PLD.
- 9745 obtains a ROM descriptor pointer from 88E5,Y, and 9751 reads ROM bank01 through X. Existing builder handles worker DP constructors 9946, 9771, 97AE, 97E2, 9875 and 98A0; do not shift caller descriptor X values 841B/8561.
- 876F sound enqueue uses existing relocated scalar/queue state; no newly constructed RAM pointer.
- C8E1..C91C has existing long-WRAM queue writes and C8FD bank constructor 007E->0040. No new constructor there.

No additional missing RAM-pointer/bank constructor was found in these directly connected helper checks. This is a bounded review, not certification of all graphics/audio worker branches.

## Runtime checks

Verify preset up/down wrap, enter edit, change every individual option, return to preset, toggle shield both directions, cancel/back, and confirm an edited loadout into gameplay. Compare logical menu fields and loadout BA..C4 against the source ROM with equivalent inputs; visual movement alone does not establish that the committed equipment changed correctly.
