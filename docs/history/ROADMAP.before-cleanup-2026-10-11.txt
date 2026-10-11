# 現在の結論と研究・ROM実装の完了範囲

## 最新: FF6の五つの仕事と共有frame-ready

[FF6の有限NMI位相試験](docs/SA1_FF6_PUBLICATION_CONTRACT_2026-10-11.md)、[6タイトルの適用matrix](docs/SA1_APPLICABILITY_MATRIX.md)。共通coreを変えず5pointer pair×2入力を隔離再現。元のframe-readyを保つ遅延と故意の早期公開を比較し、本物のNMI/RTIとCGRAM転送で部分更新の公開を検査した。途中打切りを明示拒否し、194 unit testsと4証拠改変負例も確認。

未対応は、workerを含むlive差込みとconsumer deadline、FF6低bank/vector、RS1 bank70のsave移設。今回の目標は全作品完成移植ではなく、改造で選択可能な処理退避の適用条件。現在地はmatrixを基準とし、異なるtitleのready/ack/level gateを一つのflag方式と決めつけない。


## 前段: scatter・異幅helper・logical pointer

[ロマサガ1の隔離worker](docs/SA1_SCATTER_JOB_ADAPTER_2026-10-11.md)。自然4入力、合成境界2入力、実行時故障4件、証拠改変6件を検査。転送込み費用は約6.45%短縮。190 unit tests、既存6profileのcode/完成ROM保持と自然6+FF6自然4+leaf8回帰を確認。

次の検討点はlive consumerとの公開位相。RS1では対象表のアクセスがないjob中にも別HDMAが存在する。FF6は仕事量の余裕が大きいが、同じ入力処理の成功だけではNMI下の差込みを許可できない。mapper/save移設と無関係な、元caller continuation・owned output・deadline/拒否方針の限定実証から進める。


## 前段: 自然なjobと必要adapter

[FF6/ロマサガ1の自然実行](docs/SA1_NATURAL_JOB_ADAPTERS_2026-10-11.md)。FF6の自然4入力は共通runtimeの隔離比較で受渡し費用を回収。RTS・展開code・DBR/pointer変換を狭い受入契約と負例付きで追加。ロマサガ1は236回の実HDMA表生成をモデル照合し、現在のcoreに足りないscatter/DP/pointer/異幅helper/公開条件を記録した。156 unit tests、6実行拒否、旧6profileと完成Gradius版保持、旧自然6入力と新leaf8入力の回帰を確認。

次の技術課題は、RS1のadapterを1条件ずつ実装して転送込み費用を測るか、FF6の元publishを保つ位相試験を行うこと。無制限の全ゲーム移植へは拡げず、未対応mapper/saveとlive組込みは引き続き別gateにする。SA-1は将来の改造で選べる処理退避手段として評価する。


## 前段: 6タイトルの source mapper・保存境界

[6作の結果と適用条件](docs/SA1_SIX_TITLE_SOURCE_SAVE_CONTRACTS_2026-10-11.md)。FF6/RS1のisolated kernelと元mapper oracleを8条件で照合。4,194,304 offsetのcanonical往復、固定coreの3,278読取assertion、8KiB合成保存2種のload/save/reload、6故障注入、108 unit testsを確認。旧3作6入力の再生と既存コード・完成Gradius版のbyte保持も確認した。

小leafは受渡しで遅くなる。完成した新ゲーム移植は作らず、次は十分な仕事量の候補と自然なcaller入力、動的参照/公開protocol、mapper/save adapterを組にして検証する。SA-1を将来の改造で選べる一手段として扱う。


## 前段チェックポイント: 2026-10-11 動的参照・割込み公開

[契約と実測](docs/SA1_DYNAMIC_AND_PUBLICATION_CONTRACTS_2026-10-11.md)。固定kernelに加え、動的ROM/WRAM境界とS-CPU所有の公開処理を実装・検証した。観測器のWRAM-port alias、return PC、途中ジョブの検査も修正し再測定。Gradius完成版はbyte同一で保持。

次は追加提供FF6/ロマサガ1を含む6本の適合matrix、source mapperとfixture mapperの分離、battery/save領域の保護、監査済みleafの共通core実証。目的は改造の選択肢としての処理退避であり、全改造への必須適用や性能予算を保証しない。未知のlive/保存互換を小kernel成功から推定しない。

以下は前段の履歴・根拠。現時点の追加条件は上記を優先する。

## 目的と対象

