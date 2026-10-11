# Finite HiROM-to-SA-1 ROM-layout feasibility audit

主要HiROM ROM窓は、MMC設定後に限れば配置変換で保持できることを全8,388,608 addressの記号比較で確認した。ただしreset直後、40–7DのROM alias、保存RAM、新しいI/O、コピーされたheaderのExHiROM誤判定は別の受入条件。ROM生成・起動・性能・保存互換は検証していない。

[6タイトルの現在地](SA1_APPLICABILITY_MATRIX.md) / [再現codeと実行記録](../results/2026-10-11/sa1-hirom-layout/README.md)。

Date: 2026-10-11 UTC. Scope: pure symbolic address identities and read-only source inspection. No game ROM was read, assembled, generated, patched, or executed; no emulator ran and no repository was modified. The accompanying checker uses source-offset integers as distinct symbolic byte labels, not commercial game data.

## Finding

**The proposed layout can reproduce every original 3 MiB HiROM ROM byte visible at `00–3F,80–BF:8000–FFFF` and `C0–FF:0000–FFFF`, after Super MMC setup, subject to the explicit conditions below.** It needs a **4 MiB packed low area** (`0x000000–0x3FFFFF`, pages numbered 0 through 3), a 3 MiB linear source copy (`0x400000–0x6FFFFF`), and the proposed 8 MiB Program allocation. A literal 3 MiB low area would omit the entire `A0–BF` fixed window.

**This is not an unchanged-game or complete-HiROM compatibility result.** At power-on, the high windows point to the wrong content; the original `40–7D` full-bank ROM aliases cannot coexist with the standard SA-1 apertures; boot/header edits would themselves be exceptions to original-byte identity; and normal `.sfc` auto-detection has an additional extended-header hazard.

The finite checker passed **8,388,608 symbolic ROM-address comparisons**: 4,194,304 low-window and 4,194,304 high-window addresses. It also checked reset/default-page and configuration negatives, all incompatible full-bank apertures by complete bank classification, and 262,144 save-page alias comparisons. This establishes the specified algebra under the pinned emulator mapping contract. It does not execute that core or validate hardware timing, boot, gameplay, interrupts, persistence, or speed-up.

## Exact layout proof

Let `R[f]` represent a distinct symbolic byte at normalized original file offset `f`, with original physical size `0x300000`. For an offset `x` within a 4 MiB HiROM view, define:

- `H(x) = x` when `x < 0x300000`.
- `H(x) = x - 0x100000` otherwise.

This is the original 3 MiB address-line mirror: the fourth MiB repeats the third, rather than wrapping to the first or reading padding. For an original mapped ROM bus address `a`, the source label is `H(a & 0x3FFFFF)`.

For each low-window bus bank `b` and word `w >= 0x8000`, pinned SA-1 reduction selects:

`p = ((b & 0x80) << 14) | ((b & 0x3F) << 15) | (w & 0x7FFF)`.

With all four `bmode` bits clear, these addresses ignore the programmable page values. Define the packed area at every physical `p < 0x400000` as:

`P[p] = R[H((((p >> 15) & 0x3F) << 16) | 0x8000 | (p & 0x7FFF))]`.

Thus physical `0–2 MiB` packs the original upper 32 KiB of each of the 64 HiROM banks, including the original third-MiB mirror in the last 16 banks. Physical `2–4 MiB` duplicates that packed content for bus banks `80–BF`. These are four MiB of physical slots containing only 1.5 MiB of distinct original upper-half bytes.

Define `P[0x400000 + f] = R[f]` for `0 <= f < 0x300000`. Program the page-register values to **`$2220=$04`, `$2221=$05`, `$2222=$06`, `$2223=$06`**, leaving bit 7 clear:

- `C0–CF` selects physical `0x400000–0x4FFFFF`, hence original `0x000000–0x0FFFFF`.
- `D0–DF` selects physical `0x500000–0x5FFFFF`, hence original `0x100000–0x1FFFFF`.
- `E0–EF` selects physical `0x600000–0x6FFFFF`, hence original `0x200000–0x2FFFFF`.
- `F0–FF` also selects physical `0x600000–0x6FFFFF`, reproducing the original fourth-MiB mirror explicitly.

These physical requirements do not conflict. Physical `0x700000–0x7FFFFF` is unused by these retained views; it is not automatically an additional stable bus window. `FB=7`, `bmode=1`, or writing `$84/$85/$86/$86` does not implement this layout. Any nonempty BS Memory mapping must be absent: the pinned ROM read path diverts selected physical addresses with bit 22 set to that device when present. Native S-CPU vector replacement switches must remain disabled for literal ROM-read identity.

