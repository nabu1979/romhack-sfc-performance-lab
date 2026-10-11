> 保存時注記: これは実行前の静的監査です。後のkernel実測は SA1_FOUR_TITLE_GENERALIZATION_2026-10-11.md と live-case-results.json を参照。

# 日本版 悪魔城ドラキュラ・魂斗羅スピリッツ SA-1適合候補のread-only監査

2026-10-11 UTC。本人提供ZIPと実装側が正規化したROMを読み、reset/vector・ハード依存と小routine境界を調査した。ROMとrepoの編集、ROM生成、ゲーム実行、長時間実験は行っていない。既存人間SA-1 portのコードは使用していない。逆アセンブルのopcode/addressing-mode表は既存研究で固定した公式bsnesのWDC65816 disassemblerを参照した。

## 結論

- 両作に完全同一47-byteのRAM状態更新leafがある。実SA-1とS-CPUの同一入力比較に最も小さな候補。速度向上の証明には小さすぎ、独立した2種類のゲームエンジン対応とも数えない。
- 魂斗羅には46-byteのRGB555減算leafがあり、異なるデータ境界、ROM descriptor、WRAM in-place処理を共通runtimeが扱えるかの次の候補になる。
- 悪魔城の452-byte OAM生成は構造的に閉じている。全227命令site、全452bytesをM/X込みで重複なく解析した。ただしdata-dependent effective address、入力・出力集合、時間利益とゲーム内呼出しは動的未検証。
- 両作は既に1MiB。512KiBのGradius向けROM offset0x81000への配置を流用すると元データを上書きする。配置・拡張・mirror維持はtitle profileの別gateが必要。

## 入力識別

正規化ROMは実装側共有の privateな正規化ROMディレクトリ 配下。元ZIPをメモリ展開して同一hashを独立確認した。

| 項目 | 悪魔城 | 魂斗羅 |
|---|---|---|
| ファイル | akumajou-dracula-jp.sfc | contra-spirits-jp.sfc |
| SHA256 | 3cb1bb56e18ccea0edf6fbe3b52868272ab47bae3665506a5c055808d282225b | 61f42097ef04b8c0605fad8f994e8ed14a7a6408abf33a02b9a71b5049efca21 |
| CRC32 | eda59a2a | b8cfe377 |
| サイズ | 1048576 | 1048576 |
| copier header | なし | なし |
| internal title | AKUMAJO DRACULA | CONTRA SPIRITS |
| map/type/ROMsize/RAMsize/region/revision bytes | 20/00/0A/00/00/00 | 20/00/0A/00/00/00 |
| header checksum / complement | 9324 / 6CDB | 9EA9 / 6156 |
| reset vector | $00:8000 | $00:8000 |
| NMI vector | $00:81B8 | $00:819B |
| IRQ/BRK/COP vector | $00:82BE | $00:8BE2 |

Header位置はROM offset0x7FC0、map0x7FD5、type0x7FD6、ROMsize0x7FD7、RAMsize0x7FD8、region0x7FD9、revision0x7FDB。native NMI/IRQ vectorsは0x7FEA/0x7FEE、emulation resetは0x7FFC。revision0はROM内byteの識別であり、外部ROM databaseと照合した版名の主張ではない。

以下、ROM offsetはheaderless file offset。bank0の$00:8000–FFFFはoffset0x0000–7FFFに対応する。

## 1. 両作共通の47-byte状態更新leaf

悪魔城: offset0x0189–0x01B7 inclusive ($00:8189–81B7)。魂斗羅:0x016C–0x019A ($00:816C–819A)。block SHA256は両方801da479c7346d9007eb7ad38bb365b0af852ef49df2a8d1ef416b54cbdd5ee4。

構造:23命令site、47bytes全て一意に解析、分岐2個、外部callなし、単一RTL、REP #$30以降M16/X16。両作で完全同一。用途はRNG様状態更新と推定するが、命名に依存せずbytesと契約で扱える。

- 最小read-set:元WRAM $00003A–3B、$0000E8–EBの6bytes。$3Aは初期$E8が0の場合だけ読む。
- write-set:元WRAM $0000E6–EBの6bytes。$E6–E7はwrite-before-read。
- 開始はnative E=0。比較fixtureではM16/X16を明示するのが簡単。routine自身がREP #$30; LDX #$0000; PHX; PLDでD=0/X=0にする。
- Return: A/Pは演算結果、X=0、D=0、Y/DBRは不変。SはJSL/RTLと内部PHX/PLDが釣り合う。Eは不変。PのM/Xは0で、N/Z/Cは演算結果、V/I/decimalは保存される。
- 元MMIO/ROMdata依存なし。DPは0へ明示設定され、indexed/indirect memory accessもないため、上記read/write-setを直接証明できる。
- 確認したcall site:悪魔城offset0x0183 JSL $008189、魂斗羅0x0227と0x0435 JSL $00816C。呼出し命令を静的確認したもので実行回数は未計測。

