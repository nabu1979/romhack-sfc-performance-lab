# SFCのメモリ拡張：既存ゲーム改造と一般エミュレータ互換性

最終一次情報確認：2026-10-25（JST）  
調査目的：既存のSFCゲームへ**作業用RAMを後付けする**方式を比較し、一般的なエミュレータで再現できる実装条件を明らかにする。実機改造は本研究の検証対象ではない。ROM/セーブデータの改変、動作実測は今回実施していない。

## 結論

- **RAM容量だけが必要なら、まず通常カートリッジSRAMを検討する。** S-CPUから直接参照でき、SA-1への全面移行が不要。ただし元セーブ領域との分割、ROMヘッダ・マッパ・エミュレータによる実装容量の一致が条件。
- **SA-1にもRAM増設効果がある。** 既存の本体WRAM 128KiBを大きくするのではなく、カートリッジ上のBW-RAMと2KiB I-RAMを追加する。SA-1の仕様上BW-RAM上限は256KiBだが、SA-1 Packの実用配置は128KiB。これらを混同しない。
- **Super FXはSA-1の下位互換ではない。** `PLOT`等のピクセル描画能力が固有の強み。独自描画エンジンの実装では候補だが、汎用RAM増設や通常2Dゲーム処理なら第一候補ではない。ROMマッピングとS-CPU/GSU間のアクセス所有権の変更が大きい。
- **独自拡張マッパ／エミュレータ固有RAM**は任意容量を実装しやすくても、今回の「一般的なエミュレータで動作」条件と合わない。
- **ROM容量の拡大、FastROM、SA-1の演算速度向上はRAM拡張と別の論点。** VRAM/OAM/APUや描画・DMAの帯域は増えない。

ここでの「対応」は、仕様・開発元資料・公開ソースに基づく。**本研究による改造ROMのクロスエミュレータ実測は未実施**。

## 1. ベースラインと用語

| 領域 | 代表的容量 | S-CPUからの利用 | 位置づけ |
| --- | ---: | --- | --- |
| 本体WRAM | 128KiB | `$7E:0000–$7F:FFFF`。低8KiBは低バンクにもミラー | 全SFCタイトルの基本的な作業RAM |
| 通常カートリッジSRAM | **ROM/マッパ/エミュレータ依存** | LoROMでは主に`$70–$7D:0000–7FFF`、HiROMでは主に`$20–$3F/$A0–$BF:6000–7FFF` | セーブ用途にも作業領域にも使える別のRAM |
| SA-1 BW-RAM | 仕様上最大256KiB、既存SA-1 Packの実運用は128KiB | S-CPU側の線形窓は`$40–$4F`、`$6000–7FFF`にページ窓 | 作業/保存兼用。実容量を超える窓はミラー |
| SA-1 I-RAM | 2KiB | `$00–$3F/$80–$BF:3000–37FF` | 速度重視の内蔵共有RAM |
| Super FX Game Pak RAM | GSUと共有できる範囲は128KiB | 主に`$70–$71` | GSU側とバスを共有する専用RAM |
| PPU VRAM / SPC700 ARAM | 各64KiB | 直接の汎用WRAMではない | 映像・音声処理用。CPUが任意ポインタで通常RAMのように参照する領域ではない |

- 表のアドレスは**代表的なマッピング**。LoROM/HiROM/SA-1/Super FXで異なり、メモリマップ上の窓サイズ＝実装RAM容量ではない。
- SRAMは電池バックアップ可能なRAMの呼称で、電源投入中は一般データの読み書きにも使える。一方、エミュレータの`.srm`保存・読み込みが自動で介在し得る。**セーブ領域を一時領域で上書きしない**。
- 24ビットアドレス空間が広くても、そこへ新しいRAMが自動的に生えるわけではない。ROMヘッダ変更だけで物理マップと既存ゲームのポインタが自動更新されることもない。

