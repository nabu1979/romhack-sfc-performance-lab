# SA-1適用の現在地：6タイトル

更新 2026-10-11。[現在地と完了条件](CURRENT_STATUS.md) / [利用手順](USAGE.md)。FF6公開契約とHiROMの記号配置までの成果をまとめる。SA-1は将来の改造設計で選べる計算の退避先であり、全作品を自動変換する仕組みや、機能追加の性能保証ではない。

| 提供入力 | 実証した層 | 共通化で増えた条件 | 残る主な境界 |
|---|---|---|---|
| グラディウスIII JP | OAM jobの実ゲームSA-1版、代表泡場面比較 | worker・転送・同期・ABI、既存完成版の再生成 | その他の支配処理、場面別効果、全場面/実機 |
| 超魔界村 JP | 実NMI/IRQ下の限定公開probe、小初期化job | S-CPU先行無効化、flagを除くcopyback、元継続への復帰 | 仕事量の大きいculling/OAM本体、特殊なD/DBR・logical pointer |
| 悪魔城ドラキュラ JP | 自然leafの同値性 | 同じworker/ABIを別タイトルで再利用 | 大きいOAM jobのROM/RAM混在DBR、動的範囲、全ゲーム組込み |
| 魂斗羅スピリッツ JP | 自然な動的palette 4入力の隔離比較 | ROM descriptor→ROM count→動的出力、範囲guard | 実callerへのlive hook、publish/consumer |
| FF6 JP rev0 | 自然palette 4入力＋5組10入力の隔離比較、元NMIの有限遅延/故障対照 | 展開WRAM code、RTS/JSR、DBR/pointer adapter、共有frame-ready所有権 | HiROM低bank/vector、原save、workerを含むlive copyback |
| ロマサガ1 JP rev1 | 自然scatter 4入力、境界2入力の隔離比較 | bank7F、byte/stride転送、異幅helper、logical pointerの復元 | HDMAとのlive位相、bank70 save・mapper |

最初の4作品はLoROM・save無し。FF6はHiROM/FastROM＋8KiB battery SRAM、RS1はLoROM/SlowROM＋8KiB battery SRAM。SA-1以外の特殊chipを持つ入力は、この6作品には含まれない。

隔離jobは別fixtureの同一入力比較、公開probeは元consumerへ未完成結果を渡さないための限定試験、live移植は毎回の実ゲーム入力を扱う実装を指す。HiROM記号検査はこれらと別の設計証拠。性能値の分母・区間は[README](../README.md#数値の読み方)と各報告を参照する。

## 再利用できる層

- hash/revision/mapperの照合と、元code/ABI/実効メモリアクセスの監査
- 制限したkernel形状を受け入れるworker・転送・request/complete・guard
- 元CPUとworkerの同じ入力、全出力、実return PC、命令/データbus、snapshot extent検査
- counterの混同を避けた転送込み費用比較、save排除と原本保持
- consumerへ未完成データを渡さない公開条件、失敗を検出する故意の負対照

ROM内の場所、entryのD/DBR/M/X、bufferの所有範囲、mapper alias、公開flag、NMI/IRQ/HDMAの意味はtitle profileまたはadapterで明示する。同じshapeで実行できることと、原ゲームへ安全に組み込めることを別gateにする。

## 選別基準

1. まとまった計算があり、入出力が有限・所有範囲内である。
2. MMIOや特殊chip呼出し、未解決のindexed/indirectアクセスを隠さない。
3. 転送・guard・待機込みの費用が見合う。魂斗羅2B例は1,494→3,610 clocksで逆効果だった。
4. caller/consumerとの同期を保つ。FF6では正しい最終値でも早期公開によって混在paletteをDMAした。
5. saveと既存機能を守り、未知のmapper/live条件を拒否できる。

計算の逃がし方が増えることで、改造の設計上の選択肢は広がる。ただしPPU転送量、描画仕様、APU、deadline、mapper資源などは別の制約として残る。

## 根拠

- [Gradius実ゲーム版](GRADIUS3_SA1_ROM_2026-10-11.md)
- [4タイトル共通化](SA1_FOUR_TITLE_GENERALIZATION_2026-10-11.md)
- [動的参照と超魔界村の割込み公開](SA1_DYNAMIC_AND_PUBLICATION_CONTRACTS_2026-10-11.md)
- [6入力のsource/save条件](SA1_SIX_TITLE_SOURCE_SAVE_CONTRACTS_2026-10-11.md)
- [自然な仕事量とFF6 adapter](SA1_NATURAL_JOB_ADAPTERS_2026-10-11.md)
- [RS1 scatter](SA1_SCATTER_JOB_ADAPTER_2026-10-11.md)
- [FF6の全palette/NMI公開](SA1_FF6_PUBLICATION_CONTRACT_2026-10-11.md)

日付付き文書は各段階の履歴。現在地はこの表と最新報告を優先し、昔の「未実装」をその後の成果へ上書き解釈しない。

## HiROM配置の追加設計検証

[MMC設定後のROM view保持](SA1_HIROM_LAYOUT_FEASIBILITY_2026-10-11.md)は記号比較で成立した。4MiBのlow-bank用配置と元3MiBのlinear配置を8MiB内に置く方式。ただし40–7Dの元ROM aliasは標準SA1 mappingと衝突し、reset/bootstrap・header検出・save・open-bus等は未対応。実ROM生成や起動確認をした成果ではない。