適合可能:入力をSA-1 I-RAM offsets$003A,$00E8–EBへ置けば、47bytesを変更せず実行できる。S-CPUからはI-RAM window$3000–37FFを利用する。I-RAMのworker/stack/mailboxとDPが非重複であること、双方のI-RAM write-protect設定、結果copyとABI復元を共通runtime側で確認する。

要対応:BW-RAM+$6000 DPへ置く方式なら、LDX immediateも$6000へ変えてD設定する必要があり、そのままではreturn Xまで$6000に変わる。X=0を復元するadapterが必要。単にentry Dを$6000にするだけではroutine内部で0に戻される。

不明:呼出し実測、同期・transfer含む有益な速度差、interrupt境界での実RAM owner。短いkernelなので単独offloadで遅くなる可能性を排除できない。

比較の推奨coverage:seed $E8=0/nonzero、$E8またはfallback $3Aのbit15=0/1、$EAのbit15=0/1、zero/nonzero output、異なる初期A/X/Y/P/DBR、元ROM hash/入出力byte故意破損negative。実CPU oracleが必要であり静的解析だけでCPU実行成功としない。

## 2. 魂斗羅のRGB555減算leaf

offset0x1A53–0x1A80 ($00:9A53–9A80)、46bytes、20命令site、全bytes一意に解析、外部callなし、RTL一個。block SHA256 58276f630f750a062f5c16a9f5c7b6b10cb11ad9895ab570fed2b90be2cf8366。

入口M16/X16、D=0、decimal=0を必要条件とする。DBR/Yはdescriptorの所在。確認したcallerはoffset0x1A4A JSL $009A53。周囲のroutineは低位RAMとbank5 ROMを使っており、profileとしてDBR=$05、Yが有効ROM descriptor位置であることを捕捉すべき。

- offset0x1A53 LDA $0003,Y → end word、0x1A56 STA $00 → DP scratch end。
- offset0x1A58 LDX $0001,Y → start。
- 0x1A5C LDA $7E0000,X、0x1A76 STA $7E0000,Xでcolorをin-place更新。
- 各colorの非ゼロR/G/B成分を1段階ずつ減算し、X+=2でendまで進む。bit15は保存する構造。
- Return A/P/Xが変化。Y/D/DBR/Eは不変、DP$00–01にendを書き残す。

適合可能:ROM descriptorのmappingを維持し、long data operandsをBW-RAM線形bankへrelocateする小profile。具体的operand bytesは0x1A5D–5Fと0x1A77–79 ($7E0000→$400000)。D=$6000ならscratch$00–01がBW windowへ行き、wrapperで元Dに戻せる。

要対応:descriptor readはbank5 ROM、colorはBW-RAMと明示的に別指定する。RAM start/endは同一bank内の正しいbounded偶数範囲とする。簡単な初期gateは0<=start<end<=0xFFFE、両方even、descriptorのYは$8000–FFFB。loopは最低1回実行し、odd end=$FFFFやoverflowを許すとterminationが崩れ得る。実際のゲームdescriptor、palette範囲、callerのDBR/M/X/D/decimalをtraceで確認するまではvalid live jobとしない。

不明:ゲーム内有効入力、処理頻度、palette alias/consumer、DMAまでのdeadline、実性能。Gradius OAMと同じ固定5,664-byte入力/578-byte出力を流用してはならない。

## 3. 悪魔城のOAM生成境界

offset0x0D9F–0x0F62 ($00:8D9F–8F62)、452bytes。CFGでは227 instruction sites、call-context込み650 states、全452bytes一意に解析。内部JSRは0xDD8→E40、DDD→E38、DE2→E48、DE9→E50。最大JSR深度1。RTLはE37、RTSはE8F、両return M16/X16。内部JMPはED7/EDF→F54、F5C→EAD、F60→E81。外部callはない。

確認したcallerはoffset0x023D JSL $008D9F。NMI所有のbusy $3Cが立った区間内にある。入力前提はD=0、DBR=1、native、元callerではM16/X16。

