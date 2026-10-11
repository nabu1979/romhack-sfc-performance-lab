# Profile-driven SA-1 runtime

[現在地](../../docs/CURRENT_STATUS.md) / [6タイトル表](../../docs/SA1_APPLICABILITY_MATRIX.md) / [全体の検査案内](../../docs/USAGE.md)。将来の改造で選べる処理退避手段の研究実装。任意ROMの自動SA-1変換器ではない。

## 作業directoryと入力

以下のコマンドは、repo rootから次を実行したdirectoryを基準にする。

```sh
cd experiments/sa1-profile-runtime
```

正規化ROMはprivate directoryへ置き、profileのSHAと照合する。ROM、IPL、RAM dump、state、画面、binaryをrepoへ入れない。ユーザーsaveは入力しない。新しい再現output directoryを使い、元ファイルを保持する。

## 共通部と個別契約

| 場所 | 責任 |
| --- | --- |
| `tools/core.py` | 制限付きadmission、CFG、emitter、transfer、mailbox |
| `tools/source_mapping.py` | 元source識別/canonical mapping、DP/stack所有権、save alias・battery/BML拒否 |
| `tools/dynamic_contract.py` | immutable ROM descriptor→count→線形出力のguard |
| `tools/isolated_job.py` / `tools/scatter_contract.py` | 監査済み二window/前向きhelper形状、有限banded scatter形状 |
| `tools/publication_contract.py` | S-CPU先行無効化、flagを除外する回収、元continuationへの復帰 |
| `profiles/*.json` | hash/revision、境界、ABI、relocation、所有範囲、配置、到達recipe |
| `source/profile-harness.cpp` | 固定bsnes frontend、CPU/SA-1・DMA/HDMA・WRAM-port内部・公開/return観測。明示flag時のみ能動phase試験 |
| `source/synthetic-save.hpp` | run-local合成8KiB VFS。原game save adapterではない |
| `tools/verify_cases.py` / `tools/check_bus_contract.py` | 全snapshot extent、出力/ABI/実return、順序付き実効アクセス/命令値の比較 |
| `tools/check_*publication*.py` 等 | title固有caller/consumer、途中job、負対照。title定数は共通emitterへ混ぜない |

### 10 profilesと受入の層

| Profile | 受入範囲 |
| --- | --- |
| [gradius3-jp-oam-v01](profiles/gradius3-jp-oam-v01.json) | `build_profile.py` が受入済みのlive OAM版 |
| [chou oam-init](profiles/chou-makaimura-jp-oam-init.json) / [publication](profiles/chou-makaimura-jp-oam-init-publication.json) | 隔離初期化job / 専用 `build_publication_probe.py` の限定公開試験 |
| [akumajou state-leaf](profiles/akumajou-dracula-jp-state-leaf.json) / [contra state-leaf](profiles/contra-spirits-jp-state-leaf.json) | 同一leafの別タイトル入力。同一コードを構造の異なる2例とは数えない |
| [contra palette-tail](profiles/contra-spirits-jp-palette-tail.json) | ROM descriptor/countと動的出力の隔離比較 |
| [ff6 clear-char-prop](profiles/ff6-jp-clear-char-prop.json) / [rs1 double-x](profiles/rs1-jp-rev1-double-x.json) | source mapper/save契約用の小leaf |
| [ff6 captured palette](profiles/ff6-jp-title-palette-captured.json) | 自然入力の隔離job。5組のpointerは監査済み範囲へ限定specialize |
| [rs1 opening-scatter](profiles/rs1-jp-rev1-opening-scatter.json) | 自然scatter、異幅helper、logical pointerの隔離比較 |

`build_fixture.py` の生成物は比較用カート。`build_profile.py` のlive受入はGradiusだけ。source保持/live経路のLoROM/type00制約と、FF6 HiROM/type02・RS1 LoROM/type02から別fixtureへ抽出する経路を分ける。extract-kernel-onlyの小leaf制約と、その後のcaptured/scatter adapterを混同しない。保存RAMを使う原ゲームのlive buildは引き続き拒否する。

## 再現を選ぶ

