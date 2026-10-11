# FF6 JP: caller / NMI publication 境界の独立監査

2026-10-11。これは能動的位相試験より前の自然baseline監査。後続の[有限遅延と負対照](SA1_FF6_PUBLICATION_CONTRACT_2026-10-11.md)とは観測段階を分けて読む。

本人提供の日本版 rev0 原本と、自然な cold boot の既存 capture を読み取り専用で調べた。監査自身は emulator を実行せず、hook・ROM・repository を変更していない。追加の passive capture は別途実行されたものを入力として受け取った。第三者の逆アセンブルや移植コードを本文へ転載していない。

## 結論

最小の将来契約は、**元の root 呼出しを同期的に置き換え、caller が持つ frame-ready byte `$17` を一切変更せず、全結果の回収と ABI 復元を済ませて `$7E:731E` へ戻る**こと。1 job の完了を frame の公開と混同しない。

実際の consumer は `$7E:30C0–30DF` の32Bだけでなく、**`$7E:3000–31FF` の palette 全512B**を DMA する。`$17` は palette 専用 flag ではなく、OAM・palette・任意の VRAM 転送・scroll 設定・一部の frame bookkeeping をまとめて許可する byte である。

元 caller は WRAM の古い palette を別面へ保存しない。gate=0 の間に同じ backing buffer を書き換え、NMI が公開前の buffer を転送しないことで、**前回の CGRAM 等の表示状態を保持する**。この構造は有望だが、遅延 worker / 部分 copyback に NMI を重ねた安全性はまだ未検証である。

## 根拠と観測範囲

- 原本 SHA-256: `7187333502021addc80ce27d5b0b4316dcac9318871e1c3ed5ed474b10177b65`
- 固定された自然実行: 520 frames、controller 入力なし
- 従来4 capture: frames367/399/434/466、同じ第1 pointer pair の fade31/23/15/7
- 追加10 capture: frames367/371、各 frame の全5 jobs、fade31/30
- 拡張 watch: gate `$17` 1B、DP `$E0–F2`、WRAM `$3000–3AFF`
- root 内の hardware transfer は address によらない別 trace でも観測
- source continuation / NMI / dispatcher の captured code は追加10入力で一致。各 capture の前後で code を含む未所有 WRAM の変更なし
- 最終 WRAM・画素・合成 save の final/file/reloaded は従来実行と byte 一致

独立集計は PASS。1,296,328 watched events、155 root jobs、31 frames、各 frame 5 jobs。root が動く frame 範囲は367–490。

## 5 jobs と本当の caller continuation

| queue slot / entry X | 現 palette 32B | 目標 32B | 自然 root 回数 |
| --- | --- | --- | ---: |
| 0 | `$7E:30C0–30DF` | `$7E:7BC5–7BE4` | 31 |
| 2 | `$7E:3040–305F` | `$7E:7BE5–7C04` | 31 |
| 4 | `$7E:3060–307F` | `$7E:7BE5–7C04` | 31 |
| 6 | `$7E:30E0–30FF` | `$7E:7C05–7C24` | 31 |
| 8 | `$7E:30A0–30BF` | `$7E:7BA5–7BC4` | 31 |

5つの出力は重ならない。slot2/4 の目標は同じ読み取り window。目標は出力・DP scratch・code・S-CPU stack と重ならない。これはこの自然経路の有限な pointer 集合であり、任意 pointer の許可ではない。

1. 自然 title loop の `$7E:50B5` が dispatcher `$749B` を呼ぶ。dispatcher は `$3200` の queue を走査し、slot を DP `$1D` に保存する。
2. palette task は `$72FD` に入り、delay byte `$3900+slot` が0のとき、reload byte `$3901+slot` を戻し、queue の `$3300/$3400/$3600+slot` から DP `$E0/$E3/$F1` を設定する。
3. `$731B` の呼出しから root `$7334` に入る。root は16色を処理し、`$734D` の RTS で実際に `$731E` へ戻る。
4. `$731E` 以降は8-bit Aへ戻し、slot を `$1D` から再ロードする。fade counter / delay を更新し、carry で task の存続を dispatcher に返す。root の X=0 を slot として使い続けるわけではない。
5. dispatcher の `$74C8` へ戻り、退避した走査 X を復元して後続 slot を進める。全走査後、title loop の `$50B8` から frame wait / publish `$7189` を呼ぶ。

10 capture の実 stack は root return `$731E`、dispatcher continuation `$74C8`、title continuation `$50B8` と一致した。155 root の全 return PC、slot 順序0/2/4/6/8、全 pair を拡張 trace でも確認した。