- entryに13CE flag、13D0 pointerを読む。object recordはDP indexedで$0200–0EFFを巡回、座標等はrecord offsets00/02/04/0A/0E/26を参照。
- $9Cがobject順序を選択する。$1C/$1Eのview offsetを計算し、$13DE maskを使う。
- DBRは0xDC9–DCCで4に設定。$04:graphics-YのROM sprite descriptorをabsolute,Yで読む一方、同じDBRの低位$0000–1FFFは元S-CPU WRAM mirrorとして使う。
- OAM書込みは主にDP indexed$0F08–10FFとabsolute,Yのhigh-table$1100–111F。DMA consumerはoffset0x0345–0386で$7E:0F00から0x0220bytesをOAMへ転送する。最初の8bytesを含むbuffer全体を、この生成routine単独のwrite-setと断定しない。
- return直前E31–E34でDBR=1へ戻す。DP scratch$00–1F/$FC–FF等も変更するためOAM bytesだけのreturn-copyでは不足する可能性がある。live read/write traceで正確な集合を確定する。

適合可能:CFGが閉じているので、source hash、profile range、width/state、限定relocation、同一入力実CPU比較という工程を再利用できる。

要対応:DBRを一律$40へ変更してはいけない。ROM bank4参照を保持する案は、D=$6000をwrapperで設定し、WRAM absolute operandだけ+0x6000すること。候補operand開始offsetは0xDA4:$13D0→73D0、0xDAA:$13CE→73CE、0xE6B:$13DE→73DE、0xE05/0xE25/0xF40:$0000,Y→6000,Y。内部JSR4個/JMP4個はcode placementに合わせてrelocate。これは提案であり実装・実CPU確認未実施。

不明:graphics pointersが必ずbank4 ROM領域に入ること、13D0由来のdirect-indexed coordinate pointerがwindow範囲内であること、descriptorの長さ/終端、実reachable read/write集合。literal MMIO operandがないだけではpure kernelの証明にならない。IRQ/NMIの間にcopy対象を読み書きするconsumer、HDMA有効期間、benefitも未確認。

## 4. ハード所有権とS-CPUに残すべき境界

### 共通reset/DP/DBR/stack

両作offset0x0000でCLC/XCE native移行、0x0004 REP #$30、0x0006 LDX #$1DFF→TXS、0x000A LDX #0→PHX/PLDでD=0。DBR immediateは悪魔城0x0012=1、魂斗羅0x0012=5。$1DFF stackは元S-CPU WRAM内でありSA-1 I-RAMへそのまま移せない。SA-1 workerの独立stackとcaller復元が必要。

両作offset0x0015 LDA $4210、0x001A STA $4200、0x001F STA $2100。reset code全体をSA-1側へ移す構造ではない。

### 悪魔城

- NMI offset0x01B8: A/X/Y/D/DBR保存後D=0、DBR=1。0x01CAで$4210を読む。
- busy/test:0x01D4 LDA $3C、0x01E6 STA $3C、0x0259 STZ $3C。0x01CFの$1F2Aもskip条件。Gradiusのbusy統計offsetは流用できない。
- IRQ offset0x02BE、0x02D3で$4211 ack、0x02F3 indirect dispatch。IRQ内の0x031D/0x0323などで$2128/$4209更新。timing-sensitive S-CPU処理。
- OAM+palette DMA:0x0345–0386。DMA0/1 registersを設定し0x0381で$420B=3、OAM source$7E0F00 length$0220。元hardwareへ戻す必要がある。
- queued VRAM DMA:0x0D06–0x0D51。WRAM$7E:Xの11-byte recordsを読み$2116/$4300–4306を設定し0x0D45 STA $420B。計算とDMA消費のboundaryを区別できる。
- HDMA:0x0263 STZ $420C、0x02B8 STA $420C。table-driven indexed writesもあり後述。
- APU queue:0x055D CMP $2140、0x057A STA $2140。S-CPU所有。

### 魂斗羅

