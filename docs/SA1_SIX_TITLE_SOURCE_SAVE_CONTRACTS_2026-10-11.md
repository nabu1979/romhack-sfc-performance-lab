# 6タイトル: source mapper・混合幅ABI・保存RAMの境界

2026-10-11。目的は、将来の改造設計で選べる処理退避手段と、その適用条件を把握すること。全改造へのSA-1必須適用、計算予算や追加機能数の保証は目標にしない。

## 結論

元ROMの読み方と、処理を実行するSA-1試験ROMの配置を分離した。同じworker・mailbox・転送・復帰coreを、FF6日本版とロマサガ1日本版Rev1にも再利用できた。ただし、ここで受け入れるのは厳しく限定した隔離leafである。両作のゲーム全体を起動・移植する入口は拒否したまま。

新しい成果は小kernelの一致だけではない。HiROMの3MiB実体とmirror、LoROMのSRAM alias、8KiB保存領域の所有権、保存経路そのものを検証した。意図的な同値書込み・違うページの書込み・未観測の間接経路・誤った保存属性も検出する。

- 新2作の各4条件、計8条件: 元S-CPUと実SA-1の結果・全レジスタ・実戻り先・順序付きバス列が一致
- mapper: 元ROMの全4,194,304物理offsetをcanonical PCへ往復。固定bsnes上で3,278件の読取assertionとalias書込みを実行
- 8KiB合成保存データ2種: 読込→実行→保存→cartridge unload/loadの再読込が一致。ユーザーのセーブは使っていない
- 保存に関する6種類の故障注入を検出。書込み後の破損値が保存・再読込へ実際に伝わることも確認
- 108 unit tests。既存3作の実ゲーム由来6入力も新core/frontendで再照合
- 既存6 profilesのworker/interface bytes、Gradius完成ROM、超魔界村の公開契約試験ROMを全byte相当のSHAで旧版と比較し一致

[集計と識別情報](../results/2026-10-11/sa1-six-title-contracts/README.md)、[再現コード](../experiments/sa1-profile-runtime/README.md)。

## 6作の適用範囲

| 原本 | mapper・保存 | 共有部で確認できたこと | title adapter / 未確認 |
|---|---|---|---|
| Gradius III JP | LoROM $20、SRAMなし、512KiB | 共通coreから完成v0.1を同一byte再生成。実ゲームOAM hookの既存実測あり | OAM入口/配置/実ゲーム統合は専用。全game logicではない |
| 超魔界村 JP | LoROM $20、SRAMなし、1MiB | initの隔離入力。前段で第1面の元NMI/IRQ下の無効化・42byte回収・元公開順序を実測 | 共有coreと別に専用reset/call adapter。cullingのD由来pointer正規化や全OAM移植は未実装 |
| 悪魔城ドラキュラ JP | LoROM $20、SRAMなし、1MiB | 閉じたstate leafを元ゲーム由来2入力で照合 | OAMはROM/RAM混在DBR・動的pointerの監査が必要。live hookなし |
| 魂斗羅スピリッツ JP | LoROM $20、SRAMなし、1MiB | state leaf、前段の動的ROM descriptor→paletteの4入力と17 runtime拒否 | 動的paletteは隔離実証。ゲーム中の公開/統合は未検証 |
| FF6 JP | HiROM/FastROM $31、battery 8KiB、物理3MiB | source mapper、29byte leafのM8/X16・隠れB、I-RAM2byte入力/16byte出力、保存排除 | 原本の低bank ROM alias・reset/vector・保存窓/page/ファイル形式のlive adapterなし |
| ロマサガ1 JP Rev1 | LoROM/SlowROM $20、battery 8KiB、1MiB | source mapper、10byte leafのM8/X16・隠れB変化・stack、保存排除 | bank70のsave/load/MVN/checksumを含むlive adapterなし |

悪魔城と魂斗羅の最初のstate leafは同一コードなので、それだけを独立した2種類のアルゴリズムと数えない。今回のFF6/RS1も速度改善候補ではなく、異なる入力mapper/保存/ABIの検証用である。

## Source と実行imageを分離

