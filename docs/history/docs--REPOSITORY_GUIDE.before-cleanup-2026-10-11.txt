# リポジトリ案内

[目的・要約](../README.md) → [現在の課題](../ROADMAP.md) → 以下の実装・証拠、の順で読む。ここは案内であり、新しい測定結果や全試験の成功を追加するものではない。

## 最新の共通runtime

[6タイトル適用matrix](SA1_APPLICABILITY_MATRIX.md) → [FF6 caller/NMI契約](SA1_FF6_PUBLICATION_CONTRACT_2026-10-11.md) → [再現CLI](../experiments/sa1-profile-runtime/README.md)。計算同値・転送費用・consumer公開・全ゲームmapper/saveを別の層で確認する。


[RS1 scatter adapter](SA1_SCATTER_JOB_ADAPTER_2026-10-11.md) → [再現CLI](../experiments/sa1-profile-runtime/README.md) → [集計](../results/2026-10-11/sa1-scatter-jobs/README.md)。自然job段階は1c54103固定、現在はRS1隔離workerまで。live mapper/save/HDMA安全性と分けて読む。


[自然な仕事量と必要adapter](SA1_NATURAL_JOB_ADAPTERS_2026-10-11.md) → [再現CLI](../experiments/sa1-profile-runtime/README.md) → [集計](../results/2026-10-11/sa1-natural-jobs/README.md)。展開code/RTS/DBR/pointerの狭い共通契約と、RS1のHDMA候補を区別する。前段source/saveのmanifestはa212263固定時点。


[6タイトルのmapper・保存契約](SA1_SIX_TITLE_SOURCE_SAVE_CONTRACTS_2026-10-11.md) → [再現CLI](../experiments/sa1-profile-runtime/README.md) → [集計](../results/2026-10-11/sa1-six-title-contracts/README.md)。共通coreとprofileを継続使用し、元source mapperと独立fixtureを分ける。以下の動的/公開段階のartifact manifestはe66dab5固定時点の記録として読む。


[動的参照・割込み公開の結果](SA1_DYNAMIC_AND_PUBLICATION_CONTRACTS_2026-10-11.md) → [現在の再現CLI](../experiments/sa1-profile-runtime/README.md) → [新しい集計](../results/2026-10-11/sa1-dynamic-publication/README.md)。

以下の4タイトル段階はf974時点の履歴として読む。

[4タイトルの到達点と制約](SA1_FOUR_TITLE_GENERALIZATION_2026-10-11.md) → [core/profile/reproduce CLI](../experiments/sa1-profile-runtime/README.md) → [集計とmanifest](../results/2026-10-11/sa1-generalization/README.md)。独立したprototypeを一つのexperiment内にまとめ、root toolsとの二重正本は作らない。既存Gradius ROM generatorは固定成果として保持し、新coreによるbyte一致を検査する。

## 実装・結果・再現を選ぶ