一次情報：[SNESdev memory map](https://snes.nesdev.org/wiki/Memory_map)、[SA-1詳細](https://wiki.superfamicom.org/sa-1)、[SA-1研究](https://github.com/VitorVilela7/SNES-SA-1-doc)、[Super FX](https://sneslab.net/wiki/Super_FX)。

## 2. 方式A：既存カートリッジSRAMを増やし、作業用領域として使う

**改造規模が比較的小さく済む可能性のある第一候補。SA-1 CPUを起動する必要はない。**

### 実装原理

1. オリジナルのLoROM/HiROMマップ、SRAMの有無・容量・実アドレスと`.srm`形式を確定。
2. 通常カートリッジRAMの未使用部分または拡張分に、**既存セーブとは重複しない**領域を確保。
3. ROMのRAM容量メタデータ、利用アドレス、必要な初期化、データ構造・ポインタを変更。
4. ゲーム本体の読み書きを本体WRAMから新領域へ移し、旧領域を開放するか、追加データをそこで管理。
5. 電源再投入・通常セーブ／ロード・リセット・別スロットを含め、データ破壊とエイリアスを検査する。

### 容量上限の注意

LoROMの`$70–$7D:0000–7FFF`には14×32KiB＝**448KiB分のバス窓**がある。しかし**448KiBの独立したSRAMが一般エミュレータで動くという意味ではない**。小さなSRAMは複数のアドレスにミラーされる。

Snes9xの公開Issue #714（2021年時点）には「Snes9xは128KBまで、他のエミュレータには256KB例もある」と利用者が報告している。このIssueは**現行版全体の上限実証ではない**。クロスエミュレータ前提なら8/32/64/128KiBを容量別に試し、256KiB以上は未検証として別扱いするのが安全。

[SRAM領域の回路・アドレス条件](https://mousebitelabs.com/2019/05/18/custom-pcb-explanation/comment-page-1/) / [Snes9x #714](https://github.com/snes9xgit/snes9x/issues/714)。

### 制約

- 既存作品が既に`$70`等へセーブしていれば、**セーブ領域と作業領域が競合**する。拡張`.srm`は保存形式変更の可能性がある。
- 多くの既存コードは`$7E/$7F`や16bitポインタを前提としており、単純な一括置換では済まない。DBR、long addressing、DMAの参照先も監査する。
- カートリッジRAMは本体WRAMと同じアクセス性能ではない。容量増を性能改善として主張しない。
- 元のROMがSRAMなし／異なるマッパの場合、ヘッダ値とROMマッピングを共に変更し、複数エミュレータの読み込み結果を確認する。

### 適した用途

追加ステージ状態、ユニット表、行動履歴、キャッシュ、ワークバッファ等。処理を高速化したいだけならFastROM・局所最適化を先に比較する。

## 3. 方式B：SA-1をRAM増設目的で導入する

SA-1は10.74MHz級CPUを備えるだけでなく、**S-CPUも読書き可能なBW-RAM**（バックアップ＋ワークRAM）と2KiBのI-RAMを搭載する。**SA-1側から本体WRAM`$7E/$7F`やPPU/APUレジスタを直接参照できない**ことがRAM再配置の重要な理由。

### 容量の区別

| 分類 | BW-RAM | 解釈 |
| --- | ---: | --- |
| SA-1チップの仕様上の最大 | 256KiB | 公式仕様・SA-1技術文書の上限。任意のROM/エミュレータで使える保証ではない |
| [SMW SA-1 Pack の実装](https://github.com/VitorVilela7/SMW-SA1-Pack/blob/master/docs/programming.md) | 128KiB | `$40:0000–$41:FFFF`を利用。文書は256KiBについて当時動作できなかった旨を明示 |
| [SA1-Root: Contra III](https://github.com/VitorVilela7/SA1-Root/blob/master/Contra-III/README.md) | 128KiB | WRAMの`$7E/$7F`を`$40/$41`へ再配置。米国版を対象にした公開パッチ |
| [SA1-Root: Super R-Type](https://github.com/VitorVilela7/SA1-Root/blob/master/Super-R-Type/README.md) | 32KiB | 対象ゲームの使用量に絞って移設。必要量はゲームごとに違う |

- 単純な物理容量合算では、標準128KiB＋128KiB BW＋2KiB I＝**258KiB**（128KiB BW利用時）、仕様上256KiB BWなら**386KiB**。双方のCPUから任意に連続アクセスできる単一領域ではない。
- BW-RAMは**セーブも兼ねる**。SA-1へ移行すると通常SRAMとはマッパとセーブ契約が変わる。元の保存データと同一物として扱わない。
- 標準BW-RAM窓は実容量をミラーする。`$40–$4F`の16バンクが1MiBの独立RAMを意味するわけではない。
- SRAM/BW-RAMのライトプロテクト設定、I-RAMの初期化時アクセス、コールドブート、NMI/IRQ、ROM窓の消失を扱う必要がある。

### SA-1を演算オフロードせずRAMだけに使う案

**構造上は検討可能**だが、既存の一般ゲームを「SA-1に変更してRAMだけ追加」する万能パッチが成立しているとは本調査では確認していない。

少なくとも、①起動時mapperとSA-1レジスタの設定、②元ROM参照エイリアスの変化、③データポインタと保存領域、④割込み・DMAの副作用、⑤複数エミュレータでのROM識別を処理する必要がある。HiROMは特に、SA-1にすると従来ROMだった`$40–$7D`の窓が消えることがある。

本repo既存の[HiROM→SA-1記号配置監査](SA1_HIROM_LAYOUT_FEASIBILITY_2026-10-11.md)は**819万超アドレスの記号検査**であり、ROM作成や起動成功を示すものではない。

### 演算オフロードを併用する場合

[SA1-Root](https://github.com/VitorVilela7/SA1-Root) は、グラディウスIII、魂斗羅III（米国版）、スーパーR-TYPE、Race Drivin' 等の既存ソフトを後付け対応させた実装。ROM全体のRAM参照再配置やCPU間のcallbackを扱っている。[SMW SA-1 Pack](https://github.com/VitorVilela7/SMW-SA1-Pack) はスプライト数やROM容量等の制限緩和まで含む大規模改造。

本repoの[6タイトルの適用表](SA1_APPLICABILITY_MATRIX.md)、[共通runtime](../experiments/sa1-profile-runtime/README.md)と[現状](CURRENT_STATUS.md)は別の研究成果。**外部のContra III米国版パッチを本repoの魂斗羅スピリッツ日本版実装と同一視しない**。局所jobの同値性・転送費用・ゲームへのlive統合は別の受入判定。

一次情報：[SA-1 Hardware Behavior](https://sneslab.net/wiki/SA-1_Hardware_Behavior)、[SA-1詳細資料](https://github.com/VitorVilela7/SNES-SA-1-doc)、[bsnes BW-RAM read/write実装](https://github.com/bsnes-emu/bsnes/blob/master/bsnes/sfc/coprocessor/sa1/bwram.cpp)。

## 4. 方式C：Super FXはSA-1の下位互換ではなく、ピクセル描画専用の強みを持つ

**採用判定：一般的なゲームロジックの高速化はSA-1、ピクセル単位の独自レンダリングはSuper FXを候補とする。メモリ増設だけならSuper FXを優先しない。**

| 比較軸 | SA-1 | Super FX（GSU） |
| --- | --- | --- |
| CPU命令系 | S-CPUに近い65816系。既存65816ルーチンの移植・呼出し契約が比較的作りやすい | 独自16bit RISC。原則GSU向けコードを新規作成する |
| 公称動作クロック | 約10.74MHz | 約10.74MHz / 約21.48MHzの系統。ただしメモリ待ち・命令差があるためMHzだけで優劣は判定できない |
| 作業RAM | BW-RAM最大256KiB（実用的な配置は個別確認）、I-RAM 2KiB | Game Pak RAMのGSU・S-CPU共有領域は最大128KiB |
| 独自の描画機能 | ビットマップからSFCタイル形式への文字変換DMAを搭載 | **`PLOT`・`RPIX`など、ピクセル操作を直接支援する命令と回路** |
| 元ゲームへの後付け | RAM再配置・mapper・同期が必要。既存ゲームへの後付け事例と本repoでの限定実装がある | mapper、GSU向けコード、ROM/RAMバス所有、VRAM転送まで設計変更。一般的な既存ゲームの後付けは別途実証が必要 |

### Super FX固有の有効な用途

- **ソフトウェア描画エンジン**：`PLOT`命令は座標と色から1ピクセルをGame Pak RAMのSFC向けプレーナ形式へ描く。8ピクセル単位の描画キャッシュと`RPIX`による読み出し・フラッシュ挙動まで考慮する。
- **ポリゴン、線画、疑似3Dなどのラスタライズ**：頂点変換や線分描画の結果をピクセルへ展開する場面。16bit RISCのレジスタ・512バイト命令キャッシュを用いた描画ループはSA-1の単純な65816移植と別の強みがある。
- **ピクセル描画結果のタイル化**：一般にSFCはPPU向けタイル形式が必要。Super FXはその形式の描画を直接支援する。SA-1もキャラクタ変換DMAを持つため「SA-1で描画できない」わけではないが、**任意座標のピクセル描画を専用命令で行う点**はSuper FX固有。

開発サンプルとして[OpenSNES SuperFX 3D Cube](https://k0b3n4irb.github.io/opensnes/examples_chips_superfx_3d.html)がある。頂点計算をS-CPU側、12本の辺のBresenham描画をGSUの`PLOT`で処理し、Game Pak RAMのフレームバッファをDMAでVRAMへ転送する。**これは開発用の新規プログラム例であり、非対応の市販ROMを後付け改造できた実証ではない。**

### Super FXを通常の高速化に使いにくい理由

- 元の65816コードはそのままGSUで実行できない。計算器だけを置き換えるにも入力・出力・ABI・同期を新設する。
- GSUから本体WRAMやPPU/APUを直接アクセスできない。カートリッジ側のROM・RAMもS-CPUとのアクセス所有権を調停する必要がある。実装によってはGSU実行中のS-CPU側コードをWRAMへ移す設計になる。
- `PLOT`の出力はそのままPPUへ現れず、適切な転送期間にSRAMからVRAMへ送る必要がある。PPUのVRAM容量や転送帯域は増えない。
- Super FXの共有RAMはセーブ領域とフレームバッファが重なる場合もあるため、保存範囲を確保し、競合と再起動を検査する必要がある。
- **一般的エミュレータ互換性**：チップの対応と「新規作成したSuper FX ROMが各コアで正しく認識される」ことは別。上記OpenSNESの3D Cubeは公開された検証表でbsnes成功、Snes9xでGSUを認識しないと報告している。これはそのサンプルの結果でありSnes9x全体のSuper FX非対応を意味しない。ROMヘッダ、拡張RAM宣言、mapper自動認識を組み合わせて確認する。

**判断**：一般2Dゲームの当たり判定、AI、オブジェクト・OAM管理、ユニット計算ならSA-1を先に選ぶ。元のゲームを3D化する、独自ソフトウェアレンダラを作る、ピクセルを大量に描くなど、`PLOT`の恩恵が明確な場合だけSuper FXを候補に残す。両チップの併用や他チップとの組合せを、一般エミュレータの標準的なボード構成として前提にしない。

一次情報・実装：
- [Super FXの仕様とメモリ・バス](https://sneslab.net/wiki/Super_FX)
- [Super FXのPLOTとキャッシュ、転送の実装チュートリアル](https://k0b3n4irb.github.io/opensnes/tutorial_superfx.html)
- [SuperFX 3D Cubeの実装・エミュレータ検証表](https://k0b3n4irb.github.io/opensnes/examples_chips_superfx_3d.html)
- [bsnes Super FXのROM/RAM読書きと命令キャッシュ](https://github.com/bsnes-emu/bsnes/blob/master/bsnes/sfc/coprocessor/superfx/memory.cpp)
- [SA-1の文字変換DMA・共有RAM仕様](https://wiki.superfamicom.org/sa-1)

## 5. その他：RAM拡張と混同しやすい技術

| 方式 | 何を拡張するか | RAM増設とみなせるか |
| --- | --- | --- |
| FastROM | ROMアクセス時間 | **いいえ**。容量もRAMも増えない |
| ExHiROM / ExLoROM等 | ROMアドレス可能範囲 | **いいえ**。データ・コード置き場は増え得るが作業RAMではない |
| SA-1 CPU・乗算器・DMA | 計算能力／転送機構 | それ自体はRAM容量ではない。BW-RAM/I-RAMを別に数える |
| S-DD1 / SPC7110 | 主に圧縮データ展開・ROMアクセス | 汎用WRAMの単純増設手段ではない |
| MSU-1 | 大容量データストリーム・外部音声 | **いいえ**。追加のランダムアクセス作業RAMではない |
| 独自エミュレータ専用マッパ | 任意 | この研究のクロスエミュレータ要件からは原則除外 |

ROMが大きければ常時参照する定数・圧縮データを置けるためRAM需要を下げる効果はあり得る。しかし「読み書きできる作業用RAMが増えた」とは区別する。

## 6. 一般的なエミュレータとの互換性

| 方式 | Snes9x | bsnes | ares | 判定 |
| --- | --- | --- | --- | --- |
| 既存LoROM/HiROMの通常SRAM | 基本対応 | 基本対応 | 基本対応 | **標準機構**。ただし大容量上限とヘッダ判定は個別検証 |
| SA-1 + 128KiB級BW-RAM | 対応実例あり | 対応実例あり | 対応実例あり | **公開パッチの開発者記載を確認** |
| SA-1 + 256KiB BW-RAM | 未実証 | 未実証 | 未実証 | チップ仕様値だけで互換性を断定しない |
| Super FX共有RAM | チップ自体は対応 | チップ自体は対応 | チップ自体は対応 | 独自改造のバス調停・ヘッダ等は未検証 |
| 独自RAMマッパ | 個別実装次第 | 個別実装次第 | 個別実装次第 | **一般互換を前提にできない** |

「基本対応」「対応実例」は今回のROM実行試験ではない。[SA1-Root公開README](https://github.com/VitorVilela7/SA1-Root) と [SMW-SA1-Pack互換性説明](https://github.com/VitorVilela7/SMW-SA1-Pack) が根拠。

**bsnesの注意**：ROMロード時に商用ゲームデータベース、近傍のmanifest、ROMヒューリスティックが異なる優先度で参照される。改造ROMが元タイトルとして識別された場合、ROMヘッダを更新しても想定のmapperにならない可能性がある。開発時は実際に認識されたboard/RAM容量を確認し、manifestによる動作だけを「そのまま一般互換」とは判定しない。[bsnes manifestドキュメント](https://bsnes.readthedocs.io/en/latest/how-to/manifest/)。

### クロスエミュレータの最小受入ゲート（未実行の試験計画）

1. ROM hash/リビジョン、設定したマッパとRAM容量を固定し、**新規プロセス・電源投入相当の起動**を確認。
2. 既存セーブと追加作業領域に相互に異なるcanaryパターンを書き、全想定バンクの**ミラー/重複がない**ことを読む。256KiB挑戦時は少なくとも128KiB境界の非ミラーを証明。
3. 作業RAMの0x00/0xFF・境界・DMA参照等を試し、元ゲームのポインタ・DBR・割込み・NMI/HDMAを監査。
4. 元セーブを取り込んだ状態で通常セーブ→停止→再起動→ロードして全スロット・ファイル長・再開内容を比較。**作業バッファを書き換えたことがセーブ内容へ波及しない**ことを検証。
5. Snes9x／bsnes／aresの**バージョンと自動判定結果**を記録。manifest等の個別補助が必要なら通常動作と分離報告。
6. 3エミュレータの同じ進行・入力を比較し、動作範囲、未到達ケース、失敗時のログと復帰条件を明記。

単純なRAM書込み成功だけでは、元ゲームの通常起動、別場面、保存互換、処理性能を証明しない。

## 7. 既存研究への適用：候補の選び方

| 要件 | 第一候補 | 判断根拠・注意 |
| --- | --- | --- |
| 追加表/履歴/バッファで数KiB～数十KiB不足 | **通常SRAM** | 元ROMにSRAMがあるなら未使用領域・保存契約から優先確認 |
| セーブを持つRPGの状態表を拡張 | SRAMまたはSA-1 BW-RAM | 既存セーブを保全し、増設分へのアドレス参照と永続化を別々に試験 |
| CPU処理のボトルネックも解消 | **SA-1**、または先にFastROM | 効果は転送・同期込みの費用とgame updateを別に測る |
| 新たなソフトウェア描画・ポリゴン描画・ピクセル単位の大量描画 | **Super FX**を個別比較 | `PLOT`の実益があるか、バス所有・描画転送・他エミュレータ動作まで検証。一般的な2D処理ならSA-1を優先 |
| ROM容量不足だけを解消 | ROM mapperの拡張 | RAM拡張は不要 |
| 大容量RAMのみを狙い、エミュレータ互換を優先 | 128KiB級の通常SRAM/SA-1 BW | 256KiB以上は個別実測前提。標準的な「MB級」の汎用SFC RAM拡張は本調査で確認できず |

本repoの[ロマンシング サ・ガ1の既存検証](SA1_APPLICABILITY_MATRIX.md)はLoROM/SlowROM＋**8KiB battery SRAM**という入力条件で進めている。追加作業RAMを使うなら、その8KiBの保全、元バンク`$70`参照、DMA/HDMAのconsumer、セーブ互換を別に評価する必要がある。既存の成果が「通常SRAM拡張済み」になったわけではない。

## 8. 残る確認項目（実証で結論が変わる部分）

- **通常SRAMの128KiB/256KiB境界**：3エミュレータの現行バージョンで実容量・保存形式を同じテストROMから比較。過去のSnes9x Issueを現行実装保証に読み替えない。
- **256KiB SA-1 BW-RAM**：bsnes/Snes9x/aresそれぞれのロード容量決定、`$42/$43`のミラー、全バンク書込み保持、セーブ結果を確認。
- **既存ゲームへSA-1のRAMだけを後付け**：コールドブートできる最小構成で、元ROMエイリアス・ベクタ・既存セーブ・DMAを含めて実行。演算オフロードの成否とは別に判断。
- **Super FXへの非対応ROMの後付け**：アクセス所有権を含めた改造範囲が通常SRAM方式に見合うか比較。

これは**未実施の検証候補**であり、この文書の保存をもって着手・成功したとは扱わない。

## 一次情報と検証水準

最終確認日：**2026-10-25**。今回の区分は「開発元・一次技術資料の記載と公開ソースを確認」。本repoでの新規独立実行検証はなし。

- SA-1容量・WRAM非可視・レジスタ：<https://wiki.superfamicom.org/sa-1>
- SA-1独立調査とアドレス：<https://github.com/VitorVilela7/SNES-SA-1-doc>
- SA-1 Packメモリ配置・128KiBの明記：<https://github.com/VitorVilela7/SMW-SA1-Pack/blob/master/docs/programming.md>
- SA1-Root個別RAM再配置例：<https://github.com/VitorVilela7/SA1-Root/blob/master/Contra-III/README.md> / <https://github.com/VitorVilela7/SA1-Root/blob/master/Super-R-Type/README.md>
- Super FX共有RAM/バス：<https://sneslab.net/wiki/Super_FX>
- Super FX命令・専用描画・独立サンプル：<https://k0b3n4irb.github.io/opensnes/tutorial_superfx.html> / <https://k0b3n4irb.github.io/opensnes/examples_chips_superfx_3d.html>
- bsnes Super FXキャッシュ・ROM/RAMバス実装：<https://github.com/bsnes-emu/bsnes/blob/master/bsnes/sfc/coprocessor/superfx/memory.cpp>
- LoROMのカートリッジSRAMデコード：<https://mousebitelabs.com/2019/05/18/custom-pcb-explanation/comment-page-1/>
- Snes9x 256KiB SRAM要望：<https://github.com/snes9xgit/snes9x/issues/714>
- bsnes SA-1 RAM実装：<https://github.com/bsnes-emu/bsnes/blob/master/bsnes/sfc/coprocessor/sa1/bwram.cpp>
- bsnes mapper識別：<https://bsnes.readthedocs.io/en/latest/how-to/manifest/>
- 本repo：<https://github.com/nabu1979/romhack-sfc-performance-lab/blob/main/docs/SA1_HIROM_LAYOUT_FEASIBILITY_2026-10-11.md>

**未確認**：各エミュレータの現行版での256KiB実用上限、商用タイトル向け「SA-1をRAMだけに使う」汎用パッチ、Super FX後付けの3エミュレータ横断互換。本調査の仕様・開発者証言・既存repoの限定試験を、新たな実ゲーム動作検証と混同しない。
