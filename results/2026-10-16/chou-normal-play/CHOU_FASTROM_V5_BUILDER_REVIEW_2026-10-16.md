# FastROM v5 builder: independent read-only audit

Date: 2026-10-16 UTC, approximately 22:04–22:07. No emulator run, candidate write, source edit, or execution of the release builder/tests was performed by this reviewer. The candidate was reconstructed independently in memory and compared byte-for-byte. This report contains no ROM payload.

## Result

**The inspected v5 ROM exactly matches the declared bounded patch set.** No unexpected ROM-data, graphics, audio, vector, or size change was found. This is a construction/scope review, not an all-state gameplay-equivalence or hardware-compatibility certification.

- Source: 1,048,576 bytes; SHA-256 `514cfb608ef9107739795623973f18ff3aea48eb6c7509e63f957edd10e52378`.
- Fast v5: 1,048,576 bytes; SHA-256 `be1abb3b6e80610bc871757d24853fcc42df9f94f569a41ff1a1a09cb016eff6`.
- Independently reconstructed slow control: SHA-256 `eb8d1af577c03ca20988d99627a3a47d83d15305abf2f246519730bf90b332dd`.
- Inspected builder snapshot: SHA-256 `9d98875f302c1f54b0d42689ab916517898c050660cb05029b403816bf8b0dd9`.
- Inspected tests snapshot: SHA-256 `5f37dd2249171eab4ed7644c273f6c849b7a8a09050e811f49baa6a1893b2a8f`.

## Exact changed-byte accounting

178 bytes differ from the original, with zero differences outside the following set:

| Category | Changed bytes |
|---|---:|
| Reset call hook, file `$0001DB–0001DD` | 3 |
| Stub in verified filler, file `$000C90–000C96` | 7 |
| Previously selected code-bank operands | 25 |
| Additional closed-helper JSL bank operands | 135 |
| Additional task-root JML bank operands | 3 |
| Mapping header, file `$007FD5` | 1 |
| Checksum/complement, file `$007FDC–007FDF` | 4 |
| **Total** | **178** |

The 163 bank operands comprise 158 JSL targets and five JML targets. Each changes only the bank alias, with the target word and instruction opcode preserved. Three are bank02→82; the remainder are bank01→81.

Relative to v4, there are 140 differing bytes: the 138 newly selected bank operands and two checksum bytes. The new helper operands are exactly the full tuples in `audits/bank-mirrors/closed-helper-census.json`, without omissions or additions:

- Animation: 93
- Movement: 28
- DMA-descriptor preparation: 6
- RNG: 6
- Distance tests: 2

For all 135 entries, the original four-byte JSL encoding and exact target were independently checked against the source; the candidate has the same opcode/target word and the high bank alias. The three new JML roots match `task-root-census.json`: file `$00FF3B/$00FF3F/$00FF43`, targeting original `$019C86/$019CE0/$019DE5` through their high aliases.

The five separately proposed extra collision sites and optional bank02 cleanup groups are **not** silently included in this candidate. Their omission does not invalidate the selected bounded set.

## Reset, checksum and waits

The reset hook retains the original `$02F1` store, then enables `$420D`, using the original established M8/A.low=1 context and a balanced same-bank JSR/RTS. It runs after the original indexed reset clear of `$420D`; that clear remains unchanged. No D/DBR conversion is introduced. The stub's seven source bytes are all original filler. The prior audit's unused-space qualification still applies: filler and finite no-fetch evidence are not an all-state dynamic-read proof.

The diagnostic slow control changes only the stub's MEMSEL write to a zero store, then recomputes the checksum. Its code aliases remain identical to fast v5.

- Fast checksum `$4B1E`, complement `$B4E1`; the final byte sum modulo 65,536 equals `$4B1E`, and checksum XOR complement equals `$FFFF`.
- Slow checksum `$4B2D`, complement `$B4D2`; independently reconstructed final byte sum is consistent.
- Vector region `$007FE0–007FFF` is byte-for-byte original.
- ROM size, cartridge type and declared RAM fields are unchanged; the mapping byte alone advertises FastROM.

All five audited arithmetic wait sequences are byte-for-byte unchanged, including all NOPs:

- `$018977–897E`: eight NOPs after divide trigger `$018974`.
- `$0189B3–89BA`: eight NOPs after divide trigger `$0189B0`.
- `$018A76–8A79`: four NOPs after multiply trigger `$018A73`.
- `$018A84–8A8B`: eight NOPs after divide trigger `$018A81`.
- `$019718–971F`: eight NOPs after divide trigger `$019715`.

The added helper/task closures have no explicit hardware-math access according to the separate closed-flow census. No new wait deletion, shortened branch, data-bank operand or hardware-operation replacement appears in v5. The existing arithmetic-unit timing qualification and accurate-math test requirement remain applicable.

## Builder/test review and repaired finding

The initial builder rejected identical resolved paths but could overwrite the original through a distinct hardlink pathname. This was reported immediately. The parent repaired it before this final snapshot:

- Existing output or manifest paths are rejected.
- Actual output creation uses exclusive binary creation; manifest creation is also exclusive.
- Existing files, hardlinks and intervening path creation therefore fail rather than being overwritten.
- A valid-source hardlink regression test verifies rejection and unchanged source bytes.

The source SHA guard uses an explicit parser error, so it remains active under Python `-O`. The negative tests cover invalid content under both normal and optimized Python. Optional positive tests verify both output SHA values, exact size, checksum sum, and unchanged source. The reviewer independently reproduced both expected target SHA values in memory, but did not rerun the test program; parent-reported PASS is separate execution evidence.

Non-blocking limits: individual patch assertions disappear under `-O`; the immutable source SHA and independent expected-output tests carry the reproducibility protection. The builder reports the final SHA rather than enforcing a built-in expected final SHA. Output and manifest are not a transactional pair: a late manifest creation failure can leave a correctly created ROM without its manifest, while still preserving existing files.

## Scope wording and gameplay qualification

“Saved handler PBR data unchanged” should mean that the builder does not directly rewrite saved RAM frames. Runtime JSL/BRK/COP/yield frames can naturally contain `$81/$82` instead of `$01/$02`. The separate audit has already observed HDMA consuming a changed saved-PBR byte during one blank-screen transition. Thus the exact ROM-diff result must not be promoted to a claim that all runtime RAM or hardware inputs are identical.

Retain the bounded helper/root proofs, raw differences and timing qualifications. In particular, the original task-zero scope is broader than the new small closed helpers; this review does not replace its finite gameplay and interrupt/publication tests.