## ROM aliases that cannot survive by layout alone

The standard pinned `HIROM-RAM` board exposes all of `40–7D:0000–FFFF` as ROM. The standard `SA1-RAM` **S-CPU** board has:

| Original S-CPU address | Original 3 MiB source content | SA-1 S-CPU meaning |
| --- | --- | --- |
| `40–4F:0000–FFFF` | source `0x000000–0x0FFFFF` | BW-RAM, 1,048,576 bus addresses |
| `50–5F:0000–FFFF` | source `0x100000–0x1FFFFF` | no SA-1 cartridge mapping |
| `60–6F:0000–FFFF` | source `0x200000–0x2FFFFF` | no SA-1 cartridge mapping |
| `70–7D:0000–FFFF` | source `0x200000–0x2DFFFF`, mirrored | no SA-1 cartridge mapping |

The latter three rows total 3,014,656 bus addresses. `7E–7F` is S-CPU WRAM, not original cartridge ROM. There is no MMC page value that changes the dispatch of these lost apertures into ROM. A custom emulator-only board which maps ROM there would change the hardware contract and cannot establish ordinary SA-1 compatibility.

Do not conflate the two CPUs: the SA-1's own core dispatches `40–5F` to linear BW-RAM, `60–6F` to bitmap BW-RAM, and leaves `70–7D` unmapped. This does not restore S-CPU HiROM aliases. Any future game adapter must either prove the lost aliases unused across its admitted workload, or separately audit all affected access paths, including computed addresses and DMA. Static references alone cannot close that gate.

## Reset, bootstrap, and header gates

1. **Power-on is not the claimed mapping.** Pinned reset initializes the four pages to `0,1,2,3`, all modes clear. `C0:0000` then reads packed source label `0x008000`, whereas original HiROM expects `0x000000`. The content theorem therefore requires a separately reviewed low-window bootstrap to complete all four page writes before any dependent high-window instruction fetch or data access. Interrupts and DMA must not enter or read incomplete high views. No bootstrap was written or validated here.
2. **The low reset vector can be represented before MMC.** `00:FFFC` maps to physical `0x007FFC`, where the symbolic packing represents original `0x00FFFC`. Similarly, original low-bank reset code is representable. This alone does not initialize MMC or prove the unchanged reset path safe. Introducing bootstrap instructions or a new reset vector requires explicit changed-byte allowances and entry/return-state auditing.
3. **Required header edits break literal original-byte identity at declared offsets.** The SA-1 primary title/header would be at physical `0x7FC0`; metadata must match SA-1, an actual 8 MiB Program allocation, and the chosen save contract. For the reviewed 8 KiB battery contract, use SA-1 mode/type semantics such as `0x23/0x35`, ROM-size code `0x0D`, and SRAM-size code `3`; verify their actual loader interpretation. A checksum must cover the final 8 MiB physical image, with a valid complement, after all declared edits. This audit produced no such image or checksum. Original source identity and the original 3 MiB mirror oracle remain separate from the candidate allocation.
4. **Important automatic-detection hazard at physical `0x40FFC0`.** The linear source copy places the original HiROM header at `0x40FFC0`. Pinned bsnes scores extended headers at `0x407FB0` and `0x40FFB0` as well as conventional headers, and adds **four points** to positive extended candidates. A retained plausible reset instruction and complement/checksum pair can make the original copied header win over the new SA-1 header. The scorer only checks that checksum plus complement equals `0xFFFF`, not that the embedded checksum equals the new image sum. Consequently an old copied header can remain a strong misleading candidate. Merely replacing the low header is insufficient evidence that a normal `.sfc` loads as SA1-RAM. The four candidate scores, selected header, board, exact Program extent, and save extent must be independently verified if a future adapter is authorized. An explicitly supplied SA1-RAM manifest bypasses this ambiguity but proves only that manifest route. Editing or disabling the copied header would be another declared original-byte-identity exception.
5. **Alias coherence and vector switches need explicit ownership.** A changed original upper-half byte may have copies in both packed areas and the linear area, with additional physical replicas for the original mirror. Patch propagation must be declared rather than assumed. Pinned SA-1 additionally substitutes S-CPU native NMI/IRQ vector reads at `00:FFEA/B` and `00:FFEE/F` when its switches are enabled; the S-CPU reset vector itself is not one of those substitutions.

## SRAM, battery, and open-bus guards

