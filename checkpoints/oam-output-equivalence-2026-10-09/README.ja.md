# OAM出力の限定一致チェックポイント

2026-10-09 UTC。既存watchと固定ソース0935ea513107b8e59db31f8d5bbc7817ae986147を使った、Gradius III日本版の泡場面の短い収録結果。エミュレータ変更や外部SA-1実装の参照・移植は行っていない。このパッケージ化ではビルド・テスト・エミュレータを再実行していない。

## 確認できた範囲

CPU側全体の1倍→2倍→1倍再試行の3フレーム収録で、共通更新番号4204→4205のOAM出力バッファ全544バイト（物理WRAM $3C00–$3E1F）が一致した。これは候補関数だけの2倍比較とは別の収録である。OAM SHA-256は4b0db3f8f490cf7907de6e1a40fbc29df98f6e15288dcbe53809ddd9930f47ae。

各対象jobの開始を含み終了を含まない時計区間で544バイトすべてが独立に上書きされ、GDMA/HDMAの差分はともに0、実際のsystem-bank $2180 WRAMデータportへの書込みも0だった。この条件下で、CPU watchの物理bank $7Eの記録から最終書込み値を復元した。初期stateのバッファ値や未観測の書込みは推測していない。各区間の160バイト管理領域hashも一致した。

全traceは1倍2,228件・2倍3,618件・1倍再試行2,228件で、process全体の4,096件上限に届いていない。checkerは未加工stderrの各行を検査し、不正形式・上限到達・時計逆行・範囲外記録を拒否する。1倍とその再試行の全JSONと全traceはそれぞれ全バイト一致した。checkerの既存7テスト成功ログを添付した。

## 既存の時間・busy観測との対応

timing-crosscheck.jsonで、同じ更新4204→4205の開始/終了時計、計測差分、管理領域hash、設定期限が、既存のCPU側全体比較とguard記録に一致することを照合した。1倍は631,178 master cycles・期限余裕−298,976、2倍は315,125 cycles・余裕+23,344。既存guard記録では、この同じprefixのbusy拒否は1→0だった。

元資料はrepoのresults/2026-10-08/bubble-cpu/{A1,B2,A1-repeat}.jsonとresults/2026-10-08/guard-validation/{guard-1x,guard-2x}.json。OAM一致の収録と既存guard収録は別processであり、同時採取と主張しない。

## 失敗と資源記録

全6実行の合計host時間は3.905秒、最大child RSS上限観測は20,316 KiB。各実行のargv、終了コード、上限、時間、レポート/trace hashをcommand-resource-manifest.jsonに収録した。

- 最初の6フレーム試行は、公開済みstrict recipeが開始未観測の終了マーカーをunmatched_endとして拒否した。成功には数えない。
- allow_initial_unmatched_end=trueだけを加えた派生recipeで先頭不明区間を分離したが、2倍の6フレーム試行は4,096件上限に達した。OAM一致には使わない。
- その後の3フレームA1/B2/A1-repeatだけを共通更新の出力一致に使った。派生recipeはrecipes/probe-initial-prefix.jsonに保持した。

## 限界と再確認に必要なもの

証明したのは共通する一つの完了更新のOAM出力一致まで。過去58更新すべて、他場面、全ゲーム状態、描画pixel、次のS-CPU DMA消費までの所有権、実SA-1での速度や移設可能性へは一般化しない。2倍側にある次の完了更新は1倍側と対応する完了更新がないため、共通比較を増やす根拠にはしていない。

check_oam_trace.pyとtest_check_oam_trace.pyは検査のソース。比較の再計算には非配布の生traceとreportが必要で、このチェックポイント単独でゲーム収録を再現できるとはしていない。比較済みの数値・識別hashをcomparison.json、試行判断とソース箇所をfeasibility.json、出所と置換前後SHAをSOURCE-AND-EVIDENCE-MANIFEST.jsonに保存した。ローカル絶対rootは${RESEARCH_ROOT}へ置換し、元ファイルは変更していない。

ROM・state・movie・画像・audio・生memory/trace・実行形式・認証情報は含めない。GPL-3.0-onlyと元LICENSEを保持する。SHA256SUMSは自身を除く全同梱ファイルを対象とする。