SFCの処理落ちをCPU・DMA/PPU・意図的な待機に分け、SA-1化の改善見込みを根拠付きで評価する、再利用可能な解析基盤を作る。先行する人間の移植実装を答えとして流用せず、自分の観測・実装・測定で評価する。

2026-10-09はGradius IIIまでに限定して研究を完了。2026-10-11、本人の追加指示により、最初の4タイトル（Gradius III・超魔界村・悪魔城ドラキュラ・魂斗羅スピリッツ）を用いる汎用SA-1研究へ対象を拡げた。

## 最新の到達点: 共通runtimeと4タイトル（2026-10-11）

[共通化の結果](docs/SA1_FOUR_TITLE_GENERALIZATION_2026-10-11.md)と[再現CLI](experiments/sa1-profile-runtime/README.md)。共通coreからGradius完成版を全byte同一で再生成し、新3作の実入力6件を隔離SA-1 kernelで一致させた。37件の静的受入/拒否テスト、4合成入力、2つの258-job系列、2つの実行negative、capture on/offと最終一括再現まで完了。

今回の有限なcheckpointは、ROM識別→共通化→別構造の実kernel→検証・費用・未適合記録まで。全4本の完成SA-1ゲームROMではない。小処理は転送込みで元より遅く、3作にはlive hookを認めていない。4本はLoROM/SRAMなしに偏り、悪魔城/魂斗羅は同一47-byte leafである。

次の技術課題は、動的なROM/RAM範囲、処理粒度/状態保持、割込みと結果公開の共通protocol、別mapper/保存RAMの受入境界。新タイトルの投入は別途の資料・範囲確認を前提とする。既存完成ROMは保持する。

## 完成済み: Gradius III 実ゲーム用ROM（2026-10-11）

本人の追加指示に基づき、全場面網羅を完了条件にせず、通常起動・代表場面で実際にSA-1計算を行う改造ROMを作成しました。OAM routine全体の静的監査、毎回のlive入力転送、計算結果/ABI照合、負荷比較、観測器の非干渉検証を保存しています。

現在の実装範囲と数値は[ROM実装資料](docs/GRADIUS3_SA1_ROM_2026-10-11.md)、再現は[生成器](experiments/gradius3-sa1-rom/README.md)を正本とします。OAM以外の広いゲーム処理はS-CPUに残ります。先行の二つの固定job成功を、そのまま全ゲーム移植の証拠にしていません。

REAを含む[静的ツール調査](docs/research/RETRO_REVERSE_TOOLS_2026-10-10.md)と[自作fixtureの実測](experiments/retro-re-tools-poc/POC_2026-10-10.md)も追加。[Ghidra/SNES拡張の実測](experiments/ghidra-snes-poc/GHIDRA_POC_2026-10-11.md)ではCPYの幅不整合を再現しました。[REA/native ELF実測](experiments/rea-native-poc/README.md)はCLIとGhidra解析まで到達し、bridge用Unix socketの環境制約で残り未完了です。

## 既存プロジェクトとの比較（2026-10-11）

完成候補と実測commitを固定した後、本人の依頼で[SA1-Rootとのsource/docs比較](docs/GRADIUS3_EXISTING_SA1_COMPARISON_2026-10-11.md)を行いました。既存版は広いゲーム処理と共有BW-RAM、S-CPU callbackを使う移植で、今回のOAM-only版より移植範囲が広く、公表された互換性実績もあります。今回の+17.1%を既存版への性能比とは扱いません。

既存パッチの適用・実行・追加最適化は行っていません。固定treeで明示的なsource再利用licenseを確認できなかったため、既存sourceを今回のGPLコードへ転用する許諾は未確認です。既知の閲覧履歴と今回の比較段階は[独立性記録](docs/INDEPENDENCE_AND_SCOPE.md)へ分けて記載しました。

## 先行研究の結論（2026-10-09）

Gradius III日本版の固定した泡場面では、busyによる更新拒否の主因はCPU側の実行時間と判断できる。独立に導いた広いゲーム処理＋OAMの具体的SA-1案は、実測した更新に対して改善見込みが高い。具体的な意味・数値・限界は[結論資料](docs/SA1_PARTITION_2026-10-09.md)を正本とする。