`source_mapping.py` は正規化SHA、物理長、header位置、mapmode、type、revision、SRAM量、kernel SHA/範囲とcanonical PCを照合する。FF6の512byte copier headerは入力正規化時だけ除去し、原本は別に保持。3MiBをheaderのsize codeから4MiBに水増ししない。

`extract-kernel-only` は元ROM全体をLoROM扱いしてコピーしない。別の自作1MiB LoROM/SA-1 bootへ、監査済み29/10bytesだけをI-RAM imageとして抽出する。ROM-data参照、動的転送、公開protocol、BW-RAM転送、DMA、operand relocation、live builder使用を拒否する。FF6の元S-CPU oracleは本来のHiROM配置、RS1は本来のLoROM/SRAM配置で実行する。

抽出leafは閉じた直線命令集合に限定。M/Xを追跡し、DPの各実効byteがsource WRAMとworker I-RAMの宣言した入力/出力へ一対一で対応すること、read-before-write、stackのunderflow/上限32bytes/RTL前balanceを検査する。DP=$6000/$2200へ変えるだけで保存領域/MMIOへ向かうprofileは拒否する。unsupportedを推測して通さない。

これは汎用compilerではなく、対応条件が明確な小さな共通runtimeである。既存特殊chip、未対応mapper、ROM/RAM混在の動的参照は依然個別監査を要する。

## 新leafのABI

FF6: 原本D4:CA00–CA1C、JP caller C3:7087。E0/M8/X16/D0。DP0000のwordを4回書き、0069–0078を初期化する。A下位FF、隠れB保持、Yは入力word、N1/Z0、X/D/DBR保持。公開解析のClearCharPropという名前を参照したが、日本版実体・caller・SHAで照合し、他版の位置を流用していない。元商用コードbytesは公開しない。

RS1: 原本00:8312–831B。E0/M8/X16、既知caller D1200/DBR0。Xを2倍、A下位保持、隠れBは2倍したXの上位へ変化する。Cは元Xのbit15、N/Zは復元したA下位。PHA/PLAの1byte scratchがあり、D/Y/DBRは保持する。

0/7FFF/8000/FFFFのX、非zero/境界のAとFF6入力word、C/V/D/Iの違いを含む各4合成条件。元S-CPU結果を独立した算術/出力モデルでも確認。自然なゲーム中の到達を採取した結果ではない。S-CPU oracleはbootを飛ばした制御状態で、ゲームのMEMSEL/FastROM設定を再現した性能試験ではない。

受渡し費用を含む制御条件のS-CPU master clocksはFF6 452→2,016、RS1 180→1,008。どちらも小さ過ぎて遅くなる。SA-1 kernel内部counterとは単位・範囲を混ぜず、ゲーム全体の速度効果に換算しない。

## Mapper と保存領域の実測

