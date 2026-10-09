# 出典・検証記録

[リポジトリ案内](../docs/REPOSITORY_GUIDE.md)へ戻る。

元のrootにあった7個のJSONと対応するSHA256SUMSを用途別にまとめた。実行時の設定は [recipes/](../recipes)、測定結果は [results/](../results) を参照する。

## 固定ソースとパッチの出典

- [UPSTREAM.json](upstream/UPSTREAM.json): 原版YamabukiのURL・固定commit・ライセンス、初期パッチ、Zigの版と配布物ハッシュ。
- [UPSTREAM-PHASE2A.json](upstream/UPSTREAM-PHASE2A.json): 処理単位probe段階の親ソース、パッチ、変更ファイルのハッシュ。
- [UPSTREAM-PHASE2B.json](upstream/UPSTREAM-PHASE2B.json): CPU時間モデル段階の前提・参照binary・変更ハッシュ。
- [UPSTREAM-ANCHORED.json](upstream/UPSTREAM-ANCHORED.json): anchor固定比較のソース・binary識別と当時の検証概要。
- [UPSTREAM-GUARD.json](upstream/UPSTREAM-GUARD.json): busyガード観測段階のソース・配布ファイルのハッシュと検証概要。

## 候補時計比較の保存時記録

- [SOURCE-LICENSE-MANIFEST.json](candidate-clock-2026-10-08/SOURCE-LICENSE-MANIFEST.json): パッチ0006段階の出典・ライセンス・ファイル一覧とハッシュ。
- [VERIFICATION.json](candidate-clock-2026-10-08/VERIFICATION.json): 同段階を梱包した際の一致・ハッシュ・公開対象検査。エミュレータ試験の再実行を意味しない。
- [SHA256SUMS](candidate-clock-2026-10-08/SHA256SUMS): 同段階の照合表。現在のrepo全体を検証する一覧ではない。

この3ファイルの元の公開commitは [8f148baa](https://github.com/nabu1979/romhack-sfc-performance-lab/tree/8f148baa4b59cada62bf155887f34991538f3a09)。README/ROADMAP等には後から更新があるため、当時の対象集合・版と組にして解釈する。

## パスと履歴の読み方

- 移動した8ファイルは内容を1 byteも変更していない。元のファイル名も保持する。
- JSON内の `patches/...`・`tools/...`・`VERIFICATION.json` 等とSHA256SUMS内のパスは、当時のrepo rootまたは記録に示す上流ソースのパスを保持している。現在のこのフォルダを起点とする相対パスではない。
- 旧rootの `VERIFICATION.json` は現在 `metadata/candidate-clock-2026-10-08/VERIFICATION.json`、旧rootの `UPSTREAM-ANCHORED.json` は現在 `metadata/upstream/UPSTREAM-ANCHORED.json` にある。
- 過去のresults manifestや保存文書には記録当時の旧rootパスを残している。現在の入口リンクはREADME・リポジトリ案内・対応する技術文書からたどれる。
- `sha256sum -c` をこのディレクトリで実行して現在版全体の成功を判断しない。元の対象集合を照合し、当時からの内容変更と移動を区別する。
- root配置を要求する実行コード・build設定はない。今後の出典・検証記録も対象段階の分かるフォルダへ置く。
