# OAM作成区間だけの2倍モデル：時間短縮はあるが、拒否された処理数は変わらない

## 結果

Gradius III日本版の保存済み2面泡場面を、同じanchorと120フレーム分の入力から1倍（A1）→候補内のみ2倍（B2）→1倍再試行（A1-repeat）の順に実行した。共通する完了58処理（開始カウンタ4204〜4261）は、全件で指定WRAM 160バイトの結果SHA-256が一致した。

| 共通58処理の観測 | A1 | B2 |
| --- | ---: | ---: |
| 経過master cycles合計 | 32,619,018 | 26,182,530 |
| busy拒否を受けた処理数 | 58 | 58 |
| busy拒否のイベント数 | 61 | 58 |
| 設定VBlank締切を超えた処理数 | 58 | 58 |

経過時間は6,436,488 cycles、約19.73%減った。ただし拒否を受けた処理は58件のままで、拒否がなくなった共通処理は0件だった。機械判定は `localized_acceleration_reduces_time_but_not_busy_job_count`。以前のCPU全体2倍モデルで観測した58→4件の改善を、今回のOAM候補だけの加速へそのまま移すことはできない。

B2だけが完了した末尾4262・4263は共通合計へ含めていない。末尾未完了と初期不明区間も保存した。A1の生JSONとwatchログはそれぞれ再試行とバイト一致し、旧1倍参照とは、候補用メタデータを除く物理フレーム・probe・状態・入力・設定が一致している。

## 何を2倍にしたか

root JSLの呼出元$0082A2、候補entry $008EF1、復帰先$0082A6をレシピで固定した。native JSL、対象PC、stackを検証してrootをarmし、候補entryから正しいroot RTLまでのCPU時間とCPU所有アクセスをモデル上で短縮する。候補内の子呼出しは対象となる。root callerは同一bank内で成立し、bank境界のwrapは認めない。

arm後に新たに入るNMI/IRQは、dispatch、handler、handlerの子呼出し、対応するRTIまで1倍のまま。既に動作中の外側NMI/IRQ内から正しく呼び出された候補は対象となり得る。DMA/HDMA、PPU/APUの公称scheduler、cart chipの時間は変更しない。開始state以前の呼出し・割込み履歴は推定せず、初期の不明prefixは1倍・未評価のまま保持する。

比較器の最終版は、各処理の設定締切をその開始後の最初の物理VBlankレコードへ結び付ける。任意の後続VBlankへの差し替えを拒否する。最終14試験と実データの比較が成功した。

## 別候補の失敗

ゲーム更新候補$00829E→$00878E→$0082A2は1倍のbaselineで `return_stack_mismatch` により停止した（終了コード1、0.67秒、JSON出力0バイト）。この候補の2倍試行は行っておらず、速度改善や同等性の結果は存在しない。失敗要約と資源記録のみを収録し、壊れた生エラーログは収録していない。

## 保存済み検証と限界

- core 27件成功（declaration-smoke試験を含む）。27件すべてが独立した候補機能試験という意味ではない。
- frontend 10件成功、Debug headless build成功。
- A1/B2/A1-repeat、各guard照合、最終比較器14件、最終実データ比較が成功。
- 各実行は逐次、1コア、nice +10、90秒timeout、address space 2 GiB。詳細は[資源記録](../results/2026-10-08/candidate-clock/resources.json)。
- sourceのみのレビューでcoreの阻害事項は報告されなかった。この梱包作業ではエミュレーター・build・試験を再実行していない。

160バイトの一致はOAM全体、全WRAM、映像、音声、ゲーム全状態の同等性を証明しない。busy writerの意味はROM固有レシピに依存し、plain watchログ単独では同一run由来や完全性を証明できない。一般的なCPU原因、全ゲーム同等性、SA-1適性はすべて `unknown` を維持する。SA-1移設、共有bus競合、転送・同期費用や実機校正は未検証。

このphase 6 checkpointはローカルのレビュー用。前提のphase 5は公開commit `881cbc5daa289612aae4ed4e283c45a0a5e7edbf`（tree `464f15e75861a15460fe7a69daf854619f01e477`）で反映され、26ファイルのbyte/blob一致まで確認されたと親作業から報告された。phase 6は未公開であり、この梱包作業では公開README/ROADMAPやsourceを変更していない。

## 再現

### 保存データだけの比較

