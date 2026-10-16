# Gradius III 第6面: resident SA-1 dispatch の限定試作

## 結論

本人承認の触手2区間に限り、敵処理・当たり判定を含むゲーム本体dispatchとOAM生成をSA-1へ移し、ゲームRAMを共有BW-RAMへ常駐させる独自試作を実装した。通常100%クロックのbsnesで実測し、**冒頭370→599、密集297→591更新完了**を得た。同じ更新番号で比較すると、冒頭370更新・密集297更新のゲーム状態と観測した処理順序が一致する。密集区間の音声転送はpayloadと正常完了が一致し、完了時刻は変わる。

これは**既存fixtureを明示的に移行して測る試作**である。起動初期化、全編、実機、任意入力を保証する通常の試遊版ではない。前回納品ZIPの置換や新しい配布ROMの納品は行っていない。先行SA1-Rootのソース取り込みは行わず、所有者ROMの命令・データと既存の独自OAM実装を使って実装した。先行実装の再利用許諾が確認できたという主張はしない。

## 条件と速度

- bsnes upstream `78474e5d39f58872dc21aca18cf9eb583b147fe7` と既存research hooks。SCPU/SA1とも100%、accurate PPU/DSP、同じ入力B押下、同じ2つの保存状態。
- 旧版を同じ安全なforeground境界 `$0081C3` まで進めてから計測。600回の `core.run()` に先頭の部分フレームを含むため、対象NMIは両者599回。
- 旧版の前回未整列測定371/600と今回370を混同しない。今回は双方同じ整列手順の対照。
- 無敵fixtureの `$0346/$0350=2` を**両者とも各accepted update入口**で適用。高速側だけ動画フレームごとに多く入力介入する比較を避けた。自然な無改変プレイの証明ではない。
- 1 core、nice10、実行上限90秒、アドレス空間2GiB。各エミュレータは直列実行。

| 区間 | 旧版 accepted / completed | resident accepted / completed | resident SA1 dispatch / OAM入口 | busy拒否 旧→新 |
|---|---:|---:|---:|---:|
| 触手冒頭 | 370 / 370 | 599 / 599 | 599 / 599 | 229 → 0 |
| 触手密集 | 297 / 297 | 591 / 591 | 591 / 591 | 302 → 8 |

完了数の増加はそれぞれ61.9%、99.0%。residentの更新間隔は冒頭1 frameが598回、密集1 frameが582回・2 framesが8回。3 frames以上はない。

同じ最初の280完了更新で費用を比較する。単位は共通master clock。accepted NMI入口から `$0082BA` のbusy clear直前までで、NMI前処理、ゲームdispatch、OAM、同期待ち、ROM/RAM競合、SCPU後処理を含む。初回fixture移行とbusy clear命令自体は含まない。

| 区間 | mean 旧→新 | p95 旧→新 | max 旧→新 | nominal 357368超過 旧→新 |
|---|---:|---:|---:|---:|
| 冒頭 | 447331 → 203300 | 669758 → 294818 | 754304 → 327970 | 200 → 0 |
| 密集 | 503030 → 248170 | 778818 → 344582 | 862306 → 379308 | 258 → 8 |

平均費用は54.6%、50.7%減。密集側にはまだ1 frame予算を超える更新が8件ある。これは仮定の予算計算ではなく、実装を実行して観測した値。

## 状態・挙動の確認

比較器は最初の280更新に加え、全共通prefix（冒頭370、密集297）を入口と完了で独立に検査する。snapshot長、entry/complete ID連続性、順序、非ゼロのpass coverageを確認し、短い方を黙って切り詰めて合格にしない。速度差がある600-frame終了画面同士の一致は要求していない。

