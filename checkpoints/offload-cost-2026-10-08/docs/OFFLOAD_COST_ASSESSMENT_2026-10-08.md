# 条件付きオフロード費用評価

既存の独自計測A/B/Aから、候補CPU処理を別の処理時間へ置き換える場合の費用予算を計算する。新しいエミュレーション、SA-1変換、外部実装の流用は行わない。

## 実データで確認したこと

Gradius III日本版の泡場面で一致した58区間を使用。OAM候補のみ2倍のCPU時計モデルでは、経過時間は32,619,018から26,182,530 master cyclesへ減少したが、busyを観測した区間数は58のまま。これは既存A/B/Aの観測である。

今回の評価器は、候補呼出し内の割込み時間を取り除かず、候補CPUだけ12,867,408 cyclesを置換対象とする。残す経過時間は19,751,610 cycles。各A1区間の開始時刻と非候補処理時間を固定し、候補計算と全追加費用をゼロと置くと、設定期限内30区間・期限超過28区間になる。これは独立した各区間の予算で、成立する新しい実行スケジュールや最適化後のbusy回数を予測していない。

実SA-1の費用を与えていない通常の結果は、58区間とも unknown_missing_costs、sa1_potentialもunknown。起動、入力転送、候補計算、出力転送、同期手続の5項目を不足として示す。未知値をゼロへ置き換えない。

## 計算規則と制限

条件付き経過時間 = 観測A1経過時間 − A1候補CPU時間 + 非重複の直列費用合計。

同期費用は、候補計算やコピーの時間を二重に含めない手続費用に限る。重なりによる短縮は計上しない。入力・状態の配置、アドレス互換性、実SA-1命令時間やバス競合はこの式から確定しない。時間を変更すれば割込みやDMAの発生関係も変わり得るため、固定条件の計算値をリプレイの結果へ読み替えない。

対応入力は現在のcandidate-clock-comparison schema v1で、16bit連番と160-byteのWRAM投影を持つ比較結果。超魔界村の8bit scheduler counterはこの入力条件を満たさない。ハッシュは入力ファイルを固定するが、実測の真正性や全ゲーム状態の同値を認証しない。この評価器は元のA/B/A・ガード検証器を置き換えない。

## 実行と再現

Python標準ライブラリだけを使用する。研究repoのルートから実行する。

    python3 -B tools/assess_offload_budget.py --comparison results/2026-10-08/candidate-clock/comparison-v2.json --expected-comparison-sha256 987c53f4e52cc5e83941a46c0bbf8b334357adab76ef15941a881febbd6049b6 --recipe recipes/gradius3-jp-offload-costs-unknown.json --output unknown-costs.json

ゼロ費用は recipes/gradius3-jp-offload-zero-scenario.json による、明示的な楽観仮定。intervalの例も算術の例であり、測定したSA-1費用ではない。既存ファイルへの上書きや入力の上書きは拒否する。

    python3 -B -m unittest discover -s tools -p test_assess_offload_budget.py -v

別の場所にfixtureを置く場合はOFFLOAD_COMPARISON_FIXTUREで指定する。全25テストが通過。最初の実行0.406秒、テスト入力パスのrepo互換修正後0.402秒。計算モデル本体は同じSHAのまま。実データCLIのunknownとzeroの2実行は0.104秒と0.097秒、各約14.4MiB。全てCPU1コア、nice+10、90秒、2GiB上限で順番に実行した。

モデル本体SHA-256: 6fc7d9ccd2dd993a38a20dfe742bebc0569c4657d03daed6a23d9ff0777cf75e

独立の読取レビューで、候補区間の包含・時計会計・割込み保持・設定期限の計算を確認。設定max_jobsと投影内sequence offsetの境界を補強し、テスト済み。外部SA-1実装はモデル本体・テスト・費用例の入力に使用していない。

