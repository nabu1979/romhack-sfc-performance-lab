# 自然な仕事量から選ぶ SA-1 adapter: FF6 / ロマサガ1

2026-10-11。前段は [a212263 の source/save 契約](https://github.com/nabu1979/romhack-sfc-performance-lab/blob/a212263127bf8dcf172d26ef06c0ee3cd5640683/docs/SA1_SIX_TITLE_SOURCE_SAVE_CONTRACTS_2026-10-11.md)。今回は小leafの成功から進み、元ゲームが自然に実行する仕事を選び、共通runtimeで引き受ける条件と費用を調べた。

## 結論

- **FF6:** タイトル画面のpalette計算を自然な4入力で共通SA-1 workerへ渡せた。guard・入力72B・回収42B・同期・CPUへのreturn込みで、元CPUの同処理より約43–46%短い。独立fixtureの同一入力比較であり、FF6ゲームROMへの組込みやFPS改善の測定ではない。
- **ロマサガ1:** 自然な導入画面で236回動く、HDMAスクロール表生成を見つけた。全236回の出力/戻りと4入力の全RAM/ABIを確認した。現在のcoreに必要なscatter転送・bank7F/DP/論理pointer・異幅helper・HDMA公開adapterはまだ未実装。SA-1側の速度や適合は未確定として残す。
- **汎用化の前進:** ROM常駐RTL leafに加え、WRAMへ展開されたcode、RTS/内部JSR、DBR変換、限定pointer変換を、title定数と共通処理に分離して扱える。ただし受入は監査済みの狭い形に限定し、任意codeの自動変換を意味しない。

目的は、将来の改造設計で選べる処理退避手段と適用条件を増やすこと。SA-1の必須適用、常時性能予算、未作成機能の実現を約束しない。

## 入力・実行条件

本人提供の正規化原本を読む。FF6日本版rev0/HiROM31/3MiB/SRAM8KiB、RS1日本版rev1/LoROM20/1MiB/SRAM8KiBの同一hashを前後確認。6原本と追加2作のZIP・header付き原本も再照合。本人のsaveファイルは開かず、run内生成の合成8KiB VFSを使用した。

原本cold boot、controller入力なし、state再開やゲームRAMのpokeなし。FF6は520 frames、RS1は600 framesを有限窓として観測。選択後のoracleでは、この自然実行で採ったRAM/register入力を元mapperへ戻して再実行する。oracle/SA-1 fixtureへのseed投入と自然captureを混同しない。

固定bsnes upstream `78474e5d39f58872dc21aca18cf9eb583b147fe7` と既存passive hooksを使用。frontendにRTS return幅、entry間引き、1-byte公開flag、任意の全PC費用表を追加。全compiler/emulatorは1 core、nice+10、90秒、2GiB上限。新規unknown toolの導入なし。

## FF6: WRAM常駐のpalette transform

JP実物の `$7E:7334–73D0`、157bytes/82 instruction sites。caller `$7E:731B` のJSRから入り、root RTS `$7E:734D` で `$7E:731E` に戻る。helper `$7E:734E` への内部JSRがある。E0/M16/X16/D0/DBR7E。

今回の4入力はframes367/399/434/466、fade値31/23/15/7。**同じpointer pairの異なるfade段階**であり、4種類のpointer/rangeではない。DP `$E0` と `$E3` のwordが示す32Bの現palette `$7E:30C0` と32Bの目標 `$7E:7BC5` を使う。これらは16-bit pointerで、隣接byteを含む24-bit pointerではない。

共通adapterは入力をI-RAMへコピーし、pointerをprivate window `$0280/$02A0` へ変換する。Dは0、worker DBRは0。CPU側DBR7Eをmailboxアクセス時だけ退避し、結果復帰時に元へ戻す。pointer値そのものはCPUへ戻さない。scratch `$E7–F0` と現paletteを回収し、caller-owned gate `$17` は変更しない。

| 入力frame | 元ゲームkernel master clocks | 元mapper隔離oracle | SA-1受渡し全体のS-CPU master clocks |
| --- | ---: | ---: | ---: |
| 367 | 24,856 | 24,856 | 14,214 |
| 399 | 25,460 | 25,460 | 14,370 |
| 434 | 26,072 | 26,072 | 14,526 |
| 466 | 27,926 | 27,966 | 14,994 |

最後のoracleとの差40 clocksは開始位相に依存するrefresh差。code/workerの初回install費用は表に含めない。interfaceの値はguard・copy・polling待ち・ABI復元・RTLまでを含む。異なるSA-1内部counterをS-CPU master値と直接割算していない。

4件とも出力42B、入力/出力register、DP/DBR/P/E、stack増減、元capture/oracle/interface/workerの**実際の戻り先PC**、相対実行経路、論理dataアクセス順序、内部JSR stackの正規化列が一致。元oracleは全128KiB WRAMも一致した。未契約WRAM/I-RAM/BW-RAM変化なし。2種類の合成保存はload→entry→exit→final→save→fresh cartridge reloadで一致し、kernel/bridgeの保存領域アクセスは0。

### 受入を狭くする理由

`isolated_job.py` にゲーム名・ゲームのPC・palette住所は置かない。profileが定数を持つ。共通受入は以下を要求する。

- 固定word数の二つのwindowを巡るroot、単一内部JSR、前向き分岐だけの算術helper
- 元D0/DBR7E、worker D0/DBR0、native M16/X16端点、D保持、RTSの明示契約
- index=0、二つのpointerが監査済み範囲、比較値0–31、公開gate=0の事前guard
- CPU/workerのdirect-page byte対応を保存。翻訳済みpointerをhelperが数値として読む経路は禁止
- helperのM幅ごとに、合流点では全経路の初期化済み集合を交差。read-before-writeと未初期化outputのcopybackを拒否
- gate・captured code・CPU return stackへのcopybackを拒否。I-RAM stack/mailbox/codeをdata windowから分離

実行負例6件（index非zero、二つの不正pointer、比較値32/FFFF、既公開gate）は、input copy/dispatch前に拒否した。元A/X/Y/P/D/DBR/Eと戻り先、game RAM、合成saveを保持。前回のstatus相当の非zero初期値A5A5も有効呼出しで0に消す。

これは固定native ABIの隔離fixture用である。壊れたCPU実行modeから安全にrecoverするlive fallbackではない。元ROM hashとcapture code hashを両方要求し、live builderはこのprofileを拒否する。

### 元ゲームの公開境界

元520-frame実行では155 root jobs、31 framesに各5 jobs。watchした `$30C0–30DF` の更新は31 jobs、残り124 jobsの別palette範囲は未監視。gate17は全active観測中0、各rootのreturnは正常。観測した153NMIのうちjob内は0。

`$7E:718F` で81を公開し、NMIが選択palette32BをDMAし、`$7E:71E5` で0へ戻す。150回の公開→32B消費→clearが完了し、消費値は直前の更新と一致。151番目の公開は観測窓終端でpendingであり、完了数に入れない。3回のgate0 NMIはjob外で、このpaletteを転送しない。

observer on/offで最終WRAM・画素・合成saveと4 captureのbytes/traceが同一。合成save使用時は未観測runToSaveを避け、state serializationは行わない。

**ここにはlive SA-1 bridgeも意図的な長時間待ち/部分copybackもない。** 元処理の無割込み実行から、遅延したworkerのNMI安全性を証明しない。将来のlive対応には、元の5-job単位とpublishを保ち、NMI位相を跨ぐ待ち/回収・拒否fallback・mapper/saveも検証する必要がある。

## ロマサガ1: HDMA表の生成

`$03:87C6–8823`、94bytes/49 sites、root RTS `$03:8812`。自然caller `$03:804A` → return `$03:804D`。外側M8/X16/D1200/DBR0、内部helperはM16。749 instructions/5 helper呼出し/80 word stores。

- ROM table22Bを読み、5つの位置word `$7F:2B50–2B59` を更新
- `$7F:0308 + 4*i`、i=0..79へword出力。間の2Bは変更しない
- DP scratch15Bと、内部JSR stack2Bも書く。各sampleのdistinct writeは187B
- DPにROM/data pointerを**数値として生成**するので、単純なD/DBRの変更とcopybackではpointer値が壊れる

frames124/244/364/484の4sampleは22,474/21,774/21,774/21,774 master clocks。独立モデルで128KiB全WRAM（未変更byte・scatter holes・stack residue含む）とABIが一致。全236 jobsの160B scatter出力・5位置・native returnも一致した。

公開symbolの名称だけではOAMと見えるが、実物のMMIO設定とtraceは**HDMA channel1からBG2 scroll registerへの表**を示す。`$1205` は次に適用するHDMA maskであり、hardware `$420C` が停止している証明ではない。元caller後の待機・queue設定・NMI適用の流れを確認した。

監視範囲の151,050 HDMA readsはすべてjob外。更新160Bの消費値は完了済みjobと一致。最後のscatter writeから最初のHDMA readまで104,898–355,074 clocks（中央値108,952）。これはroot returnからの余裕でも、安全に挿入できるdelayの保証でもない。既存HDMAが走る位置関係を変える可能性がある。

必要adapterは、(1) bank7Fのscatter/odd-byte所有範囲、(2) D1200と生成pointerの論理値、(3) M8 root/M16 helperの別ABI、(4) HDMA consumerの有効期間/結果公開、(5) 8KiB保存をworkspaceにしない配置。現coreの制限を外して「適合済み」とせず、worker実装/費用は未測定として保存する。

## 魂斗羅と比較した選別条件

前段の魂斗羅paletteは動的ROM descriptor→ROM色→WRAMで、入力範囲をguardしROM bankを保持するadapterが有効だった。96/96/32Bのケースは転送込みで短くなり、2Bケースは元1,494→受渡し3,610 clocksで遅くなった。

FF6はROMからの直接抽出だけでは足りず、展開codeとRAM pointer/DBR/RTSが課題。32B出力でも算術量が多いため今回の4条件では費用を回収した。RS1は仕事量があるが、scatterと走査線consumerが支配する安全条件を持つ。**byte数やチップ名だけで採用せず、計算量・転送量・caller ABI・公開単位・save所有権を組にして判断する。**

6作の現在地は、Gradius実ゲームOAM、超魔界村実NMI/IRQ下の限定公開probe、悪魔城の自然leaf、魂斗羅の動的palette隔離比較、FF6の自然captured-job隔離比較、RS1の自然HDMA候補監査。各段階を「6本完成SA-1化」とまとめない。

## 回帰・失敗記録・限界

- unit tests156件。条件付き未初期化出力、pointer数値利用、DP mapping不一致、DBR不一致、D結果捏造、gate/stack重複、return誤り、同一値のJSR return bytes、公開/消費の負例を含む
- 旧6profileのcode/imageとGradius完成ROM/Chou publication probeをbyte同一で再生成。旧3作6自然入力をfresh oracle/workerで再生。元の古いcapture形式に実return PCが無いため、その項目は未観測と明記し、今回fresh3側では検査した
- 前段FF6/RS1の8synthetic leafも再生し、mapper/save/ABI結果を保持
- RS1最初の公開traceは隣接byte `$1206` のbusywaitまで監視し、2,000,000-event上限で終了。1-byte gateへ範囲を正して600 framesを再採取。失敗runを完成結果へ混ぜない
- static reviewerが見つけた受入穴は自己作成fixtureで負例化し、最終形で拒否を確認。任意のコードに対する形式証明ではない
- 全場面、実機、FF6/RS1のlive mapper/save移植、新機能の実装は対象外。合成VFS保存はユーザーsave互換やOSファイル永続化の証明ではない

## 再現・証拠・資料の扱い

[共通runtimeと再現CLI](../experiments/sa1-profile-runtime/README.md)、[今回の集計](../results/2026-10-11/sa1-natural-jobs/README.md)。ROM/RAM/state/画面/raw bus/実行バイナリは収録しない。

FF6の調査案内には [cutscene source](https://github.com/everything8215/ff6/blob/813013276c952fdd27edcf7b8b86f17291542cbf/src/cutscene/cutscene_main.asm)・[JP配置](https://github.com/everything8215/ff6/blob/813013276c952fdd27edcf7b8b86f17291542cbf/cfg/ff6-jp.cfg)、RS1には [固定symbol表](https://github.com/retroscribe/rsmod/blob/98e4bd006fd6936c7cff9d2a03314b1bd73785e3/cmd/rsunpack/specter/rs.spsym)を参照した。アドレス・用途・依存は提供された日本版と実traceで再検証した。名称の推定と実測を区別する。既存の人間作成SA-1移植codeの流用ではなく、これらの第三者projectを実行/転載していない。今回のemitter/checkerは独自実装、GPL-3.0-only。
