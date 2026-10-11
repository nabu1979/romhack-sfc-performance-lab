# SA-1 共通契約の拡張：動的メモリ参照と割込み下の結果公開

2026-10-11 UTC。前段の [4タイトル共通化](SA1_FOUR_TITLE_GENERALIZATION_2026-10-11.md) に続く検証。

## 結論

**固定範囲の小kernelに加え、ROMから出力先・長さを求める処理と、元ゲームのNMI/IRQを止めない結果回収を、共通core＋明示的なタイトル契約で扱えた。**

- 魂斗羅スピリッツ：通常起動から採取した4呼出しで、二段階のROM参照、動的WRAM出力、CPU状態、順序付きread/write列が元S-CPUと一致。出力長は96・96・2・32 bytes。
- 超魔界村：タイトル、導入、第1面の元ゲームコードを動かした私的試験ROMで、S-CPUによる先行無効化→SA-1計算→42-byte回収→元の公開点、という契約を検証。第1面600 framesでは326回の戻りABIも一致。待機中に実NMI97回・実IRQ329回が入った。
- 回収途中を故意に遅くした試験も成立。先行無効化を削除した負の対照は、古いOAM末尾をDMAが読む競合を検出した。
- Gradius v0.1は共通coreから全byte同一に再生成でき、既存成果を保持した。

目的は、**将来の改造設計で選べる処理退避手段と、その適用条件を把握する基礎研究**。計算負荷を軽減できれば改造の選択肢が広がるが、SA-1を全改造の必須前提とはしない。転送・同期込みで得になる仕事を選ぶ必要がある。追加できる機能数や全SFC対応を実証したものではない。PPUの描画・VBlank転送量、APU、ゲーム固有の同期などは別の制約である。

## 1. 共通部分とタイトル依存部分

共通部分：

- 制限付きCFG/ABI検査、SA-1 worker、要求番号と完了待ち、CPU16転送
- ROM descriptor→ROM内count→線形BW-RAM出力という契約のguard生成
- 順序付き実効busアクセス検査とwrite-before-read検査
- S-CPU所有のword無効化、フラグを含めない回収、外側の継続コードへ戻す仕組み
- passive CPU/SA-1 memory observer、S-CPU DMA/HDMAアクセス観測、interrupt/return境界記録

タイトル別profile/adapter：

- ROM/revision/hash、kernel境界・ABI・relocation、ROM bank、descriptor形式、出力許容範囲
- どのフラグを誰が所有し、どの割込みが何を読むか
- 元の公開順序、reset/call-site adapter、自然入力で到達するレシピ

通常のlive ROM生成器は依然、既に検証済みのGradiusだけを許可する。超魔界村の新生成器は、独立した明示的な「私的公開契約試験」であり、任意profileへlive移植許可を与えない。

## 2. 魂斗羅の動的参照

対象は日本版 `$00:9ACA–9B36`、109 bytes / 59 instruction sites。descriptorのbankは5、palette sourceはbank8。ROM側のbyte-length-minus-oneを解釈し、WRAMへの出力先と長さを決める。元のlong storeのbankだけを `$7E→$40` に移す。D=0のI-RAM scratchを使い、ROM参照用DBRの5→8→5は保持する。

通常起動・入力なしのframe905/1084/1585/2054から4種類のdescriptorを採取。2件は同じ96-byte範囲だが減光入力が異なり、残り2件は別のROM source、出力先、長さを持つ。捏造したゲーム状態を自然入力として数えていない。

| 出力長 | 元kernel単独 S-CPU clocks | 転送・guard・待機込み S-CPU clocks | 結果 |
|---:|---:|---:|---|
| 96 | 41,416 | 23,020 | 短縮 |
| 96 | 39,446 | 22,656 | 短縮 |
| 2 | 1,494 | 3,610 | 遅くなる |
| 32 | 14,290 | 9,828 | 短縮 |

同じ入力を隔離したS-CPU oracleとSA-1 fixtureに渡した比較。元ゲーム中の計測値とはrefresh/開始位相が異なる場合があるため、表は隔離oracleを基準にしている。ゲーム全体のFPSではなく、live palette hookもまだ組み込んでいない。

