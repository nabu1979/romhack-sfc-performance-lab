# 第二タイトルへの計測移植チェックポイント

2026-10-08 UTC。既存成果をローカルで整理したレビュー用パッケージ。
今回、新しいビルド・テスト・エミュレータ実行・GitHub 書込みは行っていない。

## 到達点

超魔界村 日本版で、開始 PC が見えていない先頭の終了マーカーを明示的に除外する
計測オプションを適用した。allow_initial_unmatched_end の既定値は false。
true の場合も、開始を一度も観測していない epoch の最初の unmatched end
一件だけを別記録にする。開始時刻、所要時間、結果ハッシュ、完了件数を捏造しない。
二件目の unmatched end、開始後の unmatched end、nested start、clock/accounting
不整合、結果サイズ不正等は引き続き失敗する。変更は二つの計測ソースのみ。

- 有効な二回の JSON は全 175,279 bytes 一致。
- SHA-256: 6af89245c83f5eeece69b5aa0384126df8e7392e47d4997c3521545f1dc734d6
- 完了 119 jobs、末尾未完了 1 job、開始不明の先頭終了 1 件を別記録。
- 120 計測区間の accounting は全件一致。最初の一つは部分フレーム。
- 過去ログでは focused core tests 25/25、frontend tests 12/12、headless build 成功。
  全テストスイートを通したという意味ではない。
- Gradius の旧 1x 参照 JSON と今回回帰 JSON も全バイト一致。
  これは超魔界村の全ゲーム状態が旧 build と同値という証明ではない。

## 数値と解釈の限界

フレーム計測合計は CPU 41,938,630、GDMA 835,792、HDMA 59,280、
経過 42,833,702 master cycles（約 1.994373494 emulated 秒）。
CPU 等の排他的区分の和が経過値に一致する。host 実行秒数とは別物。
119 完了 jobs の経過は 189,736–259,006 cycles、合計 24,685,068。
設定した「開始後の次 VBlank」までの余裕は 80,128–148,508 cycles。
全完了 job がこの設定期限内だったが、ゲーム更新全体・本来の締切の意味は未検証。
先頭部分フレームと開始不明 prefix、末尾未完了 job は別の境界概念として保持する。
最後の未完了 job の開始は最終フレーム計測境界後の runFrame 残り区間にある。

WRAM 02c3 は 8-bit slot scheduler count、02c4 は別の NMI count。
二つを 16-bit 更新番号として扱わず、recipe に sequence_u16_offset を設定していない。
CPU が遅さの原因か、SA-1 で改善するかはともに unknown。

## 描画比較と過去 replay

同じ生成入力スケジュールの 1,800 frames を accurate で完走した過去ログがあり、
20.442 host 秒、終了コード 0。最終 PPM は fast 側 600 frames × 3 段階の
到達画像と全バイト一致した。画像 SHA-256:
488bfc65e3902b3a0a7eb00e764d508bab9fd1d209e42e99758452c07a2520d2

以前の画面確認は両モードとも HUD と黒い playfield。混雑場面、操作成立、
独立エミュレータとの互換性は確認していない。同一エンジンの renderer-mode agreement
に限定する。生成 movie は end hash を持たず、cross-core の録画 replay 同値ではない。

normal-replay は prefix 採取より前の別 build による二回比較。
保存済み七種類の出力は今回も元ファイルを照合し全バイト一致を確認した。
この過去 build 内の再現性を、新 prefix build との同値へ拡張しない。

## 失敗・無効記録

1. 初回 strict probe の unmatched_end が今回の opt-in の契機。
2. skip を省略した再試行は既定 300 に対して movie が 120 frames しかなく、
   0 samples。終了コード 0 でも無効。reports/invalid-repeat-default-skip300.json
   と対応ログを保持し、成功に数えていない。修正版は明示 --skip 0。
3. fast タグ movie を accurate で読ませた試行は core 不一致で終了コード 1。
4. accurate で --dump-ppu を指定した試行は fast union 参照で panic、終了コード -6。
   unsupported diagnostic を外した再実行だけが成功。修正コードは追加していない。
   名前に valid とあるログも、この失敗を表すので成功と読まないこと。

## ファイルと出所

- patches/: commit 0935ea513107b8e59db31f8d5bbc7817ae986147 の差分
- source-review/: 変更した二ファイルの同 commit 全文
- recipes/: マーカー設定、入力スケジュール、段階到達条件
- reports/: 生の数値レポート一回分、無効試行、Gradius 回帰、過去 replay
- NUMERICAL-RESULTS.json / VERIFICATION.json: 集計と今回の静的検証
- SOURCE-MANIFEST.json: commit、tree、88 source/build ファイル SHA と出所制限
- evidence/: 過去ログ・リソース記録。空ログも原状保持
- manifests/: コピー原本/置換後 SHA、配布しない入力・成果物の識別情報
- REPRODUCE.ja.md / SANITIZATION.md / LICENSE / SHA256SUMS

生レポートの collector_revision は古い固定文字列で exact_modified_tree_revision は null。
変更せず保存した。SOURCE-MANIFEST は現ソースの commit 対応を補うが、
過去実行 binary と source/build の独立した対応証明ではない。
旧 normal-replay の manifest は 87 ファイルで、現 prefix manifest と 7 ファイルが異なり、
candidate_timing.zig も未収録。現 prefix binary の SHA は保存時点の識別情報に限定する。

patch の親は e67555b2464f17886a357d5770d73928974f1877。
このパッケージは差分とレビュー用ソースであり、親の全ソースは含まない。
GPL-3.0-only の既存表示を保持し、元 LICENSE をそのまま収録した。
ROM・state・movie・画像・audio・memory dump・実行形式は含めない。
SHA256SUMS は自身を除く全同梱ファイルを対象とする。
