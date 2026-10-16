## 2026-10-17 JST: Chou Makai-Mura normal-play FastROM selected

FastROM v5 is the selected personal build (not SA-1). The second automatic demo retains 2,332 game updates while observed non-update frames fall from 25 to 3; the first demo already updates every frame. Normal start, movement/attack/jump, pause/unpause and death/revival were checked. Uninterrupted 14,400-frame final-ROM and 9,600-frame original/slow-control checks pass the documented comparisons. The investigated blank-transition transfer difference is masked before display enable. See the [final report](../results/2026-10-16/chou-normal-play/FINAL_FASTROM_REPORT.md) for exact evidence and finite testing limits. ROM delivery is private; GitHub contains source and reports only. Earlier checkpoint text below is historical and superseded for this title.

## 2026-10-16 Chou Makai-Mura live-bridge checkpoint (not released)

The v4 slow-access control matches 9,600-frame video/audio and 3,344 logical game updates; a blank-transition DMA bank-byte difference remains under targeted review. Live OAM-only SA-1 transfer/worker tests are running: initial mean transfer-inclusive cost is higher than S-CPU, so isolated speedups are not treated as a playable performance result. Bounded FastROM v5 and normal-controller tests continue. See [working status](../results/2026-10-16/chou-normal-play/WORKING_STATUS.md). No final ROM is released by this checkpoint.

# 現在地と研究の完了条件

## 2026-10-16 超魔界村の通常プレイ高速化（進行中）

本人の追加依頼で日本版原ROMを確認し、原処理を保持するFastROM候補と大きいSA-1 jobを比較中。14,400フレームの自動デモ試験では、2本目の2,332更新区間の更新抜けが25→4回。SA-1 culling＋OAMの隔離30入力も同値だが、転送・割込込みのlive移植とは別。通常操作と同配置対照の検証が継続中で、完成ROMは未配布。[測定と限界](../results/2026-10-16/chou-normal-play/WORKING_STATUS.md)。以下の超魔界村に関する旧記述は過去時点の履歴。

## 2026-10-16 デモ巡回の停止修正（Fix2）

Fix1の2種類目のデモ停止を再現し、敵・武器・メニュー・描画転送の移設漏れを修正。最終ROMで4種類のデモが一巡し、最初へ戻って855更新まで進む45,600フレームと通常操作回帰を確認した。各デモのSCPU対照、終了演出、観測器ON/OFF、144件のテストも合格。全編・実機保証とは区別する。[修正と検証範囲](GRADIUS3_DEMO_ROTATION_FIX_2026-10-16.md)。以下は旧版の履歴。

## 2026-10-16 初回デモ後半の停止修正

提供済み通常版の停止を再現し、初回デモの後半と終了後ランキング処理を修正。[停止修正報告](GRADIUS3_DEMO_FREEZE_FIX_2026-10-16.md)に原因・新規起動からの再確認・残る範囲を記録する。以下は修正前を含む履歴。

## 2026-10-16 通常進行と最初のデモへの適用拡張

元の面順で開始する通常プレイ用SA-1版を実装。第6面だけだった本体処理の移管条件を、全ステージの通常プレイ状態と最初の自動デモへ広げた。無操作起動経路の不足も修正し、通常開始・ポーズ・死亡後の復帰を確認。全ステージでの動作保証や実機確認とは区別する。

[変更内容・測定結果・再現方法](GRADIUS3_NORMAL_PLAY_2026-10-16.md)。以下は過去の版の記録。

## 2026-10-16 通常起動対応版

第6面resident試験を通常起動可能な試用ROMへ進めた。起動時RAM移行、通常メニュー、ポーズ、死亡・再開を有限検証。元の面順と植物面練習開始の2種類を用意し、全dispatch移管は植物面の通常プレイ状態に限定。全編・実機の互換性は未確認。詳細は[通常起動版の報告](GRADIUS3_COLDBOOT_RESIDENT_2026-10-16.md)。以前の記録は以下に保持する。

2026-10-11。技術成果の基準commitは `ef273cb65301aef211c4bcce821fdabcc278dd56`。その後の案内整理は測定結果やruntimeを変更しない。[タイトル別の到達層](SA1_APPLICABILITY_MATRIX.md) / [利用手順](USAGE.md)。

## 2026-10-15 第6面の追加試用版

10月11日の6タイトル基礎研究完了とは別に、本人の追加依頼によるGradius III第6面の個別軽量化を実施した。[追加報告](GRADIUS3_STAGE6_COLLISION_2026-10-15.md)とcommit `230bb8589f08c6ea6b8839642d82c6f59abf369c`が、この限定成果の根拠。既存OAM v0.1を保持し、その上にステージ限定の当たり判定FastROM化を加えている。

準備済みの触手3区間・各600 framesでゲーム更新回数が2.79〜6.07%増加した。音声転送の完了時刻は変わるため全状態の完全一致とはせず、観測した3転送のpayload・正常完了等の一致と区別する。全編、ボス、全武器構成、実機は未検証。

本人の保存承認（Slack C0C6NK8RBH7、thread 1791674994.902379、message 1792062654.757689）後、試用版ZIPを既存の本人専用Driveへ保存し、再取得したZIPと全5ファイルの一致を確認して納品報告した（1792062753.567589）。この納品は本人の試遊後の採用や全性能作業の完了を意味しない。現在は納品済み試用版へのフィードバックに対応する段階で、追加の改修・検証は具体的な依頼や不具合の内容に沿って判断する。

## 2026-10-15 試遊後の残存負荷調査