全件で以下を確認した：

- 元captureとS-CPU oracleの全128KiB WRAM入力/出力、entry/exit registerが一致
- SA-1の10-byte scratch＋動的palette出力、A/X/Y/P/D/DBR/E、通常RTLのstack差分が一致
- 実行命令の相対順序、immutable ROM read、論理RAM read/write、stackアクセスが一致
- 契約外の実効アクセスとread-before-writeが0

[最終4件の結果](../results/2026-10-11/sa1-dynamic-publication/dynamic-positive-final.json)。96-byte先頭ケースでは4,521 bus events、うち1,454件のROM/RAM data read/writeを順序付きで照合した。命令fetchとstack return targetは別分類し、移設によって異なるreturn addressをデータ同一性と混同しない。

### Guardと拒否

Aの監査済み範囲、M/X/decimal、descriptorのROM窓、source pointer、countの奇偶と上限、bank wrap、出力先の整列・上下限・除外領域を実行時に検査する。失敗時は要求を送らず、copybackせず、失敗statusを立て、caller A/X/Y/Pを戻す。

[17件の実行時拒否](../results/2026-10-11/sa1-dynamic-publication/dynamic-runtime-rejections.json) で、未dispatch、BW-RAM不変、ゲームWRAM不変、caller context/RTL復帰を確認。M8/X8/decimalの負例は通常builderの受入検査を通した後、生成済み試験bootstrapだけを意図的に変更したもの。元ROMは変更しない。

E=0、正しいD/DBR、caller stack領域、同時再入禁止は入口契約であり、このruntimeが不正状態から安全復旧するとは主張しない。ROM descriptorは実行中に変化しないことが前提。WRAM中の可変descriptorにはsnapshot/version管理が別途必要。

## 3. 超魔界村の公開契約

元の40-byte initは44 bytesを書き換えるが、`$0379/$037A` は単純な「OAM ready」ではない。NMIのOAM DMAと複数のVRAM処理を制御し、通常callerと短いcallerでは後段の公開順序も異なる。NMIは`$0379`を消去せず、level gateとして読む。

採用した契約：

1. S-CPUで元と同じword無効化を行い、`$0379`と`$037A`を同時に0へする
2. 元initをSA-1で計算する
3. フラグ2 bytesを除いた42 bytesだけをS-CPUの直接load/storeで回収する
4. 元のcontinuationへ戻す。元のゲームコードが各場面の順序で公開する

DMA0や`$2180`を転送用に借りず、S-CPUのI flagを一律に立てず、ゲームのNMI/IRQ制御を残す。完了通知はpollingで、SA-1由来IRQをゲームのHV IRQ handlerへ流さない。wrapper内で新たなready=1を発行しない。

[静的な所有者/公開順序監査](CHOU_PUBLICATION_STATIC_AUDIT_2026-10-11.md) と [実装profile](../experiments/sa1-profile-runtime/profiles/chou-makaimura-jp-oam-init-publication.json) を参照。

### 実割込みと負の対照

元ゲームをcold bootし、900-frame単位のstate継続でタイトル→導入→第1面へ進めた。計算中のpreemptionを確実に観測するため、私的試験だけでSA-1 workerに意図的なdelayを入れている。これを速度測定や完成ROMとして扱わない。

- 第1面600 frames：326回収、326戻りABIが成立。NMI/IRQ各600回のうち、bridge内にNMI97回・IRQ329回。元の通常公開点 `$01:B223` を観測
- 先行のタイトル/導入では短い公開点 `$01:803D` も観測
- 42-byte回収先への割込み/DMAアクセスは、無効化後の観測期間で0件
- 回収の最初のwordを書いた後にもdelayを入れた対照：9件の完了回収で、部分回収中にNMI63回。window末尾の未完了1件にも6回があり、合計69回。未完了件は成功件数に加えない
- 先行STZを3個のNOPへ置換した負の対照：33件でNMIがnonzero gateを読み、各32 bytes、計1,056回のOAM末尾DMA readが計算待ち中に発生。最終出力hashは正しくても、公開契約は不成立になる

