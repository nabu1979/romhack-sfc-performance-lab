# 超魔界村: Enhanced Arthur Edition v1.1 と FastROM v5 の比較

実測日: 2026-10-17。対象は GoodLuckTrying の **Enhanced Arthur Edition** 日本版。Artoria Edition ではない。

## 結論

**今回の同条件デモ測定では、Enhanced FastROM版と自作FastROM v5の処理落ち削減は同等。** 残る待ち3回の位置も一致した。速度だけを目的にEnhancedへ移る根拠は、この測定では得られなかった。

- 原作の内容・操作を維持して軽くしたい: 自作v5が目的に合う。
- 空中操作などの任意設定、武器収集、ランキングのSRAM保存が欲しい: Enhanced FastROM版が目的に合う。
- Enhanced通常版は追加機能版であり、今回の処理落ちは原作と同じだった。

これは2本の内蔵デモでの結論。全ステージ、手動操作全般、実機での優劣や完全互換を保証するものではない。

## 同条件の実測

同じ日本版rev0を起点に、同じbsnesコア、同じ観測器、NTSC、CPU100%、速度hack無効、9600連続フレーム、電源投入から入力なしで測定した。Enhanced各版は別々の初期化SRAMから開始。途中セーブからの継ぎ足しは使っていない。

| 条件 | 第1デモ: 更新/経過/待ち | 第2デモ: 更新/経過/待ち |
|---|---:|---:|
| 原作 | 1012 / 1012 / 0 | 2332 / 2357 / 25 |
| 自作FastROM v5 | 1012 / 1012 / 0 | 2332 / 2335 / 3 |
| Enhanced通常v1.1 | 1012 / 1012 / 0 | 2332 / 2357 / 25 |
| Enhanced FastROM v1.1 | 1012 / 1012 / 0 | 2332 / 2335 / 3 |

「待ち」はデモ中の論理更新間で1フレーム余分に空いた回数。25→3は待ち88%減、デモ区間全体は22フレーム、約0.93%短縮。ゲーム全体が88%速くなる意味ではない。ホスト実行秒数は計測器の負荷を含むため速度比較に使わない。

FastROM両版の残り待ちは第2デモの更新1646、1669、2204に対応し、区間内の全更新間隔が一致した。タイトル・演出・ロードに要する時間は異なるため、電源投入からの同じ絶対フレーム同士を比べると不公平になる。デモ開始から同じ論理更新数で合わせた。

### 動作の対応と差

全3344論理更新について、原作とEnhanced通常版のcamera X/Y・slot・mode・OAMハッシュは一致した。デモの比較対象は対応している。

自作v5とEnhanced FastROMではcamera X・slot・modeが一致。一方、camera Yは26更新、OAMハッシュは28更新で異なった。原作対v5でもcamera Y30更新・OAM34更新に差がある。高速化により表示処理と更新の観測時点が変わる影響を含み得るが、この比較だけで全差の原因を確定したり「完全に同じ動作」とは言えない。

オブジェクト領域には改造で変わるコード・データポインタも含まれるため、そのハッシュ不一致だけでゲーム性が変わったとは判定していない。

## 技術的な範囲

| 項目 | 自作v5 | Enhanced通常 | Enhanced FastROM |
|---|---|---|---|
| 原版に対する実際の差分byte | 178 | 166,698 | 168,970 |
| ROM容量 | 1MiB | 1MiB | 1MiB |
| FastROM header/MEMSEL | 有効 | 無効 | 有効 |
| SRAM追加 | なし | 8KiB | 8KiB |
| 追加メニュー・ランキング等 | なし | あり | あり |
| NMI/IRQ vector値 | 原作のまま | 原作と同値 | 81FC / 83ABへ移動 |

v5はコードを高速アクセス可能なミラーバンクから実行する変更を、監査したforeground処理・helperに限定。ゲームデータ・操作仕様を足さず、NMI/IRQを変更していない。MEMSEL設定、FastROM対応header、checksum修正を含む。

Enhanced FastROMもMEMSEL有効化と高速ミラーバンクへの実行/参照変更を使っている。通常版との差は27,152byteあるが、これはコード挿入による位置ずれも含む。27KB分の最適化があるという意味ではない。割込まわりも通常版と異なり、v5より広い改変範囲。NMI vector自体は低bankなので「NMI全体が高速bankで動く」とは断定しない。

パッチ容量や変更byte数は性能・品質の順位ではない。Enhancedには機能・画像・文字等の変更が多数含まれる。作者配布にEnhancedのソースコードはなく、静的な機械語差分と説明書から確認した範囲である。公開disassemblyは原作再構成で、Enhancedのソースとは扱わない。

## ゲーム性と設定

説明書のSecret Menu設定はすべて初期OFF。OptionsのEXITに合わせL+Startで開く。

