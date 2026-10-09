# SFC Performance Lab

SFC/SNES の処理落ちについて、CPU・DMA・PPU の制約と意図的な待機を区別し、SA-1 化を検討するための根拠を蓄積する研究リポジトリです。複数タイトルで再利用できる計測・再現・検証の基盤を目指します。

## 2026-10-09: 現在の検証基準と追加チェックポイント

現在の基準は、固定した入力・anchor・場面での限定比較です。Gradius III泡場面の候補CPUだけ2倍の比較は共通58処理・160バイト投影まで確認済みです。今回、CPU側全体の1倍→2倍→1倍による短い別収録では、共通する更新4204→4205のOAM出力544バイトが一致しました。全58処理のOAM、描画pixel、次のDMA消費、実SA-1への移設を確認した結果ではありません。

- [OAM出力の限定一致と失敗記録](checkpoints/oam-output-equivalence-2026-10-09/README.ja.md)・[比較結果](checkpoints/oam-output-equivalence-2026-10-09/comparison.json)
- [第二タイトルの計測移植](checkpoints/second-title-portability-2026-10-08/README.ja.md)・[数値結果](checkpoints/second-title-portability-2026-10-08/NUMERICAL-RESULTS.json)・[追加パッチ0007](patches/0007-explicit-unknown-initial-probe-prefix.patch)。超魔界村では完了119・末尾未完了1・開始不明prefix1を分離し、反復JSONが全バイト一致しました。混雑場面・操作成立・CPU原因は未確認です。
- [条件付きオフロード費用評価](docs/OFFLOAD_COST_ASSESSMENT_2026-10-08.md)・[保存済み結果](checkpoints/offload-cost-2026-10-08/results/2026-10-08/offload-budget)・[追加パッチ0008](patches/0008-conditional-offload-budget.patch)。実SA-1費用はunknownです。追加費用ゼロの例による期限内30・超過28は、A1の開始予定を固定した算術であり、実際のbusy回数の予測ではありません。

第二タイトルと費用モデルのパッケージは元の相対パスとSHA256SUMSを保持しています。[独立検証の意味と既存資料の扱い](docs/INDEPENDENCE_AND_SCOPE.md)・[利用者の関与が必要な地点](docs/USER_INVOLVEMENT_2026-10-08.md)も参照してください。人が得た先行結果とdotが得た結果を区別し、実SA-1有効性と他タイトル・他場面への一般化はunknownを維持します。

## 2026-10-08: OAM作成だけ2倍にした比較

候補関数だけを速くする時間モデルを追加しました。2面泡場面でOAM作成だけを2倍にすると、同じ58処理の経過時間は約19.73%減りましたが、busy拒否を受けた処理数は58→58でした。拒否された機会は61→58へ減り、指定160バイトの結果ハッシュは全件一致しました。CPU側全体2倍での58→4件という改善とは分けて扱います。

初期の不明区間と新たな割込みは1倍、DMAと周辺時計は固定します。51項目のコア/frontend/比較試験と独立レビューを通し、通常1倍と同じ物理記録も確認しました。[結果・再現手順](docs/CANDIDATE_CLOCK_RESULTS_2026-10-08.md)・[比較結果](results/2026-10-08/candidate-clock/comparison-v2.json)・[追加パッチ0006](patches/0006-candidate-only-cpu-clock.patch)。SA-1有効性と全ゲーム状態の同等性は未確定です。

## 2026-10-08: 実際の更新拒否と部分加速の限界

泡場面のコードとtraceを照合し、前のゲーム更新・描画準備が終わらずbusyガードで次の更新と転送を見送る動作を確認しました。同じ58処理で拒否を起こした処理数はCPU側1倍→2倍モデルで58→4、拒否された更新機会の総数は61→4です。従来の設定締切判定とも全58件で一致しました。

OAM作成部分は経過時間の約39.5%ですが、58処理中27処理はその開始前に最初の更新機会を逃していました。各処理の観測済み開始時刻とOAM前の実行予定を固定した場合、そのOAMだけを速くしても既に起きた27件を取り戻せません。連続した改良後の再生でも27件が残るという予測ではありません。ROMごとの設定を使うガードcheckerと候補区間checkerを追加し、実データと計53件のpure/frontend試験で検証しました。

[結果・再現・限界](docs/GUARD_AND_CANDIDATE_EVIDENCE_2026-10-08.md)・[機械可読の要約](results/2026-10-08/guard-validation/summary.json)・[追加パッチ0005](patches/0005-guard-and-candidate-evidence.patch)。SA-1への移設費用、共有bus競合、全状態の同等性は未検証で、有効性は unknown を維持します。

## 2026-10-08: 2面泡場面のCPUモデル比較