| 目的 | 読む資料 | 実装・設定 | 保存結果 |
| --- | --- | --- | --- |
| 基礎計測と合成試験 | [初期再現](REPRODUCE.md)、[実装](IMPLEMENTATION.md) | [初期checker](../tools/check_bottleneck_evidence.py) | [第1段階](../results/2026-10-07/verification.json) |
| 処理単位probe | [第2A](PHASE2A_PROBES.md) | [checker](../tools/check_work_probes.py) | [第2A](../results/2026-10-07/phase2a-verification.json) |
| CPU時間モデル合成比較 | [第2B](PHASE2B_CPU_MODEL.md) | [checker](../tools/check_cpu_counterfactual.py) | [第2B](../results/2026-10-07/phase2b-verification.json) |
| 通常速度の場面再現 | [手順](REPRODUCE_SCENE.md)、[到達記録](GRADIUS3_BUBBLE_ARRIVAL_2026-10-08.md) | [checker](../tools/check_scene_replay.py)、[入力生成](../tools/make_frame_movie.py)、[recipes](../recipes) | [通常再現](../results/2026-10-08/bubble-cpu/normal-replay.json) |
| anchor固定CPU比較 | [手順](ANCHORED_CPU_MODEL_2026-10-08.md)、[泡場面](GRADIUS3_BUBBLE_CPU_COMPARISON_2026-10-08.md) | [checker](../tools/check_anchored_cpu_counterfactual.py) | [比較](../results/2026-10-08/bubble-cpu/comparison.json) |
| 実際の更新見送り | [guardと候補](GUARD_AND_CANDIDATE_EVIDENCE_2026-10-08.md)、[probeの意味](GRADIUS3_JP_PROBE_SEMANTICS.md) | [guard](../tools/check_guard_trace.py)、[候補区分](../tools/check_candidate_partition.py) | [要約](../results/2026-10-08/guard-validation/summary.json) |
| 候補部分だけの時間変更 | [候補時計比較](CANDIDATE_CLOCK_RESULTS_2026-10-08.md) | [checker](../tools/check_candidate_clock_comparison.py) | [比較v2](../results/2026-10-08/candidate-clock/comparison-v2.json) |
| 移設費用の条件付き算術 | [費用評価](OFFLOAD_COST_ASSESSMENT_2026-10-08.md)、[依存関係](GRADIUS3_OAM_OFFLOAD_DEPENDENCIES.md) | [評価器](../tools/assess_offload_budget.py)、[テスト](../tools/test_assess_offload_budget.py) | [保存パッケージ](../checkpoints/offload-cost-2026-10-08/results/2026-10-08/offload-budget) |
| 超魔界村への計測移植 | [要約](../checkpoints/second-title-portability-2026-10-08/README.ja.md)、[再現条件](../checkpoints/second-title-portability-2026-10-08/REPRODUCE.ja.md) | [保存レシピ](../checkpoints/second-title-portability-2026-10-08/recipes) | [数値結果](../checkpoints/second-title-portability-2026-10-08/NUMERICAL-RESULTS.json) |
| OAM出力一致の限定検査 | [要約・制限](../checkpoints/oam-output-equivalence-2026-10-09/README.ja.md) | [保存checker](../checkpoints/oam-output-equivalence-2026-10-09/check_oam_trace.py) | [比較](../checkpoints/oam-output-equivalence-2026-10-09/comparison.json) |
| 通常OAM引渡し・転送費用・別候補 | [範囲・再現条件](SA1_TRANSFER_COST_2026-10-09.md) | [合成fixture差分0009](../patches/0009-sa1-shared-ram-transfer-fixture.patch)、[転送設定](../recipes/gradius3-jp-contiguous-copy-partial-costs.json)、[別候補設定](../recipes/gradius3-jp-alternate-work-clock-window.json) | [出典・ファイルmanifest](../results/2026-10-09/sa1-transfer/manifest.json)、[別候補比較](../results/2026-10-09/sa1-transfer/alternate-candidate-comparison.json) |
| 広い処理群と条件付き予算 | [境界・比較・限界](WIDE_GROUP_EVIDENCE_2026-10-09.md) | [非局所return差分0010](../patches/0010-validated-nonlocal-returns.patch) | [比較・テスト証跡](../results/2026-10-09/wide-group/evidence.json) |
| 候補のデータ配置・乗算依存 | [観測条件・数値検査の範囲](CANDIDATE_DATA_CONSTRAINTS_2026-10-09.md) | [アクセス観測0011](../patches/0011-candidate-data-access-census.patch)、[範囲上限0012](../patches/0012-bounded-complete-access-ranges.patch)、[数値checker](../tools/check_unsigned_multiply_contract.py) | [全追加成果manifest](../results/2026-10-09/candidate-access/manifest.json)、[観測証跡](../results/2026-10-09/candidate-access/evidence.json)、[数値結果](../results/2026-10-09/candidate-access/multiply-contract.json) |
| 実SA-1効果の判定条件 | [第1段階の評価・次の最小実測](FEASIBILITY_CRITERIA_2026-10-09.md) | 実装追加なし。保存済み一更新の固定条件による算術 | [倍率・追加費用の感度計算](../results/2026-10-09/candidate-access/feasibility-sensitivity.json)、[元の2領域会計](../results/2026-10-09/wide-group/evidence.json) |

## どのコピーを使うか

- 共通Pythonツールとその `test_*.py` はrootの `tools/` を入口とする。同じ階層のimportと、repo内fixtureを前提にしている。checker一つだけを別ディレクトリへコピーしない。
- rootの `recipes/` は対応資料に示したROM・schema・場面で使う設定。タイトル名だけで他のbuildや状態へ流用しない。
- `tools/check_unsigned_multiply_contract.py` は外部入力を取らず、全8-bit operand組をゼロ拡張して数値・byte順だけを検査する。ROM、エミュレータ、実機を実行せず、mode/待ち時間/実ゲームoperandの対応や速度向上は検証しない。
- `checkpoints/` は当時の相対パス、元のbyte列、出典、失敗記録を保つ保存パッケージ。開発用ツールを更新しても、過去の証拠を現在版に置き換えない。
- 費用評価のrootとcheckpointのtool/test・3レシピ・3文書、および0007/0008パッチの複製は、整理前mainでそれぞれ同じGit blobだった。複製は保存目的であり二つの開発正本ではない。
- OAMのcheckerはこの時点ではcheckpoint内だけに存在する。この限定試験を再確認するときは、そのREADME・入力条件とセットで使う。汎用現役ツールへ昇格済みとはしない。
- 第二タイトルの `source-review/` はレビュー用の一部ソース。完全なbuild用ツリーではない。そこからエミュレータを組み立てようとしない。
- checkpointの費用評価テストを単独で実行すると、既定の比較fixture相対パスがrootと異なる。rootのtool/testを使うか、資料にある `OFFLOAD_COMPARISON_FIXTURE` を明示する。