- Chest Hints: 宝箱出現地点の目印
- Slower Timer: 1カウント63→94フレーム。実時間を延長する設定で、処理速度改善とは別
- Enhanced: 空中操作、崖からの落下、投擲キャンセルを一組で変更。個別に3項目を選べるとは書かれていない
- Better Armor: 被弾時に鎧を段階的に失う
- Weapon Collect: 武器を保持しL/Rで切替
- Better Shield: OFF/ON/PERM。ONは防御しても壊れず、PERMは常時盾等
- 1-Up Fix: 壺の進捗をステージ間で維持
- Tripping: 姫変身時のジャンプ後転倒

通常Optionsでの音楽ミュート、1周目の姫の台詞をSTARTでスキップ、The EndからSTARTでタイトルへ戻る操作も追加される。

全OFFなら任意の操作/難易度変更を避けられるが、タイトル、台詞、鎧の回転ジャンプ絵、ランキングなど常設変更は残る。**原作ROMと同じ内容に戻す設定ではない。** 説明書のuncensor表記はUSAを基準とした説明なので、日本版で同じ規模の規制解除が発生するとは判断しない。

ランキングは4難易度×4分類、各20件。CLEAN/MINIMAL/ENHANCED/OTHERに分かれる。CLEANはTrippingを許すため、CLEAN表示だけで厳密な原作仕様とはいえない。

SRAMは設定・ランキング保存。途中から再開するゲーム進行セーブではない。Secret MenuのSTAGE/AREA/MUSIC/SOUNDは保存されない。今回、8KiBの割当、保存ファイルと再読込後の全8192byteが最終SRAMと一致し、範囲超過・想定外の保存ファイル要求は0件だった。ランキングを実際に登録して保持できるかは別途未試験。

配布FastROMパッチにはこれらの機能も含まれる。原作に速度改善だけを足すパッチではない。MSU-1は対応する改造済みROMへ重ねる別パッチで、今回未使用・未検証。自作v5へEnhancedを重ねる互換性は確認していないため、それぞれ指定の原版へ別々に適用する。

## バージョンと注意

作者配布ZIPのNotes.txtはv1.1で、変更履歴は「stage4ボス戦中のクラッシュ修正」。日本版プレビューもVER1.1。公開ページの古いキャッシュにはv1.0表記が残っていたため、検索要約のみで版を判定しない。

今回の9600frame走行では4条件とも正常終了。ただしstage4ボスには到達していないので、修正そのものの実機/エミュレータ再現試験はしていない。作者の修正履歴と、こちらの動作確認範囲を分けて扱う。

日本版原版SHA1: 35025845c2d54d262218ebe50161705b207c7f3d、CRC32: CF8A8DBA。USA用CRC6AABA901は日本版への適用条件ではない。パッチ適用後CRCは通常DA872543、FastROM5E73E891。保存したstatic-summary.jsonに全4条件SHA256とheader値を収録。

## 改善余地と次の優先順位

1. 速度だけならEnhancedへ移しても、このデモでは残り3回を消せない。まず同じ残留3区間を対象に処理負荷・割込・DMA時点を計測するのが具体的。
2. v5のこの第2デモで、残留待ちをすべて除く改善余地はさらに3フレーム、現在2335に対して約0.13%。ゲーム全体の上限ではない。
3. より価値があるのは、実操作で重い場面・後半ステージ・ボスの追加検証。Enhancedは設定で負荷もルートも変わり得るため、OFF同士の比較と追加機能ONの遊び心地は別試験にする。
4. NMI/IRQを広く高速化する案はDMA/表示のタイミングや互換性を変え得る。残り3回の原因確認なしにv5へ機械的に移植しない。今回はパッチの改変・統合はしていない。

## 再現資料と出典

- 同梱比較結果: comparison.json、static-summary.json、全4条件の比較用updates.csv（frame/ordinal/OAM/slot/mode/cameraを保持）、完了resource/input records
- 実行手順・observer: experiments/enhanced-arthur-comparison
- 作者ページ: https://romhackplaza.org/index.php/romhacks/super-ghouls-n-ghosts-enhanced-arthur-edition-super-nintendo-romhack
- 作者プロフィール: https://github.com/GoodLuckTrying/GoodLuckTrying/blob/main/README.md
- 直接資料: 本人提供のEnhanced Arthur配布ZIP内Notes.txt、Main/FastROM日本版IPS/BPS、プレビュー
- v5正本: https://github.com/nabu1979/romhack-sfc-performance-lab/blob/bf7ce18c46cd1bafb4a437223c7d7281fd06640d/results/2026-10-16/chou-normal-play/FINAL_FASTROM_REPORT.md

実行中に環境が一度巻き戻り、初回ローカル証拠が失われたため全条件を再測定した。また再測定のv5初回を出力取得状況確認中に途中終了したので、別名attract-retryで電源投入から再実行し正常完了した分だけ採用。原作の終了時serialize停止は確認されず、正常完了記録で否定された。未完了runは成功に含めない。