最新の自然jobは[FF6 5組/元NMI](../../docs/SA1_FF6_PUBLICATION_CONTRACT_2026-10-11.md)と[RS1 scatter](../../docs/SA1_SCATTER_JOB_ADAPTER_2026-10-11.md)。下の各CLIは段階ごとに目的が異なる。過去の小leaf試験は現行完成移植数を表さない。

## 観測器の構築

公式bsnes固定commit `78474e5d39f58872dc21aca18cf9eb583b147fe7` と、以前に承認・構築したpassive instruction版を使用する。旧buildの詳細は [Gradius build](../gradius3-sa1-rom/README.md) と [f974時点のprovenance](https://github.com/nabu1979/romhack-sfc-performance-lab/blob/f97443000fbae9949858b057da35d5dd81153543/results/2026-10-11/sa1-generalization/source-provenance.json)。

既存のsourceを新しいprivate directoryへコピーし、差分だけを適用する。baseと適用後の8ファイルをSHAで照合する。source/tool/ROMの自動downloadやinstallは行わない。

```sh
export SFC_BSNES_WORK=/private/pinned-bsnes-build
export SFC_DYNAMIC_WORK=/private/sa1-observer-build
export SFC_OBSERVER_SOURCE=$SFC_DYNAMIC_WORK/private/observer-upstream
mkdir -p "$SFC_DYNAMIC_WORK/private" "$SFC_DYNAMIC_WORK/resources"
python3 tools/prepare_observer.py /private/approved-passive-source "$SFC_OBSERVER_SOURCE"
python3 tools/build_observer.py build-1
export SFC_PROBE=$SFC_DYNAMIC_WORK/private/bus-probe
```

`SFC_BSNES_WORK/build/0.o..32.o`のうちCPU(22)・coprocessor(28)を現在のpassive sourceから再構築し、frontendをリンクする。object33は旧fixture mainなので使わない。

全compiler/emulator実行は`run_bounded.py`で1 core / nice+10 / 90秒 / 2GiB。既存resource記録の上書きを拒否する。大きいcaptureを同時実行するとwall上限へ近づくため、再現CLIは順番に実行する。

## ROM不要の検査

```sh
python3 -m unittest discover -s tools -p 'test_*.py'
```

現行は194件。source/save、captured/scatter job、正確なreturn、内部JSR byte正規化、公開checker等を検査する。合成ログの負例はemulatorでの実現を主張しない。

## 動的処理の再現

出力先は存在しない新しいprivate directoryを指定する。

```sh
python3 tools/reproduce_dynamic.py \
  --rom-dir /private/normalized-roms --ipl /private/ipl.rom \
  --probe "$SFC_PROBE" --out /private/dynamic-run-new
```

入力なしの2400 framesから4種類のdescriptorを採取し、元S-CPU oracleとSA-1を同一入力で比較。17種類の意図的な不正条件で、guardの拒否と副作用不在を確認する。生成されたROMは処理単位のfixtureで、paletteをlive移植したゲームROMではない。

## 割込み公開契約の再現

```sh
python3 tools/reproduce_publication.py \
  --rom-dir /private/normalized-roms --ipl /private/ipl.rom \
  --probe "$SFC_PROBE" --out /private/publication-run-new
```

1. 超魔界村の原本から私的な試験ROMを作る
2. 900 frames×3を元controller入力とstate継続で実行し、第1面へ進める
3. 同じstateから600 framesをobserver on/offで実行し、WRAM・画面・stateを完全比較
4. 全戻りについて元stack上のreturn addressと実PC、entry条件・exit ABIを照合
5. 部分回収でのpreemption、先行無効化を削除した負の対照を別ROMで試す

フレーム境界で保存したstateを次へ渡す。ゲームRAMを任意状態へ書換えて到達したことにはしない。SA-1/回収のdelayは試験用として明記し、性能測定や完成ROMへ流用しない。

WRAM-portの観測器自体の対照は、上記private workspaceを指定して実行できる。

```sh
export SFC_DYNAMIC_WORK=/private/publication-run-new
export SFC_ROM_DIR=/private/normalized-roms
export SFC_IPL=/private/ipl.rom
python3 tools/probe_wram_port.py
```

これは生成fixtureへ意図的な`$2180`readを加え、内側のWRAMアドレスが記録されるかを調べる。生のログはprivateに保持する。

## 過去結果の再現と限界

旧 `tools/reproduce.py` は全profileに旧schemaのcapture recipeを要求するため、現行10 profilesの一括入口として実行しない。f974時点の4タイトル一括CLI・37テスト・source hash一覧は、そのcommitへ固定して読む。現在のcore更新後に、過去のartifact manifestを現在のファイルhashとして解釈しない。Gradius v0.1のbyte同一性は当該研究段階で再確認済み。今回の案内整理で新たにROMを再生成した意味ではない。

source hashや静的CFGの受入だけで、任意のdata依存、interrupt ownership、SRAM互換や全場面の正しさは証明できない。title profile監査と実CPU比較が必要。S-CPU hardware interrupt entryのstack pushはvector到達前なので、stackと回収範囲の明示的な非重複も契約に含める。

GPL-3.0-only。自己作成のemitter/検証コード。既存の人間作成SA-1 game port sourceは含めない。

## FF6 / ロマサガ1のsource・保存契約を再現

```sh
python3 tools/reproduce_six_title.py   --ff6 /private/ff6-normalized.sfc --rs1 /private/rs1-rev1.sfc   --ipl /private/ipl.rom --probe "$SFC_PROBE"   --out /private/six-title-run-new
```

既存8条件、mapper境界、6故障注入を順に再現。新output directory必須。source filesのSHAを前後照合する。fresh cartridge reloadは同一process内の新loadで、OS保存や実機batteryの検査ではない。original/source-oracleと別SA-1 fixtureを混同しない。

旧profile生成物の比較は `python3 tools/check_historical_regression.py --baseline-root /private/e66-checkout/experiments/sa1-profile-runtime --rom-dir /private/normalized-roms --gradius-artifact /private/fixed-gradius-v01.sfc --out /private/regression.json`。旧3作の自然入力がある場合は `python3 tools/replay_historical_cases.py --baseline-work /private/four-title-work --ipl /private/ipl.rom --probe "$SFC_PROBE" --out /private/replay-new`。

過去のartifact manifestは、4タイトル段階をf9744300、動的/割込み段階をe66dab5の固定treeで確認する。現在の可変coreを過去hashへ照合しない。

## 自然なFF6 / ロマサガ1のjobを再現

[今回の結果・限界](../../docs/SA1_NATURAL_JOB_ADAPTERS_2026-10-11.md)。`isolated_job.py` は固定幅二window＋前向き算術helperの狭い契約。展開WRAM code、RTS/JSR、DBR/pointerをprofileで明示し、live builderは拒否する。この再現CLIでのRS1は元CPU監査まで。現行のSA-1比較は後述の `reproduce_scatter_jobs.py` を使う。

```sh
python3 tools/reproduce_natural_jobs.py   --ff6 /private/ff6-normalized.sfc --rs1 /private/rs1-rev1.sfc   --ipl /private/ipl.rom --probe "$SFC_PROBE"   --out /private/natural-jobs-new
```

新directoryを使う。順にFF6の原本520framesをobserver on/off、4自然入力の元mapper oracle/独立SA-1、6拒否入力、RS1原本600framesとモデル/consumer照合を実行。原本hashを前後検査し、合成save以外を入力しない。coreの一度だけのinstall時間は各job費用に含めない。原本が自然に行うsave初期化と、隔離workerによるsave無アクセス試験は別。

`check_ff6_natural_publication.py` と `check_rs1_natural_job.py` は実busログのread-only checker。両方title-specificで、ゲーム定数はここまたはprofileに置く。`verify_cases.py` はRTS/RTLの実return PCをstackから照合し、対応外のstack wrapping/low-RAM外を拒否。`check_bus_contract.py` は単一内部JSRのreturn-byte位置と、明示pointer変換だけを正規化する。

古い自然captureにはreturn_pc記録がない。`replay_historical_cases.py` はその旧項目だけを未観測と明記し、新oracle/interface/workerの実PC検査は必須のまま維持する。旧資料の欠測を成功値で埋めない。

source/save段階のartifact manifestは[a212263の固定tree](https://github.com/nabu1979/romhack-sfc-performance-lab/tree/a212263127bf8dcf172d26ef06c0ee3cd5640683)に対する履歴。今回の可変core/READMEのhashとは分ける。

## RS1の自然scatter workerを再現

[今回の適用契約と実測](../../docs/SA1_SCATTER_JOB_ADAPTER_2026-10-11.md)。`scatter_contract.py` は固定ROM tableを使う有限banded-fill形だけを認める。元Dとworker D、helper幅、scatter holes、3-byte logical pointerを明示し、live組込みを拒否する。段階当時は190 tests、現行suiteは194件。

```sh
python3 tools/reproduce_scatter_jobs.py   --rs1 /private/rs1-rev1.sfc --ipl /private/ipl.rom   --probe "$SFC_PROBE" --out /private/scatter-jobs-new
```

原本600framesの追加transfer trace on/off、4自然入力のoracle/worker、2合成境界、4実行時故障、6証拠改変、immutable input検査を新private directoryで実行する。`check_rs1_transfer_trace.py` は対象外hardware busのcensus。追加traceは環境変数`SFC_TRANSFER_JOB_TRACE`が存在すると有効（`0`という文字列でも有効）なので、off runでは変数を除外する。

`fixture_allocation` は物理BW-RAMとbattery属性を明示する。FF6/RS1隔離profilesは8 KiB、旧profileのdefault128 KiB非batteryは不変。`verify_cases.py` は全input/output snapshotの正確なextentを必須とする。`check_bus_contract.py` に監査済みcode imageを渡した場合は実instruction read値とopcode列を照合し、渡さない旧callerは`instruction_fetch_values_verified=false`と明記する。

fixtureは原本そのもののSA-1 mapper化ではない。RS1のsave bank70、FF6のHiROM reset/low-bank alias、原ゲームHDMA/NMIへのlive adapterは別途必要。

## FF6全paletteと元NMIへの公開を再現

[5pointer pairと有限位相試験](../../docs/SA1_FF6_PUBLICATION_CONTRACT_2026-10-11.md)。共通core/workerは前段と不変。同じ正確な二window profileを5自然pointer pairへ限定する。

```sh
python3 tools/reproduce_ff6_publication.py   --ff6 /private/ff6-normalized.sfc --ipl /private/ipl.rom   --probe "$SFC_PROBE" --out /private/ff6-publication-new
```

新probeは明示した`SFC_PHASE_CHALLENGE`時だけ能動的な遅延を入れる。無指定は従来passive動作のまま。scriptは介入なしcontrol、gate0を保つ30,000 NOP、故意の早期gate81、372frame途中打切り（期待exit48）を分ける。自然な初回起動から始め、元ROMやsaveをpatchしない。検査用WRAMの1命令byteは各after callbackで復元し、完了/未復元/割込み復帰を明示検査する。保存されるraw介入traceを消したり自然runとして読み替えたりしない。

続いて5pair×2の同じ自然入力を元CPUとSA1workerへ渡し、全出力/ABI/bus/saveを比較する。`check_ff6_all_palette_publication.py` は自然155jobs/150×512B公開、`check_ff6_phase_challenge.py` は84項目のnativeNMI/RTI/部分palette/consumer検査、`check_ff6_phase_artifact_faults.py` は証拠改変4件の拒否を検査する。active試験と隔離SA1比較の両方が通っても、FF6live SA1版という意味ではない。

frame-readyはOAM等を含むcallerの共有公開単位。1jobが勝手にpublishしない。IRQ/NMI禁止で競合を隠さず、元continuationへ戻す条件を先に監査する。形状・mapper・consumerが違うタイトルには個別adapterが要る。

## HiROMのROM不要な記号検査

```sh
python3 tools/check_hirom_layout.py
```

[配置の成立条件](../../docs/SA1_HIROM_LAYOUT_FEASIBILITY_2026-10-11.md)と[保存結果](../../results/2026-10-11/sa1-hirom-layout/README.md)。原ROMを読まず、MMC設定後の主要ROM viewを比較する。ROM生成・起動・save互換は検証しない。