ROM・state・movie・実行ファイルなしで比較器の再計算ができる。Python 3を使用し、出力先には未使用名を指定する。以下は手順であり、梱包時に実行した記録ではない。

```bash
R=results/2026-10-08/candidate-clock
python3 tools/check_candidate_clock_comparison.py \
  --a1 "$R/A1.json" --b2 "$R/B2.json" --a1-repeat "$R/A1-repeat.json" \
  --guard-a1 "$R/guard-A1.json" --guard-b2 "$R/guard-B2.json" \
  --guard-a1-repeat "$R/guard-A1-repeat.json" \
  --ordinary-reference "$R/ordinary-reference.json" \
  --output comparison-reproduced.json
cmp "$R/comparison-v2.json" comparison-reproduced.json
```

guardも `tools/check_guard_trace.py --trace "$R/A1.stderr" --report "$R/A1.json" --recipe recipes/gradius3-jp-nmi-guard.json --output guard-A1-reproduced.json` で再計算できる。B2、A1-repeatも対応する組を使う。最終比較器の試験対象は `python3 -m unittest discover -s tools -p test_check_candidate_clock_comparison.py -v`（保存ログは14件）。コピーした他のcheckerと試験fixtureはimport依存のため同梱している。

### 元の入力から再採取

上流固定commit `be4edb712f5c7c0f9c9a8688085f1dd39f6f4843` と既存0001〜0005のsource系列から、親commit `e2b45bd1a66bfce312a920f5bc187aab471138c2` を用意する。本packageは追加patch0006だけを含む。親に対する `git apply --check` 成功を確認してから別checkoutへ適用する。期待する変更後treeは `047d71409979eb963baa2b5a5e214e07c5afd7f2`。Zig 0.16.0のDebug・diagnostics有効headlessを用いる。

私的入力の本体は同梱しない。A1.jsonにあるloaded ROM SHA-256、movie SHA-256、anchor SHA-256へ一致する、使用権限のある元入力が必要。ROMは `47ddf3204dc99421f6029eaaed4eaa1a6660b5ddf2f07a5c2cd5879c70ca9043`、正規化movieは `2fb9875e0ee7faed07c01c25494bf56e7dda2b70baeccd0d350fc6d295a4d92f`、介入前anchorは `6c7f7844db90268c5b2cc22804aa348460bd3d26232b0666fa77e0e35987383d`。パスは各自の保管先を環境変数で指定する。

Linuxの資源制限例（`ONE_CPU`にはその環境で許可された1コアを選ぶ）:

```bash
bounded() (
  ulimit -v 2097152
  timeout --signal=TERM --kill-after=3s 90s nice -n 10 taskset -c "$ONE_CPU" "$@"
)
```

1→2→1を逐次実行し、`SPEED`を順に1、2、1、`LABEL`をA1、B2、A1-repeatとする。`OUT`は新しい私的出力ディレクトリにする。watchは必ずstderrへ分離し、stdoutへ混ぜない。

```bash
bounded "$HEADLESS" "$ROM" --bottleneck-report \
  --movie "$MOVIE" --skip 1 --frames 119 \
  --work-probe recipes/gradius3-jp-nmi-tail-sequence-probe.json \
  --experimental-anchored-cpu-speed "$SPEED" \
  --experimental-anchor-state-sha256 6c7f7844db90268c5b2cc22804aa348460bd3d26232b0666fa77e0e35987383d \
  --experimental-candidate-window recipes/gradius3-jp-oam-clock-window.json \
  --watch 003A-003C > "$OUT/$LABEL.json" 2> "$OUT/$LABEL.stderr"
```

更新候補用レシピは失敗の再現対象であり、有効な加速区間として流用しない。元の開始入力が異なる再実行は、ここに保存した結果と同じケースとは扱わない。

## ファイルの出典

[manifest](../metadata/candidate-clock-2026-10-08/SOURCE-LICENSE-MANIFEST.json)にsource commit・11変更ファイル・コピー元の種別・各SHA-256・GPL-3.0-onlyの出典を収録した。[VERIFICATION.json](../metadata/candidate-clock-2026-10-08/VERIFICATION.json)は梱包時の検査結果、[SHA256SUMS](../metadata/candidate-clock-2026-10-08/SHA256SUMS)はmanifestを含むファイルの照合用。ROM/state/movie/imageや実行バイナリ本体、私的絶対パス、token、Drive IDは含めない。
