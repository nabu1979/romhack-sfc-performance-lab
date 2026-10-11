# Profile-driven SA-1 runtime prototype

[動的参照・割込み公開の前段結果](../../docs/SA1_DYNAMIC_AND_PUBLICATION_CONTRACTS_2026-10-11.md) と [前段の4タイトル検証](../../docs/SA1_FOUR_TITLE_GENERALIZATION_2026-10-11.md)。

将来の改造設計で選べる「処理をSA-1へ逃がす手段」と、その適用条件を把握する基礎研究。全改造への必須適用や速度・機能数の保証を目標にしない。

[最新: 6タイトルのsource/save契約](../../docs/SA1_SIX_TITLE_SOURCE_SAVE_CONTRACTS_2026-10-11.md)。

## 構成

- `tools/source_mapping.py`: 元source識別/canonical mapping、隔離leaf DP/stack所有権、保存alias・battery/BML拒否
- `source/synthetic-save.hpp`: run内生成の8KiB VFS。ユーザーsave入力なし
- `tools/core.py`: ゲーム定数を持たない制限付き admission / CFG / emitter / transfer / mailbox
- `tools/dynamic_contract.py`: immutable ROM descriptor→ROM count→線形出力のguard
- `tools/publication_contract.py`: S-CPUのword無効化、フラグを除外した回収、元continuationへの復帰
- `profiles/*.json`: ROM/revision、境界、ABI、relocation、所有者、配置、到達レシピ
- `tools/build_profile.py`: 受入済みGradius v0.1だけのlive builder
- `tools/build_fixture.py`: 隔離kernel比較。完成ゲームROMではない
- `tools/build_publication_probe.py`: 超魔界村専用reset/call adapter付きの私的試験。通常live builderとは別の入口
- `source/profile-harness.cpp`: 固定bsnes frontend。CPU/SA-1命令・memory、S-CPU DMA/HDMA、WRAM-portの内側のアドレス、公開/戻り境界を観測
- `tools/verify_cases.py`: 同一入力のRAM/CPU状態/経路比較
- `tools/check_bus_contract.py`: kernelの順序付き実効read/writeとwrite-before-read検査
- `tools/check_publication.py`: 完了/途中ジョブ、無効化、回収hash、割込みアクセス、元公開点の検査
- `tools/check_chou_boundaries.py`: 監査済みのタイトルABI、native入口条件、実return PCの照合

## 私的入力

正規化ROMはprivate directoryへ置き、profileのSHAと照合する。ROM、SPC IPL、RAM dump、state、画面、binaryを公開repoへ入れない。ユーザーのsaveファイルは入力にしない。

通常のsource保持/live系は従来どおりLoROM/type00に限定。新しいextract-kernel-onlyは監査済みFF6 HiROM/type02とRS1 LoROM/type02を元のmapperで読み、別の自作SA-1 fixtureへ小leafだけ抽出する。ROM-data、BW-RAM workspace、DMA、live hookは拒否する。保存canary試験は専用type35/8KiB BMLを使い、ゲームsave adapterとは分ける。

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

156件。source/saveまでの108件に、captured-jobの受入、正確なreturn、内部JSR byte正規化、公開checkerの自己作成負例を追加。合成ログの負例はemulatorでの実現を主張しない。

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

f974時点の4タイトル一括CLI・37テスト・source hash一覧は、そのcommitへ固定して読む。現在のcore更新後に、過去のartifact manifestを現在のファイルhashとして解釈しない。Gradius v0.1のbyte同一性は今回も再確認した。

source hashや静的CFGの受入だけで、任意のdata依存、interrupt ownership、SRAM互換や全場面の正しさは証明できない。title profile監査と実CPU比較が必要。S-CPU hardware interrupt entryのstack pushはvector到達前なので、stackと回収範囲の明示的な非重複も契約に含める。

GPL-3.0-only。自己作成のemitter/検証コード。既存の人間作成SA-1 game port sourceは含めない。

## FF6 / ロマサガ1のsource・保存契約を再現

```sh
python3 tools/reproduce_six_title.py   --ff6 /private/ff6-normalized.sfc --rs1 /private/rs1-rev1.sfc   --ipl /private/ipl.rom --probe "$SFC_PROBE"   --out /private/six-title-run-new
```

既存8条件、mapper境界、6故障注入を順に再現。新output directory必須。source filesのSHAを前後照合する。fresh cartridge reloadは同一process内の新loadで、OS保存や実機batteryの検査ではない。original/source-oracleと別SA-1 fixtureを混同しない。

旧profile生成物の比較は `check_historical_regression.py --baseline-root /private/e66-checkout/experiments/sa1-profile-runtime --rom-dir /private/normalized-roms --gradius-artifact /private/fixed-gradius-v01.sfc --out /private/regression.json`。旧3作の自然入力がある場合は `replay_historical_cases.py --baseline-work /private/four-title-work --ipl /private/ipl.rom --probe "$SFC_PROBE" --out /private/replay-new`。

過去のartifact manifestは、4タイトル段階をf9744300、動的/割込み段階をe66dab5の固定treeで確認する。現在の可変coreを過去hashへ照合しない。

## 自然なFF6 / ロマサガ1のjobを再現