**root return 直後に publish してはいけない。** 次の4 palette jobs と dispatcher の残りの仕事がある。最後の root の最終 watched access から公開までも39,702–39,876 master clocksあり、公開位置は root の出口と同一ではない。この値は RTS からの時間でも、挿入可能な delay 予算でもない。

## gate producer / consumer の正確な役割

### Caller producer: `$7E:7189–71A6`

- NMI / auto-joypad 用の値 `$81` を hardware `$4200` に書いた後、`$718F` で DP `$17` に `$81` を書く。
- IRQ を許可し、`$7192` で `$17` が0になるまで待つ。完了後は IRQ を mask する。SEI は NMI を禁止しない。
- 待ちが終わってから DP `$32` の brightness と `$31` の次の HDMA mask を hardware に反映し、入力処理を行う。
- root / worker が独自に `$17` を clear / publish すると、この handshake と frame 全体の完成条件を壊す。

### NMI consumer: `$7E:71BF–71EF`

- native CPU context を保存し、DBR=0 / D=0、A8 / X16 にして `$71D5` で `$17` を読む。
- gate=0 なら共通転送・timer 更新を skip し、`$71E5` で0を書いて context を戻す。
- gate が非zeroなら `$71F1` の共通転送を行う。その後 `$15` の timer を非zero時だけ decrement、`$18` を increment し、最後に `$71E5` で gate=0 とする。
- 分岐は zero/nonzero 判定。`$81` の個別 bit が job 完了数を表す契約ではない。

### Ready 時の共通転送

- HDMA / DMA enable register を0にし、DP `$25–30` から scroll registers を設定
- channel0 で OAM source `$00:0300–051F`、544Bを転送
- channel0 を再設定し、source `$7E:3000–31FF`、512Bを CGRAM data port `$2122` に転送。trace 上の DMA PC は `$7E:72AF`
- DP `$10` が `$FFFF` でなければ、`$12/$14` の source、`$0E` の長さによる VRAM 転送も行う

OAM / optional VRAM の範囲・順序は captured code の静的確認。今回の拡張 palette trace で実測検証した consumer payload は全512Bの palette であり、他の転送 payload まで動的検証済みとはしない。

### 拡張 trace の結果

- NMI 153回: ready `$81` を読む150回、gate0を読む3回
- ready150回すべてで、512Bが `$3000→31FF` の順に読み出され、最後に clear。計76,800B
- 全 DMA byte が直前の WRAM 書込み shadow と一致
- 公開済みで未clearの期間に、512B palette backing への書込み0
- 31回の公開は直前に5 roots、120回は新しい root なし
- 最後の公開はframe519で pending、DMA0B。完了数には含めない
- 全155 rootsで gate0、各32Bを1回ずつ順番に store。合計4,960B
- roots内 NMI / IRQ / hardware transfer はすべて0。これは自然実行での不在であり、遅延時の安全性の証明ではない

**新 root がない公開でも palette が不変とは限らない。** frames498–515には別の copy routine `$7E:72BA` が毎frame96B、計1,728Bを書いている。将来の hook は他の producer を置き換えたり無視したりしない。

## scratch / ownership / alias

- root の通常所有出力は選択した32Bと DP `$E7–F0` の10B。DP `$E0/$E3/$F1` は inputであり、translated pointer を game側へ戻さない
- internal JSR の S-CPU stack residue 2Bは元呼出し由来。worker の private stack や mailbox と混同しない
- 全10 capture の128KiB WRAM差分は、選択32B・scratch10B・helper stack2Bだけに収まった
- 全155 roots の拡張 watchでも、palette32Bとscratch10B以外の writeなし
- `$E7/$EB` 等は他の object / palette-copy routine も使う。root外の scratch write sites を実際に観測したため、jobを送って caller を先に走らせ、後でscratchを戻す方式は契約外
- NMIの確認した経路は `$E0–F2` を書かない。元の context保存/復元は bridge が中断されることを想定しても維持する必要がある
- 10 entry の pending HDMA mask `$31` は0。ただしこれは hypothetical delay 中の hardware `$420C` 状態を単独で証明しない

## 最小の将来 live-offload 契約

