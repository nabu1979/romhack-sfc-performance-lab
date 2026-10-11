# SFC Performance Lab

SFC/SNESの処理落ちを、CPU処理不足・DMA/PPUの制約・意図的な待機に切り分け、SA-1化の見込みを根拠付きで評価する研究です。目標は、再利用できる解析・判定基盤です。Gradius IIIの実ゲーム用SA-1 OAM版を作成した後、2026-10-11の追加依頼により、提供された4タイトルから、追加のFF6・ロマサガ1を含む6タイトルへ、汎用性を優先するSA-1研究を拡げました。

## まず読む

- **現在の到達点・次の検証:** [ROADMAP.md](ROADMAP.md)
- **コード・再現手順・証拠の入口:** [リポジトリ案内](docs/REPOSITORY_GUIDE.md)
- **過去の説明と経緯:** [保存履歴](docs/history/README.md)
- **研究の独立性と既存資料の扱い:** [方針](docs/INDEPENDENCE_AND_SCOPE.md)

## 最新の成果: FF6の共有frame公開契約

[6タイトルの適用matrix](docs/SA1_APPLICABILITY_MATRIX.md) / [FF6のNMI位相検証](docs/SA1_FF6_PUBLICATION_CONTRACT_2026-10-11.md)。5種類の自然palette仕事10入力を同じworkerで再現。元のready=0を保った有限遅延ではNMIが途中paletteを転送せず、故意の早期公開では混在paletteの512B CGRAM転送を検出しました。原ゲームの公開契約の試験で、SA1 live組込みやHiROM/save adapterは未実装です。

## 前段: ロマサガ1のscatter jobを共通workerへ

[適用契約・実測・限界](docs/SA1_SCATTER_JOB_ADAPTER_2026-10-11.md)。自然4入力のHDMA表生成を再現し、転送・待機込み20,370対21,774 clocks、約6.45%短縮。bank7F・byte/scatter転送・内部helperの幅・pointer結果変換を追加。190 tests、境界/故障/証拠欠落の負例、旧成果回帰を通過。live HDMA同期と原ゲームのmapper/save移設は未実装です。

## 前段: 自然なFF6/ロマサガ1の仕事量とadapter

[結果・費用・安全な適用条件](docs/SA1_NATURAL_JOB_ADAPTERS_2026-10-11.md)。FF6の自然なpalette計算4入力を共通workerで再現し、受渡し込みで元CPUより約43–46%短い条件を確認。展開WRAM code・RTS・DBR・pointer変換を追加しました。ゲームROMへのlive組込みやFPS改善は未測定です。ロマサガ1は236回のHDMA表生成を監査し、scatterと走査線consumerに必要なadapterを整理。SA-1での速度はまだ測っていません。

## 前段: 6タイトルの source mapper・保存RAM契約

[6作比較・結果・適用条件](docs/SA1_SIX_TITLE_SOURCE_SAVE_CONTRACTS_2026-10-11.md)。FF6/ロマサガ1にも共通coreを再利用し、元mapperでのCPU結果とSA-1を8条件で照合。HiROMのmirror、SRAMのalias、合成保存のload/save/reload、故障を拒否する条件を検証しました。新2作は隔離leafの実証で、ゲーム全体の移植・save adapterは未対応です。

目的は、将来の改造で選べる処理退避手段を増やし、その適用条件を知ること。全改造への必須適用や速度・追加機能の保証にはしません。

## 前段: 動的参照と割込み公開の共通契約

[結果・適用条件](docs/SA1_DYNAMIC_AND_PUBLICATION_CONTRACTS_2026-10-11.md)。魂斗羅の動的palette処理4入力を元CPUと照合し、超魔界村の第1面で元のNMI/IRQを残した回収・公開契約を検証。小仕事が遅くなる条件、負の対照、observerの観測漏れ修正も保存しました。将来の改造設計で選べる処理退避手段を増やす基礎研究です。

この前段のコード・manifestはe66dab5に固定。新2作のsource抽出と保存排除は上記の最新段階で追加し、live mapper/save移植は引き続き拒否します。

## 前段: 4タイトルの共通SA-1 runtime

2026-10-11。ゲーム定数を持たないcoreとtitle profileへ分離し、完成済みGradius v0.1を全byte同一で再生成。超魔界村・悪魔城・魂斗羅の元ゲームから各2入力を採取し、同じcoreによる実SA-1 kernel結果/ABIを照合しました。別途、合成branch、258回連続受渡し、負の対照と受入拒否も検証しています。

- [結論・4作比較・まだ汎用化できていない部分](docs/SA1_FOUR_TITLE_GENERALIZATION_2026-10-11.md)
- [共通core / profiles / 再現CLI](experiments/sa1-profile-runtime/README.md)
- [実測・識別・検証の集計](results/2026-10-11/sa1-generalization/README.md)

この前段時点の新3作は隔離kernel実証まで。小処理は受渡し費用で遅くなるため、高速化ROMの成果とはしません。4作とも通常LoROM・SRAMなしで、悪魔城/魂斗羅の選択leafは同一コードです。全SFCへの自動適用を保証しません。

## 完成済み: Gradius III 実ゲーム用SA-1 OAM ROM

2026-10-11。本人提供の日本版から、毎回の実ゲーム状態を受け取りOAM生成をSA-1で動かすROMを作成しました。通常起動・操作・代表的な泡場面を確認し、元処理とのlive入力照合と負荷比較を保存しています。ゲームロジック全体の移植や全場面保証とはしていません。