- NMI offset0x019B: A/X/Y/D/DBR保存、D=0、DBR=5。0x01ADで$4210、0x01B4 $4200、0x01BC $4207、0x01C2 $4209更新。
- busy:0x01C6 LDA $3C、0x01D1 INC $3C、0x01D8 STZ $3C。0x01D5で($81E0,X)によるphase dispatch。phase table3entryは$81E6/$823C/$83A3。0x42のvalid値をtraceで確定する。
- IRQ offset0x0BE2:0x0BF4 LDA $4211、0x0BFC STA $4200、0x0C03 indirect dispatch。Mode7の$211B–2120/scroll$210D/210Eを更新するhandlersがC15/C8Cにあり、S-CPU timingを維持する。
- OAM+palette DMA:0x0452–048E。source$7E0FC0 length$0220、DMA0/1、0x0489で$420B=3。
- controller:0x0B1D LDA $4212のauto-joy busy待ち、0x0B2E LDY $4218,X。SA-1へ直接移せない。
- APU:0x05FD CMP $2140、0x061A STA $2140。
- HDMA:0x0BA9 STZ $420C、0x0BDC STA $420C、0x03BDも$420C更新。HDMA有効時のDMA channel借用は既存Gradiusの「観測時HDMA=0」結果で代用できない。

### 重要:直接operand scannerが見落とすMMIO

悪魔城offset0x0280 LDX $0000,Y→0x0293 STA $00,X。DBR1のtable ROM offset0x805Aにはpointer$81E8、record0x81E8先頭word=$4370。D=0なのでこのSTAは実効$4370、DMA/HDMA channel7 registerへのwriteになる。

魂斗羅offset0x0BB8 LDX $0000,Y→0x0BC3 STA $00,X。DBR5のtable ROM offset0x28230にはpointer$852B、record0x2852B先頭word=$4370。同様に実効MMIOになる。

従って「STAのoperandが$00なのでRAM専用」「literal$21xx/$42xx/$43xxが0件なのでpure」は不可。indirect/indexed address provenance、到達target範囲の証明、または実bus traceをacceptance gateにする。

## 5. 共通runtimeとtitle profileの分担

共通runtimeで再利用できるもの:両CPUのstart/stop/sync mailbox、source hash gate、CPU context capture/restore、宣言されたmemory-windowのcopy、width-aware relocation検証、same-input oracle、timing/noninterference/negative tests。ここにゲーム固有offsetやコピー長をhardcodeしない。

各profileが宣言すべきもの:

1. source hash、headerless size、mapper/header/revision、元ROMの保持領域と追加code配置。
2. entry/exit/call kind、native/M/X/D/DBR/decimal、stack深度と結果として変化するregister集合。
3. Read/write/range、ROM descriptor bank、dynamic-pointer constraints、window alias対応。
4. relocation whitelist:code operandとdata operandを区別し、expected source bytesとoperand幅を検証。
5. S-CPU-owned MMIO、IRQ/NMI/HDMA/DMAのchannel ownership、transfer期間のconsumer exclusions。
6. 実ゲームのcall/busy/phase offsets、同一入力の実CPU oracle、通常起動/復帰/interruptとcorruption negative。

最小完成gateは「別タイトル元コードの宣言されたjobを共通emitter/ABIでSA-1上に実行し、S-CPU同一入力とoutputs/registers一致」。このgateだけで「そのゲームがSA-1化済み」「4タイトル汎用」「処理落ち改善」とはしない。ライブ組込み・全ROM mapping・速度測定は次の独立gate。

## 6. 根拠と生成物

- 元ROMは上記SHA256と全source offsetsで再確認できる。
- JSON: akumajou-dracula-jp-0189-cfg.json、contra-spirits-jp-016c-cfg.json、contra-spirits-jp-1a53-cfg.json、akumajou-dracula-jp-0d9f-cfg.json。
- cfg.pyとaudit.pyはこの/tmpディレクトリのみ。CFGは機械的にbyte coverage、分岐/call/return、M/X consistencyを検査した。意味/データ範囲の証明ではない。粗いlinear dumpは探索用でありdata tableやPLPを跨ぐ箇所を根拠に使わない。
- 固定公式bsnes source: sfc-bsnes-20261009/upstream/bsnes/sfc/coprocessor/sa1/memory.cpp lines21–106。SA-1のROM/BW-RAM/I-RAM mappingを確認。PPU/APU/WRAM $7E/$7FにはこのSA-1 busのmappingがない。
- 同iram.cppはSA-1/S-CPU write-protect、rom.cppはLoROM変換とMMCを確認する根拠。これはemulator実装上の根拠であり実機測定ではない。
- source revisionは既存研究指定78474e5d39f58872dc21aca18cf9eb583b147fe7。web上のcommit file取得はcache missだったため、上記ローカル固定sourceを直接確認した。人間portのcodeは読み込んでいない。