- authoritative BW-RAMを元の128KiB論理RAMに対応させる。pointer bank 4箇所、型0 DMA descriptor bank 5箇所だけを厳密な40→7E / 41→7Fの組で正規化。隣接byteや任意の同じ数値は除外しない。この有限schemaは任意キューの一般parserではない。
- SCPU stack `$1D00..1DFF` は除外。割込み時のforegroundが速度によって異なるため、cross-ROM stack byte一致は意味を持たない。各ROM内部ではbridge前後のS/D/DBR/E保存を検査。
- `$BC83/$BC89` の分岐passと `$F421` の敵dispatchの更新順・A/Xを比較し一致。全未観測call graphを証明したという意味ではない。
- OAMを含む論理RAMが同じ完了更新で一致。bridge後A/X/Y/P/DBR/EもDP対応後一致。DMA0..7の実レジスタ各0..6をbridge前後比較し違反0。
- candidate PC allowlist・D/DBR/MX context・SA1入口stack/DP/DBR/E・stage scope・HDMA禁止のguard違反0、各599/591件の非ゼロABI/DMA検査。旧版対照v7には新しいcontext guardがないことを集計に明記。

`completed` はSCPU後処理を終えbusy clearへ到達した数で、SA1の入口数とは別に数える。OAM入口は完了数と同数で、比較snapshotはその後に取得する。一方、**後続NMIによる各PPU/DMA公開の独立完了カウンタは今回未実装**。表示publication全体の一般的な安全性や全フレームの視覚的同一性まで主張しない。

## 音声と観測器

冒頭は音声転送jobなしで音声workspaceも一致。密集は更新177で同じpointer35392のjobを要求し、646件の順序付きcontrol/ACK、641 payload bytes、正常完了、APURAM `$3C00` の同じpayload到達を確認した。

Payload SHA256: `f55b07ea103f7c7c3f1c4bd459efc7bf95d13784a56778487940e8bd782d6f3e`。

旧版の完了は更新227/NMI482、residentは更新287/NMI295。最初の280更新より後のcandidate完了まで確認している。内容と完了は同値だが、音声時刻・音声workspace全byteの一致とはしない。密集のみ、このjob証拠が合格した後に `$1F00..1F31` と `$3800..3BFF` の非同期workspace差を別分類する。pointer bank `$1F05` は分類除外に埋めず別途検査する。

各ROMについて観測ON/OFFのRAM・IRAM・画面PPM・serialized stateを比較し、2区間×2 ROM×4種=16比較で完全一致。OFFでもfixture移行と入力介入は残す。OFFのゼロguard countを合格証拠に使わない。

## 実装と残る範囲

128KiB共有RAM常駐、clone ROM bank20..2F、独立IRAM stack/mailbox、IRAM上の46byte SCPU bridgeと92byte SA1 worker、30byte乗算adapter。SA1がgame-mainとOAMを順に実行する。毎更新の全RAMコピーを行わず、SCPUは共有データをNMI/DMA/audioで読む。初回seedはテストfrontendが一度だけ行う。初期ROM-poll版はバス競合が大きく、IRAM-pollへ直した。

未対応: cold boot初期化、一般のRAM/間接pointer移行、HDMA、全ステージ/ボス/武器/死亡/メニュー、実機、save-state互換、先行ROMとの同一条件速度比較。特に既存HDMAコードのDP-indexed MMIOは追加対応が必要で、今回HDMAが起動した場合はguardで拒否する。対象を広げるにはこれらを新たに検証する必要がある。

試行中に密集audioのDP constructor `$9946` 漏れを発見して修正。v8はゲーム状態比較が合格でもNMI入口context1件が未登録でprocess exit11となり、guard失敗として保存した。実際の割込みcontextをレビューして正確なtupleを追加し、同じROMのv9を再実行して違反0を確認。失敗を合格に読み替えていない。

## 再現物

- [builder / frontend / 手順](../experiments/gradius3-sa1-rom/RESIDENT_DISPATCH.md)
- [状態・音声・guard集計](../results/2026-10-16/gradius3-resident/comparison-v9.json)
- [速度・ABI・実行上限](../results/2026-10-16/gradius3-resident/timing-and-abi.json)
- [観測ON/OFF比較](../results/2026-10-16/gradius3-resident/observer-equivalence.json)
- [入力識別と再現検査](../results/2026-10-16/gradius3-resident/verification.json)
- [旧v8のguard失敗記録](../results/2026-10-16/gradius3-resident/comparison-v8.json)

正本へ保存するのは独自source、アドレス/型inventory、集計、検証結果。ROM、IPL、保存状態、RAM/audio raw dump、ゲーム画像は含めない。