## パッチと固定ソース

パッチを**研究repo自身へ適用しない**。別の固定Yamabuki checkoutを対象とする。番号は段階を示すが、資料・親ソース・必要な参照binaryを確認してから選ぶ。

| 差分 | 前提・出典 |
| --- | --- |
| [0001](../patches/0001-bottleneck-evidence.patch) | 原版 `be4edb712f5c7c0f9c9a8688085f1dd39f6f4843`。[UPSTREAM](../metadata/upstream/UPSTREAM.json) |
| [0002](../patches/0002-logical-work-probes.patch) | 0001適用後。[第2A識別情報](../metadata/upstream/UPSTREAM-PHASE2A.json) |
| [0003](../patches/0003-cpu-timing-counterfactual.patch) | 0001/0002後。第2Aの参照binaryを先に保存。[第2B識別情報](../metadata/upstream/UPSTREAM-PHASE2B.json) |
| [0004](../patches/0004-anchored-cpu-counterfactual.patch) | 0001–0003後へのapply-checkが記録済み。[anchor識別情報](../metadata/upstream/UPSTREAM-ANCHORED.json) |
| [0005](../patches/0005-guard-and-candidate-evidence.patch) | 親ソース `644ee02bac01e7666a451b9a61a0e59f1a1fe713`。[guard識別情報](../metadata/upstream/UPSTREAM-GUARD.json) |
| [0006](../patches/0006-candidate-only-cpu-clock.patch) | 親ソース `e2b45bd1a66bfce312a920f5bc187aab471138c2`、出力 `e67555b2464f17886a357d5770d73928974f1877`。[段階manifest](../metadata/candidate-clock-2026-10-08/SOURCE-LICENSE-MANIFEST.json) |
| [0007](../patches/0007-explicit-unknown-initial-probe-prefix.patch) | 上記 `e67555b...` が親。出力 `0935ea513107b8e59db31f8d5bbc7817ae986147`。[第二タイトル再現](../checkpoints/second-title-portability-2026-10-08/REPRODUCE.ja.md) |
| [0008](../patches/0008-conditional-offload-budget.patch) | 上記 `0935ea...` が親。Python費用評価器の追加。[費用manifest](../checkpoints/offload-cost-2026-10-08/SOURCE-AND-EVIDENCE-MANIFEST.json) |
| [0009](../patches/0009-sa1-shared-ram-transfer-fixture.patch) | 親ソース `e40c2e78b2cb47e551764ddfa59de9f9895aef87`、出力 `ba51a1ae7d7d2d11ec3d1d699fa5405543e189f5`。合成転送fixtureと説明文書のみ。[manifest](../results/2026-10-09/sa1-transfer/manifest.json) |
| [0010](../patches/0010-validated-nonlocal-returns.patch) | 親 `ba51a1ae7d7d2d11ec3d1d699fa5405543e189f5` → `cbf24c8290ef1416d63883d559528e3af48d464d`。一意に検証できる非局所returnのみ。[広い窓manifest](../results/2026-10-09/wide-group/manifest.json) |
| [0011](../patches/0011-candidate-data-access-census.patch) | 親 `cbf24c8290ef1416d63883d559528e3af48d464d` → `a6c60af75fe620a10c067ff66e974da6334e76b9`。通常1倍・最初の候補1件のアクセス観測、128範囲。[manifest](../results/2026-10-09/candidate-access/manifest.json) |
| [0012](../patches/0012-bounded-complete-access-ranges.patch) | 親 `a6c60af75fe620a10c067ff66e974da6334e76b9` → `34e91e02ad244f4210740ef02310dbf7d194f756`。固定256範囲と境界試験。旧上限失敗も証跡に保持。[manifest](../results/2026-10-09/candidate-access/manifest.json) |

これは保存済み識別情報の対応表であり、今回の保存で0001–0012の全連結buildを再実行したという意味ではない。復元先で `git apply --check`、対応manifestのハッシュ、必要な段階の試験を確認する。ローカル研究ソースのcommitと、証拠を保存したこのrepoのcommitは別物である。0009の合成試験ソースは `ba51a1ae...`、通常OAM引渡しと別候補の既存実ゲーム記録は資料に示す `0935ea513107b8e59db31f8d5bbc7817ae986147` で、同じ実行buildとは扱わない。

