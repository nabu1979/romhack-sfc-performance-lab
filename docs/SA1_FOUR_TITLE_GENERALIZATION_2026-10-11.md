# 4タイトルで検証した SA-1 共通 runtime と残る境界

2026-10-11 UTC。速度の最高値よりも、別タイトルへ再利用できる仕組みを優先する研究。

## 結論

**Gradius 専用だった ROM 生成・受渡し処理を、ゲーム定数を持たない共通 core とタイトル別 profile に分離し、元の4タイトルすべてから取り出した処理で再利用できた。** Gradius の完成済み v0.1 ROM は、共通 core から全 byte が同一のまま再生成できた。

新たに超魔界村・悪魔城ドラキュラ・魂斗羅スピリッツの元ゲームから各2呼出しを採取し、同じ core が生成する SA-1 worker/interface で実行した。合計6件で、必要な入力・出力・CPU状態・相対命令経路が元 S-CPU と一致した。

ここで増えたのは **複数タイトルに使える処理単位の実装と検証基盤**。新3作のゲーム全体を SA-1 化した ROM、速度向上、割込み下でのライブ統合は未達である。4作とも通常の LoROM・追加チップなし・SRAMなしという同じハードウェア群なので、全SFC対応の証明にもならない。

悪魔城と魂斗羅の選択処理は47 bytesが完全に同一。4タイトルで **3種類の異なる kernel byte 列** を扱ったことになり、4種類の独立したエンジン移植と数えない。

- [共通実装・再現手順](../experiments/sa1-profile-runtime/README.md)
- [ROM識別](../results/2026-10-11/sa1-generalization/input-inventory.json)
- [6件の同一入力比較](../results/2026-10-11/sa1-generalization/live-case-results.json)
- [繰返し受渡し](../results/2026-10-11/sa1-generalization/repeat-protocol.json)
- [観測の非干渉](../results/2026-10-11/sa1-generalization/noninterference.json)

## 1. 対象と識別

本人が最初に提供した4本だけを使用。原ZIPと原ROMを保持し、512-byte copier header がある Gradius のみ正規化コピーから除去した。改造済み Gradius v0.1 も保持した。

| タイトル | 正規化サイズ | SHA-256 | header revision byte |
|---|---:|---|---:|
| Gradius III 日本版 | 524,288 | `47ddf3204dc99421f6029eaaed4eaa1a6660b5ddf2f07a5c2cd5879c70ca9043` | 0 |
| 超魔界村 日本版 | 1,048,576 | `514cfb608ef9107739795623973f18ff3aea48eb6c7509e63f957edd10e52378` | 0 |
| 悪魔城ドラキュラ 日本版 | 1,048,576 | `3cb1bb56e18ccea0edf6fbe3b52868272ab47bae3665506a5c055808d282225b` | 0 |
| 魂斗羅スピリッツ 日本版 | 1,048,576 | `61f42097ef04b8c0605fad8f994e8ed14a7a6408abf33a02b9a71b5049efca21` | 0 |

全て header mapmode `$20` / cartridge type `$00` / RAM size `$00`。checksum・complement・実データの加算値を確認した。revision 0 は ROM 内 byte の識別であり、外部データベース由来の版名ではない。HiROM、FastROM設定、SRAM共存、既存特殊チップの併用は今回の4本で評価できない。

## 2. 共通化した部分と profile に残した部分

### 共通 core

- 正規化 ROM のサイズ・SHA・mapper・cartridge type・revision の受入検査
- M/Xを追う限定的な CFG、内部 JSL/JMP の配置変更、operand単位のdata relocationと変更後の構造再監査
- SA-1 起動、独立 stack、I-RAM code/mailbox、request/completion byte、S-CPU 側の待機
- profile が指定する I-RAM/BW-RAM と WRAM の入出力コピー
- A/X/Y/P の受渡し、動的 M/X の結果保存、D保存または明示定数への復元
- same-input S-CPU oracle、出力・レジスタ・入力コピー・最終RAM差分・命令経路の比較
- 実行上限、source/hash記録、負の対照、合成試験

core.py にタイトル名・ROM SHA・ゲーム内 entry/hook アドレス・ゲームごとのコピー長はない。ハードウェアの MMIO アドレスや試作 ABI の固定予約領域は共通層にある。

### タイトルごとの責任

- 元 ROM の識別、kernel入口・長さ・call形式・M/X/D/DBR/decimal条件
- 読書き範囲、データとROM参照の違い、pointerの意味、return状態
- data relocation の whitelist と元 operand 値
- 元ROMを壊さない追加領域、mapper変換、hook位置、resetの復帰先
- DMA/HDMA/IRQ/NMI、APU/PPU等の所有権、結果公開順序、タイミングと費用