[第1面の公開検査](../results/2026-10-11/sa1-dynamic-publication/chou-publication-gameplay.json)・[戻りABI](../results/2026-10-11/sa1-dynamic-publication/chou-gameplay-boundaries.json)・[部分回収preemption](../results/2026-10-11/sa1-dynamic-publication/chou-copy_preemption.json)・[負の対照](../results/2026-10-11/sa1-dynamic-publication/chou-negative_late_invalidation.json)。

これで、観測した呼出しにおける無効化、回収、元continuationへの復帰とconsumerの非接触を確認した。全OAM/VRAM payloadの世代一致、全間接DMA descriptor、全場面、実機は未検証。遅い完了がどのVBlankへ間に合うかは変化しうるため、元ROMと同一タイミングとは主張しない。

## 4. 観測器、回帰、失敗試行

公式bsnes固定commit `78474e5d39f58872dc21aca18cf9eb583b147fe7` の既存passive instruction版へ、追加のread/write hookを適用した。元のbus操作を再実行せず、その一回の実アクセスのaddress/valueを記録する。CPU命令、S-CPU DMA/HDMA、`$2180`内側のWRAMアクセスを含む。SA-1 DMAの一般的な追跡機構ではない。

同じ第1面stateから600 framesをobserver on/offで実行し、WRAM・画面・全serialized stateがbyte単位で一致した。[非干渉結果](../results/2026-10-11/sa1-dynamic-publication/noninterference.json)。Gradius v0.1再生成SHAも従来どおり `d3be649c1e26c62cab0f3091dfa80cb7107169646526df3c3bbfd55183b9e124`。[保存確認](../results/2026-10-11/sa1-dynamic-publication/gradius-preservation.json)。

37件の既存受入テストに26件の契約境界と14件の検証器負例を追加、計77件。レビューで見つけたdynamic profileのp-only入力許可と、除外範囲上端`$10000`のemitter問題を修正し、拒否/境界テストに含めた。

保存前レビューでは、旧observerの`$2180`内側WRAM未観測、途中ジョブの過剰な除外、return PC/入口条件/公開点/出力hashを必須にしていない検査を見つけた。これらを修正し、旧ログだけから新しい観測範囲を主張せず、修正版でcold bootから再測定した。部分ジョブも安全性検査の対象とし、最終の実行中ジョブだけを未完了として扱う。hardware interruptのstackと回収先は明示的に非重複とする。observer on/off一致は同じ試験ROMの非干渉であり、元ROMとのゲーム状態完全一致ではない。

未成功の試行も区別する：最初の46-byte palette候補は900/1800 framesで到達せず、通常introで到達する109-byte候補へ変更。最初の900-frame監視は実際の初回到達905に足りなかった。2400-frameの8種類要求では4種類を採取してexit10、後の再現は4件を要求する。長いobserver-off実行1件は並行負荷下で90秒上限となり、より短い同一state比較へ変更した。超魔界村の最初の一試行は指定return PC誤りでevent capに達し、builderが返す正しいPCで再実行した。これらを検証passへ数えない。

## 5. 次の適用条件

4原本はLoROM/SRAMなしの同じhardware群だった。追加されたFF6はHiROM/FastROM/8KiB battery RAM、ロマサガ1 Rev1はLoROM/SlowROM/8KiB battery RAMであり、ここで保存するcoreは両方をまだ受け入れない。

次は、原本mapperと生成fixture mapperを分離し、監査済みleafの処理契約を再利用する。保存RAMは読込・上書きせず、workspace BW-RAMと保存領域の分離、battery属性、元save窓、boot/vector/ROM aliasを別々に検証する。小kernelの一致だけで全ゲームの保存互換や汎用移植を宣言しない。

[再現手順・共通実装](../experiments/sa1-profile-runtime/README.md)。ROM、IPL、raw RAM、save state、画面、実行binaryはprivateのまま。
