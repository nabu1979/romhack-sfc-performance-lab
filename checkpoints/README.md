# 歴史的な保存パッケージ

[全体案内](../docs/REPOSITORY_GUIDE.md#履歴ハッシュと複製の扱い)。各directoryの相対パス・元byte・出典・失敗記録・LICENSEを保持する。rootやexperimentsの開発正本とは別。

- [offload-cost-2026-10-08](offload-cost-2026-10-08/)：条件付き費用算術と固定checker。現行利用はrootの[tools](../tools/README.md)へ。checkpoint単独testでは `OFFLOAD_COMPARISON_FIXTURE` の基準pathに注意。
- [second-title-portability-2026-10-08](second-title-portability-2026-10-08/README.ja.md)：超魔界村への計測移植・119-job probe。ゲームSA-1完成版ではない。`source-review`は一部sourceのみ。
- [oam-output-equivalence-2026-10-09](oam-output-equivalence-2026-10-09/README.ja.md)：限定OAM出力照合と専用checker。

SHA256SUMSは当該folder内の対象表で、repo全体の成功表ではない。保存目的の複製は削除しない。