コード解除後の泡場面を通常速度で2回再生し、画像列・音声・終了state等の一致を確認しました。続く1倍→CPU側2倍→1倍比較では、更新カウンタで対応付けた58probe処理の160バイト結果が全一致し、設定VBlank超過が58件から4件へ減りました。共通probe処理の時間合計は32,619,018→16,283,061 master cyclesでした。

この場面はCPU側時間短縮に強く反応しました。ただし部分的な結果範囲と診断モデルでの確認です。ゲーム全体のCPU原因・SA-1有効性の出力は unknown を維持します。[結果と限界](docs/GRADIUS3_BUBBLE_CPU_COMPARISON_2026-10-08.md)・[比較全文](results/2026-10-08/bubble-cpu/comparison.json)を参照してください。

1面で先行した同じ比較も記録しました。[共通実装・1面結果](docs/ANCHORED_CPU_MODEL_2026-10-08.md)、[追加パッチ0004](patches/0004-anchored-cpu-counterfactual.patch)、[固定ソースと検証](UPSTREAM-ANCHORED.json)に再現条件を収録しています。

## 2026-10-08: 2面の泡場面へ到達

既存の日本版面select・無敵コードを使い、Gradius IIIの2面で複数の泡が出る場面へ到達しました。無敵の保持を停止しても2値が残ったため、一度通常の無シールド値00へ戻し、書込みなし120フレームで00と4オプション射撃の継続を確認しました。到達前後のstateは私的に保全し、repoには手順とハッシュだけを記録しています。

到達時点では反復再生と比較が未完了でした。その後の限定比較は上記に追加し、SA-1有効性は unknown を維持しています。[到達・解除の確認範囲](docs/GRADIUS3_BUBBLE_ARRIVAL_2026-10-08.md)、[結果](results/2026-10-08/gradius3-jp-bubble-arrival.json)、[区間別手順](recipes/gradius3-jp-bubble-arrival-segments.json)を参照してください。

## 2026-10-08: 実ゲームの通常速度再現（先行記録）

受領ROM4本を静的に識別し、最初の実ケースとしてGradius III日本版の1面導入部を確認しました。ゲーム内コマンドで通常ショット・ミサイル・4オプション・SHIELDを装備し、120フレームの射撃を2回再生して、画像ハッシュ列・音声・終了state・メモリ等の一致を検証しました。開始stateは公開したボタン列から再生成でき、ROM/state本体をrepoへ保存する必要はありません。

この区間ではゲーム更新カウンタが107回進み、隣接画像が同一になる箇所が13回ありました。119区間のCPU/GDMA/HDMA時間会計は全て一致しました。これは通常速度の再現と観測であり、CPU原因・SA-1有効性の判定は `unknown` です。この先行記録時点では2面の泡場面は未到達でした。上記の到達記録を追加しています。

- [確認範囲・限界・次の地点](docs/NORMAL_SPEED_REPLAY_2026-10-08.md)・[再現手順](docs/REPRODUCE_SCENE.md)
- [検証結果](results/2026-10-08/scene-verification.json)・[反復再生](results/2026-10-08/gradius3-jp-stage1-replay.json)・[処理区間の観測](results/2026-10-08/gradius3-jp-stage1-update-probe.json)
- [汎用の短区間再生checker](tools/check_scene_replay.py)・[ケース別レシピ](recipes)・[入力4本の識別](results/2026-10-08/input-identities.json)

## 第2B段階の限定的な CPU 時間モデル比較

第2Bチェックポイントでは、生成ソースが分かる5種類の合成プログラムを、基準1倍 → CPU側2倍 → 基準1倍で比較しました。長いCPUループは同じ期待結果を保ち、処理時間が 592,018 → 296,009 → 592,018 cycle となって、設定上の締め切り超過が解消しました。64 KiB GDMA は固定転送だけで予算を超え、CPU側を短縮しても超過が残りました。

ここでの `high` / `low` は、確認済みの合成処理に対する「指定した CPU 時間モデルで設定上の超過を解消できるか」の限定的な応答です。短いCPU処理・意図的な待機・HDMAとの混合例は `unknown` を維持します。任意のゲーム用レシピの意味、単独レポートの CPU 原因、SA-1 有効性は引き続き未検証・`unknown` です。

このモデルは CPU の命令・内部時間に加え、CPU が行う ROM/WRAM 等のアクセス待ち時間も短縮します。実機の CPU オーバークロックや SA-1 移植の代用にはしません。GDMA/HDMA が所有する転送アクセスは倍率から除外し、その途中の時刻も限定試験で確認しています。