固定bsnes commit `78474e5d39f58872dc21aca18cf9eb583b147fe7` の [board定義](https://github.com/bsnes-emu/bsnes/blob/78474e5d39f58872dc21aca18cf9eb583b147fe7/bsnes/target-bsnes/resource/system/boards.bml)、[mirror/reduce](https://github.com/bsnes-emu/bsnes/blob/78474e5d39f58872dc21aca18cf9eb583b147fe7/bsnes/sfc/memory/memory-inline.hpp)、[SA-1 BW-RAM](https://github.com/bsnes-emu/bsnes/blob/78474e5d39f58872dc21aca18cf9eb583b147fe7/bsnes/sfc/coprocessor/sa1/bwram.cpp) に合わせた明示BMLを使った。ヘッダ自動判別器の試験ではない。

- FF6 original HiROMは00:FF00→file00FF00、SA-1の同じ低bank窓はfile007F00。reset/vector・低bank参照のadapterが別途必要
- 3MiBのF0:0000はfile200000へmirrorする。`address % size`や4MiBのFF paddingでは異なる
- RS1のLOROM-RAM#Aは70–7D/F0–FFの上半分にもSRAM aliasがある。70:8000とF0:8000は保存byte0へ到達する
- SA-1 S-CPUの70:0000はその保存窓ではない。旧bank70アクセスをそのまま残せない
- 8KiB BW-RAMでは40:0000/40:2000/41:0000も、SBM page0/page1の30:6000も同じ保存byte0へ戻る。上位論理pageをscratchとして確保したつもりでも壊れる

mapper probeには銀行/位置依存の自作ROMパターンを使い、両端・境界・alias・write/restoreを固定coreで読んだ。直接bus probeのアクセスは命令observerを通らないため、その保存access counterが0であることを証拠には使わない。

## 合成保存の契約と負の対照

新しい`SyntheticSave`はrun内の8192byte VFS objectだけを生成する。入力save path、自動.srm探索、ユーザーsaveの読書きはない。2種類のaddress依存パターンとその反転を使う。

原本oracleの8KiB SRAMと、別SA-1 fixtureの8KiB非volatile BW-RAMを実際にload/saveする。後者はtype$35/SRAMcode3とBMLのnonvolatile・物理量を両方検査し、kernel workspaceはI-RAMだけに置く。headerだけbatteryへ変えても、BMLや保存形式は保証されない。[固定coreのload/save](https://github.com/bsnes-emu/bsnes/blob/78474e5d39f58872dc21aca18cf9eb583b147fe7/bsnes/sfc/cartridge/save.cpp) に従い、明示saveと2回のunloadで8192bytes×3を書き、初回loadと再loadで8192bytes×2読むことを数えた。任意openは拒否し、既知のoptional MSU1 probeも明示拒否して記録する。

loaded/entry/exit/final/exported/reloadedの全byteを比較。bootから処理終了までS-CPU/SA-1/DMA側の保存accessを数え、同値書込みも拒否する。SA-1の50–5F/bitmap窓を含める。DMA/character-conversionのcontrol/triggerとVBR readは内側の全byteを観測できるとは主張せず、このprofileでは経路自体を保守的に拒否する。synthetic試験では不要なstate serializeを行わず、observer停止後の再同期実行を作らない。

| 故障注入 | 検出したこと |
|---|---|
| SA-1実命令で50:2000をread→同値write | 保存bytesは全段階一致しても1 read/1 writeで拒否 |
| 40:2000へ別値write | byte0だけ5A→3Cへ破損。final/exported/reloadedも同じ破損値となり拒否 |
| VBR230C read | 間接経路の使用自体を拒否。内部BW読取を観測したとの主張ではない |
| DMA trigger2237 write | DMA許可前でも、この経路を使うfixtureとして拒否 |
| Saveがvolatile | load/save呼出し不在とcanary不一致で拒否 |
| Saveを128KiBへ拡大 | 実allocationとbyte数/overflowが8KiB契約に違反して拒否 |

保存破損のcontrolは元ROMや完成Gradius ROMへ適用していない。自作試験生成後のprivate fixtureにだけ注入した。今回の永続化実証はin-memory VFSとfresh cartridge reloadまでで、OSファイル・実機battery・ゲームのsave/load menu・元8KiB saveからの移行を証明しない。

## 既存成果との連続性・残る条件

保存前の6正規化ROMのSHA/length/checksumは一致。FF6/RS1のZIP・original・normalizedも保存時manifestと再照合した。完成Gradius v0.1は引き続きSHA `d3be649c1e26c62cab0f3091dfa80cb7107169646526df3c3bbfd55183b9e124`。

前段の動的palette/実NMI・IRQ公開検証は [e66dab5固定記録](https://github.com/nabu1979/romhack-sfc-performance-lab/blob/e66dab5a4fbe08ed43eaf2f2270a6f7cdba03dd7/docs/SA1_DYNAMIC_AND_PUBLICATION_CONTRACTS_2026-10-11.md) を参照。今回、その長いgameplay runを再実行したとは扱わない。既存code/imageのbyte保存と3作6入力の新frontend再生で回帰を確認した。

次に進むなら、十分な仕事量の候補に対し、動的ROM/RAMの範囲証明、interrupt所有権、実game caller、結果公開、mapper/save adapterを一つずつ追加する。FF6/RS1は小leafを完成ゲームROMへ仕立てず、保存を守れるlive adapterと自然な入力の採取を先に行う。現在は「選べる手段と、安全に選ばない条件」が増えた段階である。