profile は自動で正しさが証明される設定ではない。人が監査した契約を機械検査・実CPU比較へ渡す境界である。

## 3. タイトル別の到達点

| タイトル | 今回の処理と ABI | 入力→出力 | 実証範囲 |
|---|---|---:|---|
| Gradius III | `$008EF1–9196`、678 bytes。D `$6000` と BW-RAM、M16/X16 | 5,664→578 bytes | 既存 v0.1 と全 byte 同一。以前の通常起動・泡場面の実測を保持 |
| 超魔界村 | `$018593–85BA`、40 bytes。D/DBR=0、M8/X8で戻る初期化 | game RAM read 0→44 bytes | 実ゲーム2入力とSA-1一致。I-RAMの低位/高位データ領域＋BW-RAMの混在出力 |
| 悪魔城 | `$008189–81B7`、47 bytes。Dを0へ強制する状態更新leaf | 6→6 bytes | 実ゲーム2入力と一致。実入口 D=$1F00→return D=0 を反映 |
| 魂斗羅 | `$00816C–819A`、悪魔城と同じ47 bytes | 6→6 bytes | 実ゲーム2入力と一致。DBR=5、異なる caller A/X/Y/P を受渡し |

超魔界村の出力は `$0042–45,$0344–45,$0374–77,$0379–7A,$7EF300–F31F` の44 bytes。`$0378` は対象外で保持する。元 code の long-store bank `$7E→$40` だけを変更した。悪魔城/魂斗羅の leaf は元47 bytesを変更せず実行できた。Gradius は既存28 byteの配置変更を profile で再現した。

[Gradius byte保存結果](../results/2026-10-11/sa1-generalization/gradius-byte-preservation.json) の出力 SHA-256 は `d3be649c1e26c62cab0f3091dfa80cb7107169646526df3c3bbfd55183b9e124`。共通化による新しい Gradius 配布ROMへの交換は不要。

## 4. 検証の意味

### 実ゲーム由来の6件

元ROMを通常の cold boot から実行し、宣言した kernel entry と対応RTLを観測した。悪魔城/魂斗羅は360 frames、超魔界村は900 framesの入力レシピから最初の2件を採取した。ゲームのRAMを書き換えて目的の境界へ飛ばした capture ではない。

採取後の比較は隔離 fixture で行う。

1. 同じ128KiB WRAMとentry CPU状態を元S-CPUへ渡し、元ROMの命令を実行。採取時の全WRAM結果・exit状態と一致。
2. 同じ入力を共通 interface に渡す。SA-1 kernel-entry の実 I-RAM/BW-RAM、A/X/Y/P/E/D/DBRを確認。
3. SA-1で元kernelまたは限定配置変更kernelを実行し、必要な全出力・caller CPU状態・相対命令経路を比較。
4. 宣言した出力と32-byte stack scratch以外に、**最終値の変化** がないことをWRAM/I-RAM/BW-RAMの前後差分で確認。

4は全read/writeのbus traceではない。同じ値の書込み、途中で変えて戻す書込み、read-onlyな外部参照は最終差分だけでは検出しない。選択した小kernelのdata依存は静的監査で補っている。任意の indexed/indirect operand の所有権証明へは一般化しない。

fixtureの boot/return stack は元ゲームと異なる。全WRAMの同一入力・同一出力を主張するのは「実ゲーム capture ↔ 元S-CPU oracle」の組。SA-1 fixture との照合は宣言したgameデータとCPU境界を対象にする。

### 合成経路と繰返し

- 実captureで通らなかった Konami leaf の BCC-taken 経路を含む4種類の合成値を、元S-CPU/SA-1の両方で実行して一致を確認。実ゲームで遭遇した入力とは数えない。
- 魂斗羅 leaf と超魔界村 init は、それぞれ **258回連続** 呼び出して元S-CPU系列とSA-1系列を比較。request byte の255→0 wrap後も出力・entry/exit状態が一致した。Konami側のRAM状態は前回出力を次回入力へ使う。caller contextは毎回明示設定する合成ROMで、元ゲームの割込み競合試験ではない。
- capture observer on/offで、3作ともフレーム末尾WRAM・画面・serialized stateが同一。capture-v02の正本と、oracle初期化/繰返し制御を修正した最終frontendの関係はprovenanceを参照。

### 意図的な誤り

超魔界村の `$7E→$40` 変換を抜いたfixture、魂斗羅のcopybackを抜いたfixtureは、ともにtrusted profileの出力検査で失敗した。SA-1 RAMを`$A5`で初期化し、たまたまゼロだったため初期化処理が成功に見えることを避けた。

unit testsでは未知mapper/追加chip、hash/長さ/revision違い、I-RAMのstack/mailbox/codeとの衝突、元ROM上書き、ROM bankを跨ぐ配置、危険なDBR、opcode/controlを書き換えるrelocation、未対応命令、root RTS等を拒否する。対象外条件を受け入れて「汎用」とはしない。