- [第2B段階のモデル・結果・制限・再現手順](docs/PHASE2B_CPU_MODEL.md)
- [出典・固定ソース識別情報](UPSTREAM-PHASE2B.json)・[追加パッチ 0003](patches/0003-cpu-timing-counterfactual.patch)
- [検証結果](results/2026-10-07/phase2b-verification.json)・[A/B/A の合成観測記録](results/2026-10-07/phase2b-counterfactual-fixtures.json)
- [資源使用量](results/2026-10-07/phase2b-resources.json)・[検証対象ハッシュ](results/2026-10-07/phase2b-source-manifest.json)
- [再現スクリプト](scripts/check-phase2b.sh)・[比較と失敗条件の検査](tools/check_cpu_counterfactual.py)

再現時は 0001 → 0002 を適用して第2Aの比較参照プログラムを保存し、その後で 0003 を適用します。以前のパッチ・観測記録は保持しています。

第2B時点のpower-on実験モードは fast core・自動region・補助チップなし・power-on・skip=0・明示した1〜120フレーム・ROMハッシュ付きprobeに限定します。movie、state、SRM、各種patch等との併用は未対応です。既存のAPU時間巻き戻しの問題を避けるため、DMA/HDMAが実際のAPUポートにアクセスした収録も拒否します。

第2B時点では実ゲームでの因果検証は未実施でした。一般化には対象ROM・場面・入力再生・処理境界と結果を定め、ゲーム内の意味を検証したうえで、同期を確認できる入力再生と比較の仕組みを実装する必要があります。

## 第2A段階: 処理単位プローブ

2026-10-07 の第2Aチェックポイントでは、ROM の SHA-256 に結び付けたレシピで開始 PC・完了 PC・結果 WRAM 範囲を指定し、処理単位の経過時間、CPU/GDMA/HDMA 内訳、結果ダイジェストを記録できるようにしました。タイトル固有の条件分岐は共通の観測処理へ埋め込まず、設定をレシピに分けています。

開始後の最初の VBlank を「設定上の締め切り」として記録します。実際のゲーム更新境界・必要な結果・本来の締め切りに対応しているかは未検証です。長い計算、意図的な待機、GDMA のいずれもこの締め切りを超える合成例があり、超過だけで CPU 不足とは判定しません。CPU 原因と SA-1 有効性は引き続き `unknown` です。

- [第2A段階の仕様・観測結果・再現手順](docs/PHASE2A_PROBES.md)
- [第2A段階の出典と固定版](UPSTREAM-PHASE2A.json)・[追加パッチ 0002](patches/0002-logical-work-probes.patch)
- [検証結果](results/2026-10-07/phase2a-verification.json)・[合成観測記録](results/2026-10-07/phase2a-fixtures.json)
- [資源使用量](results/2026-10-07/phase2a-resources.json)・[検証対象ハッシュ](results/2026-10-07/phase2a-source-manifest.json)
- [限定試験スクリプト](scripts/check-phase2a.sh)・[合成入力とレシピの生成・確認](tools/check_work_probes.py)

原版に 0001、0002 の順で適用します。第1段階の資料とパッチはそのまま残しています。CPU の速度変更、実ゲーム用レシピの意味の検証、SA-1 の `high` / `low` 判定はこのチェックポイントに含めません。

## 第1段階: 計測基盤

