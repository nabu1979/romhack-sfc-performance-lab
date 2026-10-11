# Profile-driven SA-1 runtime prototype

[4タイトルの結果・適合限界](../../docs/SA1_FOUR_TITLE_GENERALIZATION_2026-10-11.md) を先に読む。

- `tools/core.py`: ゲーム定数を持たない制限付き emitter / admission / CFG / transfer / mailbox。
- `profiles/*.json`: ROM識別、処理境界、ABI、data relocation、転送、配置、capture recipe。
- `tools/build_profile.py`: live-hook admission済み profileだけをゲームROMへ適用。現在はGradius v0.1だけ。
- `tools/build_fixture.py`: 元kernelを共通coreで実行する隔離fixture。新3作の完成ゲームROMではない。
- `source/profile-harness.cpp`: 固定bsnes coreを使うcapture・元S-CPU oracle・SA-1 fixture frontend。
- `tools/verify_cases.py`: 同じ入力、出力/CPU状態/経路、最終RAM差分を検査。全busアクセスの観測器ではない。
- `tools/reproduce.py`: 4本をprofileから一括再現。最終保存前にこのCLIで再実行した。
- `tools/test_core.py`: 自作byteだけを使う37件の制限/拒否テスト。商用ROM不要。

## 必要な入力

本人所有の正規化ROMをprivate directoryへ置く。Gradiusの元`.smc`だけ512-byte copier headerを除去し、inventoryのSHAと照合する。他3本はheaderless。各ファイル名はprofileの`rom_id`に`.sfc`を付けたもの。

SPC700 IPLは本人のprivate資料として別途用意する。このrepoにはROM、IPL、state、RAM、画面、実行binaryを含めない。

## 固定coreとfrontend build

今回使ったcoreは公式bsnes `78474e5d39f58872dc21aca18cf9eb583b147fe7` に、既存研究のpassive CPU/SA-1 instruction hooksを適用したもの。[旧buildの入口](../gradius3-sa1-rom/README.md)と[出典・object hash](../../results/2026-10-11/sa1-generalization/source-provenance.json)を参照する。異なる版のobjectを混ぜない。

既存の承認済みbuild workspaceを指定する。`SFC_BSNES_WORK`に`build/0.o..32.o`、`SFC_BOUNDARY_WORK`に`upstream/`と`source/cpu.o`、`SFC_KERNEL_WORK`に`source/coprocessor.o`が必要。上流のfixture mainであるobject33はリンクしない。

```sh
export SFC_BSNES_WORK=/private/pinned-bsnes
export SFC_BOUNDARY_WORK=/private/passive-cpu-build
export SFC_KERNEL_WORK=/private/passive-sa1-build
python3 tools/build_harness.py local-build-1
```

buildと全emulator実行は`run_bounded.py`経由。1 core、nice+10、90秒、2GiB。既存resource recordの上書きを拒否する。ネットワークからのROM/tool取得やインストールは行わない。

## 再現

このディレクトリをcwdにし、空の新しいprivate出力先を指定する。

```sh
python3 tools/test_core.py
python3 tools/reproduce.py \
  --rom-dir /private/normalized-roms \
  --probe private/profile-probe \
  --ipl /private/ipl.rom \
  --out /private/sa1-reproduction-new \
  --observer-check
```

1. Gradius完成版を再生成し、固定SHAと照合。
2. 新3タイトルを元ROMでcold bootし、profileの最初の2呼出しを採取。
3. 同一入力を元S-CPUと共通coreのSA-1へ渡し、検証。
4. `--observer-check`指定時はcaptureをobserver offでも実行し、WRAM/画面/stateをbyte比較。

出力directoryのROMや`.input/.output/.state/.ppm`はprivateのまま扱う。`summary.json`も公開する前に生のregister値などを整理する。公開用集計は`results/`に分けている。

## 負の対照・合成branch・連続protocol

上のCLIが作ったprivate directoryを使用する。これらは自動公開せず、新しいresource記録を作る。再実行には別出力コピーか別directoryが必要。

```sh
export SFC_CASE_DIR=/private/sa1-reproduction-new
export SFC_ROM_DIR=/private/normalized-roms
export SFC_PROBE=/path/to/this/experiment/private/profile-probe
export SFC_IPL=/private/ipl.rom
python3 tools/negative_execution.py
python3 tools/synthetic_branches.py
python3 tools/repeat_protocol.py
```

negativeは超魔界村のbank変換忘れと魂斗羅copyback忘れ。合成branchは実captureで通らなかったKonami leafの分岐を含む。repeatは魂斗羅と超魔界村各258回、初期値以外は前回出力を次の入力へ渡し、元S-CPU系列とSA-1系列を比較する。IRQ/NMI競合を含む元ゲーム進行ではない。

## 現在の受入制限

LoROM map `$20` / type `$00`、native mode、root RTL、追加領域を使う最大2MiBの配置、固定予約I-RAM ABIに限定する。opcode/controlと混同するdata relocation、bank跨ぎ、危険なDBR、未対応のPC/stack依存命令などを拒否する。

この静的検査だけで、任意のdata依存、stack discipline、ROM mirror、MMIO所有権や割込み安全性が証明されるわけではない。profile監査と実CPU比較が必要。未実証の新タイトルprofileは`isolated-kernel-only`で、live ROM生成器に渡しても拒否される。

GPL-3.0-only。自己作成のemitter/検証コード。既存の人間作成SA-1 game portのsourceを含めない。