## 5. 小処理の SA-1 化は高速化にならない

| 新規kernel | 元ゲーム内S-CPU kernel（master cycles） | 隔離SA-1 interface全体（master cycles） |
|---|---:|---:|
| 悪魔城 leaf、2件 | 782 / 684 | 1,948 / 1,948 |
| 魂斗羅 leaf、2件 | 742 / 684 | 1,848 / 1,848 |
| 超魔界村 init、2件 | 2,042 / 2,042 | 3,916 / 3,916 |

interfaceには今回の転送、同期、結果コピー、CPU状態復元を含む。cold boot準備とcaller側のJSL等は別。SA-1自身のcounterとS-CPU master cyclesを混ぜない。隔離oracleのS-CPU cycleは開始位相/refreshにより元game captureと少し異なるが、データは一致する。

これらは受渡し費用を償えない小さな処理であり、実用高速化patchにはしない。汎用化の成果は「異なるABI/メモリ形の処理を同じ仕組みで正しく動かせたこと」と「粒度ごとに費用を判定できたこと」。Gradiusの泡場面+17.1%という以前の更新数比較を、他3タイトルの性能へ流用しない。

## 6. 大きな処理へ進む際の具体的な制約

- 超魔界村の208-byte cullingは、Dそのものをlogical pointerとしてリストへ保存する。Dに`$6000`を足すだけではpointer値も変わる。544-byte OAM本体はD/DBRの保存復元順に元の0/0前提があり、単純置換できない。
- 超魔界村 init は `$0379` を早い段階でclearする。NMIが同flagを見てOAM DMAを判断するため、最後にまとめてcopybackすると公開順序が変わる。ライブhookにはflag/消費者を含むprotocolが必要。
- 悪魔城452-byte OAMはDBR=4でsprite ROMと低位WRAM mirrorを混用する。DBRを一括で`$40`に置き換える方法は不適合。data-dependent pointerの範囲とDMA consumerまで未確認。
- 魂斗羅46-byte palette loopは、ROM descriptorから範囲を読んでWRAMをin-place更新する候補。DBR/Y・start/end・偶数境界・wrap防止をlive traceで確認してからprofile化する。
- 悪魔城/魂斗羅にはtableで`$4370`を読み、`STA $00,X`からHDMA registerへ書く例がある。literal operandにMMIOが出ないことをpure判定に使えない。
- 新3作は元から1MiB。GradiusのROM offset `$81000`固定配置を流用すると元データを壊す。fixtureでは2MiBへ拡張して1MiB以降を使用したが、元ゲーム全体のmirror/MMC依存の検証とは別。

詳細: [超魔界村監査](../results/2026-10-11/sa1-generalization/audits/CHOU_BOUNDARIES.md)、[悪魔城/魂斗羅監査](../results/2026-10-11/sa1-generalization/audits/KONAMI_BOUNDARIES.md)。監査は実行前の静的段階として保持し、その「未実行」はこの文書と実測JSONで更新した範囲だけを読み替える。

## 7. 次に共通化すべきこと

1. descriptor/動的範囲/ROM+RAM混在を宣言するprofile schemaと実効busアクセス検査。候補は魂斗羅palette、次いで悪魔城OAM。
2. 大きなjobまたは状態を保持する複数jobへまとめ、転送・同期を含む費用で選ぶ。固定の小leafを全タイトルへ撒く方式は採らない。
3. interruptに対する結果公開・DMA消費・timeout/error復帰を共通protocolとして定義し、タイトル側のphase/busy/flag adapterと分ける。
4. HiROM/SRAM/FastROM/特殊chipなど、今回にないハードウェア群は別の受入判定と資料が必要。特殊chipは単にSA-1を追加できるとは限らない。

今回の有限 checkpoint は、4本の正確な棚卸し、共通化、既存完成版の保存、別構造を含む3本の実kernel比較、負の対照、費用/未適合の明記、再現可能な保存まで。将来の全SFC対応や新しい全ゲームROMを完成とするものではない。

## 出典・実行条件

本人提供ROMと自己作成の移設/検証コード。既存の人手Gradius移植sourceを再利用していない。[独立性の履歴](INDEPENDENCE_AND_SCOPE.md)は従来どおり保持する。

固定公式bsnes `78474e5d39f58872dc21aca18cf9eb583b147fe7` と既存のpassive CPU/SA-1 hooksを使用。新たな外部ツールの導入はない。1 processは1 core / nice+10 / 90秒 / 2GiB、GUI・runtime networkなし。ROM、firmware、state、raw RAM、画面、実行binaryは公開repoへ含めない。