本人から体感改善が小さいとの報告と追加調査の依頼を受け、先行比較先がSA1-Rootであることを確認した。[残存負荷調査](GRADIUS3_STAGE6_RESIDUAL_2026-10-15.md)では、納品済み版の触手冒頭371/600更新、密集区間297/600更新を再現。OAMやcollision単独を理想的に無料化しても1フレーム予算を超える更新が残るため、本体dispatchと共有RAM常駐を合わせる構成を次の有力案とした。この調査時点では新しい高速化ROMや広いRAM remapは未実装・未納品だった。先行版のROMとの同一条件速度比較も未実施。

## 2026-10-16 触手2区間の共有RAM常駐試作

本人の承認後、敵・当たり判定を含むgame dispatchとOAMをSA-1へ移す独自試作を実装した。[実装・実測報告](GRADIUS3_STAGE6_RESIDENT_DISPATCH_2026-10-16.md)では、同じ安全境界へ整列した600-frame窓で冒頭370→599、密集297→591更新完了。同じ更新番号のゲーム状態と観測処理順が一致し、音声payloadと完了も確認した（音声時刻は異なる）。既存fixtureを明示移行する有限試作であり、cold boot・全編対応の通常試遊版ではない。正本にsourceと検証結果を保存し、先行コードは取り込んでいない。

## 目的と判定

目的は、将来の改造で選べる処理退避手段を増やし、使える条件と使えない条件を把握すること。6タイトルによるこの基礎研究の有限な完了条件は満たした。保存地点に到達したためではなく、次の組を実装・実測・負対照で対応付けられたためである。

1. **異なる入力条件を識別:** 6つのROM hash/revision、LoROM/HiROM、Slow/FastROM、保存RAMあり/なしを区別。特殊chip併用は対象外と明示した。
2. **共通部を実際に再利用:** worker・転送・同期・ABI・受入guardをprofileと分離し、別タイトルの自然入力と異なる仕事の形へ適用。Gradiusの固定完成版も保持した。
3. **役に立つ仕事量と不適合を比較:** FF6 palette、RS1 scatter等の転送込み費用と、小仕事の逆効果を測定。同値性だけで高速化成功と判定しない。
4. **結果の公開と保存を独立検査:** 元consumerの所有権・割込み公開・途中終了・save alias/extentを調べ、早期公開や証拠欠落を故意の負例で検出した。
5. **再現可能な根拠と拒否条件を保存:** 入力識別、固定source、実行上限、観測器の対照、失敗記録、機械可読集計と再現CLIがある。未知のlive条件は受入を解除していない。

この目的に対する必須の追加エミュレータ実験は残っていない。以下は適用範囲の限界であり、特定の完成移植を作る場合には改めて必須になる。

## 実装済み共通部

[現行runtime](../experiments/sa1-profile-runtime/README.md) が正本。

- 固定ROM・kernel・CFG・入口/出口ABIの受入、所有範囲と配置のguard
- worker起動、request/complete、入力転送・出力回収・実return PCの照合
- immutable ROM descriptorと動的範囲、限定的なRTS/JSR・DBR/pointer変換、有限scatter形状
- 元CPU oracleとSA-1の全snapshot/ABI/命令・data bus比較、転送込み費用
- source mapperとfixture mapperの分離、8KiB合成save・battery/alias検査
- title adapterを通す公開/回収、観測器の非干渉、途中jobと故意の故障の拒否

任意65816プログラムを自動変換するコンパイラではない。ROM内位置、D/DBR/M/X、pointer、buffer所有権、MMIO、公開flag、consumerの意味はprofile/個別adapterで監査する。

## 証拠の層

| 層 | 保証できる範囲 | 追加では保証しないもの |
| --- | --- | --- |
| 静的・記号検査 | 指定したcode形状、mapper関係、有限な境界 | 自然な到達、起動、timing |
| 隔離job比較 | 採取入力での計算/ABI/アクセス、測った転送費用 | 元ゲームへのlive組込み、FPS |
| 公開protocol試験 | 指定位相での元consumer、無効化/回収/公開、負対照 | 全位相のdeadline、全場面、他タイトルのflag意味 |
| live移植 | Gradius OAM版の起動・操作・代表場面 | 全game logic移植、全場面/実機保証 |

FF6のNMI位相試験は元CPU処理へ明示した遅延を入れた試験であり、SA-1 worker入りのlive版ではない。超魔界村は限定公開probeで、高速化完成ROMとは呼ばない。

## 既知の未対応

- FF6/RS1の全ゲーム起動配置、通常.sfcのboard/header判定、原save adapter
- FF6 workerを含むlive copyback、RS1のlive HDMA位相/deadline
- 超魔界村の大きいculling/OAM、悪魔城の混在ROM/RAM DBRなど追加形状
- SA-1以外の特殊chip併用、全SFC/全場面、実機timingの独立校正
- PPU表示/転送上限やAPU等、SA-1計算を増やしても変わらない制約

HiROMのMMC設定後の主要ROM窓保持は記号的に成立したが、40–7Dの元ROM alias、reset/bootstrap、コピーheaderによるExHiROM判定、保存RAMは別gate。[HiROM資料](SA1_HIROM_LAYOUT_FEASIBILITY_2026-10-11.md)

## この先を選ぶとき

具体的な改造や完成ROMを対象にするなら、[次の問いと完了判定](../ROADMAP.md)から一つの有限な対象を選ぶ。今回の探索を無期限に続ける必要はない。一方で「完成移植も済んだ」と読み替えて未対応guardを外してはならない。