[今回の結果・限界](../../docs/SA1_NATURAL_JOB_ADAPTERS_2026-10-11.md)。`isolated_job.py` は固定幅二window＋前向き算術helperの狭い契約。展開WRAM code、RTS/JSR、DBR/pointerをprofileで明示し、live builderは拒否する。RS1 HDMA jobは監査までで、このworkerへ未対応。

```sh
python3 tools/reproduce_natural_jobs.py   --ff6 /private/ff6-normalized.sfc --rs1 /private/rs1-rev1.sfc   --ipl /private/ipl.rom --probe "$SFC_PROBE"   --out /private/natural-jobs-new
```

新directoryを使う。順にFF6の原本520framesをobserver on/off、4自然入力の元mapper oracle/独立SA-1、6拒否入力、RS1原本600framesとモデル/consumer照合を実行。原本hashを前後検査し、合成save以外を入力しない。coreの一度だけのinstall時間は各job費用に含めない。原本が自然に行うsave初期化と、隔離workerによるsave無アクセス試験は別。

`check_ff6_natural_publication.py` と `check_rs1_natural_job.py` は実busログのread-only checker。両方title-specificで、ゲーム定数はここまたはprofileに置く。`verify_cases.py` はRTS/RTLの実return PCをstackから照合し、対応外のstack wrapping/low-RAM外を拒否。`check_bus_contract.py` は単一内部JSRのreturn-byte位置と、明示pointer変換だけを正規化する。

古い自然captureにはreturn_pc記録がない。`replay_historical_cases.py` はその旧項目だけを未観測と明記し、新oracle/interface/workerの実PC検査は必須のまま維持する。旧資料の欠測を成功値で埋めない。

source/save段階のartifact manifestは[a212263の固定tree](https://github.com/nabu1979/romhack-sfc-performance-lab/tree/a212263127bf8dcf172d26ef06c0ee3cd5640683)に対する履歴。今回の可変core/READMEのhashとは分ける。

## RS1の自然scatter workerを再現

[今回の適用契約と実測](../../docs/SA1_SCATTER_JOB_ADAPTER_2026-10-11.md)。`scatter_contract.py` は固定ROM tableを使う有限banded-fill形だけを認める。元Dとworker D、helper幅、scatter holes、3-byte logical pointerを明示し、live組込みを拒否する。190 unit tests。

```sh
python3 tools/reproduce_scatter_jobs.py   --rs1 /private/rs1-rev1.sfc --ipl /private/ipl.rom   --probe "$SFC_PROBE" --out /private/scatter-jobs-new
```

原本600framesの追加transfer trace on/off、4自然入力のoracle/worker、2合成境界、4実行時故障、6証拠改変、immutable input検査を新private directoryで実行する。`check_rs1_transfer_trace.py` は対象外hardware busのcensus。追加traceは環境変数`SFC_TRANSFER_JOB_TRACE`が存在すると有効（`0`という文字列でも有効）なので、off runでは変数を除外する。

`fixture_allocation` は物理BW-RAMとbattery属性を明示する。FF6/RS1隔離profilesは8 KiB、旧profileのdefault128 KiB非batteryは不変。`verify_cases.py` は全input/output snapshotの正確なextentを必須とする。`check_bus_contract.py` に監査済みcode imageを渡した場合は実instruction read値とopcode列を照合し、渡さない旧callerは`instruction_fetch_values_verified=false`と明記する。

fixtureは原本そのもののSA-1 mapper化ではない。RS1のsave bank70、FF6のHiROM reset/low-bank alias、原ゲームHDMA/NMIへのlive adapterは別途必要。

## FF6全paletteと元NMIへの公開を再現

[5pointer pairと有限位相試験](../../docs/SA1_FF6_PUBLICATION_CONTRACT_2026-10-11.md)。共通core/workerは前段と不変。同じ正確な二window profileを5自然pointer pairへ限定する。194 unit tests。

```sh
python3 tools/reproduce_ff6_publication.py   --ff6 /private/ff6-normalized.sfc --ipl /private/ipl.rom   --probe "$SFC_PROBE" --out /private/ff6-publication-new
```

新probeは明示した`SFC_PHASE_CHALLENGE`時だけ能動的な遅延を入れる。無指定は従来passive動作のまま。scriptは介入なしcontrol、gate0を保つ30,000 NOP、故意の早期gate81、372frame途中打切り（期待exit48）を分ける。自然な初回起動から始め、元ROMやsaveをpatchしない。検査用WRAMの1命令byteは各after callbackで復元し、完了/未復元/割込み復帰を明示検査する。保存されるraw介入traceを消したり自然runとして読み替えたりしない。

続いて5pair×2の同じ自然入力を元CPUとSA1workerへ渡し、全出力/ABI/bus/saveを比較する。`check_ff6_all_palette_publication.py` は自然155jobs/150×512B公開、`check_ff6_phase_challenge.py` は84項目のnativeNMI/RTI/部分palette/consumer検査、`check_ff6_phase_artifact_faults.py` は証拠改変4件の拒否を検査する。active試験と隔離SA1比較の両方が通っても、FF6live SA1版という意味ではない。

frame-readyはOAM等を含むcallerの共有公開単位。1jobが勝手にpublishしない。IRQ/NMI禁止で競合を隠さず、元continuationへ戻す条件を先に監査する。形状・mapper・consumerが違うタイトルには個別adapterが要る。