2026-10-07 時点の初回チェックポイントです。[Yamabuki](https://github.com/oldmachines/yamabuki) の固定版に適用するパッチ、ソース監査、合成テストとその実行記録を収録しています。手元の RS1 原版を用いた起動時の限定確認も、ゲームプレイの分析とは分けて記録しています。

この段階で追加したもの:

- S-CPU・GDMA・HDMA の時間を分離し、独立したエミュレート経過時間との一致を検査する計測
- ウォームアップを集計から除く計測区間と、開始・終了境界の明示
- 短い入力ポーリング欠落区間のカウンター幅修正と、記録上限の明示
- 計測条件・再現情報・不確実性を含む `--bottleneck-report` の JSON 出力
- 商用ゲームを使わない合成回帰テストと、小さな合成結果例

SA-1 の有効性は現在すべて `unknown` と出力します。ゲームの更新周期や締め切り、CPU が遅延の原因であること、移植する処理の範囲、転送・同期コストを検証するまでは、`high` / `low` を確定しません。この初回時点ではゲームプレイ中の処理落ちを未検証でした。後続の限定比較は上記に記録しています。実SA-1による速度向上の測定とゲームROMの改造は未実施です。

## 第1段階の収録内容

- [出典・固定版・変更ファイル](UPSTREAM.json)
- [適用パッチ](patches/0001-bottleneck-evidence.patch)
- [変更前ソースの監査](docs/SOURCE_AUDIT.md)
- [実装と解釈上の制限](docs/IMPLEMENTATION.md)
- [再現手順](docs/REPRODUCE.md)
- [検証結果](results/2026-10-07/verification.json)・[資源使用量](results/2026-10-07/resources.json)
- [RS1 原版の起動時限定結果](results/2026-10-07/rs1-boot-only.json)（無入力・180 フレーム実行、先頭 60 を除いた 120 区間）
- [合成入力の結果例](results/2026-10-07/synthetic-example.json)・[検証対象のハッシュ](results/2026-10-07/source-manifest.json)
- [合成 smoke test](tools/check_bottleneck_evidence.py)・[限定試験の実行スクリプト](scripts/check.sh)

初回ソース監査は変更前の固定版に対する静的調査です。その後の修正・試験結果は実行記録に分けています。監査本文にある「未実行」は監査時点の状態を表します。

## 固定する原版

- 原版: [oldmachines/yamabuki](https://github.com/oldmachines/yamabuki)
- commit: [`be4edb712f5c7c0f9c9a8688085f1dd39f6f4843`](https://github.com/oldmachines/yamabuki/commit/be4edb712f5c7c0f9c9a8688085f1dd39f6f4843)
- ツールチェーン: Zig 0.16.0
- ライセンス: GPL-3.0-only

このリポジトリには Yamabuki の全 Git 履歴を取り込んでいません。固定 commit と適用可能な差分で変更を追跡します。再現手順に従って原版を取得し、パッチを適用してください。原版のライセンス、著作権表示、ソース内の出典コメントを保持します。

## 結果を読む際の注意

- 時間はホスト PC の処理時間ではなく、Yamabuki が扱うエミュレートされた master cycle です。実機での精度校正は未実施です。
- CPU + GDMA + HDMA を、独立して観測した経過時間と照合します。WAI/STP は CPU 時間の内数です。STP を余剰 CPU 能力として扱いません。
- 命令や GDMA は原子的に実行されます。最初の部分区間や理想的な映像境界からのずれは明示し、架空のサブ命令時刻に分配しません。
- 入力ポーリングがないことだけでは、処理落ちや CPU 不足を証明できません。固定アドレスのループも、意図的な待機と確定できません。
- 新しい証拠出力は fast core・自動 region 判定に限定します。非対応の指定、per-lap movie、フレーム途中の初期状態などは受け付けません。動的な overscan 変更などで一度のフレーム実行に VBlank 境界が 0 回または 2 回現れる場合も拒否します。
- movie の識別情報と再生同期の証明は別です。現段階の movie は `sync_unverified` として扱います。
- PPU のスプライト数・タイル数制限などのフレーム別出力、実ゲームでの意図的な待機の確定、他タイトル・他場面へのCPU時間モデル比較の一般化、SA-1の実費用・移設可能性は今後の課題です。条件付き費用評価器は上記の限定条件で追加しました。
- 従来の `--sa1-report` や変換向け集計は引き続きヒューリスティックです。新しい区間別の物理計測や、検証済みの SA-1 推奨と同一視しません。
- 合成テストの成功は、実ゲームでの汎用的な原因判定や SA-1 有効性の検証完了を意味しません。

## 試験と再現

RS1 原版の起動時確認では、無入力で 180 映像フレームを実行し、先頭 60 を除いた 120 区間すべてでクロック会計が一致しました。これは実 ROM での出力形式と時間集計の限定確認です。対象シーンの処理落ちや SA-1 化の効果は判定していません。ROM 本体は含めず、ハッシュと計測結果を保存しています。

実行済みの対象、制限、所要時間、メモリ使用量は試験記録を参照してください。初回検証は CPU 1 コアへの割り当て、低い実行優先度、時間・メモリ上限を設けた限定試験です。全テスト群や大規模 ROM コーパスの検証結果としては扱いません。GitHub Actions による CI の成功も主張していません。

商用 ROM、ユーザーのセーブデータ・録画、エミュレーターの実行バイナリ、大規模コーパスは収録しません。合成入力はテスト用ソースから一時生成します。

次の検証段階は [ROADMAP.md](ROADMAP.md) に整理しています。

## ゲームデータの非公開受け渡し

原版 ROM と必要なセーブデータ・再現入力の受け渡し先は、Google Drive の `マイドライブ / Projects / romhack-sfc-performance-lab` です。2026-10-07 に本人所有・共有なしを確認しました。最初は直下に置き、対象タイトルが増えたらタイトル別に分けます。

ゲームデータ本体はこのリポジトリへ追加しません。リポジトリには解析コード、再現手順、入力の識別ハッシュ、検証結果を残します。データの受領と現在の計測モードでの対応可否は別であり、第2Bの movie・state・SRM 等の制限は引き続き適用されます。

## ライセンス・出典

Yamabuki 由来の変更は GPL-3.0-only です。[LICENSE](LICENSE) に原版の GPL v3 本文を保持しています。変更対象・日付・原版の識別情報は同梱の出典記録とパッチを参照してください。原版開発者がこの研究の判定や変更内容を承認したという意味ではありません。