| 判定対象 | 根拠と到達点 | 判定の範囲 |
| --- | --- | --- |
| CPU側の更新過負荷 | 58共通更新のCPU-only 2×診断でbusy拒否58→4。結果projection一致、周辺時計維持 | 対象場面の原因を強く支持。純ALUだけでなくCPU所有のメモリアクセスを含む |
| DMA/HDMA | 選択処理内はともに0。GDMAは受付済みNMIの描画反映、全captureでHDMAなし | この更新過負荷の支配原因ではない |
| 意図的待機/APU待ち | intentional-syncの書込みなし、clean traceで対象spin経路なし | 観測したbusy拒否と意図的待機を区別 |
| PPU sprite/tile上限 | 合成試験では描画の欠落を扱いCPU実行を停止しない。場面のline別overflowは未測定 | 表示欠落の解消は未判定。CPU側原因を打ち消す根拠ではない |
| 実際のSA-1計算 | 二つのwide＋OAMを実行し、論理出力・register・経路一致 | 二つの観測jobに対する変換と計算を支持 |
| 転送・同期・復元 | 実copy、mailbox、DMA0 register復元、CPU RTLを含む計測 | 冷間準備、caller JSL等の区間外費用を別記 |
| 常駐状態と所有権 | 第2jobの入力1,706 bytes一致。8 bytesだけfresh merge。実code spanを安全な観測範囲へ移動 | 6-frameのCPU/DMA観測内。任意場面の空きRAMを保証しない |
| 元のtailと次の消費 | 186-instruction tail、busy解除、次のNMI受付、1,112-byte実DMA一致 | 制御された開始位相。元の自然な全ゲーム軌道と同一とはしない |
| 時計・観測器 | 4ケースのCPU時計差は全てDRAM refresh計数で説明。A/off/A state一致 | bsnesの実機精度を保証しない。SA-1演算は即時計算の限界あり |

## 先行研究で満たした有限の完了条件（2026-10-09）

1. 固定ROM・初期状態・入力・場面を識別し、原因に対する介入と反復比較を行う。
2. 選択範囲の入力、値の寿命、register/stack、ROM/WRAM/MMIO依存を抽出し、具体的配置へ結び付ける。
3. 全選択処理を実際にSA-1で動かし、同じjobの計算・転送・同期・復元を測る。古い544-byteテンプレートや別jobの費用で置き換えない。
4. 保持した状態を使う次の実jobと、元のtailから次のNMI/DMA消費までを限定実行し、必要な境界を閉じる。
5. 観測器の非干渉、negative control、時計差、実行上限を検証し、結論と残余を対応付けて保存する。

単一kernelの成功や保存だけで停止したのではない。上記の有限なGradius III研究範囲を閉じた。共通toolsとrecipe、段階的Yamabuki差分、独立bsnes試験は再利用できるが、任意ROMの自動移植や万能な原因判定器が完成したとはしない。非対応条件・未知費用をunknownとして扱う設計を維持する。

## 2026-10-09の研究だけでは保証しなかったこと

- SA-1で全58更新を実行した時の改善率、長時間・全場面の所有権とゲーム全状態の同等性
- 通常入力からの完全なゲーム進行、画面・音声の同等性、PPU line上限による欠落の解消
- 実機SA-1の乗算待ち・共有bus arbitration・refreshを含む独立した実機校正
- 完成したゲーム移植や配布可能な改造ROM

これらは今回未検証の範囲であり、測定済みの具体案の結果をunknownへ戻す理由でも、追加研究を無期限に続ける理由でもない。当時は新たなタイトルへ進まなかった。Gradius IIIのROM作成と4タイトルの汎用化研究は、その後の2026-10-11の明示依頼に基づく別段階として上記に記録した。

## 再現と履歴

[リポジトリ案内](docs/REPOSITORY_GUIDE.md)、[現在の実装・再現入口](experiments/sa1-partition/README.md)、[集計manifest](results/2026-10-09/sa1-partition/manifest.json)。以前の固定2×/3×費用、kernel単体、合成transferは各資料の歴史的範囲を保つ。現在の結論へ直接読み替えない。

一つのbounded processは1 core、nice +10、90秒、2GiB、GUI/runtime networkなし。上限拡大は行わない。商用ROM・state・raw値・録画・実行binaryはrepoへ保存しない。GPLと固定版の出典を維持する。


## HiROM mapperを進める前の受入条件

[配置の記号検査](docs/SA1_HIROM_LAYOUT_FEASIBILITY_2026-10-11.md)では、low/highの主要ROM viewを別physical領域で保持する方式が成立した。次の実装へ進むには、未保持40–7Dアクセスの実証的な扱い、reset前後のMMC切替、patch例外のalias伝播、通常.sfcのheader/board検出、8KiB save保護を別々に閉じる。今回の数式結果を理由にlive build guardを緩めない。