- Existing FF6-style `20–3F,A0–BF:6000–7FFF` save reads can retain their 8 KiB physical offsets under SA-1 BW-RAM, with page selection fixed and character-conversion DMA disabled. Exact address compatibility is not write/persistence compatibility: power-on BW-RAM protection blocks writes until explicitly configured.
- With an actual 8 KiB BW-RAM allocation, **every** 8 KiB page mirrors onto the same owned save. Higher logical pages, linear aliases, and SA-1 bitmap aliases are not workspace. Keep optional worker transport and scratch in explicitly owned I-RAM/WRAM; do not borrow any save byte.
- The pinned write-protection condition is bypassed if either SWEN or CWEN is enabled. Enabling S-CPU save writes does not by itself enforce worker write isolation. Require access traces/canaries over bootstrap, transport, worker execution, return, and unload, including attempted same-value writes and DMA paths.
- Retain exactly one nonvolatile 8 KiB Save allocation and a matching file contract. Expansion to 128 KiB is a save-format change; two indistinguishable Save nodes are not a partitioning mechanism. Require fresh synthetic-only load/save/reload canaries, exact file lengths, and independent header/BML agreement. Existing volatile or save-disabled harness results cannot prove this.
- SA-1 adds S-CPU I/O at `00–3F,80–BF:2200–23FF`, I-RAM at `3000–37FF`, and BW-RAM save aliases at `00–1F,80–9F:6000–7FFF`, in addition to replacing ROM at `40–4F`. Source-unmapped reads, writes formerly ignored, and code relying on open-bus values cannot be treated as unchanged. Likewise `50–7D` must remain classified as absent from the SA-1 cartridge mapping, not silently filled with ROM or assumed zero. The observed bus owner and open-bus history matter.
- A read-content identity proof says nothing about FastROM/wait states, shared ROM arbitration, interrupt timing, stack/ABI safety, or useful performance. An optional common offload mechanism still needs routine-specific admission; this result neither makes SA-1 mandatory nor certifies a full-game port.

## Evidence

All external code evidence is the official bsnes repository pinned at `78474e5d39f58872dc21aca18cf9eb583b147fe7`. No third-party game-port implementation was inspected or copied.

- [SA-1 ROM translation, vector substitutions, and BS Memory branch](https://github.com/bsnes-emu/bsnes/blob/78474e5d39f58872dc21aca18cf9eb583b147fe7/bsnes/sfc/coprocessor/sa1/rom.cpp), blob `6aa85f5146e99347eb58149ff6d9c7eb9eb02202`.
- [HIROM-RAM and SA1-RAM board apertures](https://github.com/bsnes-emu/bsnes/blob/78474e5d39f58872dc21aca18cf9eb583b147fe7/bsnes/target-bsnes/resource/system/boards.bml), blob `b40029b4de76ba5a6494e95c181cc1ff50178c37`.
- [Power-on MMC and save-protection state](https://github.com/bsnes-emu/bsnes/blob/78474e5d39f58872dc21aca18cf9eb583b147fe7/bsnes/sfc/coprocessor/sa1/sa1.cpp), blob `de9593e724b0df54140b3239e45624157ef9e5ab`.
- [MMC register-write masks](https://github.com/bsnes-emu/bsnes/blob/78474e5d39f58872dc21aca18cf9eb583b147fe7/bsnes/sfc/coprocessor/sa1/io.cpp).
- [BW-RAM mirroring and protection](https://github.com/bsnes-emu/bsnes/blob/78474e5d39f58872dc21aca18cf9eb583b147fe7/bsnes/sfc/coprocessor/sa1/bwram.cpp).
- [SA-1 CPU memory dispatch](https://github.com/bsnes-emu/bsnes/blob/78474e5d39f58872dc21aca18cf9eb583b147fe7/bsnes/sfc/coprocessor/sa1/memory.cpp).
- [Address-line mirror/reduce definitions](https://github.com/bsnes-emu/bsnes/blob/78474e5d39f58872dc21aca18cf9eb583b147fe7/bsnes/sfc/memory/memory-inline.hpp).
- [Four header candidates, scoring, board selection, and RAM metadata](https://github.com/bsnes-emu/bsnes/blob/78474e5d39f58872dc21aca18cf9eb583b147fe7/bsnes/heuristics/super-famicom.cpp), blob `f02cd185b1cd5bcc50a91122c686b6b54c39db78`.

Accompanying files: `check_hirom_layout.py` is a self-authored, standalone, standard-library-only symbolic checker; `check_result.json` is its recorded result. It accepts no input path and writes no ROM image. The source helper reviewed for consistency continues to declare `whole_game_mapping_admitted: false`; this mathematical result is no reason to weaken that gate.
