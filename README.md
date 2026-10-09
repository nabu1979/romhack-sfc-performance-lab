# SFC Performance Lab

SFC/SNESの処理落ちを、CPU処理不足・DMA/PPUの制約・意図的な待機に切り分け、SA-1化の見込みを根拠付きで評価する研究です。目標は、別タイトルにも適用できる解析・判定基盤です。

## まず読む

- **現在の到達点・次の検証:** [ROADMAP.md](ROADMAP.md)
- **コード・再現手順・証拠の入口:** [リポジトリ案内](docs/REPOSITORY_GUIDE.md)
- **過去の説明と経緯:** [保存履歴](docs/history/README.md)
- **研究の独立性と既存資料の扱い:** [方針](docs/INDEPENDENCE_AND_SCOPE.md)

## 現在確認できていること

2026-10-09、整理前の基準commitは `2ba2b5e0e4b9f390624afe6132b900b08abd85c2`。ここでは保存・確認済みの成果だけを案内します。

- Gradius III日本版の泡場面で、前の処理が終わらず次の更新を見送るbusyガードを確認しました。CPU側全体を2倍とする診断モデルでは、共通58処理のうち拒否を起こす処理数は58→4でした。
- OAM作成部分だけを2倍とするモデルでは、同じ58処理の経過時間は約19.73%減りましたが、拒否を起こす処理数は58のままでした。
- CPU側全体を2倍とした別の短い収録では、共通する一つの更新のOAM出力544バイトが一致しました。58処理すべてや画面全体の一致を証明した結果ではありません。
- 超魔界村への計測移植と、未知費用をunknownのまま保持する条件付き費用評価器を追加しました。

**実SA-1への移設・実機での改善効果・全ゲーム状態の同等性は未確認です。診断用の時間モデルを、ゲーム改造の完成やSA-1有効性の確定と読み替えません。**

## 構成

| 場所 | 役割 |
| --- | --- |
| `tools/`・`recipes/` | 共通checkerとゲーム別設定。用途・入力条件は案内を参照 |
| `patches/` | 固定したYamabukiソースへの段階別差分 |
| `docs/` | 技術説明・再現条件 |
| `results/` | 日付・実験別の保存済み観測結果 |
| `checkpoints/` | 元のパスとハッシュを保持した保存パッケージ。開発用コピーとは区別 |
| `scripts/` | 初期段階の限定試験。現在の全成果を一括検証するものではない |

rootの `SHA256SUMS`・`SOURCE-LICENSE-MANIFEST.json`・`VERIFICATION.json` は候補時計比較段階の**歴史的記録**です。現在のリポジトリ全体の検証表ではありません。適用範囲と確認先は[案内](docs/REPOSITORY_GUIDE.md#履歴ハッシュと複製の扱い)に明記しています。

## 入力とライセンス

商用ROM・セーブ・state・録画・実行バイナリは収録しません。本人のゲームデータはGoogle Driveの `マイドライブ / Projects / romhack-sfc-performance-lab` で受け渡し、repoには識別ハッシュと再現条件を残します。

Yamabuki由来の変更はGPL-3.0-only。[LICENSE](LICENSE)と各出典記録を保持します。固定原版は [oldmachines/yamabuki](https://github.com/oldmachines/yamabuki) の `be4edb712f5c7c0f9c9a8688085f1dd39f6f4843`、ツールチェーンはZig 0.16.0です。全Git履歴を取り込んだforkではなく、固定版・差分・証拠を保存する構成です。
