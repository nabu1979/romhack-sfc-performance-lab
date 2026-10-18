# Gradius III JP SA-1 experiments

## 最新の通常順プレイ版: Fix5（2026-10-18）

Fix5 repairs two missed fixed-option parent lookup reads while retaining SA-1 execution.
See [the focused report](../../docs/GRADIUS3_OPTION_FIX_2026-10-18.md) for the
normal-acquisition/full-equipment comparison, exact byte scope, regressions and
clean-reset requirement. The exact final ROM passed 272 tests, normal and pause-code
option checks, the 38-check menu contract, stage-2 bubble/boss traversal and the
45,600-frame demo regression. ROM/BPS distribution remains owner-private.

通常順の再生成は `python3 tools/build_coldboot_resident.py --source SOURCE --output private/fix5.sfc --report private/fix5.json`。元の本人提供ROMが必要です。ROM、BPS、firmware、保存状態はこのrepoに含めません。


## 前版 Fix4 の修正記録（2026-10-18）

[泡・2面ボス修正の記録](../../docs/GRADIUS3_BUBBLE_FIX_2026-10-18.md)を参照してください。Fix3の武器選択・1面→2面修正を引き継ぎ、2面の泡、上下のアニメーション帯、その直後のボス処理の移設漏れを修正しました。SA-1高速化を維持しています。

Fix4 の再生成には当時の commit d6cfe92a360a7727f57932979c9f3b9a2e3725fa を使用してください。現在のビルダーは Fix5 を生成します。

新規起動から2面ボス撃破・3面入口までの検証は、専用frontendによるD4だけの被弾死抑止を含みます。補助は配布ROMに含まれず、無補助完走や全面・実機保証ではありません。各範囲・回帰結果は上記記録と `results/fix4-*.json` に明示しています。

以下は初期OAM v0.1実験の歴史的記録です。最新の通常順版とビルダーを取り違えないでください。

## 初期 Gradius III JP: live SA-1 OAM ROM v0.1

2026-10-11。本人提供の headerless 日本版から、起動・通常入力で動作する SA-1 ROM を生成する独立実装です。毎回の実ゲーム状態を受け取り、OAM 生成ルーチン全体を SA-1 の I-RAM で動かします。ゲームロジック全体の移植ではありません。

- [結果・制約](../../docs/GRADIUS3_SA1_ROM_2026-10-11.md)
- [保存済み集計](../../results/2026-10-11/gradius3-sa1-rom/)
- [先行する二つの固定 job の研究](../sa1-partition/README.md)

## ROM の再生成

Python 3 標準ライブラリのみ。元 ROM は変更しません。repo rootから `cd experiments/gradius3-sa1-rom` を実行したdirectoryで以下を実行します。

```sh
mkdir -p private
python3 tools/build_rom.py /private/path/gradius3-jp.sfc private/gradius3-jp-sa1-oam-v01.sfc
SFC_SOURCE_ROM=/private/path/gradius3-jp.sfc python3 -m unittest discover -s tools -p 'test_rom_tools.py' -v
python3 tools/bps_patch.py create /private/path/gradius3-jp.sfc private/gradius3-jp-sa1-oam-v01.sfc private/gradius3-jp-sa1-oam-v01.bps --report private/bps-roundtrip.json
```

入力 SHA-256 は `47ddf3204dc99421f6029eaaed4eaa1a6660b5ddf2f07a5c2cd5879c70ca9043`、524288 bytes。別 revision、他地域、512-byte copier header 付きは拒否します。生成物は 1048576 bytes、SHA-256 `d3be649c1e26c62cab0f3091dfa80cb7107169646526df3c3bbfd55183b9e124`。

BPS は自作 reader で roundtrip を検証済みです。650 bytes の元コードは SourceCopy 参照にし、ROM からコピーする内容をパッチに埋め込みません。自作 emitter として追跡できる boot/interface/worker、および28 bytesの relocation差分 を含みます。配布 ROM は私的な Drive で扱い、repo には生成コードと識別値のみ保存します。

## 実ゲーム検証器

`source/game-harness.cpp` は固定 bsnes commit `78474e5d39f58872dc21aca18cf9eb583b147fe7` の headless frontend。既存研究の passive CPU/SA-1 hooks を使います。emulation 100%、accurate PPU/DSP、FastMath/DelayedSync/Hotfixes 無効。研究者向け build のみで、ユーザーが ROM を遊ぶ際には不要です。

既存の [bsnes build](../bsnes-sa1/README.md)、[kernel hooks](../sa1-kernel/README.md)、[boundary CPU hooks](../sa1-partition/boundary/README.md) を準備し、それぞれの実際の作業 directory を指定します。保存済み object 0–32 のみを使い、fixture 用 main の 33.o は使いません。

```sh
export SFC_BSNES_WORK=/work/sfc-bsnes-20261009
export SFC_KERNEL_WORK=/work/sfc-sa1-kernel-20261009
export SFC_BOUNDARY_WORK=/work/sfc-sa1-partition-20261009/boundary
export SFC_PARTITION_WORK=/work/sfc-sa1-partition-20261009
python3 tools/build_harness.py reproduce-1
python3 tools/run_bounded.py --record resources/boot-reproduce-1.json -- \
  private/game-probe private/gradius3-jp-sa1-oam-v01.sfc source/sa1.bml \
  /private/path/ipl.rom 600 private/boot private/inputs.txt
```

SPC IPL 64 bytes は正規の SNES firmware を私的に用意します。この実測では公式 Snes9x `apu/bapu/smp/iplrom.cpp` の同一 IPL を参照しました。firmware や実行 binary は公開しません。入力は `frame_index decimal_button_mask` の1行1frame、未指定frameは0です。host mask は SNES順 Up=2048, Down=1024, Left=512, Right=256, B=32768, A=128, Y=16384, X=64, L=32, R=16, Select=8192, Start=4096。

第7引数で private bsnes state を読めます。`SFC_POKES` は場面準備のみに使う RAM 書換えオプションで、改造 ROM には含まれません。`SFC_OBSERVER_OFF=1` は passive observer を無効化します。実行器は frame 終端の結果を保存した後で state serialization を行うため、同期 serialization に伴う追加 work を計測窓へ混入させません。

`build_rom.py --baseline` は対照用の同じ SA-1 カートを生成し、OAM call だけを元 S-CPU routine のままにします。通常 LoROM と SA-1 は state format が異なるため、この対照を同一 state 比較に用います。元 LoROM 自体の起動・通常操作比較も別に記録します。

## 公開と権利

自作 source は GPL-3.0-only。ゲームの著作権は権利者にあります。元 ROM、改造 ROM、raw memory、state、音声・映像、IPL、実行 binary は repo に含めません。元 ROM を自分で提供しなければ改造 ROM を再生成できません。

場面入力は `scene-recipe.json` と `python3 tools/make_inputs.py scene-recipe.json private` で再作成できます。記録時の sparse file と全frame出力版のhashは別記し、mask列の一致を確認しています。`tools/summarize_evidence.py` はこの実行系列のprivateログが揃った作業directoryで、公開可能な集計とresource recordだけを再出力する補助です。

## 2026-10-15: stage-six tentacle follow-up

The bounded [stage-six collision experiment](../../docs/GRADIUS3_STAGE6_COLLISION_2026-10-15.md) adds a stage-scoped FastROM clone on top of v0.1. It does not replace the original v0.1 builder. See the report for measured2.8–6.1% update-count gains in three prepared600-frame tentacle windows, state/audio validation and remaining hardware/full-playthrough limits. Reproduction is in `tools/build_stage6_collision.py` and `stage6-scene-recipe.json`.