1. **入口を限定する。** 同一ROM / 展開code / reviewed continuation、native M16/X16、D0、DBR7E、decimal clear、IRQ masked、index word `$00=0`、fade0–31、gate0、監査した source/destination pairだけを対象にする。初期段階は第1 pairだけ offloadし、残りを元CPUに残すことも可能。5 jobs全部の置換は必須ではない。
2. **CPUからは同期呼出しに見せる。** 1 outstanding job。snapshot完了→worker完了→全42B回収→ABI復元まで元callerを再開しない。queue・fade・scratchの先行更新や別job投入を許さない。
3. **gate / publisher を所有しない。** worker / bridgeは `$17` に書かない。元callerが5 jobsとその他のdispatch作業を完了してから、従来の frame wait で1回公開する。NMI enableやその実行を止めて「安全」を作らない。
4. **copybackは公開前に完了させる。** gate0を保ったままscratch10Bと選択32Bだけを戻す。palette copyback中のNMIはready routineを実行しない、という性質を実際にchallengeする。gate / input pointers / queue / code / save / mailbox / return stack を結果領域へ含めない。
5. **拒否と遅延失敗を分ける。** dispatch前に拒否した場合のみ、元のentry contextを保って元rootへ戻すfallbackを設計できる。dispatch後の timeoutでworkerを動かしたまま元処理を走らせたり、同じwindowを再利用したりしない。completion ownershipを確定するまでcallerを進めない。
6. **完了を元のABIで見せる。** A/X/Y/P/D/DBR/E/Sと実return PC `$731E` を契約どおりに戻す。割込みが残すstack residueは、非割込みのcaptureとの全RAM byte比較とは分けて、許可範囲と復帰の整合性を検証する。
7. **live mapper/saveは別の必須条件。** 現在の隔離fixtureはFF6全体のHiROM→SA-1 mapper、8KiB saveの保持、gameでの初期化/再入を実装していない。この監査はlive builderの許可にはならない。

この最小案では表示が古いまま延びる可能性がある。gate0のNMIではtimer / frame counterも進まないため、データ整合性とframe timing / deadline / 入力応答の同値性は別々に評価する。

## 次に必要な有限検証

今回、全5 pair・全155 roots・全512B palette consumerの自然観測は補えた。次は単に同じ520 framesを長く回すのではなく、以下の有限なphase challengeが必要。

- 元NMI handlerを保ったsource-context環境で、snapshot途中、worker待ち、scratch回収途中、palette回収の各store命令境界、各slotのroot return直後にNMIを重ねる
- 1 VBlankを越える待ちと複数VBlankの待ちを含める。gate0ならDMAへ未完成bufferが出ず、既存CGRAM/OAM状態が維持され、contextが戻ることを確認
- 5 jobs後のcaller continuationとready storeの前後をchallengeする。`$4200` 設定と `$17=81` の間でNMIが来る場合も含め、old-or-complete-newであり、lost wakeup / 早期公開 / 二重消費がないことを確認
- all5 slotsの通常完了とdispatch前拒否fallbackを、元callerのqueue/counter/戻り先まで比較する。後続の別palette producerも保持する
- traceに `$17`、全512B palette、DP/queue、source windows、NMI entry/exit context、channel0設定と `$4200/$420B/$420C`、OAM / optional VRAM範囲を加える。hardware DMA/HDMA観測はjob内だけでなくsnapshotから最後の回収まで取り、pending `$31` と実hardware状態を区別する
- consumerで全frameの完成snapshotと一致することを検証し、故意の早期publish / 部分結果公開を負例として検出できることを確認

合格後に言えるのは、指定したsource path・pointer集合・NMI phase集合でのpublication適合まで。全場面・全IRQ / HDMA構成・実機・full-game性能・実save互換へ一般化しない。

## 同梱物

`metadata.json` は独立集計、input hashes、captured code region hashes、pointer集合、観測の限界を持つ小さな公開用metadata。ROM/RAM/state/画面/raw bus/code payloadは本文にもmetadataにも含めない。

### 再集計

同梱の独立 checker は標準Pythonだけを使用し、指定したJSON以外を書かない。入力は拡張watchの155-job capture、先頭10件の全WRAM capture、原本ROM。比較prefixを指定すると従来runとの最終WRAM・画素・合成save同一性も検査する。

```sh
python check_ff6_all_palette_publication.py \
  --prefix /private/ff6-all-palette-520 \
  --rom /private/Final-Fantasy-VI-J-normalized.sfc \
  --compare-prefix /private/ff6-on \
  --out metadata.json
```

元入力は exit0 / PASS。別の一時コピーへ加えた3つの検査器負例はすべて exit1 / FAILを返した。

- DMA1byteの値不一致 → latest-write比較で検出
- DMA1byte欠落 → 全512Bの連続順序検査で検出
- ready中のpalette書込み追加 → 未clear公開中の更新検査で検出

これはtrace検査器の負例であり、emulatorへ遅延や早期公開を注入した試験ではない。結果は `checker-negative-controls.json` に集計した。checkerはこの固定された520-frame自然baseline用で、位相challengeや別sceneを同じ合格条件で判定する用途ではない。