`scripts/check.sh`、`check-phase2a.sh`、`check-phase2b.sh` は各段階の限定試験用。最新成果を全部保証する統一コマンドではない。時間・CPU・メモリ上限を保ち、対応する再現資料の条件に従う。

## 履歴ハッシュと複製の扱い

`metadata/candidate-clock-2026-10-08/` の [SHA256SUMS](../metadata/candidate-clock-2026-10-08/SHA256SUMS)、[SOURCE-LICENSE-MANIFEST.json](../metadata/candidate-clock-2026-10-08/SOURCE-LICENSE-MANIFEST.json)、[VERIFICATION.json](../metadata/candidate-clock-2026-10-08/VERIFICATION.json) は0006候補時計比較の保存時記録。後のREADME/ROADMAP追記後も当時のハッシュを保持していた。整理前mainでもREADME/ROADMAPの現在byte列とは不一致だった。破損の証拠やrepo全体の検証表とは扱わない。

当該段階の検証は、その[保存commit](https://github.com/nabu1979/romhack-sfc-performance-lab/tree/8f148baa4b59cada62bf155887f34991538f3a09)のファイル集合とmanifestを組にして行う。今回の整理は古いhashを書き換えて「再検証済み」にしない。移動したJSONとSHA256SUMSのbyte列は変更していない。内部のパスは当時のrepo rootまたは上流ソースを基準とする記録であり、移動先ディレクトリからの相対パスに読み替えない。対応は [metadata案内](../metadata/README.md) を参照する。

各checkpointのSHA256SUMSはそのフォルダを基準とするローカルな対象表であり、rootの全成果を包含しない。

A1とA1-repeatの同じ内容、空ログ、前後の同一hashは、反復一致や実行前後を示す個別の証拠である。同じbyte列だからという理由で削除しない。LICENSE複製も保存パッケージの出典を保つため残す。

## 今後の保存先

新しい共通機能は `tools/`、設定は `recipes/`、対応説明は `docs/` に置き、保存結果は `results/<日付>/<実験名>/` にまとめる。独立した保存パッケージが必要な場合のみ `checkpoints/<名前>/` を使い、現役コピーとの関係をここに一度案内する。READMEへ全経緯を積み上げず、現状はROADMAP、証拠は各資料、経緯は履歴へ分ける。

## 常駐状態と再利用できる受渡しの追加検証

- [値の寿命・具体的配置・残るABI](SA1_RESIDENT_CONTRACT_2026-10-09.md)
- [0013 private ordered trace差分](../patches/0013-private-live-contract-observer.patch)
- [再現用コードと手順](../experiments/sa1-resident/README.md)
- [集計とmanifest](../results/2026-10-09/sa1-resident/manifest.json)

raw traceには値が含まれるためrepoへ入れない。観測した二つのgame jobと、それぞれの形だけを使った自作SA-1試験を区別する。旧recipe名を参照していたbudget regression testは実在する3 recipeへ修正し、118 testsを通した。

## Gradius III kernelの実装・校正

この段階の対象はGradius IIIまで（2026-10-09利用者指示）。[同じkernelの配置と費用](SA1_KERNEL_2026-10-09.md)、[再現手順](../experiments/sa1-kernel/README.md)、[集計](../results/2026-10-09/sa1-kernel/summary.json)で、210回のwrapped実行、8経路の同一bsnes S-CPU校正、翻訳caller契約の代表経路を区別する。全選択処理のSA-1時間ではない。

## Gradius III combined partitionと判定の到達点

[場面の原因・具体案・費用・結論](SA1_PARTITION_2026-10-09.md)、[再現手順](../experiments/sa1-partition/README.md)、[集計manifest](../results/2026-10-09/sa1-partition/manifest.json)を現在の入口とする。全選択処理の二つのSA-1実行、実転送とdynamic ABI、保持状態を使う二回目、元のtailと次のNMI/DMA消費を区別して保存する。先のkernel・合成transfer資料は、その時点の限定結果として残す。

原ROM・入力値・state・raw trace・生成ROM・バイナリは含めない。観測on/off/on、失敗を検出するnegative control、実行上限、sample固有の所有権と時計差を明記する。現在の有限な完了範囲と残余は[ROADMAP](../ROADMAP.md)に整理した。当時は他タイトルの追加計画がなかった。現在は2026-10-11の明示依頼に基づく4タイトル段階を上記に記録している。


## HiROM設計の有限検査

[配置の記号検証](SA1_HIROM_LAYOUT_FEASIBILITY_2026-10-11.md)は、原本を読まず全8,388,608対象addressのsource-offset identityを比較する。MMC設定後のROM read関係に限定し、whole-game admissionは解除しない。コピーされた0x40FFC0 headerのExHiROM自動判定hazardも別gateとして記録。
