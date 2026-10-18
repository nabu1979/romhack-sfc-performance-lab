# Positive stage-clear relocation review

## Finding
The active SA1 gameplay dispatcher can branch from `BCBE` into `BFB7` after the stage-clear event sets `CE=1`. The successor arm has **12 missing typed relocations**: 9 scalar RAM references and 3 long code calls. First missing call is `20:BFC0 -> 00:E78A`; first missing scalar store is `20:BFC4 STZ $1288`. These are concrete omissions and a strong freeze/corruption candidate; a normal boss-clear or clearly labeled assisted emulator reproduction is still required to establish the actual failing edge.

`source/transition-reviewed-sites.json` records original and replacement bytes and the already-migrated connected helpers. It intentionally adds only the positive stage-clear arm, preserves ROM descriptors, and does not modify the builder or inventories.

## Exact path
- `BCAF`: LDA $0212; CMP #1. `BCB7`: LDA DP$CE; BEQ return; BMI negative-CE arm; `BCBE`: JMP BFB7.
- `BFB7`: stage successor reads ROM `01:A1A0,Y` using current stage86 doubled. Stage0 -> stage1 corresponds to displayed stage1 -> stage2.
- `BFC0`: JSL E78A, then clears/normalizes player scroll state.
- `BFE6`: JSL F74F initializes object script source. `BFFD`: JSL BF67 configures stage tables.
- `C006`: BRA C01B saves per-player stage state via logical DP-indexed object fields; returns to gameplay.

## Scope and caveats
Source SHA256: 47ddf3204dc99421f6029eaaed4eaa1a6660b5ddf2f07a5c2cd5879c70ca9043.
No emulator was run, no original or patched ROM was edited. M16/X16 entry is explicit at B973, and this bounded arm contains no width mutation. Helper review follows verified source boundaries and direct calls only. Adjacent negative-CE lifecycle omissions (`BE3A`, `BE53`, etc.) remain outside this patch set. Generic low-indexed descriptor readers were deliberately not swept.

## Diagnostic state evidence
- Original event handler `F8D1`: LDA #0001; STA DP$CE; RTL. CE=1 while player0212=1 selects the exact successor arm; such a test is assisted and cannot establish normal boss victory.
- `D808`: LDA DP$D4; BNE return, otherwise writes player0212=2. D4 is a verified death-inhibition flag, with no timer update yet established.
- Existing recipe `0346=2,0350=2` is shield HP/type behavior, not a verified timer: E3BC decrements0346, E699 compares0350 with2.
- Generic enemy slots08C0..11C0 step40: type at+10, HP at+06, cooldown at+16. EC91 sets cooldown3 and decrements HP; F3EF decrements cooldown. Do not assume a boss slot without observing its type/handler.

## Stage1 boss identity and test result
- Stage0 script pointer at01:AE48 isB9E2. Descriptor01:BBCE bytes `00 79 81 21` selects object slot08C0 and type21 through F7CC..F7E3. Type21 resolves through01:B8A6 to029329.
- Boss HP08C6 is initialized0010 at02939D/93A0. Its timeout08F6 starts0400 and is decremented at0293FF. Child type22 is allocated in next slot0900. Projectile handler029588 independently requires08D0==21.
- If reproducing with reduced HP, first require08D0=21 and initialized state; HP1 followed by an actual shot preserves more of the defeat path than manually zeroing the object. This still remains diagnostic assistance.
- Added `tools/test_transition_relocation.py`: four tests passed with owner source after the parent merged the12 sites. Checks exact source/replacement bytes in both copies, all12 release inventory entries, unchanged stage succession ROM table, and unchanged ROM table reads.

## Adjacent negative-CE path
The positive arm BFB7 never writes substate70 or branches to BE3A/BE53: it changes stage86, scroll/object scripts, and returns through C01B..C059. Therefore ordinary stage1->stage2 loading does not enter those negative-CE roots. BCC1 handles CE8000 by selecting substate14 (BDD4), then15 (BE1C); negative nonzero low bits select16 (BE45). A concrete CE8000 writer exists at02DE83/DE86, well outside the stage1 boss handler. These separately unreviewed lifecycle arms should not be swept into this stage1 fix without a matching observed transition.