- [実装範囲・実測値・残る制約](docs/GRADIUS3_SA1_ROM_2026-10-11.md)
- [既存SA1-Rootとのsource/docs比較](docs/GRADIUS3_EXISTING_SA1_COMPARISON_2026-10-11.md)：移植範囲・共有RAM・互換性実績・再利用許諾を整理。既存版の実行ベンチマークは未実施
- [ROM/BPS生成器と再現手順](experiments/gradius3-sa1-rom/README.md)
- [集計・検証証拠](results/2026-10-11/gradius3-sa1-rom/)
- [REA/Ghidra等のツール調査](docs/research/RETRO_REVERSE_TOOLS_2026-10-10.md)・[自作fixture](experiments/retro-re-tools-poc/POC_2026-10-10.md)・[Ghidra実測](experiments/ghidra-snes-poc/GHIDRA_POC_2026-10-11.md)・[REA実測と制約](experiments/rea-native-poc/README.md)

ROM本体は私的なDrive受け渡しです。repoに商用ROMやstateは含みません。

## 先行研究の結論（2026-10-09）

2026-10-09時点。Gradius III日本版の泡場面について、**更新拒否の主因はCPU側の処理時間で、今回実装・測定した広い処理群＋OAMのSA-1案は、観測した更新に対して改善見込みが高い**という結論です。[結論・費用・適用範囲](docs/SA1_PARTITION_2026-10-09.md)

対象anchorにはstage-select・無敵設定等の準備履歴があり、自然な無加工プレイの全場面へは一般化しません。

- 元の58更新では、CPU側全体を2倍にする診断モデルにより、busy拒否を起こす更新数が58→4になりました。選択処理内のGDMA/HDMAは0で、意図的待機の経路とも区別できました。PPUのsprite/tile上限による表示欠落は別の未測定項目です。
- 実際の二つの更新をSA-1上で実行し、論理RAM結果、register境界、実行経路を照合しました。ROM常駐コード、BW-RAM状態、小さなI-RAM乗算adapter/通信領域を用いる具体案です。既存のゲーム移植コードは使っていません。
- 実転送・同期・DMA register復元・CPU returnを含む第1更新の境界試験は298,276 master cycles。その後の元のtail、busy解除、次のNMI受付とOAM/CGRAM/VRAMへの1,112 bytesの実DMAを確認しました。制御された開始位相で、busy解除は次のNMI handler到達より3,300 cycles早くなりました。
- 同じworkerで第2更新も実行し、外で変わった8 bytesだけを渡して、必要な1,706 bytesの状態を一致させました。うち318 bytesは第1更新後にCPUへ戻さず保持したものです。この常駐状態試験での初期コピー103,172 cyclesは各呼出しと分けて明記しています。上のNMI境界試験とは別のfixtureです。
- 長いCPU校正で見つかった時間差は、bsnesが加算するDRAM refresh時間と全4例で一致しました。観測on/off/onでstate・RAMが一致し、戻し忘れ・DMA復元誤り・busy解除忘れをnegative controlで検出しました。
- 共通の観測・比較・費用評価器、ゲーム別設定、合成試験と再現コードを保存しています。根拠が不足する候補はunknownのまま保持します。この箇条書きは当時の研究範囲を記録したものです。4タイトルへの追加研究は上記の2026-10-11段階を参照します。

**ここでのhighは、この配置案・観測した更新・固定版エミュレータの条件に限ります。全58更新のSA-1化、ゲーム全体の画面・音声同等性、実機のタイミングや完成した移植を保証しません。** 全体をunknownとするのではなく、支持された部分と未確認部分を分けています。

## 構成

| 場所 | 役割 |
| --- | --- |
| `tools/`・`recipes/` | 共通checkerとゲーム別設定。用途・入力条件は案内を参照 |
| `patches/` | 固定したYamabukiソースへの段階別差分 |
| `docs/` | 技術説明・再現条件 |
| [`metadata/`](metadata/README.md) | 固定ソース・パッチの出典、過去の検証記録 |
| `results/` | 日付・実験別の保存済み観測結果 |
| `checkpoints/` | 元のパスとハッシュを保持した保存パッケージ。開発用コピーとは区別 |
| `scripts/` | 初期段階の限定試験。現在の全成果を一括検証するものではない |

[`metadata/candidate-clock-2026-10-08/`](metadata/candidate-clock-2026-10-08) の3ファイルは候補時計比較段階の**歴史的記録**です。現在のリポジトリ全体の検証表ではありません。適用範囲と確認先は[案内](docs/REPOSITORY_GUIDE.md#履歴ハッシュと複製の扱い)に明記しています。

## 入力とライセンス

商用ROM・セーブ・state・録画・実行バイナリは収録しません。本人のゲームデータはGoogle Driveの `マイドライブ / Projects / romhack-sfc-performance-lab` で受け渡し、repoには識別ハッシュと再現条件を残します。

Yamabuki由来の変更はGPL-3.0-only。[LICENSE](LICENSE)と各出典記録を保持します。固定原版は [oldmachines/yamabuki](https://github.com/oldmachines/yamabuki) の `be4edb712f5c7c0f9c9a8688085f1dd39f6f4843`、ツールチェーンはZig 0.16.0です。全Git履歴を取り込んだforkではなく、固定版・差分・証拠を保存する構成です。

